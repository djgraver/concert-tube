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
| `sync` | Reads each clip's audio (mono 8 kHz). The longest clip is the reference. GCC-PHAT searches every 30 s chunk of a clip across the whole reference and groups chunks that agree into continuous **stretches**: an unedited upload is one stretch, an edited "full show" one per uncut part. Each stretch is measured in 10 s windows (each about 0.1 ms) and fit with `t_ref = a + b·t_clip` (Theil-Sen start, weighted least squares, outliers dropped); `b` is the clock drift. Stretches of one upload share one drift value (one phone, one clock) unless the shared value clearly doesn't fit. Edit points are found by testing 2 s windows against both neighbouring stretches. Clips that don't overlap the reference are chained through ones that do; clips from another night don't match and are left out. Result: `work/sync.json`. |
| `render` | **Audio**: decodes each stretch to 48 kHz (from the file's start, cut with `atrim`: ffmpeg's input seek isn't sample-accurate on Opus/Matroska, and a seek near 0 drops a 20 ms frame), resamples by the exact drift ratio with soxr (VHQ), prepends silence so sample 0 = timeline start, writes `logic/NN_<id>_<title>.wav` (24-bit; `--bits 16` halves the size). **Video** (one `.mov` per stretch, `_sNN`): scales timestamps by the same ratio, conforms VFR to CFR with ffmpeg's `fps` filter at the timeline rate (the most common source rate unless `--fps`), trims to start exactly on a timeline frame, H.264 CRF 18 (or `--codec prores`), muxes the matching slice of the WAV, and stamps a timecode equal to its timeline position. Writes both FCPXMLs, then re-measures every WAV against the reference, and the reference WAV against its own source (`work/verify.json`). `--reuse-video` keeps segment videos that are already encoded with the right frame count and only re-muxes their audio (minutes instead of hours after a WAV-only change). |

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
- Edited uploads are split at their cuts automatically. If an upload repeats a stretch, the second copy
  goes on its own angle (`_alt1`) rather than being dropped. Speed-changed or slowed-down edits won't
  match. Each stretch's `inliers` and `rms_ms` are in `sync.json`: a high rms is worth a look.
- Parts of a clip where the audio didn't match (crowd noise, talk) stay on the nearest stretch's line;
  `t0m`/`t1m` in `sync.json` show what was actually matched.
- Disk: padded 24-bit stereo WAVs cost about 1 GB per hour of timeline per clip. `render` checks free
  space first.

## Self-test

```bash
cd tools && ~/.local/share/concert-tube/venv/bin/python -m ctpipe.selftest
```

Builds synthetic phone clips with known offsets, 20 to 80 ppm drift, VFR video, different EQ,
clipping and crowd noise (one clip only overlaps another non-reference clip, one is edited with two
cuts), runs everything, and checks: placement within 2 ms, drift within 8 ppm, edit points within
0.6 s, padded WAVs re-measured within 1 ms, video CFR, frame counts and timecodes.
