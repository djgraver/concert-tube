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
    return f"{i:02d}_{c['id']}" + (f"_alt{c['_lane']}" if c.get("_lane") else "") + f"_{t}"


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


def timeline_lanes(c):
    """A clip's segments in timeline order, split into lanes so none overlaps another in its lane.
    Uploads that repeat a stretch get its second copy on an 'alt' lane instead of losing it."""
    lanes = []
    for x in sorted((dict(x) for x in c["segments"]), key=lambda x: x["timeline_offset"]):
        for lane in lanes:
            prev = lane[-1]
            prev_end = prev["timeline_offset"] + prev["b"] * (prev["t1"] - prev["t0"])
            if x["timeline_offset"] >= prev_end - 0.5:       # touching (within an edit's slop): same lane
                if x["timeline_offset"] < prev_end:
                    cut = (prev_end - x["timeline_offset"]) / x["b"]
                    x["t0"] += cut
                    x["timeline_offset"] = prev_end
                lane.append(x)
                break
        else:
            lanes.append([x])
    return [[x for x in lane if x["t1"] - x["t0"] >= 1] for lane in lanes]


def write_wav(c, segs, out_path, bits=24):
    """One 48 kHz WAV per clip on the timeline clock: silence up to each segment, then that segment's
    audio resampled by its drift ratio. Sample 0 is the timeline start."""
    codec = {16: "pcm_s16le", 24: "pcm_s24le", 32: "pcm_f32le"}[bits]
    enc = subprocess.Popen([tool("ffmpeg"), "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-",
                            "-c:a", codec, "-rf64", "auto", out_path], stdin=subprocess.PIPE)
    zeros = np.zeros((CHUNK, 2), np.float32)
    written = 0
    for x in segs:
        target = int(round(x["timeline_offset"] * SR))
        while written < target:
            k = min(CHUNK, target - written)
            enc.stdin.write(zeros[:k].tobytes())
            written += k
        skip = written - target            # rounding overlap with the previous segment
        # No input seek (-ss before -i): with Opus in Matroska it is not sample-accurate (a seek near 0
        # drops a whole 20 ms frame, other seeks land ~1 ms late). Decode from the start like sync's
        # analysis audio does and cut with atrim, which counts samples. Costs ~3 s per 1000 s skipped.
        t0 = c["audio_origin"] + x["t0"]
        dec = subprocess.Popen([tool("ffmpeg"), "-v", "error", "-i", c["path"], "-map", "0:a:0", "-ac", "2",
                                "-ar", str(SR), "-af", f"atrim=start={t0:.6f}:duration={x['t1'] - x['t0']:.6f},"
                                f"asetpts=PTS-STARTPTS,aresample=resampler=soxr:precision=28", "-f", "f32le", "-"],
                               stdout=subprocess.PIPE)
        # in = 48 kHz on the clip's clock; out = 48k*b samples, i.e. 48 kHz on the reference clock
        rs = soxr.ResampleStream(SR, SR * x["b"], 2, dtype="float32", quality="VHQ")
        while True:
            buf = dec.stdout.read(CHUNK * 8)
            last = len(buf) < CHUNK * 8
            y = rs.resample_chunk(np.frombuffer(buf[: len(buf) // 8 * 8], np.float32).reshape(-1, 2), last=last)
            if skip and len(y):
                d = min(skip, len(y))
                y, skip = y[d:], skip - d
            if len(y):
                enc.stdin.write(np.ascontiguousarray(y, np.float32).tobytes())
                written += len(y)
            if last:
                break
        dec.wait()
        if dec.returncode:
            sys.exit(f"audio decode failed for {c['id']}")
    enc.stdin.close()
    enc.wait()
    if enc.returncode:
        sys.exit(f"WAV write failed for {c['id']}")
    return written


def frames_to_tc(frames, fps):
    nominal = round(float(fps))
    f = int(frames)
    return f"{f // (3600 * nominal):02d}:{f // (60 * nominal) % 60:02d}:{f // nominal % 60:02d}:{f % nominal:02d}"


def render_video(c, x, out_path, wav_path, fps, enc="libx264", crf=18, preset="medium", reuse=False):
    """One segment as frame-aligned CFR video with drift-corrected timing, muxed with the matching
    slice of the clip's padded WAV, timecode = its timeline position."""
    o, b = x["timeline_offset"], x["b"]
    f0 = math.ceil(o * fps - 1e-6)                  # first timeline frame this segment covers
    F = float(f0 / fps)                              # its time on the timeline
    X = c["audio_origin"] + x["t0"] + (F - o) / b    # matching source point, in ffmpeg's filter timebase
    n_frames = math.floor((o + b * (x["t1"] - x["t0"]) - F) * fps)
    dur = float(n_frames / fps)
    pre = max(0.0, X - 3.0)                          # fast seek to just before, then trim exactly
    Xr = X - pre
    vf = (f"[0:v:0]trim=start={Xr:.6f},setpts=(PTS-{Xr:.6f}/TB)*{b:.9f},"
          f"fps=fps={fps.numerator}/{fps.denominator}:start_time=0:round=near,format=yuv420p,"
          f"trim=end_frame={n_frames}[v]")
    venc = ["-c:v", enc, "-crf", str(crf), "-preset", preset, "-g", str(round(float(fps)) * 2)] if enc == "libx264" \
        else ["-c:v", "prores_ks", "-profile:v", "1", "-pix_fmt", "yuv422p10le"]
    if enc != "libx264":
        vf = vf.replace("format=yuv420p,", "")
    tail = ["-c:a", "pcm_s24le", "-timecode", frames_to_tc(f0, fps), "-movflags", "+faststart",
            "-video_track_timescale", str(fps.numerator)]
    have = _frame_count(out_path) if reuse else None
    if have is not None and n_frames - 3 <= have <= n_frames:   # a last stretch can end a frame or two early
        # same picture as before: keep the encoded video, only put the (re-written) WAV slice back in
        tmp = out_path[:-4] + ".remux.mov"
        subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-i", out_path, "-ss", f"{F:.6f}", "-t", f"{dur:.6f}",
                        "-i", wav_path, "-map", "0:v:0", "-map", "1:a", "-c:v", "copy", *tail, tmp], check=True)
        os.replace(tmp, out_path)
    else:
        subprocess.run([tool("ffmpeg"), "-v", "error", "-stats", "-y", "-ss", f"{pre:.6f}", "-i", c["path"],
                        "-ss", f"{F:.6f}", "-t", f"{dur:.6f}", "-i", wav_path, "-filter_complex", vf,
                        "-map", "[v]", "-map", "1:a", *venc, *tail, out_path], check=True)
    v = stream(ffprobe(out_path), "video")
    w, h = int(v["width"]), int(v["height"])
    rot = 0
    for sd in v.get("side_data_list", []):
        rot = int(sd.get("rotation", 0) or 0)
    if rot in (90, -90, 270, -270):
        w, h = h, w
    # the source's video track often ends a frame or two before its audio: report what was written
    return dict(mov=out_path, start_frame=f0, frames=_frame_count(out_path) or n_frames, width=w, height=h)


def _frame_count(path):
    """Video frames in an existing render, or None if there is no usable file."""
    if not os.path.exists(path):
        return None
    r = subprocess.run([tool("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=nb_frames",
                        "-of", "csv=p=0", path], capture_output=True, text=True)
    try:
        return int(r.stdout.strip())
    except ValueError:
        return None


def render_all(sync, dirs, fps=None, bits=24, video=True, enc="libx264", crf=18, preset="medium", log=print,
               reuse_video=False):
    placed = []
    for c in sync["clips"]:
        if not c.get("segments"):
            continue
        for k, lane in enumerate(timeline_lanes(c)):
            if not lane:
                continue
            d = dict(c, _segs=lane, _lane=k)
            d["_start"] = lane[0]["timeline_offset"]
            d["_end"] = max(x["timeline_offset"] + x["b"] * (x["t1"] - x["t0"]) for x in lane)
            if k:
                d["title"] = c.get("title", c["id"]) + f" (alt {k})"
            placed.append(d)
    order = sorted(placed, key=lambda c: (c["id"] != sync["reference"], c["_lane"], c["_start"]))
    fps = Fraction(fps) if fps else pick_fps(placed)
    total = sync["timeline_duration"]
    need = sum(c["_end"] * SR * 2 * bits / 8 for c in placed)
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
        segs = c.pop("_segs")
        r = {k: val for k, val in c.items() if not k.startswith("_")}
        r.update(name=name, wav=wav, vfr=bool(v and is_vfr(c["path"], v)), renders=[])
        drift = ", ".join(f"{x['drift_ppm']:+.1f}" for x in segs)
        log(f"  [{i}/{len(order)}] {name}: WAV ({len(segs)} segment(s), starts {segs[0]['timeline_offset']:.3f} s, "
            f"drift {drift} ppm)")
        r["wav_samples"] = write_wav(c, segs, wav, bits)
        if video and v:
            log(f"  [{i}/{len(order)}] {name}: video ({'VFR' if r['vfr'] else 'CFR'} source "
                f"{v.get('avg_frame_rate')} -> CFR {float(fps):.3f}), {len(segs)} segment(s)")
            for k, x in enumerate(segs, 1):
                mov = os.path.join(dirs.render, name + (f"_s{k:02d}" if len(segs) > 1 else "") + ".mov")
                r["renders"].append(dict(render_video(c, x, mov, wav, fps, enc, crf, preset, reuse_video), segment=k))
        out.append(r)
    return dict(fps=f"{fps.numerator}/{fps.denominator}", sample_rate=SR, duration=total, clips=out,
                reference=sync["reference"])
