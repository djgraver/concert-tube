"""Paced YouTube search (candidates only) and approved-only downloads, both via yt-dlp."""
import json, os, random, re, subprocess, sys, time
from datetime import date

from .common import ROOT, tool

sys.path.insert(0, os.path.join(ROOT, "tools"))
from refresh_youtube import matches, queries, date_tokens, VENUE_ALIASES, CITY_ALIASES  # noqa: E402

YT_BASE = ["--js-runtimes", f"deno:{tool('deno')}", "--no-warnings", "--sleep-requests", "2"]


def search_queries(show):
    d = date.fromisoformat(show["date"])
    q = queries(show)
    q += [f'{show["act"]} {show["city"]} {d.strftime("%B")} {d.year}',
          f'{show["act"]} {show["venue"]} {d.day}/{d.month}/{d.year}']
    seen, out = set(), []
    for x in q:
        if x.lower() not in seen:
            seen.add(x.lower())
            out.append(x)
    return out


def _flat_search(q, n):
    cmd = [tool("yt-dlp"), *YT_BASE, "--flat-playlist", "--ignore-errors", "-J", f"ytsearch{n}:{q}"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode and not r.stdout:
        print(f"  yt-dlp error: {r.stderr.strip()[:300]}", file=sys.stderr)
        return []
    try:
        return json.loads(r.stdout).get("entries") or []
    except json.JSONDecodeError:
        return []


def _video_meta(url):
    r = subprocess.run([tool("yt-dlp"), *YT_BASE, "-J", "--skip-download", url], capture_output=True, text=True)
    if r.returncode:
        print(f"  could not read {url}: {r.stderr.strip()[:200]}", file=sys.stderr)
        return None
    return json.loads(r.stdout)


def why(title, show):
    t = title.lower()
    r = []
    if any(dt in t for dt in date_tokens(show["date"])):
        r.append("date")
    if any(v in t for v in VENUE_ALIASES.get(show["venue"], [show["venue"].lower()])):
        r.append("venue")
    if any(c in t for c in [show["city"].lower()] + CITY_ALIASES.get(show["city"], [])):
        r.append("city")
    return r


def search(show, dirs, per_query=40, min_pause=12, max_pause=30, refresh=False):
    """Run each query with long random pauses; keep titles naming the act and the place or date."""
    if os.path.exists(dirs.candidates) and not refresh:
        print(f"Using saved search {dirs.candidates} (add --refresh to search again).", file=sys.stderr)
        return json.load(open(dirs.candidates))
    found = {}
    qs = search_queries(show)
    for i, q in enumerate(qs, 1):
        print(f"[search {i}/{len(qs)}] {q}", file=sys.stderr)
        for e in _flat_search(q, per_query):
            vid, title = e.get("id"), e.get("title") or ""
            if not vid or vid in found or not matches(title, show):
                continue
            found[vid] = dict(id=vid, title=title, channel=e.get("channel") or e.get("uploader") or "",
                              duration=e.get("duration"), views=e.get("view_count"),
                              url=f"https://www.youtube.com/watch?v={vid}", match=why(title, show), query=q,
                              short="/shorts/" in (e.get("url") or ""))
        if i < len(qs):
            time.sleep(random.uniform(min_pause, max_pause))
    # Videos the dataset already tagged to this show, even if the search missed them.
    for ev in show.get("evidence_videos", []):
        m = re.search(r"v=([\w-]{11})", ev["url"])
        if not m or m.group(1) in found:
            if m:
                found[m.group(1)]["in_dataset"] = True
            continue
        time.sleep(random.uniform(min_pause / 2, max_pause / 2))
        meta = _video_meta(ev["url"])
        if meta:
            found[meta["id"]] = dict(id=meta["id"], title=meta.get("title", ev["title"]), channel=meta.get("channel", ""),
                                     duration=meta.get("duration"), views=meta.get("view_count"), url=ev["url"],
                                     match=why(meta.get("title", ""), show), query="dataset", in_dataset=True,
                                     short=False, upload_date=meta.get("upload_date"),
                                     height=meta.get("height"), fps=meta.get("fps"))
    rank = {"date": 0, "venue": 1, "city": 2}
    cands = sorted(found.values(), key=lambda c: (min([rank[m] for m in c["match"]] or [3]), -(c["duration"] or 0)))
    for n, c in enumerate(cands, 1):
        c["n"] = n
    dirs.make()
    json.dump(cands, open(dirs.candidates, "w"), indent=1)
    return cands


def fmt_dur(s):
    if not s:
        return "?"
    s = int(s)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def print_candidates(show, cands):
    print(f"\n{show['act']}, {show['venue']}, {show['city']}, {show['date']}  ({len(cands)} candidates)\n")
    print(f"{'#':>3}  {'length':>7}  {'views':>7}  {'match':<15}  title  [channel]")
    for c in cands:
        flags = ",".join(c["match"]) + (" short" if c.get("short") else "") + (" *" if c.get("in_dataset") else "")
        v = c.get("views")
        vs = f"{v / 1000:.0f}k" if v and v >= 1000 else (str(v) if v else "")
        print(f"{c['n']:>3}  {fmt_dur(c['duration']):>7}  {vs:>7}  {flags:<15}  {c['title'][:80]}  [{c['channel'][:24]}]")
    print("\n* = already tagged to this show in the dataset. Match = what the title names (date, venue, city).")


def parse_pick(text, cands):
    nums = set()
    for part in re.split(r"[,\s]+", text.strip()):
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-")
            nums.update(range(int(a), int(b) + 1))
        else:
            nums.add(int(part))
    by_n = {c["n"]: c for c in cands}
    bad = sorted(n for n in nums if n not in by_n)
    if bad:
        sys.exit(f"Not in the candidate list: {bad}")
    return [by_n[n] for n in sorted(nums)]


def download(dirs, approved, max_height=1080, min_pause=30, max_pause=90):
    """Download only approved videos, one at a time with long pauses, into the show's src folder."""
    dirs.make()
    archive = os.path.join(dirs.src, "downloaded.txt")
    for i, c in enumerate(approved, 1):
        print(f"[download {i}/{len(approved)}] {c['title']}", file=sys.stderr)
        cmd = [tool("yt-dlp"), *YT_BASE, "--download-archive", archive, "--no-playlist",
               "-f", f"bv*[height<={max_height}]+ba/b[height<={max_height}]/bv*+ba/b",
               "--merge-output-format", "mkv", "--write-info-json", "--no-write-comments",
               "--limit-rate", "8M", "--retries", "5", "--fragment-retries", "10",
               "-o", os.path.join(dirs.src, "%(id)s.%(ext)s"), c["url"]]
        r = subprocess.run(cmd)
        if r.returncode:
            print(f"  failed: {c['url']} (left out; re-run download to retry)", file=sys.stderr)
        if i < len(approved):
            time.sleep(random.uniform(min_pause, max_pause))


def downloaded_files(dirs):
    out = []
    for f in sorted(os.listdir(dirs.src)) if os.path.isdir(dirs.src) else []:
        if f.endswith((".mkv", ".mp4", ".webm", ".mov")) and ".part" not in f and not re.search(r"\.f\d+\.", f):
            vid = os.path.splitext(f)[0]
            info_path = os.path.join(dirs.src, vid + ".info.json")
            info = json.load(open(info_path)) if os.path.exists(info_path) else {}
            out.append(dict(id=vid, path=os.path.join(dirs.src, f), title=info.get("title", vid),
                            channel=info.get("channel", "")))
    return out
