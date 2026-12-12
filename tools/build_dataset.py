#!/usr/bin/env python3
"""Build data/shows.json and data/shows.csv from the show list, the YouTube
observations, and (optionally) a measured yt-dlp refresh.

    python3 tools/build_dataset.py                 # estimates only
    python3 tools/build_dataset.py --refresh data/youtube_refresh.tsv

The scoring method is documented in METHOD below and in the web app's
"How scoring works" panel. Everything here is an estimate unless a field
name starts with measured_.
"""
import argparse, csv, json, math, os, sys
from collections import defaultdict
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from shows_base import TOURS, CROWDS, VENUES  # noqa: E402
from yt_observed import OBS  # noqa: E402

DATA_AS_OF = date(2026, 12, 12)
VERSION = open(os.path.join(ROOT, "VERSION")).read().strip()

# How much each act's fans film and upload, relative to a typical big act (1.0).
# Judgement calls from what the searches surfaced; refine after a yt-dlp refresh.
FANDOM = {
 "Taylor Swift":2.0,"Coldplay":1.5,"Harry Styles":1.6,"Billie Eilish":1.4,"Lady Gaga":1.5,"Oasis":1.4,
 "Dua Lipa":1.3,"Metallica":1.3,"Linkin Park":1.3,"Bad Bunny":1.3,"5 Seconds of Summer":1.3,
 "Foo Fighters":1.2,"Pearl Jam":1.2,"Guns N' Roses":1.2,"Ed Sheeran":1.2,"Kendrick Lamar":1.2,
 "Travis Scott":1.2,"The Weeknd":1.2,"Tyler, The Creator":1.2,"Lorde":1.2,"Jay Chou":1.2,
 "P!nk":1.1,"Drake":1.1,"Kylie Minogue":1.1,"AC/DC":1.1,"Blink-182":1.1,"Doja Cat":1.1,
 "Red Hot Chili Peppers":1.2,"Paul McCartney":1.0,"Katy Perry":1.0,"Iron Maiden":1.0,"Tame Impala":1.0,
 "Def Leppard & Mötley Crüe":0.9,"Robbie Williams":0.9,"Luke Combs":0.9,"Queens of the Stone Age":0.9,
 "Elton John":0.8,"The Offspring":0.8,"RÜFÜS DU SOL":0.8,"Hilltop Hoods":0.8,"Massive Attack":0.8,
 "Dom Dolla":0.7,"Cold Chisel":0.6,"Split Enz":0.6,"Paul Kelly":0.5,
}
# Typical main-set song count, for coverage maths.
SONGS = {"Taylor Swift":45,"Pearl Jam":26,"Lady Gaga":26,"Coldplay":24,"P!nk":24,"Harry Styles":22,
 "Foo Fighters":22,"Ed Sheeran":22,"Paul McCartney":36,"Elton John":24,"Metallica":18,"AC/DC":21,
 "Guns N' Roses":28,"Billie Eilish":26,"Dua Lipa":24,"Drake":35,"Travis Scott":30,"The Weeknd":30,
 "Tyler, The Creator":25,"Kendrick Lamar":30,"Bad Bunny":30,"Kylie Minogue":28,"Katy Perry":24}
# Acts that sell or publish an official soundboard recording of every show.
OFFICIAL_AUDIO = {"Metallica":"LiveMetallica.com sells a soundboard recording of each show",
                  "Pearl Jam":"Official bootleg soundboard recordings are released for each show (nugs.net)"}
GENRE_BASS_HEAVY = {"Drake","Travis Scott","Kendrick Lamar","Tyler, The Creator","Doja Cat","Bad Bunny",
                    "RÜFÜS DU SOL","Dom Dolla","The Weeknd","Hilltop Hoods"}
