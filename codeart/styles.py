"""Three art styles for a code-drawn Short (owner 2026-12-28: "try different animation with more pictures and
animations"). A script picks one with "style"; with no "style" a Short looks as before.

  vector  bold flat explainer look: deep gradient sky, big soft shapes, layered flat hills, dozens of flat
          drifting shapes (flakes, stars, orbs), flat emoji art instead of 3D
  paper   paper cut-out look: cream paper with grain, torn-paper hill layers with shadows that slide past each
          other (parallax), paper flakes swinging on strings; every character is a sticker with a white border
          and a drop shadow, and wobbles a little like stop motion
  sketch  whiteboard look: the whole picture becomes marker line art on a white board, lines that "boil" like
          a hand-drawn cartoon, a light marker wash for colour; each new thing is drawn in by a hand

Backdrops draw under the camera (topics/generic.world); sketch() filters the finished picture before the
captions go on (make_short.render_frame). Decoration only: nothing here registers with the layout check.
"""

from __future__ import annotations

import math
import random

import cairo
import numpy as np

from draw import H, W

STYLES = ("vector", "paper", "sketch")

# per theme: (sky top, sky bottom, far hill, mid hill, near hill, shape colour)
VEC = {"snow": ((0.07, 0.10, 0.30), (0.30, 0.38, 0.72), (0.22, 0.30, 0.62), (0.40, 0.52, 0.85), (0.86, 0.92, 1.0),
                (1.0, 1.0, 1.0)),
       "reef": ((0.02, 0.35, 0.50), (0.0, 0.10, 0.25), (0.0, 0.25, 0.38), (0.05, 0.40, 0.48), (0.95, 0.78, 0.50),
                (0.6, 1.0, 0.95)),
       "forest": ((0.98, 0.62, 0.35), (1.0, 0.86, 0.55), (0.45, 0.35, 0.55), (0.25, 0.45, 0.40), (0.15, 0.32, 0.28),
                  (1.0, 0.95, 0.70))}
PAPER = {"snow": ((0.93, 0.90, 0.84), [(0.70, 0.78, 0.90), (0.82, 0.88, 0.96), (0.97, 0.97, 0.99)]),
         "reef": ((0.80, 0.90, 0.92), [(0.35, 0.60, 0.70), (0.25, 0.50, 0.60), (0.92, 0.82, 0.62)]),
         "forest": ((0.96, 0.90, 0.76), [(0.62, 0.72, 0.52), (0.42, 0.60, 0.40), (0.30, 0.48, 0.30)])}


def _hash(j, k=0.0):
    h = math.sin((j + 1) * 12.9898 + k * 78.233) * 43758.5453
    return h - math.floor(h)


def _layer(c, y, col, amp, wl, phase, alpha=1.0):
    c.move_to(-120, H + 50)
    for x in range(-120, W + 141, 20):
        c.line_to(x, y + amp * math.sin(x / wl * 2 * math.pi + phase) + amp * 0.35 * math.sin(x / wl * 5.1 + phase))
    c.line_to(W + 120, H + 50)
    c.close_path()
    c.set_source_rgba(*col, alpha)
    c.fill()


# ------------------------------------------------------------------ vector

def vector(c, st):
    T = st.T
    top, bot, far, mid, near, shape = VEC.get(st.sc.get("_theme"), VEC["snow"])
    day = st.sc.get("_daylight", 0.0)
    if day > 0:                                                    # morning comes: sky and hills brighten
        mix = lambda a, b: tuple(x + (y - x) * day for x, y in zip(a, b))  # noqa: E731
        top, bot = mix(top, (0.40, 0.66, 0.95)), mix(bot, (1.0, 0.84, 0.66))
        far, mid = mix(far, (0.55, 0.70, 0.90)), mix(mid, (0.70, 0.82, 0.96))
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, *top)
    g.add_color_stop_rgb(1, *bot)
    c.rectangle(-120, -120, W + 240, H + 240)
    c.set_source(g)
    c.fill()
    for j, (x, y, r) in enumerate(((W * 0.78, H * 0.22, 520), (W * 0.12, H * 0.42, 380), (W * 0.6, H * 0.55, 300))):
        rg = cairo.RadialGradient(x, y, 0, x, y, r)                    # big soft glows
        rg.add_color_stop_rgba(0, *shape, 0.16)
        rg.add_color_stop_rgba(1, *shape, 0.0)
        c.arc(x + 30 * math.sin(T * 0.2 + j), y + 20 * math.cos(T * 0.17 + j), r, 0, 2 * math.pi)
        c.set_source(rg)
        c.fill()
    for j in range(26):                                                # far stars / sparks (fade by day)
        x, y = _hash(j) * W, _hash(j, 2) * H * 0.55
        k = 0.5 + 0.5 * math.sin(T * 2.4 + j * 1.7)
        _spark(c, x, y, 5 + 7 * k, shape, (0.35 + 0.5 * k) * (1 - day))
    _layer(c, H * 0.38, far, 70, 900, 0.4 + T * 0.04)
    _layer(c, H * 0.44, mid, 55, 620, 2.1 - T * 0.07)
    _layer(c, H * 0.49, near, 22, 480, 1.2 + T * 0.10)     # the ground the characters stand on
    for j in range(34):                                                # drifting flat shapes, near ones faster
        depth = 0.4 + 0.6 * _hash(j, 5)
        x = (_hash(j, 3) * (W + 200) + 25 * math.sin(T * 0.7 + j) * depth) % (W + 200) - 100
        y = (_hash(j, 4) * (H + 200) + T * 60 * depth) % (H + 200) - 100
        rot = T * (0.6 + _hash(j, 6)) * (1 if j % 2 else -1)
        kind = j % 3
        if kind == 0:
            _flake(c, x, y, 10 + 22 * depth, rot, shape, 0.45 + 0.4 * depth)
        elif kind == 1:
            _hexagon(c, x, y, 6 + 14 * depth, rot, shape, 0.25 + 0.3 * depth)
        else:
            c.arc(x, y, 4 + 9 * depth, 0, 2 * math.pi)
            c.set_source_rgba(*shape, 0.35 + 0.35 * depth)
            c.fill()


