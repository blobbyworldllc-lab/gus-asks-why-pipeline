"""g_stage: ONE cutaway scene that keeps building, beat by beat (animal-story format, owner test Dec 5 2026).

Why: the owner's reference Short (a prairie-dog chase story, 65k views on a 655-subscriber channel) keeps a single
picture on screen and adds to it every few seconds ("But ... So ..." beats), instead of cutting to a new card per
line. Here every g_stage scene redraws the same stage: everything earlier g_stage scenes put there is still on
screen, and this scene's beats land on their spoken words.

Script: "module": "generic" as usual; story scenes use "painter": "g_stage" with "beats": a list of events.
Every event has "say": the word in this scene's lines that triggers it (it lands when that word is spoken).

  enter    {"id", "emoji", "x", "y", "size", "from": "left"|"right"|"top"|"pop", "held": id}  an animal/thing
           appears (with "held": already in that character's hand; with "at": 0 and no side it is already
           there, fully drawn, in frame 0: the hook frame shows the subject, not an empty stage)
  tag      {"id", "text"}                         name tag under an actor (say the name: rule 23)
  untag    {"id"}                                 its tag goes away
  move     {"id", "x", "y", "hop": px, "spin": turns, "dur": s}   moves (a jump when hop > 0)
  lunge    {"id", "to": actor id, "reach": 0..1}  darts toward another actor and back (a strike that misses)
  kick     {"id", "to": actor id, "x", "y"}       darts in, the other actor is knocked to (x, y) spinning
  swallow  {"id": eaten, "by": eater, "mouth": [dx, dy], "belly": [dx, dy, r]}  eaten goes in; an x-ray belly
  blast    {"id"}                                 a burst inside the eater's belly (or round an actor); that actor shudders
  spit     {"id", "x", "y", "hop"}                comes back out of its eater, flies to (x, y)
  spray    {"id", "x", "y"}                       a jet of hot droplets and steam from an actor toward (x, y)
  note     {"text", "x", "y", "size", "max_w", "style": "note"|"question"|"answer"|"pop", "keep": bool}
  stamp    {"text", "on": note text}              a red rubber stamp slams onto a note (the "Nope" beat)
  eyes     {"id"}                                 a drawn animal's eyes light up with pulsing rings (this scene only)
  eyesoff  {"id"}                                 a drawn animal's eyes go dark and stay dark
  wander   {"id", "x", "y", "dur"}                zigzags lost toward (x, y), turning this way and that
  shoot    {"id", "to": actor id, "x", "y", "mouth": [dx, dy]}  a water jet from its mouth hits the other actor,
                                                  which is knocked down to (x, y) spinning (the archerfish shot)
  zap      {"id"}                                 lightning bolts crackle out of an actor, which shudders
  squeeze  {"id"}                                 the actor squeezes hard (squashes and springs back), with a puff
  measure  {"id", "to": actor id, "mouth": [dx, dy]}  a dashed measuring line with arrow ends draws itself from the
                                                  actor (its mouth) to the other actor for its scene ("keep": true
                                                  to keep it): pair it with a note that says the number ("5 FEET")
  goo      {"id", "r": size}                      a slime cloud grows round an actor to r (x its size); it stays
  exit     {"id", "to": "left"|"right"|"top"}     leaves the stage and is gone
  sky      {"to": "day"}                          night turns to morning (art styles' backdrops brighten)
  pickup   {"id": holder, "item": actor id}        the holder takes the item in its hand; it travels with it
  drop     {"id": holder, "item", "x", "y"}       the holder puts the item down at (x, y)
  act      {"id", "pose": "sleep"|"shiver"|"lick"|"cheer"|"wave"|"think", "dur": s}  a drawn character acts
           (sleep lasts until another act; the rest last "dur", default 1.6 s)
Stage scenery (optional, in the "stage" block, every scene): "water_y": a water surface across the stage at that
y (the stage under it is underwater), "branch": [x0, y, x1] a twig with leaves hanging over it.
Drawn animals (no emoji exists): "emoji": "draw:starfish" (orange) or "draw:starfish_blue", a flat five-armed
sea star with a red eye at each arm tip, drawn with code (added Dec 6 2026 for the starfish eyes Short).
Notes and tags are on-screen text, so each one waits for its own word (generic.cue, VIDEO_RULES rule 23).
"keep": false (default for question/stamp/notes on the gag) means the note is gone in later scenes.
Optional per scene: "focus": [x, y, zoom] eases the camera toward a point (zoom <= 1.15) so each beat's frame
is clearly its own picture (the picture check fails two scenes that look the same).

Stage layout (1080 x 1920): captions sit at the top (cap_y 0.15), Gus stands lower left, so the stage uses
y 380-1060 across the frame and x 400-900 down to y 1400. Everything registers with shorts/layout.py.
"""

from __future__ import annotations

import emoji as EM
import layout as LY
import styles as STY
import steady
import sync
from kit import *  # noqa: F401,F403
from topics.generic import (G, GS, GX, GY, RED, SAFE, WHITE, back_out, burst, checked, clamp, cue, ease, fit_size, star, world,
                            wrap2)

LAND = 0.10                    # a non-text beat starts this long before its word's estimated start
DUR = {"enter": 0.45, "tag": 0.35, "untag": 0.3, "move": 0.9, "lunge": 0.55, "kick": 0.7, "swallow": 0.9,
       "blast": 1.2, "spit": 0.9, "spray": 1.6, "note": 0.4, "stamp": 0.3, "eyes": 2.4, "eyesoff": 0.6,
       "wander": 2.6, "shoot": 1.6, "zap": 1.4, "goo": 1.2, "squeeze": 0.6, "measure": 0.8, "exit": 0.7, "pickup": 0.5, "drop": 0.5, "act": 0.3, "sky": 1.6}
TEXT_EVENTS = ("tag", "note", "stamp")
WATER = (0.45, 0.80, 1.0)
GOO = (0.88, 0.96, 0.86)
BOLT = (1.0, 0.92, 0.30)
STEAM = (1.0, 1.0, 1.0)
HOT = [(1.0, 0.85, 0.25), (1.0, 0.55, 0.15), (0.95, 0.30, 0.12)]


# ------------------------------------------------------------------ timing

def _words(st):
    sc = st.sc
    if sc.get("_words") is None:
        sc["_words"] = sync.word_times(sc.get("lines", []), st.sstart, sc.get("sdur") or [1.5] * len(st.sstart))
    return sc["_words"]


def _when(st, ev):
    if "at" in ev:                                   # a fixed time in the scene (a cold open at 0.0 s)
        return float(ev["at"])
    hit = sync.spoken_at(ev.get("say", ""), _words(st)) if ev.get("say") else None
    t = (hit[0] - LAND) if hit else st.sstart[0] + 0.3
    return max(0.0, t)


def _text_of(ev):
    return ev.get("text", "")


def timed(st):
    """This scene's events with their start times (texts go through generic.cue so rule 23 is logged/checked)."""
    out = []
    for ev in st.sc.get("beats", []):
        t = _when(st, ev)
        out.append((t, ev))
    out.sort(key=lambda p: p[0])
    return out


# ------------------------------------------------------------------ state

class Actor:
    def __init__(self, ev):
        self.id, self.emoji = ev["id"], ev["emoji"]
        self.x, self.y, self.size = float(ev["x"]), float(ev["y"]), float(ev.get("size", 260))
        self.base = self.size
        self.p = 1.0                 # pop-in progress
        self.rot = 0.0
        self.alpha = 1.0
        self.inside = None           # eater id while swallowed
        self.belly = None            # (dx, dy, r) x-ray window when something is inside
        self.tag, self.tag_p = None, 0.0
        self.tag_word = None
        self.moving = False          # mid-flight: drawn but not layout-checked (it passes over things)
        self.shake = 0.0
        self.dx = self.dy = 0.0      # transient offsets (lunges)
        self.eyes = 1.0              # drawn animals: 1 = eyes lit, 0 = eyes gone (eyesoff)
        self.glow = -1.0             # drawn animals: progress of an "eyes" glow in this scene (-1 = none)
        self.goo = 0.0               # slime cloud round it (x its size)
        self.zap = -1.0              # progress of a zap in this scene (-1 = none)
        self.step = None             # drawn characters: walk-cycle phase while moving
        self.react = 0.0             # drawn characters: surprise (open mouth, arms up) after a big beat
        self.held_by = None          # id of the character carrying it
        self.pose, self.pose_k = None, 0.0   # drawn characters: current act and its strength 0..1


