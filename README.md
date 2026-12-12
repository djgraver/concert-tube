# Concert Tube

A scouting list of big Australian concerts (2023 to 2026), ranked by how good a multicam
cut from fan YouTube uploads is likely to be. Lists and metadata only: no video is stored here.

Open `index.html` in a browser (works straight from disk), or turn on GitHub Pages for the repo root.

## What's in it

- **325 shows across 46 acts and 52 tours**, stadium and arena level, international and Australian.
- Per show: estimated fan uploads (with a range), whether a full-show upload was seen, song coverage,
  angles per song, audio and video quality signals, a 0 to 100 multicam score, a tier (A to D), and a
  "prior" score that ignores search evidence.
- Every video that informed a number is listed against its show, with a link.
- Exclusions and flagged acts are listed in the app (Exclusions button).

## How the numbers were made (v0.1)

YouTube is blocked from the cloud session that built v1, so the upload counts are **estimates**:
a model of crowd size, venue type, recency and how much each fanbase films, nudged by what one
paced web search per tour (restricted to youtube.com) surfaced. The exact formula is in
`tools/build_dataset.py` (`METHOD`) and in the app under "How scoring works".

Nights that weren't the one the search happened to surface will look worse than they are.
Use the **Prior** column to spot those, and refresh with yt-dlp to replace the guesses.

## Refresh with real counts (run on your own machine)

```bash
pip install -U yt-dlp        # or: sudo pacman -S yt-dlp
python3 tools/refresh_youtube.py --tier A --tier B     # top shows first, about an hour
python3 tools/refresh_youtube.py --act "Foo Fighters"  # or one act
python3 tools/build_dataset.py --refresh data/youtube_refresh.tsv
```

The refresh only searches (no downloads), one query at a time with 6 to 14 second random pauses
plus `--sleep-requests 1.5`. It can be stopped and resumed. It keeps titles that name the act and the
city, venue or date, so multi-night stands can double count clips that don't give a date.
For very big shows raise `--per-query` (default 40) or counts will cap.

## Build a multicam from one show (local)

`tools/ct.py` searches YouTube for one show (slowly), lists candidates, downloads only the ones you approve
into a folder outside the repo, syncs them by audio with drift correction, and writes an FCPXML multicam for
DaVinci Resolve plus aligned 48 kHz WAVs and an FCPXML for Logic Pro. Setup and details:
[`tools/ctpipe/README.md`](tools/ctpipe/README.md).

## Files

| Path | What |
|---|---|
| `index.html`, `app.js`, `style.css` | The desktop web app |
| `data/shows.json`, `data/shows.csv` | The dataset (JSON has evidence videos per show) |
| `data/shows.js` | Same data wrapped for the app, so it works from `file://` |
| `tools/shows_base.py` | Tour dates, venues, reported crowds, venue capacities |
| `tools/yt_observed.py` | Every YouTube video seen in search, tagged to show/city |
| `tools/build_dataset.py` | Scoring and export |
| `tools/refresh_youtube.py` | yt-dlp search-only counter |
| `tools/ct.py`, `tools/ctpipe/` | Local multicam pipeline (search, approve, download, sync, render) |

Version history is in `CHANGELOG.md`; the current version is in `VERSION`.
