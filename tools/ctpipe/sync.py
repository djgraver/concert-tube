"""Audio cross-correlation sync with clock-drift estimation.

Each clip gets a linear map from its own clock to the reference clip's clock:

    t_ref = a + b * t_clip

a is where the clip starts on the reference clock, b is its clock-rate ratio
(drift in ppm = (b - 1) * 1e6). The reference is the longest clip (a=0, b=1).
Clips that don't overlap the reference are chained through clips already placed.
Edited uploads (a "full show" with the talk cut out) are split into segments,
each continuous stretch with its own a and b.

Method: GCC-PHAT (whitened cross-correlation), which copes with phones at
different spots in a crowd hearing the same PA. A coarse pass searches every
30 s chunk of a clip across the whole reference at 2 kHz and groups chunks
that agree into continuous stretches; a fine pass measures each stretch in
10 s windows at 8 kHz with sub-sample peak interpolation, a robust line fit
(Theil-Sen start, then weighted least squares with outlier rejection) gives a
and b, and the stretch's ends are pushed out 1 s at a time while they still fit.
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


# ---------- coarse scan: where is each 30 s chunk? ----------

def chunk_votes(clip_c, ref_c):
    """Search every 30 s chunk of the clip across the whole reference.
    Returns [(a, t_chunk_start, z, ratio)], a = ref time - clip time for that chunk."""
    L = int(COARSE_CHUNK * SR_COARSE)
    n = len(clip_c)
    if n <= L * 1.2:
        starts, L = [0], n
    else:
        starts = list(range(0, n - L + 1, L))
        if starts[-1] != n - L:
            starts.append(n - L)
    nfft = sfft.next_fast_len(L + len(ref_c) - 1, real=True)
    Y = sfft.rfft(_norm(ref_c), nfft, workers=-1)          # reference spectrum once, not per chunk
    lo, hi = -L // 2, len(ref_c) - L // 2
    votes = []
    for s in starts:
        x = _norm(clip_c[s:s + L])
        if x.std() == 0 or not np.isfinite(x).all():
            continue
        R = Y * np.conj(sfft.rfft(x, nfft, workers=-1))
        R /= np.abs(R) ** 0.7 + 1e-12
        r = sfft.irfft(R, nfft, workers=-1)
        lag, z, ratio = peak(r, lo, hi)
        votes.append(((lag - s) / SR_COARSE, s / SR_COARSE, z, ratio))
    return votes, L / SR_COARSE


def _agree(a1, t1, a2, t2):
    return abs(a1 - a2) < 0.05 + MAX_DRIFT_PPM * 1e-6 * abs(t1 - t2)


def runs_from_votes(votes, chunk_s):
    """Group chunks into continuous stretches with one offset. Weak chunks (crowd noise, talk)
    don't break a stretch; a confident chunk at a different offset (an edit) starts a new one."""
    good = [v for v in votes if v[2] > 7.5 and v[3] > 1.15]
    runs = []
    for v in good:
        if runs and _agree(runs[-1][-1][0], runs[-1][-1][1], v[0], v[1]):
            runs[-1].append(v)
        else:
            runs.append([v])
    ok = [r for r in runs if len(r) >= 2 or (r[0][2] > 12 and r[0][3] > 1.4)]
    merged = []
    for r in ok:   # a lone false chunk between two halves of one stretch splits it: rejoin
        if merged and _agree(merged[-1][-1][0], merged[-1][-1][1], r[0][0], r[0][1]):
            merged[-1] += r
        else:
            merged.append(r)
    return [dict(t_lo=r[0][1], t_hi=r[-1][1] + chunk_s, a=max(r, key=lambda v: v[2])[0],
                 anchor=max(r, key=lambda v: v[2])[1] + chunk_s / 2, chunks=len(r)) for r in merged]


# ---------- fine measurement + drift fit ----------