def build(st, t_now):
    """Replay every event up to scene time t_now: earlier g_stage scenes fully, this scene by its clock."""
    actors, notes, fx = {}, [], []
    seq = [(-1e9, ev, True) for ev in st.sc.get("_prior", [])] + [(t, ev, False) for t, ev in timed(st)]
    for t_ev, ev, prior in seq:
        kind = ev["do"]
        if prior and kind in ("note", "stamp") and not ev.get("keep", False):
            continue
        if prior and kind in ("blast", "spray", "lunge", "eyes", "zap"):
            continue                                     # transient effects stay in their own scene
        if kind == "sky":
            continue
        if kind in TEXT_EVENTS and not prior:
            t_ev = cue(st, _text_of(ev), max(t_ev, 0.0))
        sketchy = st.sc.get("_style") == "sketch" and kind == "enter"
        u = (t_now - t_ev) / (0.9 if sketchy else ev.get("dur", DUR[kind])) if not prior else 9.0
        if kind == "enter" and ev.get("at") == 0 and not ev.get("from") in ("left", "right", "top"):
            u = 9.0                                   # placed at 0: already on stage in frame 0 (the hook frame)
        if u <= 0:
            continue
        p = clamp(u)
        a = actors.get(ev.get("id"))
        if kind == "enter":
            a = Actor(ev)
            a.p = p
            side = "pop" if sketchy else ev.get("from", "pop")
            a.drawn_in = sketchy
            if side in ("left", "right") and p < 1:
                x0 = -260 if side == "left" else W + 260
                a.x = lerp(x0, a.x, ease_out(p))
                a.p, a.moving = 1.0, True
                a.step = (t_now - t_ev) * 11             # drawn characters walk on
            elif side == "top" and p < 1:
                a.y = lerp(-260, a.y, p * p)
                a.p, a.moving = 1.0, True
            if ev.get("held"):                          # appears already in a character's hand
                a.held_by = ev["held"]
            if ev.get("from_cup") and ev["from_cup"] in actors:   # pulled out of that cup: it is empty now
                actors[ev["from_cup"]].empty = True
            actors[a.id] = a
            if not prior:
                fx.append(("cue", t_ev, "whoosh" if side != "pop" else "pop"))
        elif a is None:
            if kind in ("note", "stamp"):
                notes.append({"ev": ev, "p": p, "t": t_ev, "prior": prior})
                if not prior:
                    fx.append(("cue", t_ev, "slap" if kind == "stamp" else "pop"))
            continue
        elif kind == "tag":
            a.tag, a.tag_p = ev["text"], p
        elif kind == "untag":
            a.tag_p = 1 - p if a.tag else 0.0
            if p >= 1:
                a.tag = None
        elif kind == "move":
            u2 = clamp((t_now - t_ev) / ev.get("dur", DUR["move"])) if not prior else 1.0
            x0, y0 = a.x, a.y
            e = ease(u2)
            a.x, a.y = lerp(x0, ev["x"], e), lerp(y0, ev["y"], e) - ev.get("hop", 0) * math.sin(math.pi * u2)
            a.rot = 2 * math.pi * ev.get("spin", 0) * ease(u2)
            a.moving = u2 < 1
            if a.moving:
                a.step = (t_now - t_ev) * 11
            if not prior:
                fx.append(("cue", t_ev, "whoosh"))
        elif kind in ("lunge", "kick"):
            b = actors.get(ev["to"])
            if b is None:
                continue
            reach = ev.get("reach", 0.75 if kind == "lunge" else 0.9)
            k = math.sin(math.pi * p) if p < 1 else 0.0
            a.dx, a.dy = (b.x - a.x) * reach * k, (b.y - a.y) * reach * k
            a.moving = p < 1
            if kind == "lunge":
                fx.append(("speed", a, b, k))
            if kind == "kick" and p > 0.5:
                v = clamp((p - 0.5) / 0.5) if not prior else 1.0
                bx0, by0 = b.x, b.y
                b.x, b.y = lerp(bx0, ev["x"], ease_out(v)), lerp(by0, ev["y"], ease_out(v)) - 120 * math.sin(math.pi * v)
                b.rot = (1 - v) * 0.0 + 2 * math.pi * ease_out(v) if v < 1 else 0.0
                b.moving = v < 1
                if not prior and 0 < (t_now - t_ev) - DUR[kind] * 0.5 < 0.5:
                    fx.append(("star", (a.x + b.x) / 2, (a.y + b.y) / 2, (t_now - t_ev) - DUR[kind] * 0.5))
            if not prior:
                fx.append(("cue", t_ev, "whoosh"))
                if kind == "kick":
                    fx.append(("cue", t_ev + DUR[kind] * 0.5, "slap"))
        elif kind == "swallow":
            eater = actors.get(ev["by"])
            if eater is None:
                continue
            mdx, mdy = ev.get("mouth", [-0.25, 0.05])
            bdx, bdy, br = ev.get("belly", [0.0, 0.18, 0.30])
            mx, my = eater.x + mdx * eater.base, eater.y + mdy * eater.base
            eater.mouth = (mdx, mdy)
            if p < 0.55:                                      # flies (tongue-quick) into the mouth
                v = p / 0.55
                a.x, a.y = lerp(a.x, mx, ease(v)), lerp(a.y, my, ease(v)) - 80 * math.sin(math.pi * v)
                a.size = lerp(a.base, a.base * 0.5, v)
                a.moving = True
            else:
                a.inside = eater.id
                a.x, a.y = eater.x + bdx * eater.base, eater.y + bdy * eater.base
                a.size = a.base * 0.5
                eater.belly = (bdx, bdy, br, clamp((p - 0.55) / 0.45))
            a.tag = None
            if not prior:
                fx.append(("cue", t_ev, "whoosh"))
                fx.append(("cue", t_ev + DUR[kind] * 0.55, "pop"))
        elif kind == "blast":
            host = actors.get(a.inside) if a.inside else a
            if host is None:
                continue
            k = 1 - p
            host.shake = 18 * k * math.sin((t_now - t_ev) * 55)
            if host.belly:
                bdx, bdy, br, _ = host.belly
                fx.append(("blast", host.x + bdx * host.base, host.y + bdy * host.base, br * host.base, p))
            else:
                fx.append(("blast", a.x, a.y, a.size * 0.6, p))
            if not prior:
                fx.append(("cue", t_ev, "slap"))
        elif kind == "spit":
            eater = actors.get(a.inside)
            if eater is None:
                continue
            mdx, mdy = getattr(eater, "mouth", (-0.25, 0.05))
            mx, my = eater.x + mdx * eater.base, eater.y + mdy * eater.base
            v = p
            a.inside = None
            a.x, a.y = lerp(mx, ev["x"], ease_out(v)), lerp(my, ev["y"], ease_out(v)) - ev.get("hop", 160) * math.sin(math.pi * v)
            a.size = lerp(a.base * 0.5, a.base, v)
            a.rot = 2 * math.pi * ease_out(v)
            a.moving = v < 1
            if eater.belly:
                bdx, bdy, br, bp = eater.belly
                eater.belly = (bdx, bdy, br, bp * (1 - clamp(v * 2)))
                if v >= 0.5:
                    eater.belly = None
            fx.append(("slime", mx, my, a.x, a.y, v))
            if not prior:
                fx.append(("cue", t_ev, "whoosh"))
        elif kind == "spray":
            fx.append(("spray", a.x, a.y - a.size * 0.1, ev["x"], ev["y"], (t_now - t_ev)))
            if not prior:
                fx.append(("cue", t_ev, "whoosh"))
        elif kind == "eyes":
            a.glow = p if p < 1 else -1.0
            if not prior:
                fx.append(("cue", t_ev, "pop"))
        elif kind == "eyesoff":
            a.eyes = 1.0 - p
            if not prior:
                fx.append(("cue", t_ev, "pop"))
        elif kind == "shoot":
            b = actors.get(ev["to"])
            if b is None:
                continue
            mdx, mdy = ev.get("mouth", [0.40, -0.17])
            age = (t_now - t_ev) if not prior else 9.0
            fx.append(("jet", a.x + mdx * a.size, a.y + mdy * a.size, b.x, b.y, age))
            hit = 0.32
            if p > hit:
                v = clamp((p - hit) / (1 - hit)) if not prior else 1.0
                bx0, by0 = b.x, b.y
                b.x, b.y = lerp(bx0, ev["x"], ease_out(v)), lerp(by0, ev["y"], v * v) - 90 * math.sin(math.pi * v)
                b.rot = 2 * math.pi * 1.5 * v if v < 1 else 0.0
                b.moving = v < 1
            if not prior:
                fx.append(("cue", t_ev, "whoosh"))
                fx.append(("cue", t_ev + DUR[kind] * hit, "slap"))
        elif kind == "squeeze":
            if p < 1:
                a.size = a.base * (1 - 0.16 * math.sin(math.pi * p))
                if not prior and p < 0.5:
                    fx.append(("star", a.x + a.size * 0.1, a.y - a.size * 0.2, p * 0.5))
            if not prior:
                fx.append(("cue", t_ev, "pop"))
        elif kind == "measure":
            b = actors.get(ev["to"])
            if b is not None and (not prior or ev.get("keep")):     # gone after its scene unless "keep"
                mdx, mdy = ev.get("mouth", [0.40, -0.17])
                fx.append(("measure", a.x + mdx * a.size, a.y + mdy * a.size, b.x, b.y, p if not prior else 1.0))
        elif kind == "zap":
            a.zap = p if p < 1 else -1.0
            a.shake = 14 * (1 - p) * math.sin((t_now - t_ev) * 60)
            fx.append(("zap", a.x, a.y, a.size, p, t_now - t_ev))
            if not prior:
                fx.append(("cue", t_ev, "slap"))
        elif kind == "goo":
            g0 = getattr(a, "_goo0", None)
            if g0 is None or g0[0] is not ev:
                a._goo0 = (ev, a.goo)
            a.goo = lerp(a._goo0[1], ev.get("r", 1.0), ease_out(p))
            if not prior:
                fx.append(("cue", t_ev, "pop"))
        elif kind == "exit":
            side = ev.get("to", "right")
            if side == "top":
                a.y = lerp(a.y, -320, p * p)
            else:
                a.x = lerp(a.x, -320 if side == "left" else W + 320, p * p)
                a.step = (t_now - t_ev) * 11                     # walks off
            a.moving = True
            if p >= 1:
                del actors[a.id]
            if not prior:
                fx.append(("cue", t_ev, "whoosh"))
        elif kind == "pickup":
            it = actors.get(ev["item"])
            if it is None:
                continue
            hx, hy = a.x + a.size * 0.30, a.y + a.size * 0.02
            v = p if not prior else 1.0
            it.x, it.y = lerp(it.x, hx, ease(v)), lerp(it.y, hy, ease(v)) - 60 * math.sin(math.pi * v)
            it.size = lerp(it.base, it.base * 0.6, v)
            it.moving = v < 1
            it.held_by = a.id if v >= 1 else None
            if not prior:
                fx.append(("cue", t_ev, "pop"))
        elif kind == "drop":
            it = actors.get(ev["item"])
            if it is None:
                continue
            v = p if not prior else 1.0
            it.held_by = None if v >= 1 else a.id
            it.x, it.y = lerp(a.x + a.size * 0.30, ev["x"], ease(v)), lerp(a.y + a.size * 0.02, ev["y"], ease(v))
            it.size = lerp(it.base * 0.6, it.base, v)
            it.moving = v < 1
            if not prior:
                fx.append(("cue", t_ev + DUR[kind], "pop"))
        elif kind == "act":
            age = (t_now - t_ev) if not prior else 99.0
            dur = ev.get("dur", 1.6)
            if ev["pose"] == "sleep":
                a.pose, a.pose_k = "sleep", clamp(age / 0.5)
            elif age < dur:
                a.pose, a.pose_k = ev["pose"], clamp(age / 0.25) * clamp((dur - age) / 0.25)
            elif a.pose == ev["pose"] or a.pose == "sleep":
                a.pose, a.pose_k = None, 0.0
        elif kind == "wander":
            x0, y0 = a.x, a.y
            a.x = lerp(x0, ev["x"], p) + 70 * math.sin(p * math.pi * 5) * (1 - p * 0.3)
            a.y = lerp(y0, ev["y"], p) + 45 * math.sin(p * math.pi * 3.3)
            a.rot = 0.5 * math.sin(p * math.pi * 4)
            a.moving = p < 1
            if not prior:
                fx.append(("cue", t_ev, "whoosh"))
    for a in actors.values():                        # carried things ride in their holder's hand
        h = actors.get(a.held_by) if a.held_by else None
        if h is not None:
            h.holding = True
            a.stir = h.pose == "stir" and h.pose_k > 0.3
            a.x, a.y = h.x + h.size * 0.30, h.y + h.size * 0.02 - abs(math.sin(h.step or 0)) * 10
            a.size = a.base * 0.6
            a.moving = h.moving
    return actors, notes, fx


