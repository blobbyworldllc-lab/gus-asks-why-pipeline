"""Weekly long video built from a channel's own Shorts: an edited original, not a plain stitch. Free (ffmpeg, PIL).

YouTube does not pay for "generic or repetitive" mass-produced content (Partner Program policy, clarified
July 2026). So each long video adds its own work on top of the week's Shorts:
  - a narrated intro card that says what is coming,
  - one chapter per Short, shown in a 16:9 frame beside its chapter number and title,
  - after each chapter, a narrated bonus fact the Short itself never said (no fact, no card),
  - fades between every part, a narrated outro that recaps every chapter,
  - its own title, description with chapter timestamps (YouTube makes these into chapters) and thumbnail.
Long videos count toward watch hours, the other way into the Partner Program (8,000 hours a year from
2027-02-01, per YouTube's Dec 2026 update), which Shorts views alone are far from.

build(chapters, intro, outro, out_dir, say, style) -> {"mp4", "thumb", "chapters": [(seconds, title)], "seconds"}
  chapters: [{"title", "video" (a rendered Short), "card_label", "card_text" (on screen), "card_say" (spoken)}]
  say(text) -> (float32 mono samples, sample rate)
"""
from __future__ import annotations

import json
import subprocess
import textwrap
import math
from pathlib import Path

W, H, FPS = 1920, 1080, 30
UW, UH = 3840, 2160          # owner rule 2026-12-29: long videos in 4K (16:9 MainVideo), after approval (upscale)
FADE = 0.4


def _font(path: str | None, size: int):
    from PIL import ImageFont
    try:
        return ImageFont.truetype(path, size) if path else ImageFont.load_default(size)
    except OSError:
        return ImageFont.load_default(size)


def _wrap(draw, text: str, font, width: int) -> list[str]:
    words, lines, cur = str(text).split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=font) <= width or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    return lines + ([cur] if cur else [])


