"""End-to-end check on synthetic 'phone' clips with known offsets and clock drift, VFR video,
different EQ and crowd noise, and one clip that only overlaps another non-reference clip.

    python -m ctpipe.selftest  (from tools/, with the pipeline venv)
"""
import json, os, subprocess, sys, tempfile

import numpy as np
import soxr
from scipy import signal

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ctpipe import fcpxml, render, sync  # noqa: E402
from ctpipe.common import ShowDirs  # noqa: E402

SR = 48000
rng = np.random.default_rng(7)


def music(seconds):
    """Band-ish signal: drifting tempo, random chords, kick/snare, and a noisy 'vocal' line with gaps,
    so it isn't exactly periodic (real shows aren't either)."""
    n = int(seconds * SR)
    out = np.zeros(n, np.float32)
    pos, k = 0.0, 0
    while pos < seconds:
        beat = 60 / rng.uniform(100, 150)
        s, e = int(pos * SR), min(n, int((pos + beat) * SR))
        tt = np.arange(e - s) / SR
        if k % 4 == 0:
            chord = 110 * 2 ** (rng.integers(0, 24, 3) / 12)
        env = np.exp(-tt * rng.uniform(1.5, 5))
        for f0 in chord:
            for h, amp in ((1, .3), (2, .15), (3, .08)):
                out[s:e] += amp * env * np.sin(2 * np.pi * f0 * h * tt + rng.uniform(0, 6.3))
        out[s:e] += rng.uniform(.4, .9) * np.exp(-tt * 30) * np.sin(2 * np.pi * 55 * tt)
        if k % 2:
            out[s:e] += rng.uniform(.15, .4) * np.exp(-tt * 20) * rng.standard_normal(e - s)
        if rng.random() < 0.7:  # vocal: formant-filtered noise at a random pitch
            f = rng.uniform(250, 900)
            bb, aa = signal.iirpeak(f, 8, fs=SR)
            out[s:e] += 0.6 * signal.lfilter(bb, aa, rng.standard_normal(e - s)) * np.hanning(e - s)
        pos += beat
        k += 1
    return out / np.abs(out).max() * 0.7


def make_clip(master, start, length, b, delay, path, seed, fps="30000/1001"):
    r = np.random.default_rng(seed)
    seg = master[int((start + delay) * SR): int((start + delay + length) * SR)]
    seg = soxr.resample(seg, SR * b, SR).astype(np.float32)          # phone clock runs at ratio b
    bb, aa = signal.butter(2, [200 + 100 * seed, 5000 - 300 * seed], btype="band", fs=SR)
    seg = signal.filtfilt(bb, aa, seg).astype(np.float32)  # zero-phase, so ground truth stays exact
    seg += 0.006 * signal.lfilter([1], [1, -0.97], r.standard_normal(len(seg))).astype(np.float32)  # crowd
    seg = np.tanh(seg * 1.6) * 0.6                                   # phone mic clipping
    wav = path + ".wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", wav],
                   input=seg.astype(np.float32).tobytes(), check=True)
    dur = len(seg) / SR
    # VFR video: drop an irregular pattern of frames and keep real timestamps
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=size=640x360:rate={fps}:duration={dur}",
                    "-i", wav, "-vf", "select='not(eq(mod(n\\,7)\\,3)+eq(mod(n\\,11)\\,5))'", "-fps_mode", "vfr",
                    "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-b:a", "128k", "-shortest", path],
                   check=True)
    os.remove(wav)


def main():
    tmp = tempfile.mkdtemp(prefix="ct-selftest-", dir=os.environ.get("TMPDIR"))
    dirs = ShowDirs(tmp, "synthetic")
    dirs.make()
    master = music(420)
    # id: (start on master, length, clock ratio b, acoustic delay)
    spec = {"ref": (0, 260, 1.0, 0.0), "bbb": (150, 200, 1.00008, 0.12), "ccc": (290, 100, 0.99995, 0.05),
            "ddd": (60, 25, 1.00002, 0.0)}
    clips = []
    for i, (cid, (st, ln, b, dl)) in enumerate(spec.items()):
        p = os.path.join(dirs.src, cid + ".mp4")
        make_clip(master, st, ln, b, dl, p, i)
        clips.append(dict(id=cid, path=p, title=f"synthetic {cid}"))
    res = sync.sync_all(clips, dirs.work)
    ok = True
    print("\n  clip   start expected/got (s)     drift expected/got (ppm)")
    for c in res["clips"]:
        st, ln, b, dl = spec[c["id"]]
        exp_a, exp_ppm = st + dl, (b - 1) * 1e6
        err = abs(c["a"] - exp_a) * 1000
        perr = abs(c["drift_ppm"] - exp_ppm)
        good = err < 2 and (perr < 8 or not c["fit"].get("drift_measured", True))
        ok &= good
        print(f"  {c['id']}  {exp_a:9.3f} / {c['a']:9.4f} ({err:.2f} ms)   {exp_ppm:+7.1f} / {c['drift_ppm']:+7.1f}  "
              f"{'ok' if good else 'FAIL'}")
    r = render.render_all(res, dirs, preset="ultrafast")
    json.dump(r, open(os.path.join(dirs.work, "render.json"), "w"), indent=1)
    fcpxml.logic_project(r, os.path.join(dirs.logic, "synthetic_logic.fcpxml"), "Synthetic")
    fcpxml.resolve_multicam(r, os.path.join(dirs.render, "synthetic_resolve.fcpxml"), "Synthetic")
    ref = next(c["wav"] for c in r["clips"] if c["id"] == "ref")
    print("\n  verify: padded, drift-corrected WAVs vs reference")
    v = sync.verify([c["wav"] for c in r["clips"]], ref, dirs.work)
    ok &= all(abs(x["median_ms"]) < 1 and x["worst_ms"] < 2 for x in v.values())
    # chained clip ccc has no overlap with ref, so check it against bbb's WAV
    bwav = next(c["wav"] for c in r["clips"] if c["id"] == "bbb")
    v2 = sync.verify([c["wav"] for c in r["clips"] if c["id"] == "ccc"], bwav, dirs.work)
    # its overlap with bbb (60 s) is too short to measure drift, so allow the drift it can't see
    ok &= bool(v2) and all(abs(x["median_ms"]) < 1 and x["worst_ms"] < 5 for x in v2.values())
    # rendered video: CFR and starting on the frame the timecode says
    for c in r["clips"]:
        out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                              "stream=r_frame_rate,avg_frame_rate,nb_frames:stream_tags=timecode", "-of", "json", c["mov"]],
                             capture_output=True, text=True).stdout
        s = json.loads(out)["streams"][0]
        cfr = s["r_frame_rate"] == s["avg_frame_rate"] == r["fps"]
        ok &= cfr
        print(f"  {c['name']}: {s['avg_frame_rate']} fps, {s.get('nb_frames')} frames (expected {c['frames']}), "
              f"tc {s.get('tags', {}).get('timecode')} (frame {c['start_frame']}), "
              f"source {'VFR' if c['vfr'] else 'CFR'} -> {'CFR ok' if cfr else 'NOT CFR'}")
    print(f"\n{'PASS' if ok else 'FAIL'}  (files in {tmp})")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