# ------------------------------------------------------------------ drawing

def _belly(c, x, y, r, k, T):
    """An x-ray window in the eater's belly: dark glass, dashed rim, a few ribs."""
    if k <= 0:
        return
    rr = r * back_out(k) if k < 1 else r
    c.save()
    c.arc(x, y, rr, 0, 2 * math.pi)
    c.set_source_rgba(0.08, 0.10, 0.20, 0.78 * min(1, k * 2))
    c.fill_preserve()
    c.set_source_rgba(0.55, 0.95, 1.0, 0.9 * min(1, k * 2))
    c.set_line_width(7)
    c.set_dash([18, 12], T * 30)
    c.stroke()
    c.set_dash([])
    c.set_source_rgba(0.55, 0.95, 1.0, 0.25 * min(1, k * 2))
    c.set_line_width(5)
    for j in (-1, 0, 1):
        c.arc(x, y + j * rr * 0.32, rr * 0.82, math.pi * 1.15, math.pi * 1.85)
        c.stroke()
    c.restore()


def _spray(c, x0, y0, x1, y1, age):
    """A jet of hot droplets arcing from (x0, y0) to (x1, y1), then steam puffs where it lands."""
    if age <= 0 or age > DUR["spray"] + 0.6:
        return
    rng = random.Random(7)
    n = 46
    for i in range(n):
        born = i * 0.022
        u = (age - born) / 0.55
        if not 0 < u < 1:
            continue
        sx, sy = rng.uniform(-16, 16), rng.uniform(-16, 16)
        x = lerp(x0, x1, u) + sx * u
        y = lerp(y0, y1, u) - 140 * math.sin(math.pi * u) + sy * u
        col = HOT[i % 3]
        circle(c, x, y, 12 * (1 - 0.5 * u) + 3, col, alpha=0.95)
    k = clamp((age - 0.45) / 1.2)
    if 0 < k < 1:
        for j in range(7):
            a = j * 0.9
            r = 40 + 60 * k
            circle(c, x1 + math.cos(a) * 60 * k, y1 - 50 * k + math.sin(a) * 30 * k, r, STEAM, alpha=0.55 * (1 - k))


def _speed(c, a, b, k):
    if k <= 0.05:
        return
    ang = math.atan2(b.y - a.y, b.x - a.x)
    c.save()
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_source_rgba(1, 1, 1, 0.75 * k)
    c.set_line_width(8)
    for j in (-1, 0, 1):
        ox, oy = -math.sin(ang) * j * 40, math.cos(ang) * j * 40
        sx, sy = a.x + a.dx + ox, a.y + a.dy + oy
        c.move_to(sx - math.cos(ang) * 60, sy - math.sin(ang) * 60)
        c.line_to(sx - math.cos(ang) * (60 + 180 * k), sy - math.sin(ang) * (60 + 180 * k))
        c.stroke()
    c.restore()


def _slime(c, mx, my, x, y, v):
    if v >= 1:
        return
    rng = random.Random(3)
    for i in range(9):
        u = clamp(v * 1.3 - i * 0.04)
        px, py = lerp(mx, x, u) + rng.uniform(-30, 30), lerp(my, y, u) + rng.uniform(-20, 40) + 90 * u * u
        circle(c, px, py, 10 + 6 * rng.random(), (0.55, 0.85, 0.35), alpha=0.85 * (1 - v))


def _jet(c, x0, y0, x1, y1, age):
    """A thick jet of water from (x0, y0) to (x1, y1). The back of the jet is faster than the front, so the water
    piles up into one heavy blob at its head (Vailati et al. 2012), drawn swelling as it flies; then a splash."""
    if age <= 0 or age > 1.9:
        return
    rng = random.Random(11)
    fly = 0.5
    fade = 1 - clamp((age - 0.75) / 0.45)
    for i in range(40):
        born = i * 0.009
        u = (age - born) / fly * (1 + 0.6 * i / 40)        # later water flies faster and catches up
        if not 0 < u < 1.15:
            continue
        u = min(u, 1.0)
        x = lerp(x0, x1, u) + rng.uniform(-4, 4)
        y = lerp(y0, y1, u) + rng.uniform(-4, 4) - 34 * math.sin(math.pi * u)
        circle(c, x, y, 13 + 3 * (1 - u), WATER, alpha=0.95 * fade)
    u = clamp(age / fly)
    if u < 1:                                               # the blob at the head
        hx = lerp(x0, x1, u)
        hy = lerp(y0, y1, u) - 34 * math.sin(math.pi * u)
        circle(c, hx, hy, 14 + 26 * u, WATER, alpha=0.95)
        circle(c, hx - 6, hy - 8, 5 + 6 * u, (1, 1, 1), alpha=0.7)
    k = clamp((age - fly) / 0.9)
    if 0 < k < 1:
        for j in range(12):
            a = -math.pi / 2 + (j - 5.5) * 0.3
            r = 30 + 140 * k
            circle(c, x1 + math.cos(a) * r, y1 + math.sin(a) * r * 0.8, 15 * (1 - k) + 3, WATER, alpha=0.9 * (1 - k))


def _measure(c, x0, y0, x1, y1, p):
    """A dashed measuring line with arrow ends, drawing itself from (x0, y0) toward (x1, y1)."""
    if p <= 0:
        return
    u = ease(clamp(p))
    xe, ye = lerp(x0, x1, u), lerp(y0, y1, u)
    c.save()
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_dash([22, 16])
    c.set_line_width(9)
    c.set_source_rgba(1, 1, 1, 0.95)
    c.move_to(x0, y0)
    c.line_to(xe, ye)
    c.stroke()
    c.set_dash([])
    ang = math.atan2(ye - y0, xe - x0)
    for (px, py, a) in ((x0, y0, ang + math.pi), (xe, ye, ang)):
        c.move_to(px, py)
        c.line_to(px - 30 * math.cos(a - 0.45), py - 30 * math.sin(a - 0.45))
        c.move_to(px, py)
        c.line_to(px - 30 * math.cos(a + 0.45), py - 30 * math.sin(a + 0.45))
    c.stroke()
    c.restore()


def _bolt(c, x, y, ang, length, seed, lw):
    rng = random.Random(seed)
    c.move_to(x, y)
    n = 6
    for j in range(1, n + 1):
        d = length * j / n
        off = rng.uniform(-1, 1) * length * 0.12 if j < n else 0
        c.line_to(x + math.cos(ang) * d - math.sin(ang) * off, y + math.sin(ang) * d + math.cos(ang) * off)
    c.set_line_width(lw)
    c.stroke()


def _zap(c, x, y, size, p, age):
    """Lightning bolts crackling out of an actor, re-drawn every few frames, with a white flash."""
    if p >= 1:
        return
    k = 1 - p
    glow(c, x, y, size * 1.1, BOLT, 0.55 * k)
    if age < 0.15:
        circle(c, x, y, size * 0.9, (1, 1, 1), alpha=0.5 * (1 - age / 0.15))
    seed = int(age * 14)
    c.save()
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    for j in range(9):
        ang = j * 2 * math.pi / 9 + seed * 0.4
        ln = size * (0.55 + 0.35 * ((j * 7 + seed) % 5) / 4) * (0.6 + 0.4 * k)
        sx, sy = x + math.cos(ang) * size * 0.18, y + math.sin(ang) * size * 0.12
        c.set_source_rgba(1.0, 0.75, 0.1, 0.9 * k)
        _bolt(c, sx, sy, ang, ln, seed * 31 + j, 16)
        c.set_source_rgba(1, 1, 0.85, k)
        _bolt(c, sx, sy, ang, ln, seed * 31 + j, 6)
    c.restore()


def _goo(c, x, y, size, g, T):
    """A white-green slime cloud of r = g x size round (x, y), with stringy threads, wobbling."""
    if g <= 0.02:
        return
    R = size * g * 0.5
    rng = random.Random(5)
    c.save()
    for j in range(16):
        a = j * 2.4 + 0.3 * math.sin(T * 1.3 + j)
        d = R * (0.25 + 0.6 * rng.random())
        r = R * (0.30 + 0.25 * rng.random()) * (1 + 0.06 * math.sin(T * 3 + j))
        circle(c, x + math.cos(a) * d, y + math.sin(a) * d * 0.8, r, GOO, alpha=0.30)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_source_rgba(1, 1, 1, 0.75)
    c.set_line_width(4)
    for j in range(12):
        a = j * 0.52 + 0.15 * math.sin(T + j)
        r0, r1 = R * 0.2, R * (0.8 + 0.25 * math.sin(T * 2 + j))
        c.move_to(x + math.cos(a) * r0, y + math.sin(a) * r0)
        c.curve_to(x + math.cos(a + 0.4) * r1 * 0.5, y + math.sin(a + 0.4) * r1 * 0.5,
                   x + math.cos(a - 0.3) * r1 * 0.8, y + math.sin(a - 0.3) * r1 * 0.8,
                   x + math.cos(a) * r1, y + math.sin(a) * r1)
        c.stroke()
    for j in range(6):
        circle(c, x + R * 0.5 * math.cos(j * 1.1 + T), y + R * 0.4 * math.sin(j * 1.7 + T), 7, (1, 1, 1), alpha=0.8)
    c.restore()