def _measure(clip, ref, s, W, pred, margin):
    r0 = int((pred - margin) * SR_FINE)
    r1 = int((pred + margin) * SR_FINE) + W
    if r0 < 0 or r1 > len(ref) or s < 0 or s + W > len(clip):
        return None
    x = _norm(clip[s:s + W])
    y = _norm(ref[r0:r1])
    if x.std() == 0 or y.std() == 0:
        return None
    r, _ = gcc_phat(x, y)
    lag, z, ratio = peak(r, 0, r1 - r0 - W)
    return (r0 + lag) / SR_FINE, z, ratio


def fine_fit(clip, ref, a0, anchor, t_lo=0.0, t_hi=None):
    """Measure offsets in 10 s windows over [t_lo, t_hi] of the clip; fit t_ref = a + b*t_clip robustly.

    Windows are visited outward from the coarse anchor, and each search range is only as wide as
    the coarse error plus the most drift possible since the nearest measured window, so a strong
    but wrong peak (a repeated chorus, an echo) can't be picked. Returns (a, b, info) where info
    holds the clip range actually matched (t0, t1), or None."""
    n = len(clip)
    t_hi = n / SR_FINE if t_hi is None else min(t_hi, n / SR_FINE)
    W = min(int(FINE_WIN * SR_FINE), n)
    H = int(FINE_HOP * SR_FINE)
    s_lo, s_hi = max(0, int(t_lo * SR_FINE)), int(t_hi * SR_FINE) - W
    starts = list(range(s_lo, max(s_lo, s_hi) + 1, H))
    if s_hi > s_lo and starts[-1] != s_hi:
        starts.append(s_hi)
    order = sorted(starts, key=lambda s: abs(s / SR_FINE + W / SR_FINE / 2 - anchor))
    pts = []  # (t_clip at window start, t_ref, z)
    a, b = a0, 1.0
    for s in order:
        t_c = s / SR_FINE
        near = min([abs(t_c - p[0]) for p in pts] + [abs(t_c + W / SR_FINE / 2 - anchor)])
        margin = (0.1 if not pts else 0.01) + MAX_DRIFT_PPM * 1e-6 * near
        m = _measure(clip, ref, s, W, a + b * t_c, margin)
        if not m or m[1] < (12 if not pts else 9) or m[2] < 1.2:
            continue
        pts.append((t_c, m[0], m[1]))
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
    inl = [p for p in pts if abs(p[1] - (a + b * p[0])) < max(0.003, 4 * info["rms_ms"] / 1000)]
    t0 = min(p[0] for p in inl)
    t1 = max(p[0] for p in inl) + W / SR_FINE
    t0, t1 = _extend_edges(clip, ref, a, b, t0, t1, t_lo, t_hi)
    info.update(windows=len(pts), drift_measured=measured, t0=round(t0, 3), t1=round(t1, 3),
                _pts=[(float(p[0]), float(p[1]), float(p[2])) for p in inl])
    return a, b, info


def _extend_edges(clip, ref, a, b, t0, t1, t_lo, t_hi, step=1.0, win=3.0):
    """Push a stretch's ends outward 1 s at a time while 3 s windows still sit on its line."""
    W = int(win * SR_FINE)
    while t1 + step <= t_hi:
        s = int((t1 + step - win) * SR_FINE)
        m = _measure(clip, ref, s, W, a + b * s / SR_FINE, 0.01)
        if not m or m[1] < 8 or abs(m[0] - (a + b * s / SR_FINE)) > 0.003:
            break
        t1 += step
    while t0 - step >= t_lo:
        s = int((t0 - step) * SR_FINE)
        m = _measure(clip, ref, s, W, a + b * s / SR_FINE, 0.01)
        if not m or m[1] < 8 or abs(m[0] - (a + b * s / SR_FINE)) > 0.003:
            break
        t0 -= step
    return t0, t1


