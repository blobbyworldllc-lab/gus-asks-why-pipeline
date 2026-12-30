"""Cut a Short from a posted film (owner 2026-12-30: "Why did you create a new video? I asked you to cut it from the
existing shorts ... You could have taken that from the 7-minute video we have posted and cut that specific portion
and included it as part of shorts").

When a topic is a chapter of a posted film, its Short is that chapter, cut from the film's own pictures and sound,
never drawn again. The 16:9 chapter is reframed for 9:16: a 4:3 window around the action (1080 x 810, the film's
captions and both animals stay in; Gus, at the far left, drops out) sits under the Short's question, written on frame 0 in the top band, over a blurred, darkened copy of the same
footage, so nothing important lands in the bottom 20% or the right 15% (the Shorts buttons).

  reframe(src, start, end, out, title, center=0.55)   src: the chapter, or the whole film with start/end in seconds
Free: ffmpeg and cairo only."""
from __future__ import annotations

import subprocess
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FONT = ROOT / "codeart" / "fonts" / "Inter-Black.otf"
W, H, BOX_H, BOX_Y = 1080, 1920, 810, 400     # a 4:3 window of the film (75% of its width), 1080 x 810


def title_png(title: str, out: Path, footer: str = "") -> Path:
    """The Short's question in big white type with a black outline, 2-3 lines, for the top band (y 0-400)."""
    import cairo
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    c = cairo.Context(surf)
    try:
        face = cairo.ToyFontFace("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        c.set_font_face(face)
    except Exception:                                    # noqa: BLE001 the default face still reads
        pass
    lines = textwrap.wrap(title, 22)[:3]
    size = 86 if len(lines) <= 2 else 74
    c.set_font_size(size)
    top = (BOX_Y - len(lines) * size * 1.12) / 2 + size * 0.85
    for i, ln in enumerate(lines):
        ext = c.text_extents(ln)
        x, y = (W - ext.width) / 2 - ext.x_bearing, top + i * size * 1.12
        c.move_to(x, y)
        c.text_path(ln)
        c.set_source_rgb(0, 0, 0)
        c.set_line_width(14)
        c.set_line_join(cairo.LINE_JOIN_ROUND)
        c.stroke_preserve()
        c.set_source_rgb(1, 0.86, 0.25) if i == len(lines) - 1 else c.set_source_rgb(1, 1, 1)
        c.fill()
    if footer:   # under the film window, above the bottom 20%: sends viewers to the full film (watch hours)
        lines = textwrap.wrap(footer, 30)[:2]
        c.set_font_size(54)
        y0 = BOX_Y + BOX_H + 120
        for i, ln in enumerate(lines):
            ext = c.text_extents(ln)
            c.move_to((W - ext.width) / 2 - ext.x_bearing, y0 + i * 66)
            c.text_path(ln)
            c.set_source_rgb(0, 0, 0)
            c.set_line_width(10)
            c.stroke_preserve()
            c.set_source_rgb(1, 1, 1)
            c.fill()
    surf.write_to_png(str(out))
    return out


def reframe(src: str | Path, start: float | None, end: float | None, out: str | Path, title: str,
            center: float = 0.5, crf: int = 20, footer: str = "") -> Path:
    """16:9 footage (any size) -> a 1080 x 1920 Short. center: where the action is, as a share of the width."""
    out = Path(out)
    png = title_png(title, out.with_suffix(".title.png"), footer)
    cut = (["-ss", f"{start:.3f}"] if start is not None else []) + (["-to", f"{end:.3f}"] if end is not None else [])
    fc = (f"[0:v]split[a][b];"
          f"[a]crop=ih*4/3:ih:'max(0,min(iw-ih*4/3,iw*{center:.4f}-ih*2/3))':0,scale={W}:{BOX_H}[sq];"
          f"[b]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=28:4,eq=brightness=-0.18[bg];"
          f"[bg][sq]overlay=0:{BOX_Y}[v0];[v0][1:v]overlay=0:0,fps=30,format=yuv420p[v]")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *cut, "-i", str(src), "-i", str(png),
                    "-filter_complex", fc, "-map", "[v]", "-map", "0:a?", "-c:v", "libx264", "-crf", str(crf),
                    "-preset", "medium", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)],
                   check=True)
    png.unlink(missing_ok=True)
    return out