def _note(c, st, n, idx, notes_by_text):
    ev, p = n["ev"], n["p"]
    style = ev.get("style", "note")
    name = f"note {ev.get('text', '')!r}"
    if ev["do"] == "stamp":
        target = notes_by_text.get(ev.get("on", ""))
        if target is None:
            return
        tx, ty = target["ev"]["x"], target["ev"]["y"]
        size = fit_size(c, ev["text"], ev.get("size", 80), ev.get("max_w", 420))
        stamp(c, tx, ty + 4, ev["text"], p, size=size, rot=-0.12)
        return
    x, y = ev["x"], ev["y"]
    if style == "question":
        lines, size = wrap2(c, ev["text"], ev.get("size", 86), ev.get("max_w", 940), min_size=44)
        lh = size * 1.12
        y0 = y - (len(lines) - 1) * lh / 2
        k = back_out(p) if p < 1 else 1.0
        c.save()
        c.translate(x, y)
        wmax = max(text_size(c, ln, size).x_advance for ln in lines)
        LY.add(c, name, "text", -wmax / 2 - 10, -len(lines) * lh / 2 - size * 0.25, wmax / 2 + 10,
               len(lines) * lh / 2, vis=p, group=name)
        c.scale(k, k)
        for j, ln in enumerate(lines):
            text(c, ln, 0, (y0 - y) + j * lh + size * 0.36, size, fill=YELLOW, sw=12)
        c.restore()
        return
    if style == "answer":
        lines, size = wrap2(c, ev["text"], ev.get("size", 66), ev.get("max_w", 460) - 80, min_size=36)
        lh = size * 1.12
        cw = max(text_size(c, ln, size).x_advance for ln in lines) + 80
        ch_ = len(lines) * lh + 70
        c.save()
        c.translate(x, y + 4 * math.sin(st.T * 1.5))
        LY.add(c, name, "text", -cw / 2, -ch_ / 2 - 26, cw / 2, ch_ / 2, vis=p, group=name)
        k = back_out(p) if p < 1 else 1.0
        c.scale(k, k)
        c.set_source_rgba(*INK, 0.92)
        rrect(c, -cw / 2, -ch_ / 2, cw, ch_, 34)
        c.fill()
        y0 = -(len(lines) - 1) * lh / 2 + size * 0.36
        for j, ln in enumerate(lines):
            text(c, ln, 0, y0 + j * lh, size, fill=WHITE, stroke=None, sw=0)
        pill(c, 0, -ch_ / 2, "THE ANSWER", size=30, bg=YELLOW, fg=INK)
        c.restore()
        return
    size = fit_size(c, ev["text"], ev.get("size", 60), ev.get("max_w", 460), "Black", 26, pad=1.1)
    e = text_size(c, ev["text"], size, "Black")
    pw, ph = e.x_advance + size * 1.1, size * 1.6
    bg = {"note": YELLOW, "pop": (1.0, 0.42, 0.20)}.get(style, YELLOW)
    fg = INK if style == "note" else WHITE
    c.save()
    c.translate(x, y + 3 * math.sin(st.T * 1.8 + idx))
    c.rotate(ev.get("tilt", (-0.04, 0.035, -0.02)[idx % 3]))
    LY.add(c, name, "text", -pw / 2, -ph / 2, pw / 2, ph / 2, vis=p, group=name)
    k = back_out(p) if p < 1 else 1.0
    c.scale(k, k)
    c.set_source_rgba(0, 0, 0, 0.18)
    rrect(c, -pw / 2 + 6, -ph / 2 + 8, pw, ph, 18)
    c.fill()
    c.set_source_rgb(*bg)
    rrect(c, -pw / 2, -ph / 2, pw, ph, 18)
    c.fill_preserve()
    c.set_source_rgb(*INK)
    c.set_line_width(5)
    c.stroke()
    text(c, ev["text"], 0, size * 0.36, size, fill=fg, stroke=None, sw=0, weight="Black")
    c.restore()


def _actor(c, st, a, actors):
    host = actors.get(a.inside) if a.inside else None
    if host is not None and host.belly is None:
        return
    bob = 0.0 if a.moving else 6 * math.sin(st.T * 2.2 + hash(a.id) % 7)
    x, y = a.x + a.dx + a.shake, a.y + a.dy + bob
    if host is not None:
        x += host.shake
    group = host.id if host is not None else (a.held_by or a.id)
    vis = 0.0 if (a.moving or a.dx or a.dy) else a.p
    r = a.size * 0.45
    LY.add(c, f"{a.id} {a.emoji}", "emoji", x - r, y - r, x + r, y + r, vis=vis, group=group)
    look = st.sc.get("_style")
    drawing = look == "sketch" and getattr(a, "drawn_in", False) and a.p < 1
    size = a.size * (back_out(a.p) if a.p < 1 and not drawing else 1.0)
    rot = a.rot + 0.04 * math.sin(st.T * 1.7 + len(a.id))

    def body():
        if a.emoji.startswith("draw:"):
            DRAWN[a.emoji[5:]](c, x, y, size, rot, a, st.T)
        else:
            EM.draw(c, a.emoji, x, y, size, rot=rot, alpha=a.alpha)
        _goo(c, x, y - a.base * 0.15, a.base, a.goo, st.T)

    reach = a.size * 0.7
    if look == "paper":
        STY.sticker(c, body, (x - reach, y - reach, x + reach, y + reach), st.T, seed=len(a.id))
    elif drawing:                                    # sketch: drawn in left to right by a hand with a marker
        edge = x - reach + 2 * reach * a.p
        c.save()
        c.rectangle(x - reach - 20, y - reach - 40, edge - (x - reach - 20), 2 * reach + 80)
        c.clip()
        body()
        c.restore()
        EM.draw(c, "✍️", edge + 30, y + reach * 0.35 * math.sin(a.p * math.pi * 6), 150, rot=0.2)
    else:
        body()
    if a.belly and a.belly[3] > 0:
        bdx, bdy, br, bk = a.belly
        _belly(c, x + bdx * a.base, y + bdy * a.base, br * a.base, bk, st.T)
        for o in actors.values():                    # whatever is inside is drawn in the window, on top
            if o.inside == a.id:
                ox, oy = x + bdx * a.base, y + bdy * a.base
                EM.draw(c, o.emoji, ox + o.shake, oy + 4 * math.sin(st.T * 3), o.size,
                        rot=0.2 * math.sin(st.T * 2.5))


STAR_COLORS = {"starfish": ((1.0, 0.56, 0.24), (0.80, 0.32, 0.10)),
               "starfish_blue": ((0.30, 0.55, 0.95), (0.13, 0.28, 0.66))}
EYE_RED = (0.88, 0.08, 0.12)


def star_tips(x, y, size, rot):
    """Where a drawn starfish's five arm-tip eyes are."""
    R = size * 0.42
    return [(x + R * math.cos(rot - math.pi / 2 + k * 2 * math.pi / 5),
             y + R * math.sin(rot - math.pi / 2 + k * 2 * math.pi / 5)) for k in range(5)]


def _starfish(c, x, y, size, rot, a, T, kind="starfish"):
    """A flat five-armed sea star seen from above: rounded arms, bumpy skin, a red eye at each arm tip."""
    body, rim = STAR_COLORS.get(kind, STAR_COLORS["starfish"])
    R, r = size * 0.41, size * 0.155
    pts = []
    for k in range(10):
        ang = rot - math.pi / 2 + k * math.pi / 5
        rad = R if k % 2 == 0 else r
        pts.append((x + rad * math.cos(ang), y + rad * math.sin(ang)))
    c.save()
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    # soft shadow
    c.save()
    c.translate(10, 14)
    c.move_to(*pts[0])
    for px, py in pts[1:]:
        c.line_to(px, py)
    c.close_path()
    c.set_source_rgba(0, 0, 0, 0.18 * a.alpha)
    c.set_line_width(size * 0.11)
    c.stroke_preserve()
    c.fill()
    c.restore()
    for col, lw in ((rim, size * 0.13), (body, size * 0.085)):
        c.move_to(*pts[0])
        for px, py in pts[1:]:
            c.line_to(px, py)
        c.close_path()
        c.set_source_rgba(*col, a.alpha)
        c.set_line_width(lw)
        c.stroke_preserve()
        c.fill()
    # bumpy skin: rows of dots down each arm, and a ring in the middle
    for k in range(5):
        ang = rot - math.pi / 2 + k * 2 * math.pi / 5
        for j in range(1, 5):
            d = R * (0.18 + 0.17 * j)
            rad = size * (0.028 - 0.003 * j)
            c.arc(x + d * math.cos(ang), y + d * math.sin(ang), rad, 0, 2 * math.pi)
            c.set_source_rgba(1, 1, 1, 0.45 * a.alpha)
            c.fill()
    c.arc(x, y, size * 0.05, 0, 2 * math.pi)
    c.set_source_rgba(*rim, 0.8 * a.alpha)
    c.fill()
    # the eyes
    for k, (ex, ey) in enumerate(star_tips(x, y, size, rot)):
        er = size * 0.034
        if a.eyes < 1:                                   # the spot where the eye was
            c.arc(ex, ey, er, 0, 2 * math.pi)
            c.set_source_rgba(*rim, 0.9 * a.alpha)
            c.fill()
        if a.eyes > 0:
            c.arc(ex, ey, er * (0.4 + 0.6 * a.eyes), 0, 2 * math.pi)
            c.set_source_rgba(*EYE_RED, a.eyes * a.alpha)
            c.fill()
            c.arc(ex - er * 0.3, ey - er * 0.3, er * 0.28, 0, 2 * math.pi)
            c.set_source_rgba(1, 1, 1, 0.9 * a.eyes * a.alpha)
            c.fill()
        if a.glow >= 0 and a.eyes > 0:                   # "eyes" beat: pulsing rings round every eye
            g = a.glow
            for ring in range(2):
                ph = (g * 3 + ring * 0.5) % 1.0
                c.arc(ex, ey, er * (1.4 + 3.2 * ph), 0, 2 * math.pi)
                c.set_source_rgba(1.0, 0.85, 0.2, 0.9 * (1 - ph) * min(1.0, (1 - g) * 4))
                c.set_line_width(6)
                c.stroke()
    c.restore()