def _robust_line(pts, fix_slope=None):
    t = np.array([p[0] for p in pts])
    y = np.array([p[1] for p in pts])
    w = np.array([p[2] for p in pts])
    # start from a Theil-Sen estimate (median of pairwise slopes): one bad window can't drag it
    if fix_slope is None and len(t) >= 3:
        i, j = np.triu_indices(len(t), 1)
        if len(i) > 20000:
            sel = np.random.default_rng(0).choice(len(i), 20000, replace=False)
            i, j = i[sel], j[sel]
        dt = t[j] - t[i]
        ok = dt > 0
        b = float(np.median((y[j] - y[i])[ok] / dt[ok])) if ok.any() else 1.0
    else:
        b = 1.0 if fix_slope is None else fix_slope
    a = float(np.median(y - b * t))
    res = y - (a + b * t)
    mad = np.median(np.abs(res)) * 1.4826
    keep = np.abs(res) < max(0.002, 3.5 * mad)
    if keep.sum() < 2:
        keep[:] = True
    for _ in range(6):
        if fix_slope is not None:
            b = fix_slope
            a = float(np.median(y[keep] - b * t[keep]))
        elif keep.sum() >= 2 and np.ptp(t[keep]) > 0:
            A = np.vstack([np.ones(keep.sum()), t[keep]]).T
            sw = np.sqrt(w[keep])
            a, b = np.linalg.lstsq(A * sw[:, None], y[keep] * sw, rcond=None)[0]
        res = y - (a + b * t)
        mad = np.median(np.abs(res[keep])) * 1.4826
        new = np.abs(res) < max(0.002, 3.5 * mad)
        if new.sum() < 2 or (new == keep).all():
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

def segments_against(c, p):
    """Continuous stretches of clip c found in placed clip p, each mapped to the reference clock.
    An unedited upload gives one segment; an edited 'full show' gives one per uncut stretch."""
    votes, chunk_s = chunk_votes(c["_xc"], p["_xc"])
    raw = []
    for run in runs_from_votes(votes, chunk_s):
        lo = max(0.0, run["t_lo"] - chunk_s)
        hi = run["t_hi"] + chunk_s
        ff = fine_fit(c["_x"], p["_x"], run["a"], run["anchor"], lo, hi)
        if ff:
            raw.append(list(ff))
    _pool_drift(raw)
    segs = []
    for a1, b1, info in raw:
        info.pop("_pts", None)
        # compose with the parent's own mapping (the parent segment covering this stretch)
        mid_p = a1 + b1 * (info["t0"] + info["t1"]) / 2
        ps = min(p["segments"], key=lambda q: 0 if q["t0"] <= mid_p <= q["t1"] else min(abs(q["t0"] - mid_p), abs(q["t1"] - mid_p)))
        segs.append(dict(t0=info["t0"], t1=info["t1"], a=ps["a"] + ps["b"] * a1, b=ps["b"] * b1, fit=info,
                         pa=a1, pb=b1))
    segs.sort(key=lambda s: s["t0"])
    clean = []
    for s in segs:   # no overlaps in clip time: trim against the previous stretch
        if clean and s["t0"] < clean[-1]["t1"]:
            s["t0"] = clean[-1]["t1"]
        if s["t1"] - s["t0"] >= 3:
            clean.append(s)
    # Matched ranges stop where the evidence does (crowd noise, the end of the parent). Keep the
    # rest of the clip on the nearest stretch's line: ends run to the clip's ends, and the gap
    # between two stretches (where the edit is) is split at its midpoint.
    dur = c["duration"]
    for i, s in enumerate(clean):
        s["t0m"], s["t1m"] = s["t0"], s["t1"]
    cuts = [_find_cut(c["_x"], p["_x"], clean[i], clean[i + 1]) for i in range(len(clean) - 1)]
    for i, s in enumerate(clean):
        s["t0"] = 0.0 if i == 0 else cuts[i - 1]
        s["t1"] = dur if i == len(clean) - 1 else cuts[i]
        s.pop("pa"), s.pop("pb")
    return clean