def card(path: Path, title: str, body: list[str], style: dict, label: str = "", size=(W, H), left_pad=140,
         area_w=None) -> Path:
    """A plain, readable card: brand background, a small label, a big title, body lines."""
    from PIL import Image, ImageDraw
    img = Image.new("RGB", size, style.get("bg", (20, 24, 40)))
    d = ImageDraw.Draw(img)
    sw, sh = size
    aw = area_w or sw - 2 * left_pad
    fb, fm = style.get("font_bold"), style.get("font_body")
    y = int(sh * 0.16)
    if label:
        f = _font(fb, int(sh * 0.045))
        tw = d.textlength(label, font=f)
        d.rounded_rectangle([left_pad, y, left_pad + tw + 40, y + int(sh * 0.07)], 18, fill=style.get("accent", (255, 196, 0)))
        d.text((left_pad + 20, y + int(sh * 0.012)), label, font=f, fill=style.get("bg", (20, 24, 40)))
        y += int(sh * 0.11)
    ft = _font(fb, int(sh * 0.085))
    for ln in _wrap(d, title, ft, aw)[:4]:
        d.text((left_pad, y), ln, font=ft, fill=style.get("fg", (255, 255, 255)))
        y += int(sh * 0.1)
    y += int(sh * 0.03)
    if len(body) > 6:                      # a long list (a 10-chapter recap) in two columns, so nothing runs off
        fbd = _font(fm, int(sh * 0.04))
        half = (len(body) + 1) // 2
        for col, items in enumerate((body[:half], body[half:])):
            yy = y
            for para in items:
                d.text((left_pad + col * aw // 2, yy), _wrap(d, para, fbd, aw // 2 - 30)[0], font=fbd,
                       fill=style.get("muted", (210, 215, 230)))
                yy += int(sh * 0.06)
        img.save(path)
        return path
    fbd = _font(fm, int(sh * 0.05))
    for para in body:
        for ln in _wrap(d, para, fbd, aw)[:6]:
            d.text((left_pad, y), ln, font=fbd, fill=style.get("muted", (210, 215, 230)))
            y += int(sh * 0.065)
        y += int(sh * 0.02)
    img.save(path)
    return path


def side_label(path: Path, label: str, title: str, style: dict, size=(W, H)) -> Path:
    """A see-through overlay for a chapter: its number and question in a dark panel at the left, over the blurred
    side of the frame (the chapter itself plays full height in the middle)."""
    from PIL import Image, ImageDraw
    sw, sh = size
    side = (sw - int(sh * 9 / 16)) // 2
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pad = 40
    fb = style.get("font_bold")
    fl, ft = _font(fb, int(sh * 0.04)), _font(fb, int(sh * 0.055))
    lines = _wrap(d, title, ft, side - 2 * pad - 40)[:5]
    h = int(sh * 0.07) + len(lines) * int(sh * 0.068) + 50
    d.rounded_rectangle([pad, 60, side - pad, 60 + h], 28, fill=(*style.get("bg", (20, 24, 40)), 215))
    tw = d.textlength(label, font=fl)
    d.rounded_rectangle([pad + 20, 80, pad + 20 + tw + 30, 80 + int(sh * 0.055)], 14, fill=style.get("accent", (255, 196, 0)))
    d.text((pad + 35, 84), label, font=fl, fill=style.get("bg", (20, 24, 40)))
    y = 80 + int(sh * 0.075)
    for ln in lines:
        d.text((pad + 20, y), ln, font=ft, fill=style.get("fg", (255, 255, 255)))
        y += int(sh * 0.068)
    img.save(path)
    return path


def _run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def seconds(path: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def _wav(path: Path, samples, sr: int) -> Path:
    import numpy as np
    import soundfile as sf
    a = np.asarray(samples, dtype=np.float32).reshape(-1)
    sf.write(path, a if a.size else np.zeros(sr // 2, np.float32), sr)
    return path


def still(png: Path, text: str, out: Path, say, min_s: float = 3.5) -> float:
    """A card held while its narration plays, with fades. Returns its length."""
    a, sr = say(text) if text else ([], 24000)
    wav = _wav(out.with_suffix(".wav"), a, sr)
    dur = max(min_s, len(a) / sr + 0.8)
    _run(["ffmpeg", "-y", "-loop", "1", "-framerate", str(FPS), "-i", str(png), "-i", str(wav), "-filter_complex",
          f"[0:v]fade=t=in:st=0:d={FADE},fade=t=out:st={dur - FADE:.3f}:d={FADE},format=yuv420p[v];"
          f"[1:a]apad,atrim=0:{dur:.3f},aresample=48000,aformat=channel_layouts=stereo[a]",
          "-map", "[v]", "-map", "[a]", "-t", f"{dur:.3f}", "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast",
          "-crf", "20", "-c:a", "aac", "-b:a", "160k", str(out)])
    return dur


def clip(video: Path, side: Path, out: Path) -> float:
    """The chapter, unchanged, full height in the middle of the 16:9 frame (the subject as big as it can be), with a
    blurred, dimmed copy of itself filling the sides and its chapter label (side, a see-through PNG) over the left."""
    dur = seconds(video)
    _run(["ffmpeg", "-y", "-loop", "1", "-framerate", str(FPS), "-i", str(side), "-i", str(video), "-filter_complex",
          f"[1:v]split[a][b];[a]scale={W}:-2,crop={W}:{H},boxblur=24:2,eq=brightness=-0.12,setsar=1[bg];"
          f"[b]scale=-2:{H},setsar=1[fg];[bg][fg]overlay=x=(W-w)/2:y=0[m];[0:v]format=rgba[lab];"
          f"[m][lab]overlay=0:0,"
          f"fade=t=in:st=0:d={FADE},fade=t=out:st={dur - FADE:.3f}:d={FADE},format=yuv420p[v];"
          f"[1:a]aresample=48000,aformat=channel_layouts=stereo[a]",
          "-map", "[v]", "-map", "[a]", "-t", f"{dur:.3f}", "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast",
          "-crf", "20", "-c:a", "aac", "-b:a", "160k", str(out)])
    return dur


def thumbnail(path: Path, title: str, frame_from: Path | None, style: dict) -> Path:
    """1280x720: a frame of the best chapter on the right, the title on the left."""
    from PIL import Image
    card(path, title, [], style, label=style.get("thumb_label", ""), size=(1280, 720), left_pad=60, area_w=640)
    if frame_from and frame_from.exists():
        fr = path.with_name("_frame.png")
        try:
            _run(["ffmpeg", "-y", "-ss", "1.5", "-i", str(frame_from), "-frames:v", "1", str(fr)])
            im, f = Image.open(path), Image.open(fr)
            f = f.resize((int(f.width * 680 / f.height), 680))
            im.paste(f, (1280 - f.width - 30, 20))
            im.save(path)
        except (subprocess.CalledProcessError, OSError):
            pass
    return path


def build(chapters: list[dict], intro: str, outro: str, title: str, out_dir: Path, say, style: dict) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    segs, marks, t = [], [], 0.0
    # The intro card lists the questions; the narrator reads the intro (never the same words on screen and aloud).
    listing = [f"{i}. {c['title']}" for i, c in enumerate(chapters, 1)][:5] if style.get("intro_list", True) else []
    p = card(out_dir / "intro.png", title, listing, style, label=style.get("intro_label", "THIS WEEK"))
    segs.append(out_dir / "s000.mp4")
    t += still(p, intro, segs[-1], say, min_s=10)   # YouTube chapters need 10 s each
    marks.append((0, "Intro"))
    for i, ch in enumerate(chapters, 1):
        side = side_label(out_dir / f"side{i:02d}.png", f"CHAPTER {i}", ch["title"], style)
        segs.append(out_dir / f"s{i:02d}a.mp4")
        marks.append((int(t), ch["title"]))
        t += clip(Path(ch["video"]), side, segs[-1])
        if ch.get("card_say"):                    # a card only when there is something new to say
            p = card(out_dir / f"card{i:02d}.png", ch.get("card_text", ""), [], style,
                     label=ch.get("card_label", "BONUS FACT"))
            segs.append(out_dir / f"s{i:02d}b.mp4")
            t += still(p, ch["card_say"], segs[-1], say)
    recap = [f"{i}. {c.get('recap', c['title'])}" for i, c in enumerate(chapters, 1)][:12]
    p = card(out_dir / "outro.png", style.get("outro_title", "That's the week"), recap, style, label="RECAP")
    segs.append(out_dir / "s999.mp4")
    marks.append((int(t), "Recap"))
    t += still(p, outro, segs[-1], say, min_s=10)
    lst = out_dir / "list.txt"
    lst.write_text("".join(f"file '{s.resolve()}'\n" for s in segs))
    mp4 = out_dir / "long.mp4"
    _run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", "-movflags", "+faststart", str(mp4)])
    thumb = thumbnail(out_dir / "thumb.png", style.get("thumb_title", title), Path(chapters[0]["video"]) if chapters else None,
                      style)
    return {"mp4": str(mp4), "thumb": str(thumb), "chapters": marks, "seconds": round(seconds(mp4), 1)}


XFADE = 0.4                  # s: one chapter dissolves into the next (film)


def segment(video: Path, out: Path, fade: bool = True) -> float:
    """A wide (16:9) drawn scene as it is (with a short fade in and out unless fade=False), re-encoded so all
    segments join cleanly."""
    dur = seconds(video)
    fades = f",fade=t=in:st=0:d={FADE},fade=t=out:st={dur - FADE:.3f}:d={FADE}" if fade else ""
    _run(["ffmpeg", "-y", "-i", str(video), "-filter_complex",
          f"[0:v]scale={W}:{H},setsar=1{fades},format=yuv420p[v];"
          f"[0:a]aresample=48000,aformat=channel_layouts=stereo[a]",
          "-map", "[v]", "-map", "[a]", "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
          "-c:a", "aac", "-b:a", "160k", str(out)])
    return dur


def upscale(src: Path, out: Path, size: tuple = (UW, UH)) -> Path:
    """Owner 2026-12-29: render fast, then upscale the approved video to 4K with a free tool (ffmpeg lanczos).
    Long videos 3840 x 2160; Shorts pass size=(2160, 3840). Sound is copied as is."""
    w, h = size
    _run(["ffmpeg", "-y", "-i", str(src), "-vf", f"scale={w}:{h}:flags=lanczos,setsar=1", "-c:v", "libx264",
          "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", str(out)])
    return out


def collage(path: Path, frames: list[tuple[Path, float]], words: str, style: dict) -> Path:
    """1280x720 thumbnail: three action frames side by side, a few huge words across the bottom."""
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (1280, 720), style.get("bg", (20, 24, 40)))
    w = 1280 // max(1, len(frames))
    for i, (video, t, *cx) in enumerate(frames):      # cx: where the action is (0..1); cx[1]: zoom in
        fr = path.with_name(f"_thumb{i}.png")
        try:
            _run(["ffmpeg", "-y", "-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1", str(fr)])
            f = Image.open(fr).convert("RGB")
            if len(cx) == 4:                                               # a box (fractions): one hero shot
                W0, H0 = f.size
                f = f.crop((int(cx[0] * W0), int(cx[1] * H0), int(cx[2] * W0), int(cx[3] * H0)))
                f = f.resize((w, 720))
                cx = []
            else:
                f = f.crop((0, int(f.height * 0.2), f.width, f.height))   # below the burned-in captions
            if len(cx) > 1 and cx[1] > 1:                                  # a close-up on the action
                zw, zh = int(f.width / cx[1]), int(f.height / cx[1])
                x0 = max(0, min(f.width - zw, int(f.width * cx[0] - zw / 2)))
                f = f.crop((x0, f.height - zh, x0 + zw, f.height))
            f = f.resize((int(f.width * 720 / f.height), 720))
            left = max(0, min(f.width - w, int(f.width * (cx[0] if cx else 0.5)) - w // 2))
            img.paste(f.crop((left, 0, left + w, 720)), (i * w, 0))
        except (subprocess.CalledProcessError, OSError):
            pass
    d = ImageDraw.Draw(img)
    for i in range(1, len(frames)):
        d.line([(i * w, 0), (i * w, 720)], fill=(255, 255, 255), width=8)
    f = _font(style.get("font_bold"), 104)
    lines = _wrap(d, words.upper(), f, 1220)[:2]               # one hero frame and a short line: keep it short
    if len(frames) == 1:                                         # hero shot: words over the sky, no black band
        y = 34
        for ln in lines:
            tw = d.textlength(ln, font=f)
            d.text(((1280 - tw) / 2, y), ln, font=f, fill=style.get("accent", (255, 196, 0)), stroke_width=10,
                   stroke_fill=(0, 0, 0))
            y += 118
        img.save(path)
        return path
    y = 720 - 40 - len(lines) * 118
    d.rectangle([0, y - 20, 1280, 720], fill=(0, 0, 0))
    for ln in lines:
        tw = d.textlength(ln, font=f)
        d.text(((1280 - tw) / 2, y), ln, font=f, fill=style.get("accent", (255, 196, 0)))
        y += 118
    img.save(path)
    return path


STING = {"intro": 2.9, "transition": 3.2, "halfway": 4.6, "outro": 4.2}     # s: music.py's sting lengths


def _frame_png(video: Path, out: Path, last: bool = False) -> Path:
    """One frame of a scene (its first, or its last) as a background for a bumper."""
    at = ["-sseof", "-0.1"] if last else ["-ss", "0.05"]
    _run(["ffmpeg", "-y", *at, "-i", str(video), "-frames:v", "1", "-vf", f"scale={W}:{H},gblur=sigma=22", str(out)])   # soft: its words are not readable yet
    return out


def _hero(kind_emoji: str, x: float, y: float, size: float, t: float, c) -> None:
    """The next chapter's animal, drawn and acting (its own idle motion), on a number card."""
    import sys as _sys
    here = Path(__file__).resolve().parent
    if str(here.parent / "codeart") not in _sys.path:
        _sys.path.insert(0, str(here.parent / "codeart"))
    from topics import generic  # noqa: F401  (loads topics.stage)
    stage = _sys.modules["topics.stage"]
    a = stage.Actor({"id": "hero", "emoji": kind_emoji, "x": x, "y": y, "size": size})
    a.t_now = t
    stage.DRAWN[kind_emoji[5:]](c, x, y, size, 0.0, a, t)


def bumper(kind: str, bg: Path, out: Path, n: int = 0, hero: str | None = None, long: bool = False) -> float:
    """A short music bumper (owner 2026-12-29: intro music at the start and end, music-only transitions between
    chapters, never music under the narration). Drawn like the film: the scene behind it, softly dimmed, and
    Gus or the chapter's number acting on top. The camera stays still; only the drawings move.
    kind: "intro" (Gus pops up with a big question mark), "transition" (the next chapter's number), "outro" (Gus
    waves goodbye). Returns its length in seconds."""
    import subprocess
    import sys as _sys
    import cairo
    import numpy as np
    here = Path(__file__).resolve().parent
    _sys.path[:0] = [str(here), str(here.parent / "codeart")]
    import music
    import draw as D
    audio = {"intro": music.intro, "outro": music.outro}.get(
        kind, lambda: music.transition(n, STING["halfway"] if long else STING["transition"]))()
    dur = len(audio) / music.SR
    wav = out.with_suffix(".wav")
    import soundfile as sf
    sf.write(wav, audio, music.SR)
    bgs = cairo.ImageSurface.create_from_png(str(bg))
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    c = cairo.Context(surf)
    nf = int(round(dur * FPS))
    p = subprocess.Popen(["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS),
                          "-i", "-", "-i", str(wav), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                          "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2",
                          "-shortest", str(out)], stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    for f in range(nf):
        t = f / FPS
        c.set_source_surface(bgs, 0, 0)
        c.paint()
        dim = min(1.0, t / 0.25, max(0.0, (dur - t) / 0.3)) if kind == "transition" else min(1.0, t / 0.3)
        c.set_source_rgba(0.05, 0.07, 0.12, 0.45 * dim)
        c.paint()
        if kind == "transition":
            gone = 1.0 - D.ease(min(1.0, max(0.0, (t - (dur - 0.9)) / 0.45)))     # cleared before the dissolve
            k = D.back_out(min(1.0, max(0.0, (t - 0.25) / 0.35))) * gone
            bx = W * (0.36 if hero else 0.5)
            r = 175 * k
            if r > 1:
                c.save()
                c.translate(bx, H / 2 - 40)
                c.rotate(0.06 * math.sin(t * 5))
                c.arc(0, 0, r, 0, 2 * math.pi)
                c.set_source_rgb(*D.YELLOW)
                c.fill_preserve()
                c.set_source_rgb(*D.INK)
                c.set_line_width(14 * k)
                c.stroke()
                D.text(c, str(n), 0, 78 * k, 230 * k, fill=D.INK, stroke=D.INK, sw=1)
                c.restore()
            if hero and hero.startswith("draw:"):                    # the next animal pops in and acts
                hk = D.back_out(min(1.0, max(0.0, (t - 0.55) / 0.4))) * gone
                if hk > 0.02:
                    hop = 40 * abs(math.sin(min(1.0, max(0.0, (t - 0.95) / 0.5)) * math.pi))
                    _hero(hero, W * 0.64, H / 2 - 10 - hop, 440 * hk, t, c)
        else:
            inn = D.back_out(min(1.0, t / 0.6))
            leave = D.ease(min(1.0, max(0.0, (t - (dur - 0.5)) / 0.5))) if kind == "intro" else 0.0
            gx, gy = W / 2, H / 2 - 60 + (1 - inn) * 700 + leave * 900
            D.gus(c, gx, gy, 1.25, t=t, mood="wow" if kind == "intro" else "smile",
                  arm="up" if kind == "intro" else "down", wave=(math.sin(t * 9) * 0.5 + 0.5) if kind == "outro" else 0.0)
            if kind == "intro":                                         # a big question mark bounces above Gus
                qk = D.back_out(min(1.0, max(0.0, (t - 0.5) / 0.4)))
                D.text(c, "?", gx + 230, gy - 210 + 10 * math.sin(t * 7), 220 * qk, fill=D.YELLOW, sw=16)
        p.stdin.write(bytes(surf.get_data()))
    p.stdin.close()
    p.wait()
    return seconds(out)


def film(scenes: list[dict], out_dir: Path, thumb_frames: list[tuple[Path, float]], thumb_words: str,
         style: dict, stings: bool = False) -> dict:
    """One continuous animated film from wide drawn scenes (owner 2026-12-29: "not a copy of the shorts joined
    together"): no title cards; each scene starts a YouTube chapter. scenes: [{"title", "video"}]."""
    out_dir.mkdir(parents=True, exist_ok=True)
    segs, durs, marks, t = [], [], [], 0.0
    last = len(scenes) - 1
    for i, sc in enumerate(scenes):
        # stings (owner 2026-12-29): a music bumper before the intro, a music-only number card before each
        # chapter, and a music bumper after the outro. The chapter mark starts at its card.
        if stings and i == 0:
            segs.append(out_dir / "b_intro.mp4")
            durs.append(bumper("intro", _frame_png(Path(sc["video"]), out_dir / "b_intro.png"), segs[-1]))
            marks.append((0, sc["title"]))
            t += durs[-1] - XFADE
        elif stings and 0 < i < last:
            segs.append(out_dir / f"b{i:03d}.mp4")
            durs.append(bumper("transition", _frame_png(Path(sc["video"]), out_dir / f"b{i:03d}.png"), segs[-1], i,
                               hero=sc.get("hero"), long=(i == (last + 1) // 2)))   # a longer breather halfway
            marks.append((int(t), sc["title"]))
            t += durs[-1] - XFADE
        else:
            marks.append((int(t), sc["title"]))
        segs.append(out_dir / f"s{i:03d}.mp4")
        durs.append(segment(Path(sc["video"]), segs[-1], fade=False))
        t += durs[-1] - XFADE
        if stings and i == last:
            segs.append(out_dir / "b_outro.mp4")
            durs.append(bumper("outro", _frame_png(Path(sc["video"]), out_dir / "b_outro.png", last=True), segs[-1]))
            t += durs[-1] - XFADE
    mp4 = out_dir / "long.mp4"
    # reviewers 2026-12-29: a fade through black between chapters read as a black flash. Each chapter dissolves
    # straight into the next one instead (a short crossfade of picture and sound).
    fv, fa, prev_v, prev_a, off = [], [], "[0:v]", "[0:a]", 0.0
    for i in range(1, len(segs)):
        off += durs[i - 1] - XFADE
        fv.append(f"{prev_v}[{i}:v]xfade=transition=fade:duration={XFADE}:offset={off:.3f}[v{i}]")
        fa.append(f"{prev_a}[{i}:a]acrossfade=d={XFADE}[a{i}]")
        prev_v, prev_a = f"[v{i}]", f"[a{i}]"
    cmd = ["ffmpeg", "-y"]
    for x in segs:
        cmd += ["-i", str(x)]
    if len(segs) > 1:
        cmd += ["-filter_complex", ";".join(fv + fa), "-map", prev_v, "-map", prev_a]
    cmd += ["-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(mp4)]
    _run(cmd)
    thumb = collage(out_dir / "thumb.png", thumb_frames, thumb_words, style)
    return {"mp4": str(mp4), "thumb": str(thumb), "chapters": marks, "seconds": round(seconds(mp4), 1)}


def stamp(sec: int) -> str:
    return f"{sec // 60}:{sec % 60:02d}" if sec < 3600 else f"{sec // 3600}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


def chapter_lines(marks: list[tuple[int, str]]) -> str:
    """YouTube makes chapters from timestamps starting at 0:00, 3+ of them, each 10 s or more apart."""
    out, last = [], -99
    for sec, name in marks:
        if sec - last >= 10 or sec == 0:
            out.append(f"{stamp(sec)} {name}")
            last = sec
    return "\n".join(out)


def upload(yt, mp4: str, thumb: str, title: str, description: str, tags: list[str], publish_at: str | None,
           privacy: str = "public", made_for_kids: bool = False) -> dict:
    """Upload the long video (scheduled when publish_at is set) and try its thumbnail
    (custom thumbnails need a verified channel; a refusal is reported, not fatal)."""
    from googleapiclient.http import MediaFileUpload
    status = {"privacyStatus": "private" if publish_at else privacy, "selfDeclaredMadeForKids": made_for_kids,
              "containsSyntheticMedia": True}
    if publish_at:
        status["publishAt"] = publish_at
    body = {"snippet": {"title": title[:100], "description": description[:4900], "tags": tags[:15], "categoryId": "27"},
            "status": status}
    req = yt.videos().insert(part="snippet,status", body=body,
                             media_body=MediaFileUpload(mp4, mimetype="video/mp4", resumable=True))
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    out = {"video_id": resp["id"], "title": title[:100], "publish_at": publish_at, "thumbnail": "not set"}
    try:
        yt.thumbnails().set(videoId=resp["id"], media_body=MediaFileUpload(thumb, mimetype="image/png")).execute()
        out["thumbnail"] = "set"
    except Exception as e:                                       # noqa: BLE001
        out["thumbnail"] = f"not set: {str(e)[:160]}"
    return out


if __name__ == "__main__":
    print(json.dumps({"W": W, "H": H}))


def hero_thumb(path: Path, words: str, hero: dict, foe: dict | None = None, sky=((0.36, 0.66, 0.98), (0.98, 0.86, 0.62)),
               ground=(0.93, 0.70, 0.40), jet=None) -> Path:
    """A thumbnail drawn for the purpose, in the film's style (owner 2026-12-29: the old one "doesn't look
    enticing"): one big, clear hero animal mid-action, a high-contrast scene, 2-4 big words, and a picture that
    shows exactly what the words say. hero/foe: {"kind": "draw:...", "x", "y", "size", plus actor fields such as
    "glow", "puff", "flinch_t", "t"}; jet: {"from": [x, y], "to": [x, y], "color": (r, g, b)} a bold stream between
    them. Drawn at 1280 x 720, YouTube's thumbnail size."""
    import sys as _sys
    import cairo
    here = Path(__file__).resolve().parent
    if str(here.parent / "codeart") not in _sys.path:
        _sys.path.insert(0, str(here.parent / "codeart"))
    import draw as D
    from topics import generic  # noqa: F401
    stage = _sys.modules["topics.stage"]
    TW, TH = 1280, 720
    s = cairo.ImageSurface(cairo.FORMAT_RGB24, TW, TH)
    c = cairo.Context(s)
    g = cairo.LinearGradient(0, 0, 0, TH)
    g.add_color_stop_rgb(0, *sky[0])
    g.add_color_stop_rgb(0.62, *sky[1])
    c.set_source(g)
    c.paint()
    c.arc(TW * 0.86, TH * 0.14, 70, 0, 2 * math.pi)
    c.set_source_rgb(1.0, 0.90, 0.45)
    c.fill()
    c.move_to(0, TH * 0.66)                                    # dunes
    c.curve_to(TW * 0.3, TH * 0.58, TW * 0.6, TH * 0.72, TW, TH * 0.62)
    c.line_to(TW, TH)
    c.line_to(0, TH)
    c.close_path()
    c.set_source_rgb(*ground)
    c.fill()

    def actor(d):
        a = stage.Actor({"id": d.get("id", "h"), "emoji": d["kind"], "x": d["x"], "y": d["y"], "size": d["size"]})
        for k, v in d.items():
            if k not in ("kind", "x", "y", "size", "id"):
                setattr(a, k, v)
        a.t_now = d.get("t", 1.0)
        stage.DRAWN[d["kind"][5:]](c, d["x"], d["y"], d["size"], 0.0, a, a.t_now)

    if foe:
        actor(foe)
    actor(hero)
    if jet:
        (x0, y0), (x1, y1), col = jet["from"], jet["to"], jet.get("color", (0.85, 0.05, 0.08))
        mx, my = (x0 + x1) / 2, min(y0, y1) - 90
        for lw, cc in ((34, (0.25, 0.0, 0.02)), (24, col), (8, (1.0, 0.55, 0.55))):
            c.set_line_cap(cairo.LINE_CAP_ROUND)
            c.set_source_rgb(*cc)
            c.set_line_width(lw)
            c.move_to(x0, y0)
            c.curve_to(mx - 60, my, mx + 60, my, x1, y1)
            c.stroke()
        for j in range(9):                                     # the splash where it hits
            a_ = j * 0.7
            r = 10 + (j % 3) * 6
            stage.circle(c, x1 + math.cos(a_) * 46, y1 + math.sin(a_) * 34, r, col)
    lines = words.split("|") if "|" in words else [words]
    size = 118 if len(lines) > 1 else 104
    for i, ln in enumerate(lines):
        D.text(c, ln, TW * 0.5, 120 + i * (size * 1.02), size, fill=D.YELLOW, sw=18)
    s.write_to_png(str(path))
    return path
