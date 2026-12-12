"""FCPXML 1.9 writers: a multicam clip for DaVinci Resolve, and an audio-track project for Logic Pro."""
import os
from fractions import Fraction
from urllib.parse import quote
from xml.sax.saxutils import quoteattr

VERSION = "1.9"


def t(x):
    """Rational seconds the way FCPXML wants them: '0s', '1001/30000s', '5s'."""
    x = Fraction(x).limit_denominator(10 ** 9)
    if x == 0:
        return "0s"
    return f"{x.numerator}s" if x.denominator == 1 else f"{x.numerator}/{x.denominator}s"


def url(path, path_map=None):
    p = os.path.abspath(path)
    if path_map:
        src, dst = path_map
        if p.startswith(src):
            p = dst.rstrip("/") + p[len(src.rstrip("/")):]
    return "file://" + quote(p)


def format_name(w, h, fps):
    tag = {Fraction(24000, 1001): "2398", Fraction(24): "24", Fraction(25): "25", Fraction(30000, 1001): "2997",
           Fraction(30): "30", Fraction(50): "50", Fraction(60000, 1001): "5994", Fraction(60): "60"}.get(fps)
    if tag and (w, h) in ((1920, 1080), (3840, 2160), (1280, 720)):
        return f' name="FFVideoFormat{h}p{tag}"'
    return ""


def _head():
    return ['<?xml version="1.0" encoding="UTF-8"?>', "<!DOCTYPE fcpxml>", f'<fcpxml version="{VERSION}">', " <resources>"]


def resolve_multicam(render, out_path, title, path_map=None, seq_w=1920, seq_h=1080):
    fps = Fraction(render["fps"])
    fd = 1 / fps
    clips = [c for c in render["clips"] if c.get("renders")]
    if not clips:
        return None
    total_frames = max(r["start_frame"] + r["frames"] for c in clips for r in c["renders"])
    L = _head()
    fmts = {}

    def fmt(w, h):
        if (w, h) not in fmts:
            fid = f"f{len(fmts) + 1}"
            fmts[(w, h)] = fid
            L.append(f'  <format id="{fid}"{format_name(w, h, fps)} frameDuration="{t(fd)}" width="{w}" height="{h}"/>')
        return fmts[(w, h)]

    seq_fmt = fmt(seq_w, seq_h)
    n = 0
    for c in clips:
        for r in c["renders"]:
            n += 1
            r["_asset"] = f"a{n}"
            r["_name"] = os.path.splitext(os.path.basename(r["mov"]))[0]
            start = r["start_frame"] * fd        # matches the timecode written into the .mov
            L.append(f'  <asset id="a{n}" name={quoteattr(r["_name"])} start="{t(start)}" duration="{t(r["frames"] * fd)}" '
                     f'hasVideo="1" format="{fmt(r["width"], r["height"])}" hasAudio="1" audioSources="1" '
                     f'audioChannels="2" audioRate="48000">')
            L.append(f'   <media-rep kind="original-media" src={quoteattr(url(r["mov"], path_map))}/>')
            L.append("  </asset>")
    L.append(f'  <media id="mc1" name={quoteattr(title + " multicam")}>')
    L.append(f'   <multicam format="{seq_fmt}" tcStart="0s" tcFormat="NDF">')
    for i, c in enumerate(clips, 1):
        label = f"{i:02d} " + c.get("title", c["id"])[:40]
        L.append(f'    <mc-angle name={quoteattr(label)} angleID="ang{i}">')
        pos = 0
        for r in sorted(c["renders"], key=lambda r: r["start_frame"]):
            if r["start_frame"] < pos:
                continue
            if r["start_frame"] > pos:
                L.append(f'     <gap name="Gap" offset="{t(pos * fd)}" start="0s" duration="{t((r["start_frame"] - pos) * fd)}"/>')
            L.append(f'     <asset-clip ref="{r["_asset"]}" name={quoteattr(r["_name"])} offset="{t(r["start_frame"] * fd)}" '
                     f'start="{t(r["start_frame"] * fd)}" duration="{t(r["frames"] * fd)}" tcFormat="NDF"/>')
            pos = r["start_frame"] + r["frames"]
        L.append("    </mc-angle>")
    L += ["   </multicam>", "  </media>", " </resources>", " <library>", f"  <event name={quoteattr(title)}>",
          f"   <project name={quoteattr(title + ' multicam')}>",
          f'    <sequence format="{seq_fmt}" duration="{t(total_frames * fd)}" tcStart="0s" tcFormat="NDF" '
          f'audioLayout="stereo" audioRate="48k">', "     <spine>",
          f'      <mc-clip ref="mc1" name={quoteattr(title + " multicam")} offset="0s" start="0s" '
          f'duration="{t(total_frames * fd)}">',
          '       <mc-source angleID="ang1" srcEnable="video"/>',   # reference angle (longest clip) first
          '       <mc-source angleID="ang1" srcEnable="audio"/>',
          "      </mc-clip>", "     </spine>", "    </sequence>", "   </project>"]
    L += ["  </event>", " </library>", "</fcpxml>"]
    open(out_path, "w").write("\n".join(L) + "\n")
    return out_path


def logic_project(render, out_path, title, path_map=None):
    """Every padded WAV starts at 0, one per track; Logic: File > Import > Final Cut Pro XML."""
    fps = Fraction(render["fps"])
    fd = 1 / fps
    sr = render["sample_rate"]
    clips = render["clips"]
    total = max(Fraction(c["wav_samples"], sr) for c in clips)
    total_fr = -(-total // fd) * fd
    L = _head()
    L.append(f'  <format id="f1"{format_name(1920, 1080, fps)} '
             f'frameDuration="{t(fd)}" width="1920" height="1080"/>')
    for i, c in enumerate(clips, 1):
        L.append(f'  <asset id="a{i}" name={quoteattr(c["name"])} start="0s" duration="{t(Fraction(c["wav_samples"], sr))}" '
                 f'hasAudio="1" audioSources="1" audioChannels="2" audioRate="{sr}">')
        L.append(f'   <media-rep kind="original-media" src={quoteattr(url(c["wav"], path_map))}/>')
        L.append("  </asset>")
    L += [" </resources>", " <library>", f"  <event name={quoteattr(title)}>", f"   <project name={quoteattr(title + ' audio')}>",
          f'    <sequence format="f1" duration="{t(total_fr)}" tcStart="0s" tcFormat="NDF" audioLayout="stereo" '
          f'audioRate="48k">', "     <spine>",
          f'      <gap name="Gap" offset="0s" start="0s" duration="{t(total_fr)}">']
    for i, c in enumerate(clips, 1):
        L.append(f'       <asset-clip ref="a{i}" lane="-{i}" name={quoteattr(c["name"])} offset="0s" start="0s" '
                 f'duration="{t(Fraction(c["wav_samples"], sr))}" audioRole="dialogue"/>')
    L += ["      </gap>", "     </spine>", "    </sequence>", "   </project>", "  </event>", " </library>", "</fcpxml>"]
    open(out_path, "w").write("\n".join(L) + "\n")
    return out_path
