"""Render synced media: drift-corrected 48 kHz WAVs padded to timeline zero (Logic), and
CFR, drift-corrected, frame-aligned video clips (Resolve). Audio drift is corrected by
resampling with soxr at the exact measured ratio; video by scaling timestamps by the
same ratio before conforming VFR to CFR with ffmpeg's fps filter."""
import math, os, shutil, subprocess, sys
from collections import Counter
from fractions import Fraction

import numpy as np
import soxr

from .common import ffprobe, is_vfr, nominal_rate, snap_rate, stream, tool

SR = 48000
CHUNK = SR * 20


def safe_name(c, i):
    t = "".join(ch if ch.isalnum() or ch in " -_" else " " for ch in c.get("title", c["id"]))
    t = "_".join(t.split())[:48]
    return f"{i:02d}_{c['id']}_{t}"


def pick_fps(clips):
    rates = Counter()
    for c in clips:
        r = nominal_rate(c["path"])
        if r:
            rates[snap_rate(r)] += c["duration"]
    return rates.most_common(1)[0][0] if rates else Fraction(30000, 1001)


def disk_check(path, need_bytes):
    free = shutil.disk_usage(path).free
    if need_bytes > free * 0.95:
        sys.exit(f"Not enough disk: need about {need_bytes / 1e9:.1f} GB, {free / 1e9:.1f} GB free at {path}.")
    return free


