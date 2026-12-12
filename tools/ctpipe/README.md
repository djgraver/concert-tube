# Multicam pipeline (local)

Turns approved fan uploads of one show into a synced multicam for DaVinci Resolve and
sample-aligned stems for Logic Pro. Runs on your own machine. **Media never goes in the repo**:
everything lands in `~/Videos/concert-tube/<show_id>/` (change with `--media` or
`CONCERT_TUBE_MEDIA`; a folder inside the repo is refused).

## Setup (once)

```bash
python3 -m venv ~/.local/share/concert-tube/venv
~/.local/share/concert-tube/venv/bin/pip install -r tools/ctpipe/requirements.txt
alias ct='~/.local/share/concert-tube/venv/bin/python ~/concert-tube/tools/ct.py'   # fish: alias --save
```

You also need `ffmpeg`/`ffprobe` on PATH. `deno` comes from pip and lets yt-dlp handle
YouTube's JavaScript checks.

## Steps

```bash
ct find foo launceston                               # look up the show id
ct search foo-launceston-2026_2026-01-24             # paced search, numbered candidates
ct download foo-launceston-2026_2026-01-24 --pick 1,2,5-8
ct all foo-launceston-2026_2026-01-24                # sync + render + verify
```

| Step | What happens |
|---|---|
| `search` | 4 to 6 yt-dlp searches, 12 to 30 s random pauses, `--sleep-requests 2`. Keeps titles naming the act and the city, venue or date, adds the dataset's evidence videos, saves `candidates.json`. Downloads nothing. |
| `download` | Only the numbers you pick, one at a time, 30 to 90 s apart, capped at 1080p and 8 MB/s. `--download-archive` skips repeats. Picks accumulate in `approved.json`. |
| `sync` | Reads each clip's audio (mono 8 kHz). The longest clip is the reference. GCC-PHAT finds each clip with several 30 s chunks that must agree, then measures the offset in 10 s windows across the whole overlap (each about 0.1 ms) and fits `t_ref = a + b·t_clip` with outliers dropped. `b` is the clock drift. Clips that don't overlap the reference are chained through ones that do. Clips from another night simply don't match and are left out. Result: `work/sync.json`. |
| `render` | **Audio**: decodes to 48 kHz, resamples by the exact drift ratio with soxr (VHQ), prepends silence so sample 0 = timeline start, writes `logic/NN_<id>_<title>.wav` (24-bit; `--bits 16` halves the size). **Video**: scales timestamps by the same ratio, conforms VFR to CFR with ffmpeg's `fps` filter at the timeline rate (the most common source rate unless `--fps`), trims to start exactly on a timeline frame, H.264 CRF 18 (or `--codec prores`), muxes the matching slice of the WAV, and stamps a timecode equal to its timeline position. Writes both FCPXMLs, then re-measures every WAV against the reference (`work/verify.json`). |

## Output

```
~/Videos/concert-tube/<show_id>/
  src/        downloads + .info.json (untouched)
  work/       analysis audio cache, sync.json, render.json, verify.json
  render/     NN_*.mov (CFR, drift-corrected) + <show>_resolve_multicam.fcpxml
  logic/      NN_*.wav (48 kHz, padded to timeline 0) + <show>_logic.fcpxml
```

**Resolve:** File > Import > Timeline (FCPXML). You get a multicam clip, one angle per upload, on
a timeline. If an import ever misplaces an angle, select the `.mov` files in the Media Pool >
Create New Multicam Clip > Angle Sync **Timecode**: every file's timecode is its timeline position.

**Logic:** File > Import > Final Cut Pro XML, or just drag the WAVs in at bar 1: they all start
at 0 and are already aligned and drift-corrected.

**Moving to the Mac:** copy the show folder, then re-render the FCPXMLs with paths for where it
landed: `ct render <id> --mac-path /Volumes/T7/concert-tube/<id> --audio-only` rewrites only
WAVs + XML; drop `--audio-only` to redo the videos too. (Or let Resolve/Logic relink.)

## Limits worth knowing

- Sync is to the **sound**. A phone 100 m from the stage hears the PA about 0.3 s after it sees
  it, so far-away angles can look a few frames early once synced. Slip that angle in Resolve.
  The audio for Logic is right as it is.
- Drift is only measured when a clip overlaps another for 40 s or more. Shorter overlaps get an
  offset only (shown in `sync.json` as `drift_measured: false`).
- Uploads that were edited (cuts, speed changes, intro cards) only partly fit one line. The fit keeps
  the longest consistent stretch and reports `inliers` and `rms_ms` per clip: a high rms means split
  the clip by hand.
- Disk: padded 24-bit stereo WAVs cost about 1 GB per hour of timeline per clip. `render` checks free
  space first.

## Self-test

```bash
cd tools && ~/.local/share/concert-tube/venv/bin/python -m ctpipe.selftest
```

Builds synthetic phone clips with known offsets, 20 to 80 ppm drift, VFR video, different EQ,
clipping and crowd noise (one clip only overlaps another non-reference clip), runs everything, and
checks: placement within 2 ms, drift within 8 ppm, padded WAVs re-measured within 1 ms, video CFR,
frame counts and timecodes.
