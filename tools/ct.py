#!/usr/bin/env python3
"""Concert Tube multicam pipeline. Run with the pipeline venv (see tools/ctpipe/README.md):

    ct find foo launceston                    # look up a show id
    ct search <show_id>                       # paced YouTube search, prints numbered candidates
    ct download <show_id> --pick 1,3,5-7      # downloads only those
    ct sync <show_id>                         # audio cross-correlation + drift
    ct render <show_id>                       # WAVs for Logic, CFR clips for Resolve, both FCPXMLs
    ct all <show_id>                          # sync + render + verify

Media goes to ~/Videos/concert-tube/<show_id>/ (or --media / CONCERT_TUBE_MEDIA), never the repo.
"""
import argparse, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ctpipe import common, fetch  # noqa: E402


def cmd_find(a):
    for s in common.find_shows(" ".join(a.text)):
        print(f"{s['id']:<45} {s['act']}, {s['venue']}, {s['city']}, {s['date']}  (tier {s['tier']})")


def cmd_search(a):
    show = common.load_show(a.show)
    dirs = common.ShowDirs(a.media, a.show)
    cands = fetch.search(show, dirs, per_query=a.per_query, min_pause=a.min_pause, max_pause=a.max_pause, refresh=a.refresh)
    fetch.print_candidates(show, cands)
    print(f"\nSaved to {dirs.candidates}\nApprove with: ct download {a.show} --pick 1,3,5-7")


def cmd_download(a):
    dirs = common.ShowDirs(a.media, a.show)
    if not os.path.exists(dirs.candidates):
        sys.exit("Run search first.")
    cands = json.load(open(dirs.candidates))
    approved = fetch.parse_pick(a.pick, cands)
    prev = json.load(open(dirs.approved)) if os.path.exists(dirs.approved) else []
    keep = {c["id"]: c for c in prev + approved}
    dirs.make()
    json.dump(list(keep.values()), open(dirs.approved, "w"), indent=1)
    print(f"Approved {len(approved)}: " + ", ".join(f"#{c['n']}" for c in approved))
    fetch.download(dirs, approved, max_height=a.max_height)


def _clips(dirs):
    approved = {c["id"] for c in json.load(open(dirs.approved))} if os.path.exists(dirs.approved) else None
    clips = [c for c in fetch.downloaded_files(dirs) if approved is None or c["id"] in approved]
    if not clips:
        sys.exit(f"No downloaded clips in {dirs.src}")
    return clips


def cmd_sync(a):
    from ctpipe import sync
    dirs = common.ShowDirs(a.media, a.show)
    dirs.make()
    print(f"Syncing {dirs.src}")
    res = sync.sync_all(_clips(dirs), dirs.work)
    print(f"Timeline {res['timeline_duration'] / 60:.1f} min. Saved {dirs.sync}")


def cmd_render(a):
    from ctpipe import render, fcpxml, sync
    show = common.load_show(a.show)
    dirs = common.ShowDirs(a.media, a.show)
    if not os.path.exists(dirs.sync):
        sys.exit("Run sync first.")
    res = render.render_all(json.load(open(dirs.sync)), dirs, fps=a.fps, bits=a.bits, video=not a.audio_only,
                            enc=a.codec, crf=a.crf, preset=a.preset, reuse_video=a.reuse_video)
    json.dump(res, open(os.path.join(dirs.work, "render.json"), "w"), indent=1)
    title = f"{show['act']} {show['city']} {show['date']}"
    pm = (dirs.root, a.mac_path) if a.mac_path else None
    lx = fcpxml.logic_project(res, os.path.join(dirs.logic, f"{a.show}_logic.fcpxml"), title, pm)
    rx = fcpxml.resolve_multicam(res, os.path.join(dirs.render, f"{a.show}_resolve_multicam.fcpxml"), title, pm)
    print(f"Logic:   {lx}\nResolve: {rx}")
    if not a.no_verify:
        print("Verifying (re-measuring the padded WAVs against the reference):")
        rc = next(c for c in res["clips"] if c["id"] == res["reference"])
        sync.verify([c["wav"] for c in res["clips"]], rc["wav"], dirs.work, ref_src=rc["path"])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--media", default=common.DEFAULT_MEDIA, help="media folder outside the repo")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("find"); p.add_argument("text", nargs="+"); p.set_defaults(f=cmd_find)
    p = sub.add_parser("search"); p.add_argument("show")
    p.add_argument("--per-query", type=int, default=40)
    p.add_argument("--min-pause", type=float, default=12); p.add_argument("--max-pause", type=float, default=30)
    p.add_argument("--refresh", action="store_true"); p.set_defaults(f=cmd_search)
    p = sub.add_parser("download"); p.add_argument("show"); p.add_argument("--pick", required=True)
    p.add_argument("--max-height", type=int, default=1080); p.set_defaults(f=cmd_download)
    p = sub.add_parser("sync"); p.add_argument("show"); p.set_defaults(f=cmd_sync)
    for name in ("render", "all"):
        p = sub.add_parser(name); p.add_argument("show")
        p.add_argument("--fps", help="timeline rate, e.g. 30000/1001 (default: most common source rate)")
        p.add_argument("--bits", type=int, default=24, choices=(16, 24, 32))
        p.add_argument("--audio-only", action="store_true", help="WAVs and Logic FCPXML only")
        p.add_argument("--codec", default="libx264", choices=("libx264", "prores"))
        p.add_argument("--crf", type=int, default=18); p.add_argument("--preset", default="medium")
        p.add_argument("--mac-path", help="write FCPXML paths as if the show folder were here, e.g. /Volumes/T7/concert-tube/<id>")
        p.add_argument("--no-verify", action="store_true")
        p.add_argument("--reuse-video", action="store_true",
                       help="keep already-encoded segment videos with the right frame count; only re-mux their audio")
        p.set_defaults(f=cmd_render if name == "render" else (lambda a: (cmd_sync(a), cmd_render(a))))
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