def _rr(c, x, y, w, h, r):
    c.new_sub_path()
    c.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    c.close_path()


def _soda_cup(c, x, y, size, rot, a, T):
    """A clear cup of fruity pink soda with a wooden stirring stick; "eyesoff" freezes it (frost creeps up the
    glass, the soda turns icy, the bubbles stop)."""
    frost = 1.0 - a.eyes                                  # 0 = liquid, 1 = frozen solid
    w, h = size * 0.62, size * 0.78
    x0, y0 = x - w / 2, y - h / 2 + size * 0.08
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.translate(-x, -y)
    c.save()                                              # shadow
    c.translate(x, y0 + h + 6)
    c.scale(1, 0.18)
    c.arc(0, 0, w * 0.62, 0, 2 * math.pi)
    c.restore()
    c.set_source_rgba(0, 0, 0, 0.22 * a.alpha)
    c.fill()
    if getattr(a, "empty", False):                        # the ice pop has been pulled out
        frost = 0.0
    c.save()                                              # stick, under the soda line
    c.translate(x + w * 0.12 - (w * 0.25 * math.sin(T * 12) if getattr(a, "stir", False) else 0), y0 - size * 0.18)
    c.rotate(0.18 + (0.35 * math.sin(T * 12) if getattr(a, "stir", False) else 0.0))
    if getattr(a, "empty", False):
        c.restore()
        c.save()
        c.translate(-9999, -9999)
    _rr(c, -size * 0.035, 0, size * 0.07, h * 0.95, size * 0.03)
    c.set_source_rgba(0.80, 0.60, 0.36, a.alpha)
    c.fill_preserve()
    c.set_source_rgba(0.45, 0.30, 0.15, a.alpha)
    c.set_line_width(4)
    c.stroke()
    c.restore()
    lvl = y0 + h * (0.82 if getattr(a, "empty", False) else 0.22)   # soda (a little melt left when empty)
    liquid = (lerp(0.96, 0.98, frost), lerp(0.36, 0.55, frost), lerp(0.55, 0.70, frost))
    c.move_to(x0 + 6, lvl)
    c.line_to(x0 + w - 6, lvl)
    c.line_to(x0 + w - w * 0.08, y0 + h - 8)
    c.line_to(x0 + w * 0.08, y0 + h - 8)
    c.close_path()
    g = cairo.LinearGradient(0, lvl, 0, y0 + h)
    g.add_color_stop_rgba(0, *liquid, 0.95 * a.alpha)
    g.add_color_stop_rgba(1, liquid[0] * 0.8, liquid[1] * 0.7, liquid[2] * 0.8, 0.95 * a.alpha)
    c.set_source(g)
    c.fill()
    if frost < 0.6:                                       # fizzing bubbles while it is still soda
        for j in range(9):
            u = (T * 0.6 + j * 0.37) % 1.0
            bx = x0 + w * (0.2 + 0.6 * ((j * 0.618) % 1.0))
            by = lerp(y0 + h - 14, lvl + 6, u)
            c.arc(bx, by, size * 0.012 * (1 + j % 3), 0, 2 * math.pi)
            c.set_source_rgba(1, 1, 1, 0.7 * (1 - u) * (1 - frost / 0.6) * a.alpha)
            c.fill()
    if frost > 0:                                         # frost creeping up the glass, ice sparkle
        fy = lerp(y0 + h, y0 - 4, frost)
        c.rectangle(x0 - 4, fy, w + 8, y0 + h - fy)
        c.set_source_rgba(0.86, 0.95, 1.0, 0.30 * frost * a.alpha)
        c.fill()
        for j in range(7):
            sx = x0 + w * ((j * 0.31) % 1.0)
            sy = lerp(y0 + h, fy, (j * 0.53) % 1.0)
            star(c, sx, sy, 10 + 6 * math.sin(T * 4 + j), (1, 1, 1), alpha=frost * a.alpha)
    _rr(c, x0, y0, w, h, size * 0.05)                     # the glass
    c.set_source_rgba(1, 1, 1, 0.16 * a.alpha)
    c.fill_preserve()
    c.set_source_rgba(*INK, a.alpha)
    c.set_line_width(7)
    c.stroke()
    c.move_to(x0 + w * 0.16, y0 + 18)
    c.line_to(x0 + w * 0.16, y0 + h - 24)
    c.set_source_rgba(1, 1, 1, 0.55 * a.alpha)
    c.set_line_width(9)
    c.stroke()
    c.restore()


def _popsicle(c, x, y, size, rot, a, T):
    """A pink ice pop on a wooden stick, with a bite-sized shine and a little frost."""
    w, h = size * 0.46, size * 0.62
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    _rr(c, -size * 0.06, h * 0.2, size * 0.12, size * 0.42, size * 0.05)          # stick
    c.set_source_rgba(0.82, 0.62, 0.38, a.alpha)
    c.fill_preserve()
    c.set_source_rgba(*INK, a.alpha)
    c.set_line_width(6)
    c.stroke()
    _rr(c, -w / 2, -h / 2 - size * 0.08, w, h, w * 0.45)                          # the ice
    g = cairo.LinearGradient(-w / 2, 0, w / 2, 0)
    g.add_color_stop_rgba(0, 0.98, 0.42, 0.58, a.alpha)
    g.add_color_stop_rgba(1, 0.86, 0.22, 0.42, a.alpha)
    c.set_source(g)
    c.fill_preserve()
    c.set_source_rgba(*INK, a.alpha)
    c.set_line_width(8)
    c.stroke()
    _rr(c, -w * 0.3, -h / 2, w * 0.14, h * 0.62, w * 0.07)                        # shine
    c.set_source_rgba(1, 1, 1, 0.6 * a.alpha)
    c.fill()
    for j in range(4):
        star(c, w * (0.1 + 0.25 * j) - w / 2, -h / 2 - size * 0.04 + 22 * j, 9 + 4 * math.sin(T * 3 + j),
             (1, 1, 1), alpha=0.8 * a.alpha)
    c.restore()


def _mars(c, x, y, size, rot, a, T):
    """Mars: a dusty planet with craters; "eyesoff" rusts it, grey-brown iron turning rust red as it happens."""
    rust = 1.0 - a.eyes
    R = size * 0.46
    base = (lerp(0.55, 0.86, rust), lerp(0.50, 0.32, rust), lerp(0.46, 0.18, rust))
    c.save()
    glow(c, x, y, R * 1.5, (base[0], base[1] * 0.8, base[2] * 0.6), 0.35 * a.alpha)
    g = cairo.RadialGradient(x - R * 0.35, y - R * 0.35, R * 0.1, x, y, R)
    g.add_color_stop_rgba(0, min(1, base[0] + 0.15), min(1, base[1] + 0.12), min(1, base[2] + 0.1), a.alpha)
    g.add_color_stop_rgba(1, base[0] * 0.55, base[1] * 0.5, base[2] * 0.5, a.alpha)
    c.arc(x, y, R, 0, 2 * math.pi)
    c.set_source(g)
    c.fill_preserve()
    c.set_source_rgba(*INK, a.alpha)
    c.set_line_width(7)
    c.stroke()
    c.save()
    c.arc(x, y, R - 4, 0, 2 * math.pi)
    c.clip()
    spin = (T * 0.05 + rot) % 1.0                         # craters drift slowly: the planet turns
    for j, (u, v, r) in enumerate(((0.2, -0.3, 0.16), (0.55, 0.25, 0.11), (0.9, -0.05, 0.09), (0.35, 0.45, 0.07),
                                   (0.75, -0.45, 0.06))):
        cx = x + R * (((u + spin) % 1.2) * 2 - 1.2)
        cy = y + R * v
        c.arc(cx, cy, R * r, 0, 2 * math.pi)
        c.set_source_rgba(base[0] * 0.6, base[1] * 0.55, base[2] * 0.55, 0.75 * a.alpha)
        c.fill()
        c.arc(cx - R * r * 0.2, cy - R * r * 0.2, R * r * 0.6, 0, 2 * math.pi)
        c.set_source_rgba(1, 1, 1, 0.10 * a.alpha)
        c.fill()
    c.restore()
    if 0.02 < rust < 0.98:                                # rust spreading: specks popping red
        for j in range(14):
            ang = j * 2.4
            rr = R * (0.2 + 0.7 * ((j * 0.37) % 1.0))
            c.arc(x + rr * math.cos(ang), y + rr * math.sin(ang), 6 + 4 * math.sin(T * 6 + j), 0, 2 * math.pi)
            c.set_source_rgba(0.95, 0.35, 0.15, 0.8 * a.alpha)
            c.fill()
    c.restore()