def _spark(c, x, y, r, col, a):
    """A four-point twinkle star."""
    for k in range(8):
        ang = k * math.pi / 4
        rr = r if k % 2 == 0 else r * 0.28
        (c.move_to if k == 0 else c.line_to)(x + rr * math.cos(ang), y + rr * math.sin(ang))
    c.close_path()
    c.set_source_rgba(*col, a)
    c.fill()


def _flake(c, x, y, r, rot, col, a):
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.set_source_rgba(*col, a)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_width(max(2, r * 0.16))
    for k in range(6):
        c.move_to(0, 0)
        c.line_to(0, -r)
        c.move_to(0, -r * 0.55)
        c.line_to(r * 0.25, -r * 0.8)
        c.move_to(0, -r * 0.55)
        c.line_to(-r * 0.25, -r * 0.8)
        c.rotate(math.pi / 3)
    c.stroke()
    c.restore()


def _hexagon(c, x, y, r, rot, col, a):
    for k in range(6):
        ang = rot + k * math.pi / 3
        (c.move_to if k == 0 else c.line_to)(x + r * math.cos(ang), y + r * math.sin(ang))
    c.close_path()
    c.set_source_rgba(*col, a)
    c.fill()


# ------------------------------------------------------------------ paper

_GRAIN = {}