def _pool_drift(raw):
    """Stretches of one upload come from one phone, so they share one clock rate. Fit a common slope
    with a separate intercept per stretch; keep a stretch's own fit only if the shared slope clearly
    doesn't suit it (it may have been filmed on another device)."""
    groups = [(i, f[2]["_pts"]) for i, f in enumerate(raw) if len(f[2]["_pts"]) >= 2]
    if len(groups) < 2:
        return
    rows, ys, ws = [], [], []
    k = len(groups)
    for g, (_, pts) in enumerate(groups):
        for t, y, z in pts:
            row = np.zeros(k + 1)
            row[g], row[k] = 1.0, t
            rows.append(row)
            ys.append(y)
            ws.append(z)
    A, y, sw = np.array(rows), np.array(ys), np.sqrt(np.array(ws))
    sol = np.linalg.lstsq(A * sw[:, None], y * sw, rcond=None)[0]
    b = float(sol[k])
    if abs(b - 1) * 1e6 > MAX_DRIFT_PPM:
        return
    for g, (i, pts) in enumerate(groups):
        t = np.array([q[0] for q in pts])
        yy = np.array([q[1] for q in pts])
        a = float(np.median(yy - b * t))
        rms = float(np.sqrt(np.mean((yy - (a + b * t)) ** 2))) * 1000
        own = raw[i][2]["rms_ms"]
        if rms <= max(1.5 * own, own + 0.5):
            raw[i][0], raw[i][1] = a, b
            raw[i][2].update(rms_ms=round(rms, 3), drift_measured=True, drift="shared across this upload's stretches")
            raw[i][2].pop("note", None)


def _find_cut(clip, ref, A, B, win=2.0, hop=0.25):
    """Where the edit between stretch A and stretch B is: test short windows across the gap against
    both lines and put the cut where the better-fitting line changes over (fewest disagreements)."""
    lo, hi = A["t1m"] - win, B["t0m"] + win
    if hi <= lo:
        return (A["t1m"] + B["t0m"]) / 2
    W = int(win * SR_FINE)
    ts, pref = [], []
    for t in np.arange(lo, hi - win + 1e-9, hop):
        s = int(t * SR_FINE)
        za = _measure(clip, ref, s, W, A["pa"] + A["pb"] * t, 0.01)
        zb = _measure(clip, ref, s, W, B["pa"] + B["pb"] * t, 0.01)
        za = za[1] if za and abs(za[0] - (A["pa"] + A["pb"] * t)) < 0.003 else 0
        zb = zb[1] if zb and abs(zb[0] - (B["pa"] + B["pb"] * t)) < 0.003 else 0
        if max(za, zb) > 6:
            ts.append(t + win / 2)
            pref.append(1 if zb > za else -1)
    if not ts:
        return (A["t1m"] + B["t0m"]) / 2
    pref = np.array(pref)
    # cost of cutting before window k = B-votes before k + A-votes from k on
    before_b = np.concatenate([[0], np.cumsum(pref == 1)])
    after_a = np.concatenate([np.cumsum((pref == -1)[::-1])[::-1], [0]])
    k = int(np.argmin(before_b + after_a))
    if k == 0:
        return max(lo, ts[0] - win / 2)
    if k == len(ts):
        return min(hi, ts[-1] + win / 2)
    return (ts[k - 1] + ts[k]) / 2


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
    ref.update(segments=[dict(t0=0.0, t1=ref["duration"], a=0.0, b=1.0, fit=dict(note="reference"))], matched_to=None)
    placed = [ref]
    todo = [c for c in usable if c is not ref]
    log(f"  reference: {ref['id']} ({ref['title'][:60]})")
    progress = True
    while todo and progress:
        progress = False
        for c in list(todo):
            best = None
            for p in sorted(placed, key=lambda q: -q["duration"]):
                segs = segments_against(c, p)
                cover = sum(s["t1m"] - s["t0m"] for s in segs)
                if segs and (best is None or cover > best[0]):
                    best = (cover, segs, p)
                if best and best[0] > 0.8 * c["duration"]:
                    break
            if not best:
                continue
            cover, segs, p = best
            c.update(segments=segs, matched_to=p["id"])
            log(f"  placed {c['id']} via {p['id']}: {len(segs)} segment(s), audio matched on {cover / c['duration'] * 100:.0f}% of the clip")
            for s in segs:
                f = s["fit"]
                log(f"    clip {s['t0']:8.1f}-{s['t1']:8.1f} s -> ref {s['a'] + s['b'] * s['t0']:9.3f} s, "
                    f"drift {(s['b'] - 1) * 1e6:+6.1f} ppm{'' if f['drift_measured'] else ' (not measured)'}, "
                    f"{f['inliers']}/{f['windows']} windows, rms {f['rms_ms']} ms")
            placed.append(c)
            todo.remove(c)
            progress = True
    for c in todo:
        c["skip"] = "no audio match (different night, or no overlap with any placed clip)"
        log(f"  could not place {c['id']}: {c['skip']}")
    starts = [s["a"] + s["b"] * s["t0"] for c in placed for s in c["segments"]]
    ends = [s["a"] + s["b"] * s["t1"] for c in placed for s in c["segments"]]
    T0 = min(starts)
    out = dict(reference=ref["id"], timeline_start_ref=T0, timeline_duration=max(ends) - T0, clips=[])
    for c in clips:
        d = {k: v for k, v in c.items() if not k.startswith("_")}
        for s in d.get("segments", []):
            s["timeline_offset"] = s["a"] + s["b"] * s["t0"] - T0   # where this stretch starts on the timeline
            s["drift_ppm"] = round((s["b"] - 1) * 1e6, 2)
        out["clips"].append(d)
    json.dump(out, open(os.path.join(work, "sync.json"), "w"), indent=1)
    return out


