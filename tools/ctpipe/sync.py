"""Audio cross-correlation sync with clock-drift estimation.

Each clip gets a linear map from its own clock to the reference clip's clock:

    t_ref = a + b * t_clip

a is where the clip starts on the reference clock, b is its clock-rate ratio
(drift in ppm = (b - 1) * 1e6). The reference is the longest clip (a=0, b=1).
Clips that don't overlap the reference are chained through clips already placed.

Method: GCC-PHAT (whitened cross-correlation), which copes with phones at
different spots in a crowd hearing the same PA. A coarse pass finds each clip
inside the reference with several 60 s chunks at 2 kHz that must agree; a fine
pass measures the offset in 30 s windows across the whole overlap at 8 kHz with
sub-sample peak interpolation, and a robust line fit through those offsets
gives a and b.
"""
import json, os, subprocess, sys

import numpy as np
from scipy import fft as sfft
from scipy import signal

from .common import ffprobe, stream, tool

SR_FINE = 8000
SR_COARSE = 2000
COARSE_CHUNK = 30.0
FINE_WIN = 10.0
FINE_HOP = 10.0
MAX_DRIFT_PPM = 1000


# ---------- audio loading ----------

def analysis_audio(path, work, key):
    """Mono 8 kHz float32 of the first audio stream, cached as .npy (memory-mapped on reuse)."""
    npy = os.path.join(work, f"{key}.sync8k.npy")
    if not os.path.exists(npy):
        raw = subprocess.run([tool("ffmpeg"), "-v", "error", "-i", path, "-map", "0:a:0", "-ac", "1", "-ar", str(SR_FINE),
                              "-af", "highpass=f=120,lowpass=f=3600", "-f", "f32le", "-"],
                             check=True, capture_output=True).stdout
        x = np.frombuffer(raw, dtype=np.float32)
        np.save(npy + ".tmp.npy", x)
        os.replace(npy + ".tmp.npy", npy)
    return np.load(npy, mmap_mode="r")