def _archerfish(c, x, y, size, rot, a, T):
    """An archerfish, side view, nose tilted up to aim: silver-yellow body, black bands, a big eye; "eyes" puts
    target rings round its eye (it is aiming)."""
    L, Hh = size * 0.92, size * 0.46
    tilt = -0.30 + rot
    c.save()
    c.translate(x, y)
    c.rotate(tilt)
    wag = 0.18 * math.sin(T * 6)
    c.save()                                              # tail
    c.translate(-L * 0.40, 0)
    c.rotate(wag)
    c.move_to(0, 0)
    c.line_to(-L * 0.22, -Hh * 0.46)
    c.curve_to(-L * 0.16, 0, -L * 0.16, 0, -L * 0.22, Hh * 0.46)
    c.close_path()
    c.set_source_rgba(0.95, 0.82, 0.38, a.alpha)
    c.fill_preserve()
    c.set_source_rgba(*INK, a.alpha)
    c.set_line_width(6)
    c.stroke()
    c.restore()
    for sgn in (-1, 1):                                   # top and bottom fins
        c.move_to(-L * 0.25, sgn * Hh * 0.38)
        c.curve_to(-L * 0.18, sgn * Hh * 0.75, -L * 0.02, sgn * Hh * 0.70, L * 0.02, sgn * Hh * 0.40)
        c.close_path()
        c.set_source_rgba(0.90, 0.76, 0.30, a.alpha)
        c.fill_preserve()
        c.set_source_rgba(*INK, a.alpha)
        c.set_line_width(5)
        c.stroke()
    c.move_to(L * 0.48, -Hh * 0.10)                       # body: pointed nose, deep belly
    c.curve_to(L * 0.30, -Hh * 0.62, -L * 0.30, -Hh * 0.55, -L * 0.42, 0)
    c.curve_to(-L * 0.30, Hh * 0.58, L * 0.25, Hh * 0.62, L * 0.48, -Hh * 0.10)
    c.close_path()
    g = cairo.LinearGradient(0, -Hh * 0.5, 0, Hh * 0.5)
    g.add_color_stop_rgba(0, 0.72, 0.76, 0.70, a.alpha)
    g.add_color_stop_rgba(0.55, 0.96, 0.94, 0.80, a.alpha)
    g.add_color_stop_rgba(1, 1.0, 0.98, 0.90, a.alpha)
    c.set_source(g)
    c.fill_preserve()
    c.save()
    c.clip()
    for j, bx in enumerate((-0.26, -0.08, 0.10, 0.27)):  # the black bands
        c.move_to(L * bx, -Hh * 0.7)
        c.line_to(L * (bx + 0.07), -Hh * 0.7)
        c.line_to(L * (bx + 0.03), -Hh * 0.05)
        c.line_to(L * (bx - 0.04), -Hh * 0.05)
        c.close_path()
        c.set_source_rgba(0.10, 0.10, 0.12, 0.9 * a.alpha)
        c.fill()
    c.restore()
    c.set_source_rgba(*INK, a.alpha)
    c.set_line_width(7)
    c.stroke()
    ex, ey, er = L * 0.30, -Hh * 0.12, size * 0.07      # big eye
    circle(c, ex, ey, er, (1, 1, 1), alpha=a.alpha, stroke=INK, lw=4)
    circle(c, ex + er * 0.25, ey - er * 0.1, er * 0.55, INK, alpha=a.alpha)
    circle(c, ex + er * 0.05, ey - er * 0.35, er * 0.18, (1, 1, 1), alpha=a.alpha)
    c.move_to(L * 0.48, -Hh * 0.10)                       # mouth
    c.line_to(L * 0.38, -Hh * 0.02)
    c.set_line_width(5)
    c.stroke()
    if a.glow >= 0:                                       # aiming: target rings round the eye
        for ring in range(2):
            ph = (a.glow * 3 + ring * 0.5) % 1.0
            c.arc(ex, ey, er * (1.4 + 3.0 * ph), 0, 2 * math.pi)
            c.set_source_rgba(1.0, 0.3, 0.2, 0.9 * (1 - ph) * min(1.0, (1 - a.glow) * 4))
            c.set_line_width(6)
            c.stroke()
    c.restore()


def _long_fish(c, x, y, size, a, T, top, belly, wig=1.0):
    """Path points of a long wiggling body (head right) and its outline drawn; returns the spine points."""
    L = size * 1.05
    pts = []
    for i in range(25):
        u = i / 24
        px = x - L / 2 + L * u
        py = y + wig * size * 0.07 * math.sin(u * 7 - T * 5) * (1 - u * 0.6)
        pts.append((px, py))
    def width(u):
        return size * (0.03 + 0.11 * math.sin(math.pi * min(1, u * 1.15)) ** 0.6) if u < 0.97 else size * 0.06
    up, dn = [], []
    for i, (px, py) in enumerate(pts):
        u = i / 24
        w = width(u)
        up.append((px, py - w))
        dn.append((px, py + w))
    c.move_to(*up[0])
    for q in up[1:]:
        c.line_to(*q)
    hx, hy = pts[-1]
    c.curve_to(hx + size * 0.08, hy - size * 0.05, hx + size * 0.08, hy + size * 0.05, *dn[-1])
    for q in reversed(dn):
        c.line_to(*q)
    c.close_path()
    g = cairo.LinearGradient(0, y - size * 0.15, 0, y + size * 0.15)
    g.add_color_stop_rgba(0, *top, a.alpha)
    g.add_color_stop_rgba(1, *belly, a.alpha)
    c.set_source(g)
    c.fill_preserve()
    c.set_source_rgba(*INK, a.alpha)
    c.set_line_width(7)
    c.stroke()
    return pts


def _eel(c, x, y, size, rot, a, T):
    """An electric eel (a knifefish): long, dark olive with an orange belly; a row of power cells down its body
    lights up tail to head on "eyes" (charging) and blazes on "zap"."""
    c.save()
    pts = _long_fish(c, x, y, size, a, T, (0.30, 0.32, 0.22), (0.95, 0.55, 0.20))
    n = 16
    for i in range(n):
        px, py = pts[3 + i]
        lit = 0.15
        if a.glow >= 0:
            lit = clamp(a.glow * 1.6 * n - i)
        if a.zap >= 0:
            lit = 1.0
        c.save()
        c.translate(px, py + size * 0.01)
        _rr(c, -size * 0.022, -size * 0.035, size * 0.044, size * 0.07, size * 0.015)
        c.set_source_rgba(lerp(0.55, 1.0, lit), lerp(0.55, 0.95, lit), lerp(0.40, 0.35, lit), a.alpha)
        c.fill()
        c.restore()
        if lit > 0.5:
            glow(c, px, py, size * 0.08, BOLT, 0.35 * lit)
    hx, hy = pts[-1]
    circle(c, hx - size * 0.04, hy - size * 0.035, size * 0.025, (1, 1, 1), alpha=a.alpha, stroke=INK, lw=3)
    circle(c, hx - size * 0.035, hy - size * 0.035, size * 0.012, INK, alpha=a.alpha)
    c.move_to(hx + size * 0.06, hy + size * 0.02)          # mouth
    c.line_to(hx, hy + size * 0.03)
    c.set_source_rgba(*INK, a.alpha)
    c.set_line_width(4)
    c.stroke()
    c.restore()


def _hagfish(c, x, y, size, rot, a, T):
    """A hagfish: a long, pinkish-grey, slimy, eel-shaped fish with a row of slime pores and whiskers at the
    front."""
    c.save()
    pts = _long_fish(c, x, y, size, a, T, (0.80, 0.55, 0.58), (0.95, 0.80, 0.78), wig=1.3)
    for i in range(3, 22, 2):                               # slime pores
        px, py = pts[i]
        circle(c, px, py + size * 0.06, size * 0.012, (0.55, 0.30, 0.35), alpha=a.alpha)
    hx, hy = pts[-1]
    c.set_source_rgba(*INK, a.alpha)
    c.set_line_width(4)
    for k in (-1, 0, 1):                                    # whiskers
        c.move_to(hx + size * 0.06, hy + k * size * 0.02)
        c.line_to(hx + size * 0.13, hy + k * size * 0.05 + size * 0.01 * math.sin(T * 5 + k))
        c.stroke()
    circle(c, hx - size * 0.04, hy - size * 0.03, size * 0.018, INK, alpha=a.alpha)
    c.restore()



POSES = ("sleep", "shiver", "lick", "cheer", "wave", "think", "stir", "yawn", "pull")
KID_SHIRT = (0.95, 0.45, 0.18)
KID_HAIR = (0.45, 0.26, 0.12)


