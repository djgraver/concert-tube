#!/usr/bin/env python3
"""Measure YouTube coverage per show with yt-dlp search. Downloads nothing.

Run on your own machine (YouTube is blocked from the cloud session that built v1):

    pip install -U yt-dlp            # or: sudo pacman -S yt-dlp
    python3 tools/refresh_youtube.py --tier A --tier B      # start with the top shows
    python3 tools/refresh_youtube.py --act "Foo Fighters"
    python3 tools/refresh_youtube.py                        # everything (~1,000 searches, a few hours)
    python3 tools/build_dataset.py --refresh data/youtube_refresh.tsv

It is deliberately slow: one search at a time, a random 6 to 14 second pause
between searches, and yt-dlp's own --sleep-requests. Re-running skips shows
already in the output file, so you can stop and resume.

Output: data/youtube_refresh.tsv  (show_id, video_id, title, channel, duration_s, upload_date, url)
Only titles that mention the act AND the city, venue or date are kept.
"""
import argparse, csv, os, random, re, subprocess, sys, time
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV_IN = os.path.join(ROOT, "data", "shows.csv")
OUT = os.path.join(ROOT, "data", "youtube_refresh.tsv")

VENUE_ALIASES = {
    "Accor Stadium": ["accor", "stadium australia", "olympic park", "anz stadium"],
    "Marvel Stadium": ["marvel", "docklands"], "MCG": ["mcg", "melbourne cricket ground"],
    "Optus Stadium": ["optus", "perth stadium"], "Suncorp Stadium": ["suncorp", "lang park"],
    "Allianz Stadium": ["allianz", "sydney football stadium"], "Engie Stadium": ["engie", "giants stadium", "showground"],
    "People First Stadium": ["people first", "heritage bank", "carrara", "metricon"],
    "McDonald Jones Stadium": ["mcdonald jones", "hunter stadium"], "AAMI Park": ["aami"],
    "HBF Park": ["hbf park", "nib stadium"], "Coopers Stadium": ["coopers", "hindmarsh"],
    "Queensland Country Bank Stadium": ["queensland country bank", "qcb stadium", "north queensland stadium"],
    "UTAS Stadium": ["utas", "york park"], "Adelaide Oval": ["adelaide oval"],
    "Rod Laver Arena": ["rod laver", "rla"], "Qudos Bank Arena": ["qudos", "afterpay arena", "sydney super dome"],
    "Brisbane Entertainment Centre": ["entertainment centre", "boondall", "bec"], "RAC Arena": ["rac arena", "perth arena"],
    "Adelaide Entertainment Centre": ["entertainment centre"], "MyState Bank Arena": ["mystate", "derwent"],
    "Sidney Myer Music Bowl": ["music bowl", "myer"], "Adelaide Parklands Street Circuit": ["adelaide 500", "parklands"],
}
CITY_ALIASES = {"Gold Coast": ["gold coast", "goldcoast"], "Launceston": ["launceston", "tasmania", "tassie"],
                "Hobart": ["hobart", "tasmania"]}
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]


def act_tokens(act):
    base = act.lower().replace("&", " ").replace("!", "i")
    toks = [act.lower(), base]
    special = {"P!nk": ["pink", "p!nk"], "AC/DC": ["ac/dc", "acdc", "ac dc"], "Guns N' Roses": ["guns n", "gnr", "guns and roses"],
               "Def Leppard & Mötley Crüe": ["def leppard", "motley", "mötley"], "RÜFÜS DU SOL": ["rufus", "rüfüs"],
               "5 Seconds of Summer": ["5sos", "5 seconds"], "Queens of the Stone Age": ["qotsa", "queens of the stone age"],
               "Red Hot Chili Peppers": ["rhcp", "chili peppers"], "Tyler, The Creator": ["tyler"], "Kylie Minogue": ["kylie"]}
    return special.get(act, toks)