# Content flags. Shown in the app and hideable; not removed from the data.
FLAGS = {"Travis Scott":"Flagged for you to judge: close Kanye West collaborator; Astroworld 2021 crowd-crush deaths. Not known for hateful statements, so kept but hideable."}
EXCLUDED = [
 {"act":"Kanye West (Ye)","reason":"Antisemitic and hateful statements. No Australian tour in the window anyway (visa issues reported)."},
 {"act":"Chris Brown","reason":"Domestic violence conviction and related controversy. No Australian dates found for 2023 to 2026."},
 {"act":"Post Malone (Oct 2026)","reason":"Not excluded on content: the Australian stadium dates were postponed, so there is no show."},
 {"act":"The Weeknd (Nov to Dec 2023)","reason":"Not excluded on content: those dates were cancelled. The Oct 2024 shows are included."},
 {"act":"Green Day, Gold Coast 5 Mar 2025","reason":"Cancelled."},
 {"act":"Anything after 11 Dec 2026","reason":"Not happened yet (Harry Styles Sydney, Guns N' Roses Sydney, most QOTSA dates, Foo Fighters Perth Jan 2027)."},
]
NOTES = {
 ("swift-2024","2024-02-26"):"Final Sydney night; Sabrina Carpenter joined for surprise songs.",
 ("swift-2024","2024-02-16"):"Opening Australian night; biggest crowd of her career at the time.",
 ("sheeran-2023","2023-03-03"):"Australian concert attendance record (109,500).",
 ("elton-2023","2023-01-21"):"Elton's final Australian show.",
 ("acdc-2025","2025-11-12"):"Opening night of the Australian tour; a full audience audio tape exists.",
 ("metallica-2025","2025-11-01"):"Tour opener. Was livestreamed; fan multicam with soundboard already published.",
 ("pearljam-2024","2024-11-13"):"A fan multicam of this show is already on YouTube.",
 ("doja-2025","2025-11-25"):"A fan multicam of this show is already on YouTube.",
 ("defleppard-2023","2023-11-14"):"A curator keeps a per-show fan-video playlist.",
 ("defleppard-2023","2023-11-08"):"A curator keeps a per-show fan-video playlist.",
 ("defleppard-2023","2023-11-11"):"A curator keeps a per-show fan-video playlist.",
 ("foo-launceston-2026","2026-01-24"):"Pilot show. Beaconsfield Miners encore with Brant Webb.",
 ("massive-2026","2026-08-11"):"Elizabeth Fraser and Deborah Miller guest vocals.",
 ("styles-2023","2023-02-28"):"Livestream recording found.",
 ("rhcp-2023","2023-02-04"):"Full show in 4K found.",
 ("splitenz-2026","2026-05-22"):"Venue from a YouTube title; austadiums listed a Sydney venue, so treat as uncertain.",
 ("linkin-2026","2026-03-03"):"YouTube shorts mention Brisbane Day 1 and Day 2, so there may be a second Brisbane date not listed here.",
}

METHOD = """Estimated fan uploads = 0.036 x crowd^0.75 x fandom x recency x evidence.
crowd: reported attendance where found (austadiums), else ~90% of the venue's concert capacity.
fandom: how much this act's fans film and post (0.5 to 2.0, judgement).
recency: 0.5 if the show was under 30 days before 12 Dec 2026, 0.8 if under 90 days, else 1.
evidence: 0.6 if the web search found nothing for the tour, else 1 + 0.1 per video found for that exact date (max 8).
Song coverage = 1 - exp(-uploads / (1.5 x songs in set)); a confirmed full-show upload lifts it to at least 90%.
Angles per song = uploads x 0.6 / songs (the 0.6 drops vlogs, shorts and news).
Audio signal (0-10): arena 7, outdoor bowl 7, stadium 6; +3 if the band releases an official soundboard; +1 if a full audience audio tape was found; -1 for bass-heavy genres (phone mics clip).
Video signal (0-10): 5 base; +1 arena (closer); +1 for 2025-26 phones; +2 if a 4K upload was found; +1 if a barrier/pit upload was found.
Multicam score (0-100) = 35 x min(angles/6,1) + 20 x full-show anchor (1 found for this date, 0.5 only for the city) + 15 x audio/10 + 10 x video/10 + 10 x min(date-matched videos/6,1) + 5 if a curated fan playlist or fan multicam exists + 5 x song coverage - 3 for multi-night stands (clips often lack the date).
Potential score: the same formula with every search-evidence term removed (no anchor, no matched videos, no 4K or playlist bonus), rescaled to 0-100. Use it to spot nights the one-query-per-tour search simply missed.
Tier: A 70+, B 55-69, C 40-54, D under 40.
Confidence: medium when 3+ videos matched the exact date, else low. Nothing is high until counted with yt-dlp."""


def parse_refresh(path):
    """Read a refresh TSV from tools/refresh_youtube.sh: show_id, id, title, channel, duration, upload_date, url."""
    out = defaultdict(list)
    if not path or not os.path.exists(path):
        return out
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.reader(f, delimiter="\t"):
            if len(row) < 7:
                continue
            sid, vid, title, ch, dur, up, url = row[:7]
            try:
                dur = float(dur) if dur not in ("", "NA", "None") else None
            except ValueError:
                dur = None
            out[sid].append({"id": vid, "title": title, "channel": ch, "duration": dur, "upload_date": up, "url": url})
    return out