def _kid(c, x, y, size, rot, a, T):
    """A kid drawn the same way as Gus (round paper-white head, thick ink outline, dot eyes that blink, stick legs
    with chunky shoes): orange shirt, a tuft of brown hair. Walks (legs and arms swing) while moving; on a big
    moment ("react") the mouth pops open and both arms go up."""
    k = size / 360.0
    step = a.step
    pose, pk = a.pose, a.pose_k
    bob = -abs(math.sin(step)) * 10 if step is not None else 3 * math.sin(T * 2.4)
    if pose == "shiver":
        x += 7 * pk * math.sin(T * 60)
    c.save()
    c.translate(x, y + bob * k)
    c.rotate(rot * 0.3 + (0.18 * pk if pose == "sleep" else 0.0) - (0.22 * pk if pose == "pull" else 0.0))
    c.scale(k, k)
    lw = 8
    sw = [0.0, 0.0] if step is None else [24 * math.sin(step), -24 * math.sin(step)]
    c.set_source_rgba(*INK, a.alpha)                                   # legs and shoes
    c.set_line_width(lw + 3)
    for j, lx in enumerate((-24, 24)):
        c.move_to(lx, 96)
        c.line_to(lx + sw[j], 150)
    c.stroke()
    for j, lx in enumerate((-24, 24)):
        rrect(c, lx + sw[j] - 20 + (6 if lx > 0 else -6), 142, 40, 18, 8)
        c.fill()
    up = max(a.react, pk if pose == "cheer" else 0.0)
    for side in (-1, 1):                                               # arms
        ang = 1.2 + (0.4 * math.sin(step) * side if step is not None else 0.0)
        ang = lerp(ang, -1.0, up)
        if side == 1 and a.held_by is None and getattr(a, "holding", False):
            ang = lerp(ang, 0.1, 1.0)                                  # carrying: arm out holding it
        if pose == "wave" and side == 1:
            ang = lerp(ang, -1.1 + 0.35 * math.sin(T * 14), pk)
        if pose == "lick" and side == 1:
            ang = lerp(ang, -0.5, pk)
        if pose == "think" and side == 1:
            ang = lerp(ang, -2.3, pk)
        if pose == "stir" and side == 1:
            ang = lerp(ang, 0.35 + 0.45 * math.sin(T * 12), pk)          # stirring circles
        if pose == "yawn":
            ang = lerp(ang, -1.25, pk)                                     # big stretch
        if pose == "pull":
            ang = lerp(ang, 0.05 if side == 1 else 0.25, pk)
        if pose == "shiver":
            ang = lerp(ang, 2.4, pk)                                   # hugging itself
        if pose == "sleep":
            ang = lerp(ang, 1.45, pk)
        sx, sy = side * 52, 20
        ex, ey = sx + side * 78 * math.cos(ang), sy + 78 * math.sin(ang)
        c.set_source_rgba(*INK, a.alpha)
        c.set_line_width(lw + 2)
        c.move_to(sx, sy)
        c.line_to(ex, ey)
        c.stroke()
        c.arc(ex, ey, 13, 0, 2 * math.pi)
        c.set_source_rgba(*PAPER, a.alpha)
        c.fill_preserve()
        c.set_source_rgba(*INK, a.alpha)
        c.set_line_width(5)
        c.stroke()
    rrect(c, -56, -6, 112, 108, 34)                                    # shirt
    c.set_source_rgba(*KID_SHIRT, a.alpha)
    c.fill_preserve()
    c.set_source_rgba(*INK, a.alpha)
    c.set_line_width(lw)
    c.stroke()
    c.set_source_rgba(1, 1, 1, 0.35 * a.alpha)
    c.rectangle(-50, 30, 100, 14)
    c.fill()
    R = 72                                                              # head
    c.arc(0, -78, R, 0, 2 * math.pi)
    c.set_source_rgba(*PAPER, a.alpha)
    c.fill_preserve()
    c.set_source_rgba(*INK, a.alpha)
    c.set_line_width(lw)
    c.stroke()
    c.move_to(-60, -112)                                               # hair tuft
    c.curve_to(-50, -170, 40, -175, 62, -112)
    c.curve_to(30, -135, 0, -128, -8, -150)
    c.curve_to(-20, -128, -40, -128, -60, -112)
    c.close_path()
    c.set_source_rgba(*KID_HAIR, a.alpha)
    c.fill_preserve()
    c.set_source_rgba(*INK, a.alpha)
    c.set_line_width(6)
    c.stroke()
    open_ = 0.12 if (T + len(a.id)) % 3.3 < 0.12 else 1.0             # eyes, blinking
    if pose == "sleep" and pk > 0.5:                                    # asleep: closed eyes, floating Zs
        c.set_source_rgba(*INK, a.alpha)
        c.set_line_width(6)
        for ex in (-24, 24):
            c.arc(ex, -86, 11, 0.2, math.pi - 0.2)
            c.stroke()
        for j in range(3):
            u = (T * 0.6 + j / 3) % 1.0
            text(c, "Z", 70 + 50 * u, -150 - 120 * u, 40 + 26 * u, fill=WHITE, sw=6, alpha=1 - u)
        c.arc(0, -52, 8, 0, 2 * math.pi)
        c.fill()
        c.restore()
        return
    for ex in (-24, 24):
        c.save()
        c.translate(ex, -84)
        c.scale(1, open_)
        c.arc(0, 0, 9 + 2 * up, 0, 2 * math.pi)
        c.set_source_rgba(*INK, a.alpha)
        c.fill()
        c.arc(3, -3, 3, 0, 2 * math.pi)
        c.set_source_rgba(1, 1, 1, a.alpha)
        c.fill()
        c.restore()
    c.set_source_rgba(1.0, 0.55, 0.55, 0.45 * a.alpha)                 # cheeks
    for ex in (-44, 44):
        c.arc(ex, -58, 10, 0, 2 * math.pi)
        c.fill()
    if pose == "lick" and pk > 0.3:                                     # tongue out
        c.arc(0, -56, 20, 0.2, math.pi - 0.2)
        c.set_source_rgba(*INK, a.alpha)
        c.set_line_width(6)
        c.stroke()
        c.save()
        c.translate(10, -40 + 4 * math.sin(T * 10))
        c.scale(1, 0.8)
        c.arc(0, 0, 12, 0, math.pi)
        c.restore()
        c.set_source_rgba(0.95, 0.40, 0.50, a.alpha)
        c.fill()
    elif pose == "shiver" and pk > 0.3:                                 # chattering teeth
        rrect(c, -18, -64, 36, 16, 5)
        c.set_source_rgba(1, 1, 1, a.alpha)
        c.fill_preserve()
        c.set_source_rgba(*INK, a.alpha)
        c.set_line_width(4)
        c.stroke()
        c.move_to(-18, -56 + 2 * math.sin(T * 50))
        c.line_to(18, -56 + 2 * math.sin(T * 50))
        c.stroke()
    elif pose == "yawn" and pk > 0.3:                                    # huge yawn
        c.save()
        c.translate(0, -50)
        c.scale(0.9, 1.3)
        c.arc(0, 0, 18 * pk, 0, 2 * math.pi)
        c.restore()
        c.set_source_rgba(0.32, 0.06, 0.08, a.alpha)
        c.fill()
    elif up > 0.3:                                                      # mouth: O when surprised, else a grin
        c.save()
        c.translate(0, -48)
        c.scale(0.8, 0.6 + 0.4 * up)
        c.arc(0, 0, 14, 0, 2 * math.pi)
        c.restore()
        c.set_source_rgba(0.32, 0.06, 0.08, a.alpha)
        c.fill()
    else:
        c.arc(0, -62, 20, 0.4, math.pi - 0.4)
        c.set_source_rgba(*INK, a.alpha)
        c.set_line_width(6)
        c.stroke()
    c.restore()


DRAWN = {"starfish": lambda c, x, y, s, rot, a, T: _starfish(c, x, y, s, rot, a, T, "starfish"),
         "starfish_blue": lambda c, x, y, s, rot, a, T: _starfish(c, x, y, s, rot, a, T, "starfish_blue"),
         "soda_cup": _soda_cup, "popsicle": _popsicle, "mars": _mars,
         "archerfish": _archerfish, "eel": _eel, "hagfish": _hagfish, "kid": _kid}


def _tag(c, st, a):
    if not a.tag or a.tag_p <= 0 or a.inside:
        return
    y = a.y + a.size * 0.5 + 44
    size = fit_size(c, a.tag, 46, 400, "ExtraBold", 26, pad=1.1)
    e = text_size(c, a.tag, size, "ExtraBold")
    pw, ph = e.x_advance + size * 1.1, size * 1.6
    vis = 0.0 if a.moving else a.tag_p
    c.save()
    c.translate(a.x, y)
    LY.add(c, f"tag {a.tag!r}", "text", -pw / 2, -ph / 2, pw / 2, ph / 2, vis=vis, group=a.id, rides=True)
    k = back_out(a.tag_p) if a.tag_p < 1 else 1.0
    c.scale(k, k)
    pill(c, 0, 0, a.tag, size=size, bg=INK, fg=WHITE)
    c.restore()


BIG = ("eyesoff", "blast", "zap", "shoot", "kick", "swallow", "goo", "spit")


def _director(st, actors):
    """Movie mode: where the camera looks now. It glides toward each new beat's actor (notes are overlays and are
    not followed) on a soft spring, so it never jumps or jolts; close in while the story plays and pulled
    back slowly for the answer. Returns (fx, fy, zoom)."""
    beats = [(t, ev) for t, ev in timed(st) if t <= st.t]
    acts = [(t, ev) for t, ev in beats if ev.get("id") and ev.get("do") != "exit"]   # not chasing exits
    prior = [ev for ev in st.sc.get("_prior", []) if ev.get("do") in ("enter", "move")]

    a0 = build(st, 0.0)[0].get(prior[-1].get("id")) if prior else None   # where the last actor stood at the cut
    start = (a0.x, a0.y) if a0 is not None else (W / 2, H * 0.40)
    times = [t for t, _ in acts]
    goals = []                                     # where each beat's actor stands once that beat has played:
    for t_j, ev in acts:                           # fixed per beat, so a later jump never shifts the camera's past
        t_end = min(st.t, t_j + DUR.get(ev.get("do"), 0.6))
        then = build(st, t_end)[0] if t_end < st.t else actors
        a = then.get(ev.get("id"))
        gx, gy = (a.x, a.y) if a is not None else (goals[-1] if goals else start)
        goals.append((clamp(gx / W) * W, H * (0.3 + 0.5 * clamp((gy / H - 0.3) / 0.5))))   # stay on the stage
    cam, vel = list(start), [0.0, 0.0]
    t, dt, j = 0.0, 1 / 30, -1
    while t < st.t:                                # a soft spring: the camera eases toward the newest actor and
        while j + 1 < len(acts) and times[j + 1] <= t:   # never snaps, even when beats come fast
            j += 1
        tgt = goals[j] if j >= 0 else start
        for d in (0, 1):
            vel[d] += (SPRING ** 2 * (tgt[d] - cam[d]) - 2 * SPRING * vel[d]) * dt
            cam[d] += vel[d] * dt
        t += dt
    ans = [t for t, ev in beats if ev.get("style") == "answer"]
    zoom = 1.0 + 0.12 * (1 - ease(clamp((st.t - ans[0]) / 2.0))) if ans else 1.12
    if st.sc.get("closing"):
        zoom = 1.0
    return cam[0], cam[1], zoom


SPRING = 2.0          # movie camera follow speed (critically damped spring, rad/s): smooth, never a jolt


