# Changelog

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