def build(refresh_path=None):
    refresh = parse_refresh(refresh_path)
    shows = []
    by_tour_city = defaultdict(list)
    for tid, act, origin, tour, src, dates in TOURS:
        for d, city, venue in dates:
            by_tour_city[(tid, city)].append(d)
    for tid, act, origin, tour, src, dates in TOURS:
        tour_obs = [o for o in OBS if o[0] == tid]
        for d, city, venue in dates:
            sid = f"{tid}_{d}"
            cap, vtype = VENUES.get(venue, (15000, "arena"))
            crowd = CROWDS.get((tid, d))
            crowd_src = "reported (austadiums)" if crowd else "estimated (90% of venue capacity)"
            if not crowd:
                crowd = int(cap * 0.9)
            nights_in_city = len(by_tour_city[(tid, city)])
            direct = [o for o in tour_obs if o[1] == d]
            city_only = [o for o in tour_obs if o[1] is None and o[2] == city]
            tour_wide = [o for o in tour_obs if o[1] is None and o[2] is None]
            kinds_direct = {o[3] for o in direct}
            full_direct = bool(kinds_direct & {"full", "multicam"})
            full_city = any(o[3] in ("full", "multicam") for o in city_only + tour_wide)
            has_4k = any(o[4] for o in direct + city_only)
            fan_multicam = "multicam" in kinds_direct
            playlist = any(o[3] == "playlist" for o in direct + city_only)
            audio_tape = "audio" in kinds_direct
            barrier = any("barrier" in o[6].lower() or "pit" in o[6].lower() for o in direct + city_only)
            days_ago = (DATA_AS_OF - date.fromisoformat(d)).days
            recency = 0.5 if days_ago < 30 else 0.8 if days_ago < 90 else 1.0
            fandom = FANDOM.get(act, 1.0)
            evidence = 0.6 if not tour_obs else 1 + 0.1 * min(len(direct), 8)
            est = 0.036 * crowd ** 0.75 * fandom * recency * evidence
            songs = SONGS.get(act, 20)

            # measured refresh overrides
            m = refresh.get(sid)
            measured = None
            if m:
                long_ = [v for v in m if v["duration"] and v["duration"] >= 45 * 60]
                measured = {"count": len(m), "full_show_candidates": len(long_),
                            "channels": len({v["channel"] for v in m})}
                est = max(len(m), 1)

            coverage = 1 - math.exp(-est / (1.5 * songs))
            if full_direct or (measured and measured["full_show_candidates"]):
                coverage = max(coverage, 0.9)
            angles = est * 0.6 / songs
            audio = {"arena": 7, "outdoor": 7, "stadium": 6}[vtype]
            if act in OFFICIAL_AUDIO:
                audio += 3
            if audio_tape:
                audio += 1
            if act in GENRE_BASS_HEAVY:
                audio -= 1
            audio = max(0, min(10, audio))
            video = 5 + (1 if vtype == "arena" else 0) + (1 if d >= "2025" else 0) + (2 if has_4k else 0) + (1 if barrier else 0)
            video = min(10, video)
            anchor = 1.0 if (full_direct or (measured and measured["full_show_candidates"])) else 0.5 if full_city else 0.0
            ev_n = measured["count"] if measured else len(direct)
            score = (35 * min(angles / 6, 1) + 20 * anchor + 15 * audio / 10 + 10 * video / 10
                     + 10 * min(ev_n / 6, 1) + (5 if (playlist or fan_multicam) else 0) + 5 * coverage
                     - (3 if nights_in_city > 1 else 0))
            score = round(max(0, min(100, score)), 1)
            # Potential before any search evidence: crowd, fandom, venue and recency only.
            est0 = 0.036 * crowd ** 0.75 * fandom * recency
            cov0 = 1 - math.exp(-est0 / (1.5 * songs))
            audio0 = max(0, min(10, {"arena": 7, "outdoor": 7, "stadium": 6}[vtype] + (3 if act in OFFICIAL_AUDIO else 0) - (1 if act in GENRE_BASS_HEAVY else 0)))
            video0 = 5 + (1 if vtype == "arena" else 0) + (1 if d >= "2025" else 0)
            potential = (35 * min(est0 * 0.6 / songs / 6, 1) + 15 * audio0 / 10 + 10 * video0 / 10 + 5 * cov0
                         - (3 if nights_in_city > 1 else 0)) / 0.65
            potential = round(max(0, min(100, potential)), 1)
            tier = "A" if score >= 70 else "B" if score >= 55 else "C" if score >= 40 else "D"
            conf = "measured" if measured else ("medium" if len(direct) >= 3 else "low")
            how = []
            how.append(f"{len(direct)} video(s) matched this exact date in web search results that index YouTube")
            if city_only:
                how.append(f"{len(city_only)} more matched the city but not the night")
            if not tour_obs:
                how.append("search found nothing for this tour, so the estimate is cut by 40%")
            if measured:
                how.append(f"yt-dlp refresh counted {measured['count']} candidate uploads from {measured['channels']} channels")
            shows.append({
                "id": sid, "act": act, "origin": origin, "tour": tour, "date": d, "year": int(d[:4]),
                "city": city, "venue": venue, "venue_type": vtype, "crowd": crowd, "crowd_source": crowd_src,
                "nights_in_city": nights_in_city, "schedule_source": src,
                "est_uploads": round(est), "est_uploads_low": round(est * 0.5), "est_uploads_high": round(est * 2),
                "full_show": "found" if full_direct else ("possible (city match)" if full_city else "not found"),
                "song_coverage_pct": round(coverage * 100), "angles_per_song": round(angles, 1), "songs_in_set": songs,
                "audio_signal": audio, "video_signal": video, "has_4k_mention": has_4k,
                "fan_multicam_exists": fan_multicam, "curated_playlist": playlist,
                "official_audio": OFFICIAL_AUDIO.get(act, ""),
                "score": score, "potential_score": potential, "tier": tier, "confidence": conf,
                "evidence_videos": [{"title": o[6], "url": o[5], "kind": o[3], "match": "date"} for o in direct]
                                   + [{"title": o[6], "url": o[5], "kind": o[3], "match": "city"} for o in city_only],
                "how_estimated": "; ".join(how) + ".",
                "flag": FLAGS.get(act, ""), "note": NOTES.get((tid, d), ""),
                "days_since_show": days_ago,
                "measured": measured,
            })
    shows.sort(key=lambda s: -s["score"])
    for i, s in enumerate(shows, 1):
        s["rank"] = i
    return shows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", help="TSV from tools/refresh_youtube.sh")
    a = ap.parse_args()
    shows = build(a.refresh)
    meta = {"version": VERSION, "data_as_of": DATA_AS_OF.isoformat(), "show_count": len(shows),
            "act_count": len({s["act"] for s in shows}), "method": METHOD, "excluded": EXCLUDED,
            "sources": ["austadiums.com (artist pages, concert crowds)", "setlist.fm", "Rolling Stone Australia",
                        "themusic.com.au", "noise11.com", "Wikipedia/Wikiwand",
                        "Web search restricted to youtube.com, one paced query per tour, Dec 2026"],
            "refreshed_with_ytdlp": bool(a.refresh)}
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    with open(os.path.join(ROOT, "data", "shows.json"), "w", encoding="utf-8") as f:
        json.dump({"meta": meta, "shows": shows}, f, ensure_ascii=False, indent=1)
    with open(os.path.join(ROOT, "data", "shows.js"), "w", encoding="utf-8") as f:
        f.write("window.CONCERT_DATA = ")
        json.dump({"meta": meta, "shows": shows}, f, ensure_ascii=False)
        f.write(";\n")
    cols = ["rank", "id", "act", "origin", "tour", "date", "city", "venue", "venue_type", "crowd", "crowd_source",
            "nights_in_city", "est_uploads", "est_uploads_low", "est_uploads_high", "full_show", "song_coverage_pct",
            "angles_per_song", "audio_signal", "video_signal", "has_4k_mention", "fan_multicam_exists",
            "curated_playlist", "official_audio", "score", "potential_score", "tier", "confidence", "how_estimated", "flag", "note",
            "schedule_source"]
    with open(os.path.join(ROOT, "data", "shows.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols + ["evidence_urls"], extrasaction="ignore")
        w.writeheader()
        for s in shows:
            row = dict(s)
            row["evidence_urls"] = " ".join(v["url"] for v in s["evidence_videos"])
            w.writerow(row)
    tiers = defaultdict(int)
    for s in shows:
        tiers[s["tier"]] += 1
    print(f"{len(shows)} shows, tiers {dict(tiers)}")
    for s in shows[:15]:
        print(s["rank"], s["score"], s["tier"], s["act"], s["date"], s["city"], s["est_uploads"], s["full_show"])


if __name__ == "__main__":
    main()