@checked
def g_stage(c, st):
    """{"beats": [...]}: the one growing scene. See the module docstring for the beat types."""
    actors, notes, fx = build(st, st.t)
    for item in fx:
        if item[0] == "cue":
            if st.at(item[1]):
                st.cues.append((st.t, item[2]))
    movie = bool(st.sc.get("movie")) and not SAFE
    day = 0.0                                        # "sky" beats: night turning to morning
    for ev in st.sc.get("_prior", []):
        if ev.get("do") == "sky":
            day = 1.0
    for t_ev, ev in timed(st):
        if ev.get("do") == "sky":
            day = max(day, clamp((st.t - t_ev) / DUR["sky"]))
    st.sc["_daylight"] = day
    focus = st.sc.get("focus")
    done = [(t, ev) for t, ev in timed(st) if t <= st.t]
    newest = done[-1][1] if done else None
    since = st.t - done[-1][0] if done else 9.0
    if movie:
        LY.film()
        mx, my, mz = _director(st, actors)
        for a in actors.values():                    # characters react to the big moments
            if newest is not None and newest.get("do") in BIG and a.emoji == "draw:kid" and since < 1.6:
                a.react = math.sin(math.pi * clamp(since / 1.6))
    with world(c, st, push=0.03, pan=0):
        c.save()
        if movie:
            base = st.sc.get("movie_zoom", 1.0)       # steady camera: no punch, no shake, only a slow push
            push = 0.04 * ease(clamp(st.t / max(st.dur, 0.1)))
            k = mz * base * (1 + push)
            cx, cy = lerp(W / 2, mx, 0.45), lerp(760, my, 0.15)
            c.translate(W / 2, st.sc.get("movie_y", 710))
            c.scale(k, k)
            c.translate(-cx, -cy)
            steady.note(c, "stage camera")
        elif focus:
            fx_, fy, z = focus
            u = ease(clamp(st.t / 2.0))               # slow ease in: no zoom punch
            k = 1 + (min(z, 1.15) - 1) * u
            cx, cy = lerp(W / 2, fx_, 0.5 * u), lerp(H / 2, fy, 0.5 * u)
            c.translate(W / 2, H / 2)
            c.scale(k, k)
            c.translate(-cx, -cy)
            steady.note(c, "stage focus")
        _ground(c, st)
        for f in fx:
            if f[0] == "spray":
                _spray(c, *f[1:])
        for a in actors.values():
            if not a.inside:
                _actor(c, st, a, actors)
        for f in fx:
            if f[0] == "blast":
                _, bx, by, br, p = f
                burst(c, bx, by, st.T, 0.9 * (1 - p), n=10, col=(1.0, 0.75, 0.2), r=br * 2.4)
                for j in range(6):
                    a_ = j * 1.05 + st.T
                    star(c, bx + math.cos(a_) * br * (0.6 + p), by + math.sin(a_) * br * (0.6 + p), 16 * (1 - p) + 4,
                         YELLOW, alpha=1 - p)
            elif f[0] == "speed":
                _speed(c, *f[1:])
            elif f[0] == "jet":
                _jet(c, *f[1:])
            elif f[0] == "measure":
                _measure(c, *f[1:])
            elif f[0] == "zap":
                _zap(c, *f[1:])
            elif f[0] == "slime":
                _slime(c, *f[1:])
            elif f[0] == "star":
                _, sx, sy, age = f
                for j in range(5):
                    a_ = j * 1.25
                    star(c, sx + math.cos(a_) * 90 * age * 2, sy + math.sin(a_) * 90 * age * 2, 26 * (1 - age * 2) + 6,
                         YELLOW, alpha=clamp(1 - age * 2))
        for a in actors.values():
            _tag(c, st, a)
        if movie:
            c.restore()                              # notes are overlays: they stay put while the camera moves
        by_text = {n["ev"].get("text", ""): n for n in notes if n["ev"]["do"] == "note"}
        for i, n in enumerate(notes):
            _note(c, st, n, i, by_text)
        if not movie:
            c.restore()
    if not movie:
        G(c, st, look=0.6, brow=0.5, arm=st.sc.get("gus_arm", "point"),
          mood=st.sc.get("gus_mood", "smile"))
        return
    # Gus acts: walks on at the start, looks at the action, reacts to big moments, shrugs at the question,
    # throws an arm up for the answer, and talks (mouth follows the voice) all the way through.
    gx, gy, gs = st.sc.get("gus_at", (GX, GY, GS))
    step = None
    if st.sc.get("_i", 0) == 0 and st.t < 1.4 and st.sc.get("gus_walk_in", True):
        gx = lerp(-170, gx, ease(clamp(st.t / 1.4)))
        step = st.t * 9
    nb = len([1 for t, _ in timed(st) if t <= st.t])
    arm = ("point", "up", "shrug", "point", "glass")[nb % 5]            # a new gesture on every beat
    mood, brow = st.sc.get("gus_mood", "smile"), 0.3
    if newest is not None:
        style = newest.get("style")
        if style == "question":
            arm, brow = "shrug", -0.4
        elif style == "answer":
            arm, brow = "up", 0.8
        elif newest.get("do") in BIG and since < 1.4:
            arm, mood, brow = "up", "wow", 1.0
    if st.sc.get("closing"):
        arm, mood, brow = "up", "smile", 0.6                     # Gus waves goodbye
    look = clamp((mx - GX) / 450.0, -1.0, 1.0)
    G(c, st, x=gx, y=gy, s=gs, look=look, brow=brow, arm=arm, mood=mood, step=step, wave=st.T)


def _ground(c, st):
    """A soft shadow line the animals stand on, so the stage reads as one place; optional water and branch."""
    wy = st.sc.get("water_y")
    if wy:
        T = st.T
        c.save()
        c.move_to(0, H)
        for i in range(0, W + 41, 40):
            c.line_to(i, wy + 10 * math.sin(i / 70 + T * 2.2))
        c.line_to(W, H)
        c.close_path()
        g = cairo.LinearGradient(0, wy, 0, H)
        g.add_color_stop_rgba(0, 0.25, 0.62, 0.82, 0.55)
        g.add_color_stop_rgba(1, 0.05, 0.25, 0.45, 0.75)
        c.set_source(g)
        c.fill()
        c.set_line_width(7)
        c.set_source_rgba(1, 1, 1, 0.75)
        for i in range(0, W + 1, 40):
            y = wy + 10 * math.sin(i / 70 + T * 2.2)
            (c.move_to if i == 0 else c.line_to)(i, y)
        c.stroke()
        for j in range(8):                               # light rays and bubbles under the surface
            u = (T * 0.25 + j * 0.13) % 1.0
            circle(c, 120 + j * 120 + 20 * math.sin(T + j), lerp(wy + 600, wy + 30, u), 6 + j % 3 * 3,
                   (1, 1, 1), alpha=0.5 * (1 - u))
        c.restore()
    br = st.sc.get("branch")
    if br:
        x0, y, x1 = br
        c.save()
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.set_source_rgb(0.42, 0.27, 0.14)
        c.set_line_width(26)
        c.move_to(x0, y - 30)
        c.curve_to(lerp(x0, x1, 0.35), y - 10, lerp(x0, x1, 0.7), y + 12, x1, y)
        c.stroke()
        for j in range(5):                               # leaves hanging off it, swaying
            lx = lerp(x0, x1, 0.12 + j * 0.2)
            ly = y + 8 + 5 * math.sin(st.T * 1.5 + j)
            c.save()
            c.translate(lx, ly)
            c.rotate(0.6 + 0.15 * math.sin(st.T * 1.5 + j) + (j % 2) * 0.9)
            c.scale(1, 0.42)
            c.arc(0, 46, 46, 0, 2 * math.pi)
            c.restore()
            c.set_source_rgb(0.30, 0.66, 0.28)
            c.fill_preserve()
            c.set_source_rgb(0.12, 0.35, 0.12)
            c.set_line_width(4)
            c.stroke()
        c.restore()
    y = st.sc.get("_ground", 1000)
    if wy:
        return
    c.save()
    c.set_source_rgba(0, 0, 0, 0.10)
    c.save()
    c.translate(W / 2, y)
    c.scale(1, 0.12)
    c.arc(0, 0, W * 0.55, 0, 2 * math.pi)
    c.restore()
    c.fill()
    c.restore()


PAINTERS = {"g_stage": g_stage}
REQUIRED = {"g_stage": ("beats",)}
EVENT_KEYS = {"enter": ("id", "emoji", "x", "y"), "tag": ("id", "text"), "untag": ("id",),
              "move": ("id", "x", "y"), "lunge": ("id", "to"), "kick": ("id", "to", "x", "y"),
              "swallow": ("id", "by"), "blast": ("id",), "spit": ("id", "x", "y"), "spray": ("id", "x", "y"),
              "note": ("text", "x", "y"), "stamp": ("text", "on"), "eyes": ("id",), "eyesoff": ("id",),
              "wander": ("id", "x", "y"), "shoot": ("id", "to", "x", "y"), "zap": ("id",), "goo": ("id",),
              "exit": ("id",), "sky": (), "squeeze": ("id",), "measure": ("id", "to"), "pickup": ("id", "item"), "drop": ("id", "item", "x", "y"), "act": ("id", "pose")}


def emojis(sc) -> list:
    return [ev["emoji"] for ev in sc.get("beats", []) if ev.get("do") == "enter"]


def link(script: dict) -> None:
    """Check every beat and give each g_stage scene the beats of the g_stage scenes before it (the stage so far)."""
    prior = []
    ids = set()
    for idx, sc in enumerate(script["scenes"]):
        if sc.get("painter") != "g_stage":
            continue
        for j, ev in enumerate(sc["beats"]):
            kind = ev.get("do")
            if kind not in EVENT_KEYS:
                raise ValueError(f"g_stage: scene {idx} beat {j} has unknown 'do' {kind!r}")
            for k in EVENT_KEYS[kind]:
                if k not in ev:
                    raise ValueError(f"g_stage: scene {idx} beat {j} ({kind}) needs {k!r}")
            if not ev.get("say") and "at" not in ev:
                raise ValueError(f"g_stage: scene {idx} beat {j} ({kind}) needs 'say' (the word it lands on)")
            said = [(t, 0.0) for line in sc.get("lines", []) for t in sync.tokens(line)]
            if ev.get("say") and not sync.spoken_at(ev["say"], said):
                raise ValueError(f"g_stage: scene {idx} beat {j}: '{ev['say']}' is never said in that scene")
            if kind in ("pickup", "drop") and ev["item"] not in ids:
                raise ValueError(f"g_stage: scene {idx} beat {j} ({kind}): no actor {ev['item']!r} to carry")
            if kind == "act" and ev["pose"] not in POSES:
                raise ValueError(f"g_stage: scene {idx} beat {j}: unknown pose {ev['pose']!r}")
            if kind in ("lunge", "kick", "shoot", "measure") and ev["to"] not in ids:
                raise ValueError(f"g_stage: scene {idx} beat {j} ({kind}): no actor {ev['to']!r} to hit")
            if kind == "enter":
                ids.add(ev["id"])
                if ev["emoji"].startswith("draw:") and ev["emoji"][5:] not in DRAWN:
                    raise ValueError(f"g_stage: scene {idx} beat {j}: no drawn animal {ev['emoji']!r}")
            elif kind in ("tag", "untag", "move", "lunge", "kick", "swallow", "blast", "spit", "spray", "eyes",
                          "eyesoff", "wander", "shoot", "zap", "goo", "exit", "pickup", "drop", "act", "squeeze",
                          "measure") and ev["id"] not in ids:
                raise ValueError(f"g_stage: scene {idx} beat {j} ({kind}): no actor {ev['id']!r} yet")
        sc["_prior"] = list(prior)
        prior += sc["beats"]


def visual_texts(sc) -> list:
    return [ev["text"] for ev in sc.get("beats", []) if ev.get("do") in TEXT_EVENTS and ev.get("text")]