def write_wav(c, out_path, pad_s, total_s, bits=24):
    """Decode the clip's audio, resample by the drift ratio, prepend silence, write a 48 kHz WAV."""
    b = c["b"]
    dec = subprocess.Popen([tool("ffmpeg"), "-v", "error", "-i", c["path"], "-map", "0:a:0", "-ac", "2", "-ar", str(SR),
                            "-af", "aresample=resampler=soxr:precision=28", "-f", "f32le", "-"],
                           stdout=subprocess.PIPE)
    codec = {16: "pcm_s16le", 24: "pcm_s24le", 32: "pcm_f32le"}[bits]
    enc = subprocess.Popen([tool("ffmpeg"), "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-",
                            "-c:a", codec, "-rf64", "auto", out_path], stdin=subprocess.PIPE)
    pad = int(round(pad_s * SR))
    written = 0
    zeros = np.zeros((CHUNK, 2), np.float32)
    while written < pad:
        k = min(CHUNK, pad - written)
        enc.stdin.write(zeros[:k].tobytes())
        written += k
    # in = 48 kHz on the clip's clock; out = 48k*b samples, i.e. 48 kHz on the reference clock
    rs = soxr.ResampleStream(SR, SR * b, 2, dtype="float32", quality="VHQ")
    while True:
        buf = dec.stdout.read(CHUNK * 8)
        last = len(buf) < CHUNK * 8
        x = np.frombuffer(buf[: len(buf) // 8 * 8], np.float32).reshape(-1, 2)
        y = rs.resample_chunk(x, last=last)
        if len(y):
            enc.stdin.write(np.ascontiguousarray(y, np.float32).tobytes())
            written += len(y)
        if last:
            break
    dec.wait()
    enc.stdin.close()
    enc.wait()
    if dec.returncode or enc.returncode:
        sys.exit(f"WAV render failed for {c['id']}")
    return written


def frames_to_tc(frames, fps):
    nominal = round(float(fps))
    f = int(frames)
    return f"{f // (3600 * nominal):02d}:{f // (60 * nominal) % 60:02d}:{f // nominal % 60:02d}:{f % nominal:02d}"


def render_video(c, out_path, wav_path, fps, enc="libx264", crf=18, preset="medium"):
    """Frame-aligned CFR video with drift-corrected timing, muxed with the matching slice of the padded WAV."""
    fd = 1 / fps
    o = c["timeline_offset"]
    f0 = math.ceil(o * fps - 1e-6)                 # first timeline frame this clip covers
    F = f0 / fps                                    # its time on the timeline
    s = (float(F) - o) / c["b"]                     # clip-clock seconds trimmed from the start
    X = c["audio_origin"] + s                       # same point in ffmpeg's filter timebase
    n_frames = math.floor((o + c["b"] * c["duration"] - float(F)) * fps)
    dur = n_frames / fps
    vf = (f"[0:v:0]trim=start={X:.6f},setpts=(PTS-{X:.6f}/TB)*{c['b']:.9f},"
          f"fps=fps={fps.numerator}/{fps.denominator}:start_time=0:round=near,format=yuv420p,"
          f"trim=end_frame={n_frames}[v];"
          f"[1:a]atrim=start={float(F):.6f}:end={float(F + dur):.6f},asetpts=PTS-STARTPTS[a]")
    venc = ["-c:v", enc, "-crf", str(crf), "-preset", preset, "-g", str(round(float(fps)) * 2)] if enc == "libx264" \
        else ["-c:v", "prores_ks", "-profile:v", "1", "-pix_fmt", "yuv422p10le"]
    if enc != "libx264":
        vf = vf.replace("format=yuv420p,", "")
    cmd = [tool("ffmpeg"), "-v", "error", "-stats", "-y", "-i", c["path"], "-i", wav_path, "-filter_complex", vf,
           "-map", "[v]", "-map", "[a]", *venc, "-c:a", "pcm_s24le", "-timecode", frames_to_tc(f0, fps),
           "-movflags", "+faststart", "-video_track_timescale", str(fps.numerator), out_path]
    subprocess.run(cmd, check=True)
    v = stream(ffprobe(out_path), "video")
    w, h = int(v["width"]), int(v["height"])
    rot = 0
    for sd in v.get("side_data_list", []):
        rot = int(sd.get("rotation", 0) or 0)
    if rot in (90, -90, 270, -270):
        w, h = h, w
    return dict(start_frame=f0, frames=n_frames, width=w, height=h)


def render_all(sync, dirs, fps=None, bits=24, video=True, enc="libx264", crf=18, preset="medium", log=print):
    placed = [c for c in sync["clips"] if "timeline_offset" in c]
    order = sorted(placed, key=lambda c: (c["id"] != sync["reference"], c["timeline_offset"]))
    fps = Fraction(fps) if fps else pick_fps(placed)
    total = sync["timeline_duration"]
    need = sum((c["timeline_offset"] + c["b"] * c["duration"]) * SR * 2 * bits / 8 for c in placed)
    if video:
        need += sum(c["duration"] * 1.2e6 for c in placed)   # ~10 Mb/s H.264 1080p
    disk_check(dirs.root, need)
    log(f"  timeline {fps.numerator}/{fps.denominator} fps, {total / 60:.1f} min, {len(placed)} clips, "
        f"about {need / 1e9:.1f} GB to write")
    out = []
    for i, c in enumerate(order, 1):
        name = safe_name(c, i)
        wav = os.path.join(dirs.logic, name + ".wav")
        v = stream(ffprobe(c["path"]), "video")
        r = dict(c, name=name, wav=wav, vfr=bool(v and is_vfr(c["path"], v)))
        log(f"  [{i}/{len(order)}] {name}: WAV (pad {c['timeline_offset']:.3f} s, drift {c['drift_ppm']:+.1f} ppm)")
        r["wav_samples"] = write_wav(c, wav, c["timeline_offset"], total, bits)
        if video and v:
            mov = os.path.join(dirs.render, name + ".mov")
            log(f"  [{i}/{len(order)}] {name}: video ({'VFR' if r['vfr'] else 'CFR'} source "
                f"{v.get('avg_frame_rate')} -> CFR {float(fps):.3f})")
            r.update(mov=mov, **render_video(c, mov, wav, fps, enc, crf, preset))
        out.append(r)
    return dict(fps=f"{fps.numerator}/{fps.denominator}", sample_rate=SR, duration=total, clips=out,
                reference=sync["reference"])