def date_tokens(d):
    y, m, dd = d.split("-")
    yy = y[2:]
    di, mi = int(dd), int(m)
    return [f"{dd}/{m}/{y}", f"{di}/{mi}/{y}", f"{dd}.{m}.{y}", f"{dd}-{m}-{y}", f"{d}", f"{dd}/{m}/{yy}",
            f"{di}/{mi}/{yy}", f"{dd}.{m}.{yy}", f"{di} {MONTHS[mi-1]}", f"{dd} {MONTHS[mi-1]}", f"{MONTHS[mi-1]} {di}",
            f"{dd}{MONTHS[mi-1]}{yy}", f"{m}/{dd}/{y}", f"{mi}/{di}/{y}"]


def matches(title, show):
    t = title.lower()
    if not any(a in t for a in act_tokens(show["act"])):
        return False
    place = [show["city"].lower()] + CITY_ALIASES.get(show["city"], []) + VENUE_ALIASES.get(show["venue"], [show["venue"].lower()])
    return any(p in t for p in place) or any(dt in t for dt in date_tokens(show["date"]))


def queries(show):
    y = show["date"][:4]
    d = date.fromisoformat(show["date"])
    q = [f'{show["act"]} {show["city"]} {y}', f'{show["act"]} {show["venue"]} {y}',
         f'{show["act"]} live {d.day} {d.strftime("%B")} {y}']
    if int(show["nights_in_city"]) == 1:
        q.append(f'{show["act"]} {show["city"]} full concert')
    return q


def search(q, n, sleep_requests):
    cmd = ["yt-dlp", "--flat-playlist", "--ignore-errors", "--no-warnings", "--sleep-requests", str(sleep_requests),
           "--print", "%(id)s\t%(title)s\t%(channel)s\t%(duration)s\t%(upload_date)s\t%(webpage_url)s",
           f"ytsearch{n}:{q}"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    rows = []
    for line in r.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) >= 6:
            rows.append(parts[:6])
    if r.returncode and not rows:
        print(f"  yt-dlp error: {r.stderr.strip()[:200]}", file=sys.stderr)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tier", action="append", help="only these tiers (A/B/C/D); repeatable")
    ap.add_argument("--act", action="append", help="only these acts; repeatable")
    ap.add_argument("--limit", type=int, help="stop after this many shows")
    ap.add_argument("--per-query", type=int, default=40, help="results per search (default 40)")
    ap.add_argument("--min-pause", type=float, default=6)
    ap.add_argument("--max-pause", type=float, default=14)
    ap.add_argument("--sleep-requests", type=float, default=1.5)
    a = ap.parse_args()

    with open(CSV_IN, newline="", encoding="utf-8") as f:
        shows = list(csv.DictReader(f))
    if a.tier:
        shows = [s for s in shows if s["tier"] in a.tier]
    if a.act:
        want = {x.lower() for x in a.act}
        shows = [s for s in shows if s["act"].lower() in want]
    done = set()
    if os.path.exists(OUT):
        with open(OUT, encoding="utf-8") as f:
            done = {line.split("\t", 1)[0] for line in f}
        done |= set(open(OUT + ".done").read().split()) if os.path.exists(OUT + ".done") else set()
    shows = [s for s in shows if s["id"] not in done]
    if a.limit:
        shows = shows[: a.limit]
    print(f"{len(shows)} shows to search, about {sum(len(queries(s)) for s in shows)} searches", file=sys.stderr)

    for i, s in enumerate(shows, 1):
        seen = {}
        for q in queries(s):
            print(f"[{i}/{len(shows)}] {q}", file=sys.stderr)
            for vid, title, ch, dur, up, url in search(q, a.per_query, a.sleep_requests):
                if vid not in seen and matches(title, s):
                    seen[vid] = [s["id"], vid, title, ch, dur, up, url]
            time.sleep(random.uniform(a.min_pause, a.max_pause))
        with open(OUT, "a", encoding="utf-8", newline="") as f:
            w = csv.writer(f, delimiter="\t")
            for row in seen.values():
                w.writerow(row)
        with open(OUT + ".done", "a") as f:
            f.write(s["id"] + "\n")
        print(f"  kept {len(seen)} uploads for {s['act']} {s['date']} {s['city']}", file=sys.stderr)
    print(f"done. now run: python3 tools/build_dataset.py --refresh {os.path.relpath(OUT, ROOT)}", file=sys.stderr)


if __name__ == "__main__":
    main()