def _grain():
    if "s" not in _GRAIN:
        rng = np.random.default_rng(4)
        n = (rng.random((H // 2, W // 2)) * 255).astype(np.uint8)
        a = np.zeros((H // 2, W // 2, 4), np.uint8)
        a[..., 3] = (n > 200) * 40 + (n < 40) * 25
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W // 2, H // 2)
        np.frombuffer(s.get_data(), np.uint8).reshape(H // 2, s.get_stride() // 4, 4)[:, :W // 2] = a
        s.mark_dirty()
        _GRAIN["s"] = s
    return _GRAIN["s"]


def _torn(c, y, col, amp, wl, phase, seed, shift):
    rng = random.Random(seed)
    pts = []
    for x in range(-160, W + 181, 24):
        yy = y + amp * math.sin((x + shift) / wl * 2 * math.pi + phase) + rng.uniform(-7, 7)
        pts.append((x, yy))
    for dy, colr, al in ((12, (0, 0, 0), 0.22), (0, col, 1.0)):            # shadow, then the paper
        c.move_to(-160, H + 60)
        for x, yy in pts:
            c.line_to(x, yy + dy)
        c.line_to(W + 180, H + 60)
        c.close_path()
        c.set_source_rgba(*colr, al)
        c.fill()
    c.set_line_width(3)                                                    # torn white edge
    c.set_source_rgba(1, 1, 1, 0.7)
    for i, (x, yy) in enumerate(pts):
        (c.move_to if i == 0 else c.line_to)(x, yy + 2)
    c.stroke()


def paper(c, st):
    T = st.T
    bg, layers = PAPER.get(st.sc.get("_theme"), PAPER["snow"])
    c.rectangle(-120, -120, W + 240, H + 240)
    c.set_source_rgb(*bg)
    c.fill()
    for j in range(3):                                                     # paper clouds
        x = (W * (0.15 + 0.35 * j) + T * (14 + 6 * j)) % (W + 400) - 200
        y = H * (0.20 + 0.06 * j)
        c.save()
        c.translate(9, 10)
        _cloud(c, x, y, 1.0 - 0.15 * j, (0, 0, 0), 0.18)
        c.restore()
        _cloud(c, x, y, 1.0 - 0.15 * j, (1, 1, 1), 1.0)
    for j in range(7):                                                     # flakes swinging on strings
        x0 = W * (0.06 + 0.15 * j)
        ln = 140 + 90 * _hash(j, 1)
        sw = 0.18 * math.sin(T * 1.6 + j)
        x1, y1 = x0 + ln * math.sin(sw), ln * math.cos(sw)
        c.set_source_rgba(0.35, 0.3, 0.25, 0.6)
        c.set_line_width(2)
        c.move_to(x0, -10)
        c.line_to(x1, y1)
        c.stroke()
        c.save()
        c.translate(5, 6)
        _flake(c, x1, y1 + 18, 26, sw * 2, (0, 0, 0), 0.2)
        c.restore()
        _flake(c, x1, y1 + 18, 26, sw * 2, (1, 1, 1), 1.0)
    for i, (y, amp, wl, sp) in enumerate(((0.38, 60, 700, 10), (0.44, 45, 520, 22), (0.49, 22, 420, 40))):
        _torn(c, H * y, layers[i], amp, wl, i * 1.7, 30 + i, 60 * math.sin(T * 0.25) * (i + 1) + T * sp)
    c.save()
    c.scale(2, 2)
    c.set_source_surface(_grain(), 0, 0)
    c.paint()
    c.restore()


def _cloud(c, x, y, k, col, a):
    for dx, dy, r in ((-70, 10, 50), (0, -15, 68), (75, 8, 52), (20, 25, 55)):
        c.arc(x + dx * k, y + dy * k, r * k, 0, 2 * math.pi)
        c.close_path()
    c.set_source_rgba(*col, a)
    c.fill()


def sticker(c, draw, box, T, seed=0):
    """Paper style: draw one character as a cut-out sticker (white border, drop shadow, stop-motion wobble)."""
    x0, y0, x1, y1 = box
    c.save()
    c.rectangle(x0 - 40, y0 - 40, x1 - x0 + 80, y1 - y0 + 80)
    c.clip()
    c.push_group()
    step = math.floor(T * 8)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    c.translate(cx, cy)
    c.rotate(0.03 * math.sin(step * 2.3 + seed))
    c.translate(-cx, -cy)
    draw()
    pat = c.pop_group()
    c.save()
    c.translate(12, 16)
    c.set_source_rgba(0.15, 0.10, 0.05, 0.38)
    c.mask(pat)
    c.restore()
    for k in range(10):
        ang = k * 2 * math.pi / 10
        c.save()
        c.translate(11 * math.cos(ang), 11 * math.sin(ang))
        c.set_source_rgb(1, 1, 1)
        c.mask(pat)
        c.restore()
    c.set_source(pat)
    c.paint()
    c.restore()


# ------------------------------------------------------------------ sketch

INK = np.array([0.13, 0.15, 0.22], np.float32)          # marker ink (r, g, b)
BOARD = np.array([0.985, 0.98, 0.965], np.float32)


def board(c, st):
    """Sketch backdrop: a plain white board with a few drawn lines for the ground (the filter inks everything)."""
    c.rectangle(-120, -120, W + 240, H + 240)
    c.set_source_rgb(1, 1, 1)
    c.fill()
    c.set_source_rgb(0.55, 0.58, 0.65)
    c.set_line_width(5)
    rng = random.Random(9)
    for y in (H * 0.49, H * 0.56):
        c.move_to(-40, y)
        for x in range(0, W + 81, 80):
            c.line_to(x, y + rng.uniform(-9, 9))
        c.stroke()


def sketch(data: bytes, T: float) -> bytearray:
    """The finished picture (BGRA) as marker line art: edges become ink lines that boil a little (re-jittered
    8 times a second), colours become a light marker wash on a white board."""
    a = np.frombuffer(data, np.uint8).reshape(H, W, 4)
    rgb = a[..., 2::-1].astype(np.float32) / 255.0       # BGRA -> RGB
    lum = rgb @ np.array([0.299, 0.587, 0.114], np.float32)
    rng = np.random.default_rng(int(T * 8))
    dx, dy = rng.integers(-1, 2, 2)
    l2 = np.roll(np.roll(lum, dy, 0), dx, 1)
    gx = np.zeros_like(l2)
    gy = np.zeros_like(l2)
    q = np.round(l2 * 5) / 5                            # banded tones: shading becomes contour lines too
    gx[:, 2:-2] = q[:, 4:] - q[:, :-4]
    gy[2:-2] = q[4:] - q[:-4]
    sx = np.abs(l2[:, 4:] - l2[:, :-4])
    gx[:, 2:-2] = np.maximum(np.abs(gx[:, 2:-2]), sx * 3)
    edge = np.clip((np.abs(gx) + np.abs(gy)) * 2.4 - 0.15, 0, 1)
    edge = np.maximum(edge, np.roll(edge, 1, 1) * 0.6)  # a slightly thicker stroke
    wash = 1.0 - 0.22 * (1.0 - rgb)                      # light marker colour
    dark = (lum < 0.18)[..., None]                       # solid dark areas stay ink (eyes, outlines)
    out = BOARD * wash * (1 - edge[..., None]) + INK * edge[..., None]
    out = np.where(dark, INK, out)
    b = np.empty((H, W, 4), np.uint8)
    b[..., 2::-1] = (np.clip(out, 0, 1) * 255).astype(np.uint8)
    b[..., 3] = 255
    return bytearray(b.tobytes())


BACKDROP = {"vector": vector, "paper": paper, "sketch": board}