def verify(wavs, ref_wav, work, log=print, ref_src=None):
    """Re-measure padded, drift-corrected WAVs against the reference: offsets should all be ~0.
    With ref_src (the reference clip's source file) the reference WAV is also measured against its
    own source, decoded the way sync reads it, so a shift common to every WAV can't hide."""
    def load(p):
        raw = subprocess.run([tool("ffmpeg"), "-v", "error", "-i", p, "-map", "0:a:0", "-ac", "1", "-ar", str(SR_FINE),
                              "-af", "highpass=f=120,lowpass=f=3600", "-f", "f32le", "-"],
                             check=True, capture_output=True).stdout
        return np.frombuffer(raw, dtype=np.float32)

    def measure(x, ref, name):
        nz = np.flatnonzero(np.abs(x) > 1e-6)
        if len(nz) == 0:
            return
        s0, s1 = nz[0], min(nz[-1], len(ref) - 1)
        W = int(FINE_WIN * SR_FINE)
        errs = []
        for s in range(s0, s1 - W, int(FINE_HOP * SR_FINE)):
            r0, r1 = s - int(0.1 * SR_FINE), s + W + int(0.1 * SR_FINE)
            if r0 < 0 or r1 > len(ref):
                continue
            if np.mean(np.abs(x[s:s + W]) > 1e-6) < 0.9:   # mostly padding (a gap between stretches)
                continue
            r, _ = gcc_phat(_norm(x[s:s + W]), _norm(ref[r0:r1]))
            lag, z, ratio = peak(r, 0, r1 - r0 - W)
            edge = lag < 2 or lag > r1 - r0 - W - 2          # pinned to the search limit: no real peak
            if z > 9 and ratio > 1.2 and not edge:
                errs.append(((r0 + lag) - s) / SR_FINE * 1000)
        if errs:
            res[name] = dict(windows=len(errs), median_ms=round(float(np.median(errs)), 2),
                             worst_ms=round(float(np.max(np.abs(errs))), 2))
            log(f"  {name}: {len(errs)} windows, median {np.median(errs):+.2f} ms, "
                f"worst {np.max(np.abs(errs)):.2f} ms")

    ref = load(ref_wav)
    res = {}
    if ref_src:
        measure(ref, load(ref_src), f"{os.path.basename(ref_wav)} (reference, against its source)")
    for p in wavs:
        if p != ref_wav:
            measure(load(p), ref, os.path.basename(p))
    json.dump(res, open(os.path.join(work, "verify.json"), "w"), indent=1)
    return res
