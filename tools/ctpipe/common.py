"""Shared paths, show lookup and small helpers for the multicam pipeline."""
import json, os, shutil, subprocess, sys
from fractions import Fraction

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SHOWS_JSON = os.path.join(ROOT, "data", "shows.json")

# Media never lives in the repo. Override with --media or CONCERT_TUBE_MEDIA.
DEFAULT_MEDIA = os.environ.get("CONCERT_TUBE_MEDIA", os.path.expanduser("~/Videos/concert-tube"))
VENV_BIN = os.path.expanduser("~/.local/share/concert-tube/venv/bin")


def tool(name):
    """Find a binary, preferring the pipeline venv (yt-dlp, deno)."""
    p = os.path.join(VENV_BIN, name)
    if os.path.exists(p):
        return p
    p = shutil.which(name)
    if not p:
        sys.exit(f"{name} not found. See tools/ctpipe/README.md for setup.")
    return p


def load_show(show_id):
    shows = json.load(open(SHOWS_JSON))["shows"]
    hits = [s for s in shows if s["id"] == show_id]
    if not hits:
        near = [s["id"] for s in shows if show_id.lower() in s["id"].lower()][:10]
        sys.exit(f"No show '{show_id}'." + (f" Did you mean: {', '.join(near)}" if near else ""))
    return hits[0]


def find_shows(text):
    t = text.lower()
    shows = json.load(open(SHOWS_JSON))["shows"]
    return [s for s in shows if all(w in json.dumps([s["id"], s["act"], s["city"], s["venue"], s["date"]]).lower()
                                    for w in t.split())]


class ShowDirs:
    def __init__(self, media_root, show_id):
        root = os.path.abspath(os.path.expanduser(media_root))
        if os.path.commonpath([root, ROOT]) == ROOT:
            sys.exit(f"Media folder {root} is inside the repo. Pick one outside {ROOT}.")
        self.root = os.path.join(root, show_id)
        self.src = os.path.join(self.root, "src")          # yt-dlp downloads, untouched
        self.work = os.path.join(self.root, "work")        # analysis audio, sync report
        self.render = os.path.join(self.root, "render")    # CFR, drift-corrected clips for Resolve
        self.logic = os.path.join(self.root, "logic")      # padded WAVs + FCPXML for Logic
        self.candidates = os.path.join(self.root, "candidates.json")
        self.approved = os.path.join(self.root, "approved.json")
        self.sync = os.path.join(self.work, "sync.json")

    def make(self):
        for d in (self.src, self.work, self.render, self.logic):
            os.makedirs(d, exist_ok=True)


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, **kw)


def ffprobe(path):
    out = subprocess.run([tool("ffprobe"), "-v", "error", "-print_format", "json", "-show_format", "-show_streams", path],
                         check=True, capture_output=True, text=True).stdout
    return json.loads(out)


def stream(info, kind):
    for s in info["streams"]:
        if s.get("codec_type") == kind and s.get("disposition", {}).get("attached_pic", 0) == 0:
            return s
    return None


STANDARD_RATES = [Fraction(24000, 1001), Fraction(24), Fraction(25), Fraction(30000, 1001), Fraction(30),
                  Fraction(50), Fraction(60000, 1001), Fraction(60)]


def snap_rate(r):
    """Nearest broadcast frame rate to a measured one."""
    r = Fraction(r)
    return min(STANDARD_RATES, key=lambda s: abs(float(s) - float(r)))


def is_vfr(path, vstream, probe_frames=600):
    """True if frame intervals vary. Phones nearly always record VFR."""
    out = subprocess.run([tool("ffprobe"), "-v", "error", "-select_streams", "v:0", "-read_intervals", f"%+#{probe_frames}",
                          "-show_entries", "packet=pts_time", "-of", "csv=p=0", path],
                         capture_output=True, text=True).stdout.split()
    ts = sorted(float(x) for x in out if x not in ("", "N/A"))
    if len(ts) < 10:
        return Fraction(vstream.get("r_frame_rate", "0/1")) != Fraction(vstream.get("avg_frame_rate", "0/1"))
    d = [b - a for a, b in zip(ts, ts[1:]) if b > a]
    d.sort()
    med = d[len(d) // 2]
    return any(abs(x - med) > med * 0.25 for x in d)


def nominal_rate(path, probe_frames=600):
    """Recording rate from the median frame interval (VFR averages read low when frames are dropped)."""
    out = subprocess.run([tool("ffprobe"), "-v", "error", "-select_streams", "v:0", "-read_intervals", f"%+#{probe_frames}",
                          "-show_entries", "packet=pts_time", "-of", "csv=p=0", path],
                         capture_output=True, text=True).stdout.split()
    ts = sorted(float(x) for x in out if x not in ("", "N/A"))
    d = sorted(b - a for a, b in zip(ts, ts[1:]) if b > a)
    if not d:
        return None
    return Fraction(1 / d[len(d) // 2]).limit_denominator(1001)
