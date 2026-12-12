# Changelog

## 0.2.1 (13 Dec 2026)
- Edited uploads: `sync` finds each uncut stretch of an upload (one per part of a cut-down "full show"), places it separately and finds the edit points automatically. Stretches of one upload share one drift value. A repeated passage goes on its own "alt" angle instead of being dropped.
- `render` writes one `.mov` per stretch (`_sNN`), and both FCPXMLs place every stretch.
- Fix: WAVs could be 20 ms early. ffmpeg's input seek on Opus in Matroska (what YouTube gives) drops a 20 ms frame near 0 s and lands about 1 ms late elsewhere. Audio is now decoded from the start and cut with `atrim`, consistent with sync's analysis audio.
- `verify` also measures the reference WAV against its own source, so an offset shared by every WAV shows up, and it skips windows that are mostly silence between stretches.
- `render --reuse-video`: keep already-encoded segment videos and only re-mux their audio.
- FCPXML uses each `.mov`'s real frame count (a clip's last stretch often ends a frame or two before its audio).
- Self-test uses Opus in Matroska like real downloads, and includes an edited clip with two cuts.

## 0.2.0 (12 Dec 2026)
- Local multicam pipeline, `tools/ct.py` + `tools/ctpipe/` (see `tools/ctpipe/README.md`).
- `search`: paced yt-dlp search for one show id (12 to 30 s between queries), numbered candidates. Nothing downloads until you pick.
- `download --pick`: approved videos only, one at a time, 30 to 90 s apart, into `~/Videos/concert-tube/<show_id>/`, outside the repo.
- `sync`: GCC-PHAT audio cross-correlation, multi-chunk placement, 10 s window offset tracking and a robust line fit for clock drift; chains clips that don't overlap the reference.
- `render`: drift correction by exact-ratio soxr resampling (audio) and timestamp scaling (video); VFR conformed to CFR, frame-aligned starts, timecode stamped.
- Outputs: FCPXML 1.9 multicam for DaVinci Resolve; 48 kHz WAVs padded to the timeline start plus an FCPXML for Logic Pro; a verify pass that re-measures the WAVs.
- Synthetic end-to-end self-test (`python -m ctpipe.selftest`).
- `.gitignore` blocks media, caches and generated FCPXML.

## 0.1.0 (12 Dec 2026)
- First informal version.
- 325 shows, 46 acts, 52 tours from austadiums.com, setlist.fm and tour announcements.
- 52 paced web searches restricted to youtube.com; 334 relevant videos tagged to shows.
- Estimated uploads, full-show detection, song coverage, audio/video signals, multicam score and tiers.
- Desktop web app with search, filters, sorting, detail panel, CSV export.
- `tools/refresh_youtube.py` to replace estimates with yt-dlp counts.