def coarse(x8k):
    return signal.resample_poly(np.asarray(x8k, dtype=np.float32), 1, SR_FINE // SR_COARSE).astype(np.float32)


def audio_origin(path):
    """Seconds from the file's zero (as ffmpeg filters see it) to the first audio sample."""
    info = ffprobe(path)
    a = stream(info, "audio")
    fs = float(info["format"].get("start_time", 0) or 0)
    return max(0.0, float(a.get("start_time", fs) or fs) - fs)


# ---------- correlation ----------

def gcc_phat(x, y, beta=0.7):
    """Whitened cross-correlation of x against y. Index k (mod n) = x found at y[k]."""
    n = sfft.next_fast_len(len(x) + len(y) - 1, real=True)
    X = sfft.rfft(x, n, workers=-1)
    Y = sfft.rfft(y, n, workers=-1)
    R = Y * np.conj(X)
    R /= np.abs(R) ** beta + 1e-12
    return sfft.irfft(R, n, workers=-1), n


def peak(r, lo, hi):
    """Best lag in [lo, hi] (may be negative), with sub-sample interpolation and a z-score."""
    n = len(r)
    idx = np.arange(lo, hi + 1) % n
    seg = r[idx]
    i = int(np.argmax(seg))
    k = lo + i
    y0, y1, y2 = seg[i - 1] if i > 0 else seg[i], seg[i], seg[i + 1] if i + 1 < len(seg) else seg[i]
    den = y0 - 2 * y1 + y2
    frac = 0.5 * (y0 - y2) / den if den < 0 else 0.0
    # noise level from every lag, not just the search range: a narrow range is mostly the peak's own skirt
    sample = r[:: max(1, n // 200000)]
    med = np.median(sample)
    mad = np.median(np.abs(sample - med)) * 1.4826 + 1e-12
    # second-best peak outside +-5 ms
    guard = max(2, int(0.005 * SR_FINE))
    mask = np.ones(len(seg), bool)
    mask[max(0, i - guard): i + guard + 1] = False
    second = seg[mask].max() if mask.any() else med
    return k + frac, (y1 - med) / mad, (y1 - med) / (second - med + 1e-12)


def _norm(x):
    x = np.asarray(x, dtype=np.float32)
    s = x.std()
    return x / s if s > 0 else x


# ---------- coarse placement ----------

def coarse_offset(clip_c, ref_c, min_overlap=0.5):
    """Find the clip inside the reference using several chunks whose answers must agree.
    Returns (a, score, anchor) or None; anchor is the clip time the estimate is best at. Agreement is checked with room for up to MAX_DRIFT_PPM of drift."""
    L = int(COARSE_CHUNK * SR_COARSE)
    n = len(clip_c)
    if n <= L * 1.2:
        starts, L = [0], n
    else:
        k = int(min(16, max(3, (n - L) // (L // 2) + 1)))
        starts = [int(s) for s in np.linspace(0, n - L, k)]
    yr = _norm(ref_c)
    votes = []  # (a, chunk start s, z, ratio)
    for s in starts:
        x = _norm(clip_c[s:s + L])
        if x.std() == 0 or not np.isfinite(x).all():
            continue
        r, _ = gcc_phat(x, yr)
        lo, hi = -int(L * (1 - min_overlap)), len(ref_c) - int(L * min_overlap)
        if hi <= lo:
            continue
        lag, z, ratio = peak(r, lo, hi)
        votes.append(((lag - s) / SR_COARSE, s / SR_COARSE, z, ratio))
    if not votes:
        return None

    def agree(v, w):
        return abs(v[0] - w[0]) < 0.05 + MAX_DRIFT_PPM * 1e-6 * abs(v[1] - w[1])
    best = None
    for v in votes:
        grp = [w for w in votes if agree(v, w) and w[2] > 5]
        score = (len(grp), sum(w[2] for w in grp))
        if grp and (best is None or score > best[0]):
            best = (score, grp)
    if not best:
        return None
    (count, zsum), grp = best
    top = max(grp, key=lambda w: w[2])
    decisive = top[2] > 12 and top[3] > 1.4
    if count < 2 and not decisive:
        return None
    return float(top[0]), float(zsum), top[1] + L / SR_COARSE / 2


# ---------- fine measurement + drift fit ----------

def fine_fit(clip, ref, a0, anchor=0.0):
    """Measure offsets in short windows across the overlap; fit t_ref = a + b*t_clip robustly.

    Windows are visited outward from the coarse anchor, and each search range is only as wide as
    the coarse error plus the most drift possible since the nearest measured window, so a strong
    but wrong peak (a repeated chorus, an echo) can't be picked."""
    W = int(FINE_WIN * SR_FINE)
    H = int(FINE_HOP * SR_FINE)
    n, m = len(clip), len(ref)
    W = min(W, n)
    starts = list(range(0, max(1, n - W + 1), H))
    if n - W > 0 and starts[-1] != n - W:
        starts.append(n - W)
    order = sorted(starts, key=lambda s: abs(s / SR_FINE + FINE_WIN / 2 - anchor))
    pts = []  # (t_clip at window start, t_ref, z)
    a, b = a0, 1.0
    for s in order:
        t_c = s / SR_FINE
        near = min([abs(t_c - p[0]) for p in pts] + [abs(t_c + FINE_WIN / 2 - anchor)])
        margin = (0.1 if not pts else 0.01) + MAX_DRIFT_PPM * 1e-6 * near
        pred = a + b * t_c
        r0 = int((pred - margin) * SR_FINE)
        r1 = int((pred + margin) * SR_FINE) + W
        if r0 < 0 or r1 > m:          # the whole window must be inside the reference
            continue
        x = _norm(clip[s:s + W])
        y = _norm(ref[r0:r1])
        if x.std() == 0 or y.std() == 0:
            continue
        r, _ = gcc_phat(x, y)
        lag, z, ratio = peak(r, 0, r1 - r0 - W)
        if z < (12 if not pts else 9) or ratio < 1.2:
            continue
        pts.append((t_c, (r0 + lag) / SR_FINE, z))
        a, b, _ = _robust_line(pts, fix_slope=None if len(pts) >= 3 else 1.0)
    if not pts:
        return None
    a, b, info = _robust_line(pts, fix_slope=None if len(pts) >= 4 else 1.0)
    measured = len(pts) >= 4 and info["span_s"] >= 40 and info.get("ppm_err", 1e9) < 15
    if not measured:
        a, b, info = _robust_line(pts, fix_slope=1.0)
        info["note"] = "too short an overlap to measure drift; none applied"
    elif abs(b - 1) * 1e6 > MAX_DRIFT_PPM:
        a, b, info = _robust_line(pts, fix_slope=1.0)
        info["note"] = "drift out of range, ignored"
        measured = False
    info.update(windows=len(pts), drift_measured=measured)
    return a, b, info


def _robust_line(pts, fix_slope=None):
    t = np.array([p[0] for p in pts])
    y = np.array([p[1] for p in pts])
    w = np.array([p[2] for p in pts])
    keep = np.ones(len(t), bool)
    for _ in range(6):
        if fix_slope is not None:
            b = fix_slope
            a = np.median(y[keep] - b * t[keep])
        else:
            A = np.vstack([np.ones(keep.sum()), t[keep]]).T
            sw = np.sqrt(w[keep])
            a, b = np.linalg.lstsq(A * sw[:, None], y[keep] * sw, rcond=None)[0]
        res = y - (a + b * t)
        mad = np.median(np.abs(res[keep])) * 1.4826
        thr = max(0.002, 3.5 * mad)
        new = np.abs(res) < thr
        if new.sum() < max(2, len(t) // 3) or (new == keep).all():
            break
        keep = new
    res = y - (a + b * t)
    tk = t[keep]
    info = dict(inliers=int(keep.sum()), rms_ms=round(float(np.sqrt(np.mean(res[keep] ** 2))) * 1000, 3),
                span_s=round(float(tk.max() - tk.min()), 1))
    if fix_slope is None and keep.sum() > 2 and tk.std() > 0:
        sigma = np.sqrt(np.sum(res[keep] ** 2) / (keep.sum() - 2))
        info["ppm_err"] = round(float(sigma / (tk.std() * np.sqrt(keep.sum())) * 1e6), 2)
    return float(a), float(b), info


# ---------- whole show ----------

def sync_all(clips, work, log=print):
    """clips: list of dict(id, path, title). Returns the sync result (also saved to work/sync.json)."""
    for c in clips:
        info = ffprobe(c["path"])
        if not stream(info, "audio"):
            c["skip"] = "no audio"
            continue
        c["duration"] = float(info["format"]["duration"])
        c["audio_origin"] = audio_origin(c["path"])
        log(f"  reading audio: {c['id']} ({c['duration'] / 60:.1f} min)")
        c["_x"] = analysis_audio(c["path"], work, c["id"])
        c["_xc"] = coarse(c["_x"])
    usable = [c for c in clips if "skip" not in c]
    if not usable:
        sys.exit("No clips with audio.")
    ref = max(usable, key=lambda c: c["duration"])
    ref.update(a=0.0, b=1.0, matched_to=None, fit=dict(note="reference"))
    placed = [ref]
    todo = [c for c in usable if c is not ref]
    log(f"  reference: {ref['id']} ({ref['title'][:60]})")
    progress = True
    while todo and progress:
        progress = False
        for c in list(todo):
            for p in sorted(placed, key=lambda q: -q["duration"]):
                co = coarse_offset(c["_xc"], p["_xc"])
                if not co:
                    continue
                ff = fine_fit(c["_x"], p["_x"], co[0], co[2])
                if not ff or ff[2]["windows"] < 1:
                    continue
                a1, b1, info = ff
                c.update(a=p["a"] + p["b"] * a1, b=p["b"] * b1, matched_to=p["id"], fit=info)
                log(f"  placed {c['id']}: starts {c['a']:+.3f} s on the reference, drift {(c['b'] - 1) * 1e6:+.1f} ppm "
                    f"({info['windows']} windows, rms {info['rms_ms']} ms, via {p['id']})")
                placed.append(c)
                todo.remove(c)
                progress = True
                break
    for c in todo:
        c["skip"] = "no audio match (different night, or no overlap with any placed clip)"
        log(f"  could not place {c['id']}: {c['skip']}")
    t0 = min(c["a"] for c in placed)
    t1 = max(c["a"] + c["b"] * c["duration"] for c in placed)
    out = dict(reference=ref["id"], timeline_start_ref=t0, timeline_duration=t1 - t0, clips=[])
    for c in clips:
        d = {k: v for k, v in c.items() if not k.startswith("_")}
        if "a" in c:
            d["timeline_offset"] = c["a"] - t0
            d["drift_ppm"] = round((c["b"] - 1) * 1e6, 2)
        out["clips"].append(d)
    json.dump(out, open(os.path.join(work, "sync.json"), "w"), indent=1)
    return out


def verify(wavs, ref_wav, work, log=print):
    """Re-measure padded, drift-corrected WAVs against the reference: offsets should all be ~0."""
    def load(p):
        raw = subprocess.run([tool("ffmpeg"), "-v", "error", "-i", p, "-ac", "1", "-ar", str(SR_FINE),
                              "-af", "highpass=f=120,lowpass=f=3600", "-f", "f32le", "-"],
                             check=True, capture_output=True).stdout
        return np.frombuffer(raw, dtype=np.float32)
    ref = load(ref_wav)
    res = {}
    for p in wavs:
        if p == ref_wav:
            continue
        x = load(p)
        nz = np.flatnonzero(np.abs(x) > 1e-6)
        if len(nz) == 0:
            continue
        s0, s1 = nz[0], min(nz[-1], len(ref) - 1)
        W = int(FINE_WIN * SR_FINE)
        errs = []
        for s in range(s0, s1 - W, int(FINE_HOP * SR_FINE)):
            r0, r1 = s - int(0.1 * SR_FINE), s + W + int(0.1 * SR_FINE)
            if r0 < 0 or r1 > len(ref):
                continue
            r, _ = gcc_phat(_norm(x[s:s + W]), _norm(ref[r0:r1]))
            lag, z, ratio = peak(r, 0, r1 - r0 - W)
            if z > 9 and ratio > 1.15:
                errs.append(((r0 + lag) - s) / SR_FINE * 1000)
        if errs:
            res[os.path.basename(p)] = dict(windows=len(errs), median_ms=round(float(np.median(errs)), 2),
                                            worst_ms=round(float(np.max(np.abs(errs))), 2))
            log(f"  {os.path.basename(p)}: {len(errs)} windows, median {np.median(errs):+.2f} ms, "
                f"worst {np.max(np.abs(errs)):.2f} ms")
    json.dump(res, open(os.path.join(work, "verify.json"), "w"), indent=1)
    return res
