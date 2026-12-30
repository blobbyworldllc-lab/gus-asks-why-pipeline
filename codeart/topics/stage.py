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
  tag      {"id", "text", "dy"}                         name tag under an actor (say the name: rule 23)
  untag    {"id"}                                 its tag goes away
  move     {"id", "x", "y", "hop": px, "spin": turns, "dur": s}   moves (a jump when hop > 0)
  lunge    {"id", "to": actor id, "reach": 0..1}  darts toward another actor and back (a strike that misses)
  kick     {"id", "to": actor id, "x", "y"}       darts in, the other actor is knocked to (x, y) spinning
  swallow  {"id": eaten, "by": eater, "mouth": [dx, dy], "belly": [dx, dy, r]}  eaten goes in; an x-ray belly
  blast    {"id"}                                 a burst inside the eater's belly (or round an actor); that actor shudders
  spit     {"id", "x", "y", "hop"}                comes back out of its eater, flies to (x, y)
  spray    {"id", "x", "y", "to"}                 a jet of hot droplets and steam from an actor toward (x, y), or at the
                                                  face of actor "to" wherever it is (FACE)
  note     {"text", "x", "y", "size", "max_w", "style": "note"|"question"|"answer"|"pop", "keep": bool}
  stamp    {"text", "on": note text}              a red rubber stamp slams onto a note (the "Nope" beat)
  eyes     {"id"}                                 a drawn animal's eyes light up with pulsing rings (this scene only)
  eyesoff  {"id"}                                 a drawn animal's eyes go dark and stay dark
  wander   {"id", "x", "y", "dur"}                zigzags lost toward (x, y), turning this way and that
  shoot    {"id", "to": actor id, "x", "y", "mouth": [dx, dy], "slow": k, "fall": s}  a water jet from its mouth
                                                  hits the other actor ("slow": the jet flies k times slower;
                                                  "fall": seconds the target takes to fall to (x, y)),
                                                  which is knocked down to (x, y) spinning (the archerfish shot)
  zap      {"id"}                                 lightning bolts crackle out of an actor, which shudders
  puff     {"id", "hold"}                         a living character puffs itself up like a balloon, holds it, lets go
  squeeze  {"id", "dur"}                          the actor squeezes hard: it puffs up and trembles under pressure,
                                                  then lets go
  dart     {"id", "to", "reach"}                  darts toward the other actor and backs off without touching
                                                  (set-up motion, allowed before the key action)
  bite     {"id", "to": actor id, "latch"}       darts in, its jaws clamp on the other actor and hold, then lets go ("latch": stays on, later scenes too, until it exits)
  gag      {"id"}                                 a drawn shark's mouth hangs open full of slime, it shakes its head
  panel    {"kind", "x", "y", "r", "step", "dur"}  a round close-up window that draws how it works (PANELS below);
                                                  it closes after "dur" s; a newer panel replaces it
  measure  {"id", "to": actor id, "mouth": [dx, dy]}  a dashed measuring line with arrow ends draws itself from the
                                                  actor (its mouth) to the other actor for its scene ("keep": true
                                                  to keep it): pair it with a note that says the number ("5 FEET")
  goo      {"id", "r": size}                      a slime cloud grows round an actor to r (x its size); it stays
                                                  (slime clouds are drawn behind every animal, so no one is hidden)
  ooze     {"id", "dur"}                          white slime strands shoot out of an actor's sides (a reaction,
                                                  not a key action)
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
"off": "word" takes a note away when the narration says that word (a label that only fits while its actor is there).
Optional per scene: "focus": [x, y, zoom] eases the camera toward a point (zoom <= 1.15) so each beat's frame
is clearly its own picture (the picture check fails two scenes that look the same).

Stage layout (1080 x 1920): captions sit at the top (cap_y 0.15), Gus stands lower left, so the stage uses
y 380-1060 across the frame and x 400-900 down to y 1400. Everything registers with shorts/layout.py.
"""

from __future__ import annotations

import emoji as EM
import layout as LY
import styles as STY
import acting as ACT
import steady
import sync
from kit import *  # noqa: F401,F403
from topics.generic import (G, GS, GX, GY, RED, SAFE, UNDERWATER, WHITE, back_out, burst, checked, clamp, cue, ease, fit_size,
                            star, world, wrap2)

LAND = 0.10                    # a non-text beat starts this long before its word's estimated start
DUR = {"enter": 0.45, "tag": 0.35, "untag": 0.3, "move": 0.9, "lunge": 0.55, "kick": 0.7, "swallow": 0.9,
       "blast": 1.2, "spit": 0.9, "spray": 1.6, "note": 0.4, "stamp": 0.3, "eyes": 2.4, "eyesoff": 0.6,
       "wander": 2.6, "shoot": 1.6, "zap": 1.4, "goo": 1.2, "squeeze": 1.4, "puff": 3.6, "measure": 0.8, "bite": 1.3, "dart": 0.9, "panel": 2.6, "gag": 1.0, "ooze": 1.4, "tubes": 2.0, "exit": 0.7, "pickup": 0.5, "drop": 0.5, "act": 0.3, "sky": 1.6,
       "crack": 0.5, "break": 0.9, "bubbles": 1.2}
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
    say, nth = ev.get("say", ""), 1
    if "#" in say:                                    # "gulp#2": the second time that word is said
        say, nth = say.split("#")[0], int(say.split("#")[1])
    hit = None
    if say:
        ws = _words(st)
        for _ in range(nth):
            hit = sync.spoken_at(say, ws)
            if hit is None:
                break
            ws = [w for w in ws if w[1] > hit[0]]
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
        self.gag = 0.0
        self.snap = 0.0
        self.dx = self.dy = 0.0      # transient offsets (lunges)
        self.eyes = 1.0              # drawn animals: 1 = eyes lit, 0 = eyes gone (eyesoff)
        self.glow = -1.0             # drawn animals: progress of an "eyes" glow in this scene (-1 = none)
        self.goo = 0.0               # slime cloud round it (x its size)
        self.zap = -1.0              # progress of a zap in this scene (-1 = none)
        self.step = None             # drawn characters: walk-cycle phase while moving
        self.react = 0.0             # drawn characters: surprise (open mouth, arms up) after a big beat
        self.held_by = None          # id of the character carrying it
        self.pose, self.pose_k = None, 0.0   # drawn characters: current act and its strength 0..1
        # acting (owner 2026-12-29: "animated more", not pictures that move a little): scene times of the moments
        # the body reacts to, read by _body_pose for squash and stretch, follow-through and wind-ups
        self.land_t = self.hit_t = self.flinch_t = None
        self.flinch_from = (0.0, 0.0)
        self.wind = None             # (k 0..1, ux, uy): crouching and pulling back before its next action
        self.spraying = None         # (age, ux, uy): recoil while it sprays
        self.ax = self.ay = 0.0      # idle acting offset (scenes with "acting"), already weighted
        self.t_now = 0.0
        self.crack = 0.0             # cracks spreading over it: 0 none, 1 cracked, 2 badly cracked (stays)
        self.broken = 0.0            # broken apart: the two halves fall open and shards fly (stays)
        self.puff = 0.0              # puffed up like a balloon ("puff"), 0..1
        self.press = 0.0             # straining under a squeeze, 0..1


IDLE_AMP = 90.0       # px: an idle scoot spans at most this (small enough to stay clear of neighbours)
WIND = 0.32           # s: a body crouches and pulls back this long before it acts (anticipation)
REL = 0.12            # s: ... and springs out of the crouch this fast as the action starts
SPRAY_KICK = 1.4      # s: a sprayer recoils with each pulse this long
WIND_KINDS = ("move", "lunge", "kick", "bite", "dart", "shoot", "spit", "spray", "zap", "squeeze", "tubes", "exit")
FLINCH_KINDS = ("kick", "bite", "shoot", "blast", "zap", "spray", "lunge", "spit", "swallow", "tubes")


def _beat_len(ev):
    kind = ev["do"]
    return float(ev.get("dur", DUR.get(kind, 0.6) * ev.get("slow", 1.0) + ev.get("fall", 0)))


def _seed(a):
    return sum(map(ord, a.id))


def _idle(a, t, wet):
    """Idle acting (scenes with "acting"): every few seconds the animal scoots or swims to its other spot with a
    hop, then holds. Returns (dx, dy, seconds since it landed or None)."""
    s = _seed(a)
    period = 2.0 + (s % 7) * 0.10
    tt = t + s * 0.53
    j, u = int(tt // period), tt % period
    amp = min(IDLE_AMP, 0.20 * a.base) / 2
    src, dst = (1, -1) if j % 2 else (-1, 1)
    go = 0.62
    if u < go:
        v = ease(u / go)
        return lerp(src, dst, v) * amp, -math.sin(math.pi * v) * (0.05 if wet else 0.11) * a.base, None
    return dst * amp, 0.0, u - go


def _acting(st, t_now, actors, winds, busy_end, next_beat):
    """After the replay: wind-ups before actions, bystanders flinching at big moments, idle acting."""
    for a in actors.values():
        a.t_now = t_now
    for aid, (k, ev) in winds.items():
        a = actors.get(aid)
        if a is None or a.inside:
            continue
        b = actors.get(ev.get("to")) if ev.get("to") else None
        if b is not None:
            tx, ty = b.x, b.y
        elif "x" in ev and "y" in ev:
            tx, ty = ev["x"], ev["y"]
        elif ev["do"] == "exit":
            tx, ty = (-9e3 if ev.get("to") == "left" else 9e3, a.y) if ev.get("to") != "top" else (a.x, -9e3)
        else:
            tx, ty = a.x, a.y
        d = math.hypot(tx - a.x, ty - a.y)
        a.wind = (k, (tx - a.x) / d, (ty - a.y) / d) if d > 1 else (k, 0.0, 0.0)
    for t_ev, ev in timed(st):
        if ev["do"] in FLINCH_KINDS and t_ev <= t_now < t_ev + 1.2:
            doer = actors.get(ev.get("id"))
            if doer is None:
                continue
            for o in actors.values():
                if ev["do"] == "spray" and o.id == ev.get("to"):   # the one it is aimed at flinches as it is hit
                    o.flinch_t, o.flinch_from = t_ev + 0.55, (doer.x, doer.y)
                    continue
                if o.id in (ev.get("id"), ev.get("to"), ev.get("by")) or o.inside or o.held_by:
                    continue
                o.flinch_t, o.flinch_from = t_ev + 0.1, (doer.x, doer.y)
    if not st.sc.get("acting"):
        return
    wet = st.sc.get("_theme") in UNDERWATER or bool(st.sc.get("water_y"))
    for a in actors.values():
        if a.inside or a.held_by or a.p < 1 or a.moving or a.dx or a.dy or a.emoji == "draw:kid":
            continue
        if a.emoji[5:] in LIVING:             # they act in place with their own bodies (LIVING)
            continue
        idle = t_now - busy_end.get(a.id, -1e9)
        until = next_beat.get(a.id, 1e9) - t_now
        w = ease(clamp((idle - 0.3) / 0.6)) * ease(clamp((until - WIND - 0.2) / 0.6))
        if w <= 0:
            continue
        ox, oy, landed = _idle(a, t_now, wet)
        a.ax, a.ay = ox * w, oy * w
        if landed is not None and w > 0.6 and landed < 0.7:
            a.land_t = t_now - landed


def build(st, t_now):
    """Replay every event up to scene time t_now: earlier g_stage scenes fully, this scene by its clock."""
    actors, notes, fx = {}, [], []
    seq = [(-1e9, ev, True) for ev in st.sc.get("_prior", [])] + [(t, ev, False) for t, ev in timed(st)]
    winds, busy_end, next_beat = {}, {}, {}
    for t_ev, ev, prior in seq:
        kind = ev["do"]
        aid = ev.get("id")
        if not prior and aid and kind not in ("tag", "untag", "note", "stamp", "panel", "act", "eyes", "eyesoff", "goo",
                                              "ooze", "crack", "bubbles"):     # these leave its body free to act
            if t_ev > t_now:                         # its next beat: idle acting fades out before it
                next_beat[aid] = min(next_beat.get(aid, 1e9), t_ev)
            else:
                busy_end[aid] = max(busy_end.get(aid, -1e9), t_ev + _beat_len(ev))
            if kind in WIND_KINDS and t_ev - WIND < t_now <= t_ev + REL:
                k = ease(clamp((t_now - (t_ev - WIND)) / WIND)) if t_now <= t_ev else 1 - clamp((t_now - t_ev) / REL)
                winds[aid] = (k, ev)
        if prior and kind in ("note", "stamp") and not ev.get("keep", False):
            continue
        if prior and kind in ("blast", "spray", "lunge", "eyes", "zap", "bubbles"):
            continue                                     # transient effects stay in their own scene
        if kind == "sky":
            continue
        if kind in TEXT_EVENTS and not prior and "at" not in ev:     # "at": a fixed time (a cold-open label)
            t_ev = cue(st, _text_of(ev), max(t_ev, 0.0))
        sketchy = st.sc.get("_style") == "sketch" and kind == "enter"
        u = (t_now - t_ev) / (0.9 if sketchy else ev.get("dur", DUR[kind] * ev.get("slow", 1.0)
                                                           + ev.get("fall", 0))) if not prior else 9.0
        if kind == "enter" and ev.get("at") == 0 and not ev.get("from") in ("left", "right", "top"):
            u = 9.0                                   # placed at 0: already on stage in frame 0 (the hook frame)
        if kind in ("note", "tag") and ev.get("at") == 0 and not prior:
            u = 9.0                                   # a label placed at 0 is already readable in frame 0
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
                a.land_t = t_ev + ev.get("dur", DUR["enter"])     # it lands (or pops in) and settles
                fx.append(("cue", t_ev, "whoosh" if side != "pop" else "pop"))
        elif kind == "panel":
            if not prior:
                fx.append(("panel", ev, t_now - t_ev))
            continue
        elif a is None:
            if kind == "note" and ev.get("off"):      # "off": a word that takes the note away (a kept note too)
                hit = sync.spoken_at(ev["off"], st.sc.get("_words") or [])
                if hit is not None and t_now >= hit[0]:
                    continue
            if kind in ("note", "stamp"):
                notes.append({"ev": ev, "p": p, "t": t_ev, "prior": prior})
                if not prior:
                    fx.append(("cue", t_ev, "slap" if kind == "stamp" else "pop"))
            continue
        elif kind == "tag":
            a.tag, a.tag_p = ev["text"], p
            a.tag_dy = ev.get("dy", 0)                 # nudge the name tag closer to a thin drawn animal
        elif kind == "untag":
            a.tag_p = 1 - p if a.tag else 0.0
            if p >= 1:
                a.tag = None
        elif kind == "move":
            u2 = clamp((t_now - t_ev) / ev.get("dur", DUR["move"])) if not prior else 1.0
            x0, y0 = a.x, a.y
            e = ease(u2)
            a.x, a.y = lerp(x0, ev["x"], e), lerp(y0, ev["y"], e) - ev.get("hop", 0) * math.sin(math.pi * u2)
            if "size" in ev:                                   # grows (or shrinks) as it moves
                s0 = getattr(a, "_size0", None)
                if s0 is None or s0[0] is not ev:
                    a._size0 = (ev, a.size)
                a.size = lerp(a._size0[1], float(ev["size"]), e)
            a.rot = 2 * math.pi * ev.get("spin", 0) * ease(u2)
            a.moving = u2 < 1
            if a.moving:
                a.step = (t_now - t_ev) * 11
            if not prior:
                a.land_t = t_ev + ev.get("dur", DUR["move"])
                fx.append(("cue", t_ev, "whoosh"))
        elif kind in ("lunge", "kick"):
            b = actors.get(ev["to"])
            if b is None:
                continue
            reach = ev.get("reach", 0.75 if kind == "lunge" else 0.9)
            k = math.sin(math.pi * p) if p < 1 else 0.0
            a.dx, a.dy = (b.x - a.x) * reach * k, (b.y - a.y) * reach * k
            a.moving = p < 1
            if a.pose == "cock" and p > 0.15:                # the latch lets go: the club is no longer cocked
                a.pose, a.pose_k = None, 0.0
            if kind == "lunge":
                fx.append(("speed", a, b, k))
            if kind == "kick" and p > 0.5 and ev.get("stay"):   # the target takes the hit where it is
                if not prior:
                    b.hit_t = t_ev + DUR[kind] * 0.5
                    if 0 < (t_now - t_ev) - DUR[kind] * 0.5 < 0.5:
                        fx.append(("star", (a.x + b.x) / 2 + (b.x - a.x) * 0.3, b.y, (t_now - t_ev) - DUR[kind] * 0.5))
            elif kind == "kick" and p > 0.5:
                v = clamp((p - 0.5) / 0.5) if not prior else 1.0
                bx0, by0 = b.x, b.y
                b.x, b.y = lerp(bx0, ev["x"], ease_out(v)), lerp(by0, ev["y"], ease_out(v)) - 120 * math.sin(math.pi * v)
                b.rot = (1 - v) * 0.0 + 2 * math.pi * ease_out(v) if v < 1 else 0.0
                b.moving = v < 1
                if not prior:
                    b.hit_t, b.land_t = t_ev + DUR[kind] * 0.5, t_ev + DUR[kind]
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
            hide = "belly" in ev and ev["belly"] is None      # "belly": null -> eaten and gone, no x-ray belly
            bdx, bdy, br = ev.get("belly") or [0.0, 0.18, 0.30]
            mx, my = eater.x + mdx * eater.base, eater.y + mdy * eater.base
            eater.mouth = (mdx, mdy)
            if p < 0.55:                                      # flies (tongue-quick) into the mouth
                v = p / 0.55
                a.x, a.y = lerp(a.x, mx, ease(v)), lerp(a.y, my, ease(v)) - 80 * math.sin(math.pi * v)
                if not ev.get("suck"):                         # a fish sucks its prey in: no tongue
                    fx.append(("tongue", mx, my, a.x, a.y, eater.base, v))  # the tongue reels it in
                a.size = lerp(a.base, a.base * 0.5, v)
                a.moving = True
            else:
                a.inside = eater.id
                a.x, a.y = eater.x + bdx * eater.base, eater.y + bdy * eater.base
                a.size = a.base * 0.5
                if not hide:
                    eater.belly = (bdx, bdy, br, clamp((p - 0.55) / 0.45))
            a.tag = None
            if not prior:
                eater.hit_t = t_ev + DUR[kind] * 0.55                # the gulp
                fx.append(("cue", t_ev, "whoosh"))
                fx.append(("cue", t_ev + DUR[kind] * 0.55, "pop"))
        elif kind == "blast":
            host = actors.get(a.inside) if a.inside else a
            if host is None:
                continue
            k = 1 - p
            host.shake = 18 * k * math.sin((t_now - t_ev) * 55)
            if not prior:
                host.hit_t = t_ev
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
                a.land_t, eater.hit_t = t_ev + DUR[kind], t_ev
                fx.append(("cue", t_ev, "whoosh"))
        elif kind == "tubes":                       # sticky white tubes shoot out and wrap round another actor
            b = actors.get(ev["to"])
            if b is not None:
                age_ = (t_now - t_ev) if not prior else 99.0
                dur_ = ev.get("dur", DUR["tubes"])
                fx.append(("tubes", a.x + a.size * ev.get("from_dx", -0.4), a.y, b, age_, dur_))
                if age_ > dur_ * 0.5:
                    fx.append(("tubewrap", b, clamp((age_ - dur_ * 0.5) / (dur_ * 0.5))))
                if not prior:
                    b.hit_t = t_ev + 0.5
                    fx.append(("cue", t_ev, "pop"))
        elif kind == "crack":                     # cracks spread across it where it was hit, and stay
            lv = float(ev.get("level", 1))
            a.crack = max(a.crack, lv - 1 + ease_out(p))
            if not prior:
                a.hit_t = t_ev
                fx.append(("cue", t_ev, "slap"))
        elif kind == "break":                     # it breaks open: two halves fall apart, shards fly
            a.broken = ease_out(p) if not prior else 1.0
            a.crack = max(a.crack, 2.0)
            a.moving = p < 1 and not prior
            if not prior:
                a.hit_t = t_ev
                fx.append(("cue", t_ev, "slap"))
        elif kind == "bubbles":                   # cavitation: bubbles boil up round it, then collapse and hit it
            pop = ev.get("pop")
            hit = sync.spoken_at(pop, st.sc.get("_words") or _words(st)) if pop else None
            t_pop = (hit[0] - LAND) if hit else t_ev + 1.0
            fx.append(("bubbles", a.x, a.y, a.size, t_now - t_ev, max(0.4, t_pop - t_ev)))
            if t_now >= t_pop:
                a.hit_t = t_pop
            if not prior:
                fx.append(("cue", t_ev, "pop"))
                fx.append(("cue", t_pop, "pop"))
        elif kind == "ooze":
            fx.append(("ooze", a.x, a.y - a.size * 0.1, a.size, (t_now - t_ev), ev.get("dur", DUR["ooze"])))
        elif kind == "spray":
            fdx, fdy = ev.get("from", [0.0, -0.1])           # where on the body it fires from (x its size)
            tx_, ty_ = ev["x"], ev["y"]
            if ev.get("to") in actors:                       # aimed at an actor: hit its face where it is now
                b = actors[ev["to"]]
                kind_b = (b.emoji or "").replace("draw:", "")
                fx_, fy_ = FACE.get(kind_b.removesuffix("_l"), (0.0, -0.3))
                if kind_b.endswith("_l"):
                    fx_ = -fx_
                tx_, ty_ = b.x + b.dx + fx_ * b.size, b.y + b.dy + fy_ * b.size
            fx.append(("spray", a.x + fdx * a.size, a.y + fdy * a.size, tx_, ty_, (t_now - t_ev), ev.get("color", "hot")))
            if not prior and t_now - t_ev < SPRAY_KICK:
                d = math.hypot(ev["x"] - a.x, ev["y"] - a.y) or 1.0
                a.spraying = (t_now - t_ev, (ev["x"] - a.x) / d, (ev["y"] - a.y) / d)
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
            slow = ev.get("slow", 1.0)                  # slow motion: the jet flies slower
            age = (t_now - t_ev) / slow if not prior else 9.0
            fx.append(("jet", a.x + mdx * a.size, a.y + mdy * a.size, b.x, b.y, age))
            t_hit = 0.5 * slow                          # the jet's head reaches the target (_jet: fly = 0.5)
            fall = ev.get("fall", DUR[kind] * 0.68)     # then the target is knocked down to (x, y) over "fall" s
            since = (t_now - t_ev) if not prior else 99.0
            if since > t_hit:
                v = clamp((since - t_hit) / fall)
                bx0, by0 = b.x, b.y
                b.x, b.y = lerp(bx0, ev["x"], ease_out(v)), lerp(by0, ev["y"], v * v) - 90 * math.sin(math.pi * v)
                b.rot = 2 * math.pi * 1.5 * v if v < 1 else 0.0
                b.moving = v < 1
                if not prior:
                    b.hit_t, b.land_t = t_ev + t_hit, t_ev + t_hit + fall
            if not prior:
                fx.append(("cue", t_ev, "whoosh"))
                fx.append(("cue", t_ev + t_hit, "slap"))
        elif kind == "puff":                        # puffs up like a balloon, holds it, then lets it go
            hold = ev.get("hold", 2.4)
            age = (t_now - t_ev) if not prior else 99.0
            a.puff = clamp(age / 0.6) if age < 0.6 + hold else clamp(1 - (age - 0.6 - hold) / 0.6)
            if not prior and age < 0.1:
                fx.append(("cue", t_ev, "pop"))
        elif kind == "squeeze":
            if p < 1:                                  # squash in, hold under pressure (trembling), spring back
                sq = clamp(p / 0.25) if p < 0.75 else clamp((1 - p) / 0.25)
                a.press = ease(sq)
                living = a.emoji[5:] in LIVING                # a living character strains with its own body
                a.size = a.base * (1 + (0.03 if living else 0.16) * ease(sq)
                                   + (0 if living else 0.02) * math.sin((t_now - t_ev) * 40) * (0.25 < p < 0.75))
                fx.append(("pressure", a.x - a.size * 0.12, a.y, a.size, p))
            if not prior:
                fx.append(("cue", t_ev, "pop"))
        elif kind == "bite":
            b = actors.get(ev["to"])
            if b is not None:
                bd = ev.get("dur", DUR["bite"])
                fr = min(0.3, 0.45 / bd)                      # lunge in / let go take 0.45 s; a long bite stays latched
                latch = ev.get("latch")                       # "latch": stays clamped on, later scenes too
                k = ease(clamp(p / fr)) if (p < 1 - fr or latch) else ease(clamp((1 - p) / fr))
                a.dx, a.dy = (b.x - a.x) * 0.62 * k, (b.y - a.y) * 0.62 * k
                a.moving = p < 1
                if not prior:
                    b.hit_t = t_ev + bd * fr
                if fr <= p < 1 - fr or (latch and p >= fr):
                    a.snap = min(1.0, (p - fr) * bd / 1.2)    # jaws clamp, then hold shut
                if not prior:
                    fx.append(("cue", t_ev, "whoosh"))
                    fx.append(("cue", t_ev + bd * fr, "slap"))
                    if fr <= p < fr + 0.6 / bd:
                        fx.append(("star", lerp(a.x, b.x, 0.62), lerp(a.y, b.y, 0.62), (p - fr) * bd * 0.5))
        elif kind == "dart":                           # set-up motion: darts toward the other actor and backs
            b = actors.get(ev["to"])                    # off, no contact (not a key action: owner's set-up rule)
            if b is not None and p < 1:
                k = math.sin(math.pi * p) ** 0.7
                reach = ev.get("reach", 0.45)
                a.dx, a.dy = (b.x - a.x) * reach * k, (b.y - a.y) * reach * k
                a.moving = True
                if not prior and p < 0.2:
                    fx.append(("cue", t_ev, "whoosh"))
        elif kind == "gag":
            a.gag = ease(p)
            if not prior:
                fx.append(("cue", t_ev, "pop"))
        elif kind == "measure":
            b = actors.get(ev["to"])
            if b is not None and (not prior or ev.get("keep")):     # gone after its scene unless "keep"
                mdx, mdy = ev.get("mouth", [0.40, -0.17])
                fx.append(("measure", a.x + mdx * a.size, a.y + mdy * a.size, b.x, b.y, p if not prior else 1.0))
        elif kind == "zap":
            a.zap = p if p < 1 else -1.0
            b = actors.get(ev.get("to")) if ev.get("to") else None
            if b is not None and p < 1:                  # the shock arcs across the water into the target
                fx.append(("arc", a.x, a.y, b.x, b.y, p, t_now - t_ev))
                if not prior:
                    b.hit_t = t_ev + 0.15
            a.shake = 14 * (1 - p) * math.sin((t_now - t_ev) * 60)
            fx.append(("zap", a.x, a.y, a.size, p, t_now - t_ev))
            if not prior:
                fx.append(("cue", t_ev, "slap"))
        elif kind == "goo":
            g0 = getattr(a, "_goo0", None)
            if g0 is None or g0[0] is not ev:
                a._goo0 = (ev, a.goo)
            a.goo = lerp(a._goo0[1], ev.get("r", 1.0), ease_out(p))
            a.goo_ink = bool(ev.get("ink"))                # "ink": a dark ink cloud instead of slime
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
            if ev["pose"] in ("sleep", "tailup", "cock"):         # held until another act (a skunk keeps its tail up)
                a.pose, a.pose_k = ev["pose"], clamp(age / 0.5)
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
    _acting(st, t_now, actors, winds, busy_end, next_beat)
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


SPRAY_COLORS = {"hot": HOT, "blood": [(0.86, 0.08, 0.12), (0.66, 0.03, 0.08), (0.95, 0.22, 0.22)],
                "stink": [(0.78, 0.86, 0.22), (0.55, 0.70, 0.12), (0.90, 0.95, 0.45)],
                "ink": [(0.10, 0.08, 0.16), (0.20, 0.16, 0.28), (0.05, 0.05, 0.08)],
                "water": [(0.55, 0.85, 1.0), (0.35, 0.70, 0.95), (0.85, 0.95, 1.0)]}


# where each drawn animal's face is, from its centre, in units of its size (facing as drawn; "_l" kinds mirror x)
FACE = {"coyote": (-0.50, -0.31), "horned_lizard": (0.48, -0.10), "dog": (0.36, -0.20)}


def _stink(c, x1, y1, age):
    """A skunk's spray where it hit: a green stink cloud that hangs on the face, with wavy stink lines rising
    from it, drawn over the animals so the hit is big enough to see on a phone (the jet alone is small)."""
    if not 0.45 < age < 4.6:
        return
    k = clamp((age - 0.45) / 0.8)
    fade = 1 - clamp((age - 3.8) / 0.8)
    for j in range(8):
        a = j * 0.79
        circle(c, x1 + math.cos(a) * 62 * k, y1 + math.sin(a) * 40 * k, 30 + 40 * k,
               SPRAY_COLORS["stink"][j % 3], alpha=0.42 * fade)
    c.save()
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_width(9)
    c.set_source_rgba(0.42, 0.58, 0.08, 0.9 * fade * k)
    for j in (-1, 0, 1):
        x, y = x1 + j * 52, y1 - 60
        rise = 60 + 40 * k
        c.move_to(x, y)
        for s_ in range(1, 9):
            u = s_ / 8
            c.line_to(x + 14 * math.sin(u * 2 * math.pi + age * 5 + j), y - rise * u)
        c.stroke()
    c.restore()


def _stain(c, x0, y0, x1, y1, age, color="hot"):
    """Blood splashed on the face it hit, drawn over the animals: it stays a while after the jet, then fades."""
    if color == "stink":
        _stink(c, x1, y1, age)
        return
    if color != "blood" or not 0.55 < age < 3.4:
        return
    fade = 0.9 * (1 - clamp((age - 2.8) / 0.6))
    for (ox, oy, r) in ((0, 0, 17), (-16, 10, 11), (14, 12, 9), (6, -14, 8), (-10, -10, 7)):
        circle(c, x1 + ox, y1 + oy, r, SPRAY_COLORS["blood"][0], alpha=fade)


def _spray(c, x0, y0, x1, y1, age, color="hot"):
    """A jet of droplets arcing from (x0, y0) to (x1, y1): hot droplets with steam puffs where they land, or
    ("color": "blood") a red jet with a splat and no steam (the horned lizard)."""
    if age <= 0 or age > (4.5 if color in ("ink", "stink") else 3.4 if color == "blood" else DUR["spray"] + 0.6):
        return
    rng = random.Random(7)
    n = 80 if color == "stink" else 46                # a skunk's stream runs longer, so the hit is held on screen
    for i in range(n):
        born = i * 0.022
        u = (age - born) / 0.55
        if not 0 < u < 1:
            continue
        sx, sy = rng.uniform(-16, 16), rng.uniform(-16, 16)
        x = lerp(x0, x1, u) + sx * u
        y = lerp(y0, y1, u) - min(140, 0.22 * math.hypot(x1 - x0, y1 - y0)) * math.sin(math.pi * u) + sy * u
        col = SPRAY_COLORS.get(color, HOT)[i % 3]
        circle(c, x, y, (17 if color == "stink" else 12) * (1 - 0.5 * u) + 3, col, alpha=0.95)
    k = clamp((age - 0.45) / 1.2)
    if color == "ink":                                # a dark ink cloud spreads where it lands and stays a while
        k2 = clamp((age - 0.4) / 1.6)
        fade = 1 - clamp((age - 3.6) / 0.9)
        if k2 > 0:
            for j in range(10):
                a = j * 0.63
                circle(c, x1 + math.cos(a) * 150 * k2, y1 + math.sin(a) * 90 * k2, 60 + 110 * k2,
                       SPRAY_COLORS["ink"][j % 3], alpha=0.78 * (1 - 0.5 * k2) * fade)
        return
    if color == "blood":
        if 0 < k < 1:
            for j in range(6):
                a = j * 1.05
                circle(c, x1 + math.cos(a) * 46 * k, y1 + math.sin(a) * 30 * k, 18 * (1 - 0.4 * k),
                       SPRAY_COLORS["blood"][j % 3], alpha=0.9 * (1 - k))
        return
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
        circle(c, x, y, 26 + 6 * (1 - u), WATER, alpha=0.95 * fade)
    u = clamp(age / fly)
    if u < 1:                                               # the blob at the head
        hx = lerp(x0, x1, u)
        hy = lerp(y0, y1, u) - 34 * math.sin(math.pi * u)
        circle(c, hx, hy, 32 + 40 * u, WATER, alpha=0.97)
        circle(c, hx - 8, hy - 10, 7 + 9 * u, (1, 1, 1), alpha=0.75)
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
    """Lightning bolts crackling out of an actor, re-drawn every few frames. No white flash: on a big actor it lit
    up the whole picture, which steady.py rightly fails (owner 2026-12-28: no flashes)."""
    if p >= 1:
        return
    k = 1 - p
    glow(c, x, y, size * 0.8, BOLT, 0.35 * k * clamp(age / 0.25))
    seed = int(age * 14)
    c.save()
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    for j in range(9):
        ang = j * 2 * math.pi / 9 + seed * 0.4
        ln = size * (0.40 + 0.25 * ((j * 7 + seed) % 5) / 4) * (0.6 + 0.4 * k)   # short: never over Gus
        sx, sy = x + math.cos(ang) * size * 0.18, y + math.sin(ang) * size * 0.12
        c.set_source_rgba(1.0, 0.75, 0.1, 0.9 * k)
        _bolt(c, sx, sy, ang, ln, seed * 31 + j, 16)
        c.set_source_rgba(1, 1, 0.85, k)
        _bolt(c, sx, sy, ang, ln, seed * 31 + j, 6)
    c.restore()


def _ooze(c, x, y, size, age, dur, T):
    """White slime strands shooting out of both sides of an actor, then hanging and fading."""
    if age <= 0 or age > dur + 0.4:
        return
    u = clamp(age / 0.5)
    fade = 1 - clamp((age - dur) / 0.4)
    c.save()
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    for j in range(10):
        side = -1 if j % 2 else 1
        ang = (0.25 + 0.5 * (j // 2) / 4) * math.pi * (1 if j % 4 < 2 else -1) * 0.5
        ln = size * (0.45 + 0.06 * (j % 3)) * ease(u)
        x0, y0 = x + side * size * 0.18, y + (j // 2 - 2) * size * 0.05
        x1 = x0 + side * math.cos(ang) * ln
        y1 = y0 + math.sin(ang) * ln + 18 * math.sin(T * 3 + j) * u
        c.set_source_rgba(0.82, 0.95, 0.85, 0.85 * fade)
        c.set_line_width(14)
        c.move_to(x0, y0)
        c.curve_to(lerp(x0, x1, 0.4), y0 - 30 * side, lerp(x0, x1, 0.7), y1 + 20, x1, y1)
        c.stroke()
        circle(c, x1, y1, 16, GOO, alpha=0.9 * fade)
    c.restore()


def _goo(c, x, y, size, g, T, ink=False):
    """A white-green slime cloud of r = g x size round (x, y), with stringy threads, wobbling. ink: a dark ink
    cloud that billows and spreads instead."""
    if g <= 0.02:
        return
    R = size * g * 0.5
    rng = random.Random(5)
    if ink:
        for j in range(22):
            a = j * 2.4 + 0.25 * math.sin(T * 0.9 + j)
            d = R * (0.2 + 0.75 * rng.random())
            r = R * (0.28 + 0.22 * rng.random()) * (1 + 0.08 * math.sin(T * 1.7 + j))
            circle(c, x + math.cos(a) * d, y + math.sin(a) * d * 0.75, r, (0.10, 0.08, 0.14), alpha=0.42)
        return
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


def _cracks(c, x, y, size, k, seed):
    """Jagged cracks spreading from the hit point (the side facing left, where strikes come from). k: 0..2."""
    import random
    rnd = random.Random(seed)
    n = 3 if k <= 1 else 6
    grow = min(1.0, k) if k <= 1 else 1.0
    c.save()
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    ox, oy = x - size * 0.22, y + size * 0.02
    for i in range(n):
        reach = size * (0.40 if i < 3 else 0.55) * (grow if i < 3 else min(1.0, k - 1))
        ang = -1.3 + i * (2.6 / max(1, n - 1)) + rnd.uniform(-0.2, 0.2)
        pts, px, py = [(ox, oy)], ox, oy
        for sseg in range(4):
            step = reach / 4
            ang += rnd.uniform(-0.6, 0.6)
            px, py = px + math.cos(ang) * step, py + math.sin(ang) * step
            pts.append((px, py))
        for lw, col in ((size * 0.045, INK), (size * 0.014, (1, 1, 1))):
            c.set_line_width(lw)
            c.set_source_rgba(*col, 0.95)
            c.move_to(*pts[0])
            for q in pts[1:]:
                c.line_to(*q)
            c.stroke()
    c.restore()


def _bubbles(c, x, y, size, age, t_pop, T):
    """Cavitation: a cloud of bubbles boils up between the striker and the target, then they collapse at t_pop and
    each pop sends a little shock ring into the target."""
    if age < 0 or age > t_pop + 0.7:
        return
    for i in range(11):
        ang = i * 2.39
        r0 = size * (0.25 + 0.30 * ((i * 37) % 10) / 10)
        bx = x - size * 0.45 + math.cos(ang) * r0 * 0.7
        by = y + math.sin(ang) * r0 * 0.5 - 20 * math.sin(T * 3 + i)
        if age < t_pop:
            rad = size * (0.05 + 0.04 * (i % 3)) * ease_out(clamp(age / 0.35 - i * 0.03)) * (1 + 0.1 * math.sin(T * 9 + i))
            circle(c, bx, by, max(0.0, rad), (1, 1, 1), alpha=0.35, stroke=(1, 1, 1), lw=4)
        else:
            u = (age - t_pop) / 0.7
            rad = size * 0.07 * (1 - clamp(u * 3))
            if rad > 0:
                circle(c, bx, by, rad, (1, 1, 1), alpha=0.5)
            c.set_source_rgba(1, 1, 1, 0.8 * (1 - u))
            c.set_line_width(4)
            c.arc(bx, by, size * 0.04 + size * 0.18 * u, 0, 2 * math.pi)
            c.stroke()


def _body_pose(a, T, wet):
    """How the body bends this frame (on top of where the beats put it): breathing, the crouch before an action,
    squash on landing, the wobble of a hit, a flinch at a big moment, recoil while spraying, a shudder while it
    zaps, and its gait while it travels. Returns (dx, dy, rot, sx, sy)."""
    t, base, s = a.t_now, a.base, _seed(a)
    dx = dy = rot = 0.0
    sx = sy = 1.0
    if not a.moving and a.emoji[5:] not in LIVING:
        b = math.sin(T * 2.4 + s)
        sy, sx = sy * (1 + 0.03 * b), sx * (1 - 0.018 * b)
    if a.wind:
        k, ux, uy = a.wind
        sx, sy = sx * (1 + 0.16 * k), sy * (1 - 0.18 * k)
        dx, dy = dx - ux * 0.12 * base * k, dy - uy * 0.06 * base * k
        if abs(ux) > 0.2:
            rot -= math.copysign(0.14 * k, ux)
    if a.land_t is not None and 0 <= t - a.land_t < 0.7:
        e = math.exp(-6 * (t - a.land_t)) * math.cos(20 * (t - a.land_t))
        sx, sy = sx * (1 + 0.16 * e), sy * (1 - 0.20 * e)
    if a.hit_t is not None and 0 <= t - a.hit_t < 1.1:
        u = t - a.hit_t
        e = math.exp(-4.5 * u)
        sx, sy = sx * (1 - 0.24 * e * math.cos(24 * u)), sy * (1 + 0.20 * e * math.cos(24 * u))
        rot += 0.30 * e * math.sin(22 * u)
    if a.flinch_t is not None and 0 <= t - a.flinch_t < 0.9:
        u = t - a.flinch_t
        k = math.sin(math.pi * u / 0.9) * math.exp(-2 * u)
        fx_, fy_ = a.flinch_from
        d = math.hypot(a.x - fx_, a.y - fy_) or 1.0
        dx, dy = dx + (a.x - fx_) / d * 0.10 * base * k, dy + (a.y - fy_) / d * 0.05 * base * k
        sx, sy = sx * (1 + 0.08 * k), sy * (1 - 0.10 * k)
        rot += math.copysign(0.15 * k, a.x - fx_)
    if a.spraying:
        age, ux, uy = a.spraying
        k = (1 - age / SPRAY_KICK) * (0.5 + 0.5 * math.sin(age * 30))
        dx, dy = dx - ux * 0.07 * base * k, dy - uy * 0.07 * base * k
        sx, sy = sx * (1 + 0.08 * k), sy * (1 - 0.08 * k)
    if 0 <= a.zap < 1:
        j = math.sin(T * 48) * (1 - a.zap)
        sx, sy = sx * (1 + 0.09 * j), sy * (1 - 0.09 * j)
    if a.moving and a.step is not None:
        if wet:
            rot += 0.12 * math.sin(a.step * 0.6)
        else:
            dy -= abs(math.sin(a.step * 0.55)) * 0.07 * base
    return dx, dy, rot, sx, sy


TURNED = ("eel", "hagfish", "sea_cucumber", "horned_lizard", "coyote", "skunk", "mantis_shrimp", "ink_blob", "pufferfish",
          "fish", "crab", "dog", "toad", "seal", "snail", "beetle", "octopus")
TURNED = TURNED + tuple(k + "_l" for k in TURNED)
_PREV: dict = {}       # the actors one frame earlier (g_stage sets it): how fast each body moves, for stretch


def _actor(c, st, a, actors):
    host = actors.get(a.inside) if a.inside else None
    if host is not None and host.belly is None:
        return
    wet = st.sc.get("_theme") in UNDERWATER or bool(st.sc.get("water_y"))
    bob = 0.0 if (a.moving or st.sc.get("acting")) else 6 * math.sin(st.T * 2.2 + hash(a.id) % 7)
    pdx, pdy, prot, psx, psy = _body_pose(a, st.T, wet) if not SAFE else (0.0, 0.0, 0.0, 1.0, 1.0)
    x, y = a.x + a.dx + a.shake + a.ax + pdx, a.y + a.dy + bob + a.ay + pdy
    if host is not None:
        x += host.shake
    group = host.id if host is not None else (a.held_by or a.id)
    vis = 0.0 if (a.moving or a.dx or a.dy) else a.p
    r = a.size * 0.45
    pad = 0.35 * a.size * a.broken                                             # its broken halves lie apart
    LY.add(c, f"{a.id} {a.emoji}", "emoji", a.x + a.dx - r - pad, a.y + a.dy - r,
           a.x + a.dx + r + pad, a.y + a.dy + r, vis=vis, group=group)
    look = st.sc.get("_style")
    drawing = look == "sketch" and getattr(a, "drawn_in", False) and a.p < 1
    size = a.size * (back_out(a.p) if a.p < 1 and not drawing else 1.0)
    living = a.emoji[5:] in LIVING
    rot = a.rot + (0.0 if living else 0.04 * math.sin(st.T * 1.7 + len(a.id))) + prot
    stretch, ang = 0.0, 0.0
    b = _PREV.get(a.id)
    if b is not None and not SAFE and not a.inside:
        vx, vy = (a.x + a.dx + a.ax) - (b.x + b.dx + b.ax), (a.y + a.dy + a.ay) - (b.y + b.dy + b.ay)
        sp = math.hypot(vx, vy)
        if sp > 2:                                   # squash and stretch: a fast body stretches along its path
            stretch, ang = min(0.30, (sp - 2) / 60), math.atan2(vy, vx)
            rot += max(-0.22, min(0.22, vx / 120))   # and leans into it
        qdx, qdy, qrot, qsx, qsy = _body_pose(b, st.T - 1 / 30, wet)
        bx, by = b.x + b.dx + b.shake + b.ax + qdx, b.y + b.dy + b.ay + qdy
        limb = 0.0
        if living:                                 # their legs, tail and head moving count as acting
            kk = a.size / 360.0
            pa, pb = LIVING_PTS[a.emoji[5:]](a, st.T), LIVING_PTS[a.emoji[5:]](b, st.T - 1 / 30)
            limb = max(math.hypot(u[0] - v[0], u[1] - v[1]) for u, v in zip(pa, pb)) * kk
        ACT.note(a.id, limb + math.hypot(x - bx, y - bob - by) + a.size * 0.5 * (abs(psx - qsx) + abs(psy - qsy) + abs(prot - qrot)))

    def body():
        if a.emoji.startswith("draw:"):
            if a.emoji[5:] in TURNED and rot:          # these draw themselves upright: turn them here
                c.translate(x, y)
                c.rotate(rot)
                c.translate(-x, -y)
            DRAWN[a.emoji[5:]](c, x, y, size, rot, a, st.T)
        else:
            EM.draw(c, a.emoji, x, y, size, rot=rot, alpha=a.alpha)

    def broken_body():                               # cracks on top; broken: two halves fall apart, shards fly
        if a.broken <= 0:
            body()
        else:
            b = a.broken
            for side in (-1, 1):
                c.save()
                c.translate(x + side * 0.30 * size * b, y + 0.18 * size * b * b)
                c.rotate(side * 0.55 * b)
                c.translate(-x, -y)
                c.rectangle(x - size if side < 0 else x, y - size, size, 2 * size)
                c.clip()
                body()
                c.restore()
            for j in range(7):                       # shards
                ang = -2.6 + j * 0.75
                dist = size * (0.2 + 0.55 * b)
                sx_, sy_ = x + math.cos(ang) * dist, y + math.sin(ang) * dist + 0.4 * size * b * b
                c.save()
                c.translate(sx_, sy_)
                c.rotate(j + 6 * b)
                c.move_to(0, -size * 0.05)
                c.line_to(size * 0.04, size * 0.04)
                c.line_to(-size * 0.04, size * 0.03)
                c.close_path()
                c.set_source_rgba(0.85, 0.80, 0.95, max(0.0, 1 - b * 0.6))
                c.fill_preserve()
                c.set_source_rgba(*INK, max(0.0, 1 - b * 0.6))
                c.set_line_width(3)
                c.stroke()
                c.restore()
        if a.crack > 0 and a.broken < 0.2:
            _cracks(c, x, y, size, a.crack, _seed(a))

    def bent():                                      # the body squashes about its feet and stretches as it flies
        c.save()
        fy = y + size * 0.40
        c.translate(x, fy)
        c.scale(psx, psy)
        c.translate(-x, -fy)
        if stretch:
            c.translate(x, y)
            c.rotate(ang)
            c.scale(1 + stretch, 1 / (1 + stretch))
            c.rotate(-ang)
            c.translate(-x, -y)
        broken_body()
        c.restore()

    reach = a.size * 0.7
    if look == "paper":
        STY.sticker(c, bent, (x - reach, y - reach, x + reach, y + reach), st.T, seed=len(a.id))
    elif drawing:                                    # sketch: drawn in left to right by a hand with a marker
        edge = x - reach + 2 * reach * a.p
        c.save()
        c.rectangle(x - reach - 20, y - reach - 40, edge - (x - reach - 20), 2 * reach + 80)
        c.clip()
        body()
        c.restore()
        EM.draw(c, "✍️", edge + 30, y + reach * 0.35 * math.sin(a.p * math.pi * 6), 150, rot=0.2)
    else:
        bent()
    if a.belly and a.belly[3] > 0:
        bdx, bdy, br, bk = a.belly
        _belly(c, x + bdx * a.base, y + bdy * a.base, br * a.base, bk, st.T)
        for o in actors.values():                    # whatever is inside is drawn in the window, on top
            if o.inside == a.id:
                ox, oy = x + bdx * a.base, y + bdy * a.base
                if o.emoji.startswith("draw:"):            # a drawn animal in the x-ray window
                    c.save()
                    c.translate(ox + o.shake, oy + 4 * math.sin(st.T * 3))
                    c.rotate(0.2 * math.sin(st.T * 2.5))
                    DRAWN[o.emoji[5:]](c, 0, 0, o.size, 0.0, o, st.T)
                    c.restore()
                else:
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


def _long_body(c, x, y, size, a, T, top, belly, L=1.05, thick=0.11, wig=1.0, head=0.06):
    """A long wiggling body (head right) in the fish style: spine points, one outline, a soft top-to-belly gradient
    and a wet shine along the back. Returns (spine points, half-widths)."""
    Lp = size * L
    pts, ws = [], []
    for i in range(25):
        u = i / 24
        pts.append((x - Lp / 2 + Lp * u, y + wig * size * 0.07 * math.sin(u * 7 - T * 5) * (1 - u * 0.6)))
        ws.append(size * (0.012 + thick * min(1.0, u / 0.7) ** 0.7) * (1.0 if u < 0.9 else 1 - 0.35 * ((u - 0.9) / 0.1) ** 2))
    c.move_to(pts[0][0], pts[0][1] - ws[0])
    for (px, py), w in zip(pts[1:], ws[1:]):
        c.line_to(px, py - w)
    hx, hy = pts[-1]
    c.curve_to(hx + size * 0.09, hy - ws[-1], hx + size * 0.09, hy + ws[-1], hx, hy + ws[-1])
    for (px, py), w in reversed(list(zip(pts, ws))):
        c.line_to(px, py + w)
    c.close_path()
    _fill(c, None, a.alpha, OUT, (0, y - size * 0.14, 0, y + size * 0.14, top, belly))
    c.set_source_rgba(1, 1, 1, 0.35 * a.alpha)                  # the wet shine along the back
    c.set_line_width(size * 0.018)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.move_to(pts[4][0], pts[4][1] - ws[4] * 0.55)
    for (px, py), w in list(zip(pts, ws))[5:21]:
        c.line_to(px, py - w * 0.55)
    c.stroke()
    return pts, ws


def _eel(c, x, y, size, rot, a, T):
    """An electric eel (a knifefish, not a true eel), side-on facing right, drawn like the fish he liked: a very
    long, round, dark grey-brown body, a flat broad head with a big orange-yellow throat and belly up front, tiny
    eyes, a wide mouth, and one long ribbon fin running under the body to the tail tip that ripples as it swims (it
    has no tail fin or back fin). A row of power cells down its body lights up tail to head on "eyes" (charging) and
    blazes on "zap"."""
    al = a.alpha
    c.save()
    pts0 = []
    Lp = size * 1.3
    for i in range(25):                                         # the ribbon fin under the body, drawn first
        u = i / 24
        pts0.append((x - Lp / 2 + Lp * u, y + size * 0.07 * math.sin(u * 7 - T * 5) * (1 - u * 0.6)))
    c.move_to(pts0[0][0] - size * 0.03, pts0[0][1])
    for i in range(1, 21):
        px, py = pts0[i]
        u = i / 24
        c.line_to(px, py + size * (0.012 + 0.085 * min(1.0, u / 0.7) ** 0.7)
                  + size * (0.035 + 0.012 * math.sin(T * 14 - i * 1.1)) * min(1.0, 3 * u + 0.4)
                  * clamp((0.84 - u) * 6))
    c.line_to(pts0[20][0], pts0[20][1])
    c.close_path()
    _fill(c, (0.55, 0.40, 0.28), al, 5)
    pts, ws = _long_body(c, x, y, size, a, T, (0.24, 0.24, 0.22), (0.40, 0.33, 0.26), L=1.3, thick=0.085,
                         head=0.075)
    hx, hy = pts[-1]
    c.move_to(pts[14][0], pts[14][1] + ws[14])                  # orange-yellow throat and belly at the front
    c.curve_to(pts[18][0], pts[18][1] + ws[18] * 0.3, pts[21][0], pts[21][1] + ws[21] * 0.1,
               hx + size * 0.075, hy + ws[-1] * 0.3)
    c.line_to(hx, hy + ws[-1])
    for i in range(23, 13, -1):
        c.line_to(pts[i][0], pts[i][1] + ws[i])
    c.close_path()
    g = cairo.LinearGradient(0, hy, 0, hy + ws[-1])
    g.add_color_stop_rgba(0, 0.98, 0.62, 0.22, al)
    g.add_color_stop_rgba(1, 1.0, 0.84, 0.40, al)
    c.set_source(g)
    c.fill()
    n = 16
    for i in range(n):                                          # the power cells down the body
        px, py = pts[2 + i]
        lit = 0.15
        if a.glow >= 0:
            lit = clamp(a.glow * 1.6 * n - i)
        if a.zap >= 0:
            lit = 1.0
        c.save()
        c.translate(px, py + size * 0.012)
        _rr(c, -size * 0.019, -size * 0.03, size * 0.038, size * 0.06, size * 0.014)
        c.set_source_rgba(lerp(0.42, 1.0, lit), lerp(0.40, 0.95, lit), lerp(0.34, 0.35, lit), al)
        c.fill()
        c.restore()
        if lit > 0.5:
            glow(c, px, py, size * 0.08, BOLT, 0.35 * lit)
    c.move_to(hx + size * 0.075, hy + size * 0.022)             # the wide mouth
    c.curve_to(hx + size * 0.05, hy + size * 0.04, hx - size * 0.01, hy + size * 0.04, hx - size * 0.03, hy + size * 0.03)
    c.set_source_rgba(*INK, al)
    c.set_line_width(4)
    c.stroke()
    _eye(c, hx + size * 0.02, hy - size * 0.032, size * 0.03, al, look=(0.3, 0.0), blink=_blinking(a, T))
    c.restore()


def _hagfish(c, x, y, size, rot, a, T):
    """A hagfish, side-on facing right, drawn like the fish he liked: a long, soft, pinkish-grey, eel-shaped body
    with a wet shine, no jaws and no side fins, a low fin fold that wraps the tail into a flat paddle, a row of white
    slime pores along the side, two small pale eye spots under the skin, and four pairs of short feelers round a
    round mouth that wriggle as it searches."""
    al = a.alpha
    c.save()
    Lp = size * 1.1
    tx = x - Lp / 2
    ty = y + 1.3 * size * 0.07 * math.sin(-T * 5)
    c.move_to(tx + size * 0.24, ty - size * 0.02)               # the fin fold round the tail: a flat paddle
    c.curve_to(tx + size * 0.08, ty - size * 0.07, tx - size * 0.05, ty - size * 0.06, tx - size * 0.06, ty)
    c.curve_to(tx - size * 0.05, ty + size * 0.06, tx + size * 0.08, ty + size * 0.08, tx + size * 0.24, ty + size * 0.03)
    c.close_path()
    _fill(c, (0.86, 0.66, 0.66), al, 5)
    pts, ws = _long_body(c, x, y, size, a, T, (0.78, 0.52, 0.56), (0.96, 0.84, 0.80), L=1.1, thick=0.09, wig=1.3,
                         head=0.065)
    for i in range(4, 22, 2):                                   # the white slime pores
        px, py = pts[i]
        circle(c, px, py + ws[i] * 0.45, size * 0.012, (1, 1, 1), alpha=al, stroke=(0.62, 0.36, 0.40), lw=2)
    hx, hy = pts[-1]
    for k_ in range(4):                                         # four pairs of short feelers round the mouth
        ang = -0.75 + 0.5 * k_ + 0.15 * math.sin(T * 6 + k_ * 1.3)
        bx, by = hx + size * 0.075, hy + size * (k_ - 1.5) * 0.022
        ex, ey = bx + math.cos(ang) * size * 0.07, by + math.sin(ang) * size * 0.07
        c.move_to(bx, by)
        c.line_to(ex, ey)
        c.set_source_rgba(*INK, al)
        c.set_line_width(9)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.stroke_preserve()
        c.set_source_rgba(0.92, 0.70, 0.70, al)
        c.set_line_width(5)
        c.stroke()
    circle(c, hx + size * 0.075, hy + size * 0.012, size * 0.016, (0.40, 0.18, 0.22), alpha=al)   # round mouth
    circle(c, hx + size * 0.015, hy - size * 0.03, size * 0.016, (0.97, 0.90, 0.88), alpha=al,
           stroke=(0.62, 0.36, 0.40), lw=2)                     # a small pale eye spot under the skin
    circle(c, hx + size * 0.019, hy - size * 0.031, size * 0.007, (0.35, 0.22, 0.24), alpha=al)
    c.restore()



def _sea_cucumber(c, x, y, size, rot, a, T):
    """A sea cucumber: a fat, soft, brown sausage lying on the sea floor, covered in pale bumps, a ring of short
    frilly tentacles at its front (right) end. It squeezes (squeeze) and fires white sticky threads (ooze)."""
    c.save()
    L, Hh = size * 0.95, size * 0.30
    breathe = 1 + 0.03 * math.sin(T * 2.0)
    c.save()
    c.translate(x, y)
    c.scale(1.0, breathe)
    _rr(c, -L / 2, -Hh / 2, L, Hh, Hh / 2)
    g = cairo.LinearGradient(0, -Hh / 2, 0, Hh / 2)
    g.add_color_stop_rgba(0, 0.62, 0.40, 0.24, a.alpha)
    g.add_color_stop_rgba(1, 0.45, 0.27, 0.16, a.alpha)
    c.set_source(g)
    c.fill_preserve()
    c.set_source_rgba(*INK, a.alpha)
    c.set_line_width(7)
    c.stroke()
    rng = random.Random(11)
    for _ in range(16):                                     # bumps
        bx = rng.uniform(-L * 0.42, L * 0.36)
        by = rng.uniform(-Hh * 0.38, Hh * 0.05)
        circle(c, bx, by, size * rng.uniform(0.018, 0.03), (0.86, 0.70, 0.52), alpha=a.alpha)
    c.restore()
    hx = x + L / 2 - size * 0.02                            # frilly tentacles at the front end
    for k in range(5):
        ang = -0.9 + 0.45 * k + 0.12 * math.sin(T * 3 + k)
        tx, ty = hx + math.cos(ang) * size * 0.11, y + math.sin(ang) * size * 0.11
        c.set_source_rgba(0.92, 0.78, 0.55, a.alpha)
        c.set_line_width(9)
        c.move_to(hx, y)
        c.line_to(tx, ty)
        c.stroke()
        circle(c, tx, ty, size * 0.022, (0.98, 0.88, 0.70), alpha=a.alpha, stroke=INK, lw=3)
    c.restore()


def _tubes(c, x0, y0, b, age, dur, T):
    """Sea-cucumber tubes: white sticky strands shoot from (x0, y0) to actor b, then coil round it and stay."""
    u = ease(clamp(age / (dur * 0.5)))
    w = clamp((age - dur * 0.5) / (dur * 0.5))
    c.save()
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    for j in range(6):
        tx, ty = b.x + b.dx + (j - 2.5) * b.size * 0.08, b.y + b.dy + (j % 3 - 1) * b.size * 0.12
        ex, ey = lerp(x0, tx, u), lerp(y0, ty, u)
        c.set_source_rgba(0.98, 0.98, 0.94, 0.95)
        c.set_line_width(12)
        c.move_to(x0, y0 + (j - 2.5) * 6)
        c.curve_to(lerp(x0, ex, 0.4), y0 - 80 + 20 * math.sin(T * 3 + j), lerp(x0, ex, 0.7), ey + 50, ex, ey)
        c.stroke()
    c.restore()


def _tubewrap(c, b, w):
    """The tubes wrap round the attacker: sticky white bands loop over its body, one after another (drawn on top
    of it, so the wrap reads)."""
    c.save()
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    for k in range(4):
        v = clamp(w * 4 - k)
        if v <= 0:
            continue
        cy = b.y + b.dy + b.size * (-0.12 + 0.10 * k)
        rx, ry = b.size * 0.42, b.size * 0.10
        for lw, col in ((16, (0.35, 0.35, 0.32)), (11, (0.99, 0.99, 0.95))):
            c.save()
            c.translate(b.x + b.dx, cy)
            c.scale(1, ry / rx)
            c.set_line_width(lw)
            c.set_source_rgba(*col, 0.95)
            c.arc(0, 0, rx, 0.2 + k, 0.2 + k + 2 * math.pi * v * 0.95)
            c.restore()
            c.stroke()
    c.restore()



# Owner 2026-12-29 (round 3): "The first one ... looks like a drawn cartoon ... the animations are like shaking
# and trying to show as if they are moving, but it results in repetition." The horned lizard and the coyote are
# LIVING characters: they never scoot or wobble on the spot. They act in place with their own bodies (legs that
# step, a tail that sways, a head that looks round, push-ups, blinks, sniffs, panting), on a schedule that never
# repeats the same way, and their limb motion is what the acting gate measures (LIVING_PTS).
LIVING = ("horned_lizard", "coyote", "coyote_l")


def _hsh(*v):
    """A steady pseudo-random number in [0, 1) from integers (the same every frame, so motion is smooth)."""
    h = 2166136261
    for x in v:
        h = ((h ^ (int(x) & 0xffffffff)) * 16777619) & 0xffffffff
    return (h % 10007) / 10007.0


def _event(T, s, period, dur, salt=0):
    """Progress 0..1 of an occasional event (a blink, a push-up, a look), or -1. One per period, at a different
    moment of each period, and some periods skip it, so it never ticks like a clock."""
    n = int(T // period)
    for m in (n, n - 1):
        if _hsh(s, m, salt, 7) < 0.25:                       # a quarter of the periods: nothing happens
            continue
        start = m * period + _hsh(s, m, salt) * max(0.0, period - dur)
        if start <= T < start + dur:
            return (T - start) / dur
    return -1.0


def _bump(p):
    """0 -> 1 -> 0 over an event's progress (smooth); 0 outside it."""
    return 0.0 if p < 0 else math.sin(math.pi * p) ** 2


def _liz_geom(a, T):
    """Where the horned lizard's parts are this frame (units at size 360, facing right, centre of the body at 0,0,
    ground at y 68). Pure: the same (a, T) always gives the same pose."""
    s = _seed(a)
    t = a.t_now if a.t_now else T
    walk = a.moving and a.step is not None
    ph = (a.step or 0.0) * 0.9
    puff = ease(clamp(getattr(a, "puff", 0.0)))
    press = getattr(a, "press", 0.0)
    pu = _bump(_event(t, s, 2.9, 1.0, 1)) if not walk and press == 0 and puff < 0.5 else 0.0   # a push-up display
    nod = math.sin(math.pi * 4 * clamp((_event(t, s, 2.9, 1.0, 1)) if pu else 0.0)) * pu
    look = 0.20 * math.sin(t * 1.30 + s) + 0.12 * math.sin(t * 2.10 + 2 * s)        # it looks round, never a tick
    hit = (t - a.hit_t) if a.hit_t is not None else 9.0
    recoil = math.exp(-5 * hit) * math.sin(hit * 18) if 0 <= hit < 1.0 else 0.0
    spray = 0.0
    if a.spraying:
        age = a.spraying[0]
        spray = (1 - age / SPRAY_KICK) * (0.6 + 0.4 * math.sin(age * 28))
    tremble = press * 0.05 * math.sin(t * 46)
    head = -0.10 * pu - 0.22 * puff + look * (1 - puff) * (1 - press) - 0.10 * nod + tremble - 0.12 * spray + 0.25 * recoil
    lift = 16 * pu + 6 * puff                                  # the front of the body rises on its legs
    body_rot = -0.07 * pu - 0.04 * spray
    sx, sy = 1 + 0.28 * puff + 0.05 * press, 1 + 0.36 * puff + 0.07 * press + 0.025 * math.sin(t * 2.1 + s)
    sway = (0.55 if walk else 0.38) * math.sin(t * (2.6 if walk else 1.7) + s) + 0.25 * _bump(_event(t, s, 2.3, 0.5, 2))
    tail = []
    px, py, ang = -112 * sx, 14.0, math.pi + 0.08            # a short tail, as on the real lizard
    for i in range(4):
        ang += sway * (0.22 + 0.12 * i)
        ln = 30 - 3 * i
        px, py = px + math.cos(ang) * ln, py + math.sin(ang) * ln * 0.6
        tail.append((px, py))
    legs = []
    for j, (lx, side) in enumerate(((78, 1), (-70, 1), (88, -1), (-60, -1))):
        pair = 0 if j in (0, 3) else 1                          # diagonal pairs step together
        stp = math.sin(ph + pair * math.pi) if walk else 0.0
        up = max(0.0, math.sin(ph + pair * math.pi + math.pi / 2)) if walk else 0.0
        reach = 18 * stp + (8 * math.sin(t * 0.5 + j) if not walk else 0)
        front = lx > 0
        ext = (lift if front else 0) + (puff * 8)
        hip = (lx * sx, 18 - (lift * 0.8 if front else 0))
        knee = (lx * sx + (22 if front else -22) + reach * 0.5, 40 - ext * 0.3 - up * 10)
        foot = (lx * sx + (10 if front else -6) + reach, 68 - up * 14)
        legs.append((hip, knee, foot, side))
    blink = 1.0 if _event(t, s, 2.3, 0.16, 3) >= 0 else 0.0
    hx, hy = 122 * sx, -20 - lift * 0.7
    eye = (hx + 30 * math.cos(head) + 12 * math.sin(head), hy + 30 * math.sin(head) - 12 * math.cos(head))
    snout = (hx + 70 * math.cos(head), hy + 70 * math.sin(head))
    pts = [tail[-1], tail[2], eye, snout, (0, -60 * sy - lift * 0.5)] + [l[2] for l in legs]
    return dict(sx=sx, sy=sy, head=head, lift=lift, body_rot=body_rot, tail=tail, legs=legs, blink=blink, eye=eye,
                puff=puff, press=press, pts=pts, throat=0.5 + 0.5 * math.sin(t * 7.5 + s))


def _horned_lizard(c, x, y, size, rot, a, T):
    """A Texas horned lizard, side-on facing right, drawn like the fish he liked (owner 2026-12-29: "Look at how
    beautiful you designed the fishes ... Same thing you can do for the lizard"): one smooth silhouette with one
    outline (every part drawn outline first, fill second), soft gradient colour, and a big bright eye with a shine.
    True to the real animal (approved anatomy): a round, flat, toad-like body in sandy reddish tan, a pale stripe
    down the back with dark blotches edged in cream, a row of fringe spikes along the side above a white side line,
    a SHORT tapering tail, a broad blunt head crowned with horns (the two big ones at the back), dark lines from the
    eye to the horns, and four stocky clawed legs. It steps, sways its tail, looks round, does push-ups, blinks,
    pumps its throat, puffs up ("puff"), strains and reddens under pressure ("squeeze"), and its eyes burst."""
    g = _liz_geom(a, T)
    k = size / 360.0
    al = a.alpha
    sand, dark, belly = (0.84, 0.58, 0.36), (0.42, 0.25, 0.15), (0.97, 0.88, 0.68)
    LW = 12
    c.save()
    c.translate(x, y)
    c.scale(k, k)
    c.save()                                                   # a soft shadow on the ground
    c.translate(0, 72)
    c.scale(1.0, 0.16)
    c.arc(0, 0, 150 * g["sx"], 0, 2 * math.pi)
    c.set_source_rgba(0, 0, 0, 0.16 * al)
    c.fill()
    c.restore()
    c.translate(-60, 68)                                       # pivot on the back legs for the push-up
    c.rotate(g["body_rot"])
    c.translate(60, -68)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    sx, sy = g["sx"], g["sy"]
    lift = g["lift"]

    def legs(side, outline, shade):
        col = tuple(v * shade for v in sand)
        for hip, knee, foot, sd in g["legs"]:
            if sd != side:
                continue
            for (p0, p1, w) in ((hip, knee, 26), (knee, foot, 17)):
                c.set_line_width(w + (LW if outline else 0))
                c.set_source_rgba(*(INK if outline else col), al)
                c.move_to(*p0)
                c.line_to(*p1)
                c.stroke()
            if outline:
                c.set_line_width(4)
                for tdx in (-8, 0, 8):                         # claws
                    c.move_to(foot[0] + tdx * 0.5, foot[1] + 4)
                    c.line_to(foot[0] + tdx + 10, foot[1] + 9)
                    c.stroke()

    def tail_path():
        pts = g["tail"]
        bx0, by0 = -104 * sx, 12
        c.move_to(bx0, by0 - 22)
        for i, (px, py) in enumerate(pts):
            c.line_to(px, py - (17 - 4 * i))
        tip = pts[-1]
        c.line_to(tip[0] - 5, tip[1])
        for i, (px, py) in reversed(list(enumerate(pts))):
            c.line_to(px, py + (17 - 4 * i))
        c.line_to(bx0, by0 + 24)
        c.close_path()

    def body_path():
        c.save()
        c.translate(0, -lift * 0.4)
        c.scale(sx, sy)
        c.move_to(-118, 10)
        c.curve_to(-118, -64, 60, -80, 118, -26)
        c.curve_to(134, -4, 118, 42, 50, 46)
        c.curve_to(-20, 52, -116, 48, -118, 10)
        c.close_path()
        c.restore()

    hx, hy = 122 * sx, -20 - lift * 0.7

    def head_path():
        c.save()
        c.translate(hx, hy)
        c.rotate(g["head"])
        c.move_to(-22, -26)                                    # a broad, flat, wedge-shaped head, blunt snout
        c.curve_to(8, -38, 46, -24, 66, -6)
        c.curve_to(76, 2, 74, 14, 62, 18)
        c.curve_to(36, 26, 0, 28, -22, 18)
        c.close_path()
        c.restore()

    def horns(outline):
        c.save()
        c.translate(hx, hy)
        c.rotate(g["head"])
        for (bx, by, ang, ln, w) in ((-14, -22, -2.45, 52, 9), (-2, -28, -2.15, 58, 9),
                                     (16, -30, -1.75, 26, 6), (30, -26, -1.45, 18, 5),
                                     (-18, 6, -2.95, 30, 6), (-14, 16, 2.9, 24, 5)):
            tx, ty = bx + math.cos(ang) * ln, by + math.sin(ang) * ln
            c.move_to(bx - math.sin(ang) * w, by + math.cos(ang) * w)
            c.line_to(tx, ty)
            c.line_to(bx + math.sin(ang) * w, by - math.cos(ang) * w)
            c.close_path()
            if outline:
                c.set_source_rgba(*INK, al)
                c.set_line_width(7)
                c.stroke()
            else:
                hg = cairo.LinearGradient(bx, by, tx, ty)
                hg.add_color_stop_rgba(0, 0.70, 0.50, 0.30, al)
                hg.add_color_stop_rgba(1, 0.95, 0.86, 0.66, al)
                c.set_source(hg)
                c.fill()
        c.restore()

    def fringe(outline):
        c.save()
        c.translate(0, -lift * 0.4)
        c.scale(sx, sy)
        for i in range(11):                                    # a row of fringe spikes along the side
            u = -0.92 + 1.84 * i / 10
            bx = u * 112
            by = 34 + 12 * (1 - u * u)
            sp = 22 + 10 * g["puff"]
            c.move_to(bx - 8, by - 8)
            c.line_to(bx - 10, by + sp)
            c.line_to(bx + 8, by - 8)
            c.close_path()
            if outline:
                c.set_source_rgba(*INK, al)
                c.set_line_width(6)
                c.stroke()
            else:
                c.set_source_rgba(0.80, 0.58, 0.38, al)
                c.fill()
        c.restore()

    legs(-1, True, 0.78)                                       # far legs behind, outline then fill
    legs(-1, False, 0.78)
    horns(True)
    for f_ in (fringe, ):
        f_(True)
    for p_ in (tail_path, body_path, head_path):               # one outline round tail, body and head
        p_()
        c.set_source_rgba(*INK, al)
        c.set_line_width(LW)
        c.stroke()
    legs(1, True, 1.0)
    horns(False)
    fringe(False)
    bodyg = cairo.LinearGradient(0, -78, 0, 50)
    bodyg.add_color_stop_rgba(0, *sand, al)
    bodyg.add_color_stop_rgba(0.6, 0.91, 0.71, 0.48, al)
    bodyg.add_color_stop_rgba(1, *belly, al)
    tail_path()
    c.set_source(bodyg)
    c.fill()
    for i, (px, py) in enumerate(g["tail"][:3]):               # soft tail bands
        c.move_to(px, py - (12 - 3 * i))
        c.line_to(px, py + (12 - 3 * i))
        c.set_source_rgba(*dark, 0.8 * al)
        c.set_line_width(6)
        c.stroke()
    body_path()
    c.set_source(bodyg)
    c.fill()
    c.save()                                                   # the back pattern
    c.translate(0, -lift * 0.4)
    c.scale(sx, sy)
    c.move_to(-100, 24)                                        # the white side line with black dots
    c.curve_to(-40, 34, 40, 32, 110, 14)
    c.set_source_rgba(0.99, 0.97, 0.92, al)
    c.set_line_width(8)
    c.stroke()
    for i in range(6):
        u = -0.75 + i * 0.3
        circle(c, u * 110, 30 - 6 * u * u, 4, INK, alpha=al)
    c.move_to(-96, -28)                                        # pale stripe down the middle of the back
    c.curve_to(-30, -52, 50, -52, 100, -24)
    c.set_source_rgba(0.99, 0.92, 0.76, al)
    c.set_line_width(9)
    c.stroke()
    for (bx, by, r) in ((-74, -32, 11), (-32, -46, 12), (14, -50, 12), (58, -40, 10),
                        (-52, -12, 8), (-8, -22, 9), (36, -20, 8)):
        c.save()                                               # dark blotches edged in cream
        c.translate(bx, by)
        c.scale(1.25, 0.8)
        c.arc(0, 0, r + 4, 0, 2 * math.pi)
        c.set_source_rgba(0.99, 0.94, 0.80, al)
        c.fill()
        c.arc(0, 0, r, 0, 2 * math.pi)
        c.set_source_rgba(*dark, al)
        c.fill()
        c.restore()
    c.restore()
    legs(1, False, 1.0)
    c.save()                                                   # the head turns on the neck
    c.translate(hx, hy)
    c.rotate(g["head"])
    red = clamp(g["press"] * 1.2 + (0.6 if a.glow >= 0 else 0.0))   # blood fills the head under pressure
    hg = cairo.LinearGradient(0, -36, 0, 28)
    hg.add_color_stop_rgba(0, lerp(0.90, 0.86, red), lerp(0.68, 0.30, red), lerp(0.46, 0.26, red), al)
    hg.add_color_stop_rgba(1, lerp(0.98, 0.90, red), lerp(0.88, 0.40, red), lerp(0.70, 0.34, red), al)
    c.restore()
    head_path()
    c.save()
    c.translate(hx, hy)
    c.rotate(g["head"])
    c.set_source(hg)
    c.fill()
    th = 5 + 6 * g["throat"]                                   # the throat pumps as it breathes
    c.move_to(-4, 22)
    c.curve_to(16, 26 + th, 40, 26 + th, 56, 20)
    c.set_source_rgba(*belly, al)
    c.set_line_width(6)
    c.stroke()
    c.set_source_rgba(*INK, al)
    c.set_line_width(4)                                        # mouth
    c.move_to(68, 8)
    c.curve_to(52, 12, 32, 14, 14, 12)
    c.stroke()
    ex, ey = 26, -10
    c.set_source_rgba(*dark, al)                                # dark lines from the eye to the horns
    c.set_line_width(5)
    for (dx_, dy_) in ((-32, -14), (-28, 6), (-6, -22)):
        c.move_to(ex, ey)
        c.line_to(ex + dx_, ey + dy_)
        c.stroke()
    bulge = 1 + 0.25 * g["press"]
    blink = g["blink"] and a.glow < 0 and g["press"] == 0
    _eye(c, ex, ey, 17 * bulge, al, look=(0.3, 0.0), blink=blink, iris=(0.90, 0.66, 0.24))
    c.set_source_rgba(*INK, al)                                 # brow ridge
    c.set_line_width(5)
    c.move_to(ex - 16, ey - 15 - 4 * g["press"])
    c.line_to(ex + 14, ey - 18)
    c.stroke()
    if a.glow >= 0:                                             # "eyes": the eyelid vessels swell and burst
        gl = a.glow
        for ring in range(3):
            phs = (gl * 3 + ring * 0.33) % 1.0
            c.set_source_rgba(0.88, 0.08, 0.12, 0.9 * (1 - phs))
            c.set_line_width(5)
            c.arc(ex, ey, 18 + 40 * phs, 0, 2 * math.pi)
            c.stroke()
        if gl > 0.6:
            for d_ in range(5):
                ang = -1.9 + d_ * 0.5
                rr = 20 + 60 * (gl - 0.6) / 0.4
                circle(c, ex + math.cos(ang) * rr, ey + math.sin(ang) * rr, 6, (0.86, 0.08, 0.12), alpha=al)
    c.restore()
    c.restore()



def _coy_geom(a, T):
    """Where the coyote's parts are this frame (units at size 360, facing left, ground at y 120)."""
    s = _seed(a)
    t = a.t_now if a.t_now else T
    walk = a.moving and a.step is not None
    ph = (a.step or 0.0) * 1.1
    hurt_t = max([v for v in (a.hit_t, a.flinch_t) if v is not None and v <= t] or [-9.0])
    hurt = t - hurt_t
    shake = math.exp(-2.2 * hurt) * math.sin(hurt * 26) if 0 <= hurt < 1.8 else 0.0     # it shakes its head
    yuck = 1.0 if 0 <= hurt < 99 and hurt_t > -9 else 0.0
    sniff = _event(t, s, 2.6, 1.0, 4) if not walk and not yuck else -1.0
    sn = _bump(sniff)
    pant = 0.5 + 0.5 * math.sin(t * 9 + s) if not sn else 0.0
    head = -0.30 * sn + 0.08 * math.sin(t * 0.8 + s) + 0.42 * shake + (0.10 * math.sin(ph) if walk else 0)
    snout_twitch = 3 * math.sin(t * 40) * sn
    wag = (0.10 if yuck else 0.35) * math.sin(t * (6 if not yuck else 2) + s)
    tail_base = -0.2 if not yuck else 0.9                       # tucked once it's had a face full
    ears = 0.35 * _bump(_event(t, s, 1.9, 0.35, 5)) + (0.5 if yuck else 0)
    legs = []
    for j, (lx, pair, side) in enumerate(((-85, 0, 1), (75, 1, 1), (-60, 1, -1), (100, 0, -1))):
        sw = math.sin(ph + pair * math.pi) if walk else 0.0
        up = max(0.0, math.sin(ph + pair * math.pi + math.pi / 2)) if walk else 0.0
        shift = 6 * math.sin(t * 0.6 + s) if not walk else 0.0      # weight shifts from foot to foot
        hip = (lx, -4)
        if lx > 0:                                              # hind leg: knee forward, hock back
            knee = (lx - 20 + 14 * sw, 52 - 8 * up)
            hock = (lx + 16 + 18 * sw, 88 - 14 * up)
        else:                                                   # foreleg: nearly straight
            knee = (lx + 2 + 12 * sw, 62 - 10 * up)
            hock = (lx + 0 + 22 * sw, 96 - 14 * up)
        foot = (lx + 4 + 30 * sw + shift, 120 - 16 * up)
        legs.append((hip, knee, hock, foot, side))
    bob = -abs(math.sin(ph)) * 8 if walk else 2 * math.sin(t * 9 + s) * pant
    pts = [(-150 + 60 * math.cos(head), -60 + 60 * math.sin(head)), (190, -10 + 60 * math.sin(tail_base + wag))]
    pts += [l[3] for l in legs]
    return dict(head=head, sn=sn, snout=snout_twitch, pant=pant, wag=wag, tail_base=tail_base, ears=ears, legs=legs,
                bob=bob, yuck=yuck, shake=shake, pts=pts, blink=_event(t, s, 2.7, 0.15, 6) >= 0)




# ---------------------------------------------------------------- drawn animals (owner 2026-12-29, round 4)
# "The wolf doesn't look like a wolf at all ... I asked you to refer the previous ones": every animal is drawn in
# the style of the ones he liked (the shark, archerfish, eel, mantis shrimp): one clean bold silhouette, a thick ink
# outline, flat colour with a soft gradient, a big bright eye with a highlight, and parts that move on their own.
# No emoji stickers next to drawn animals. A kind ending in "_l" faces left (mirrored).
OUT = 7


def _eye(c, x, y, r, al, look=(0.25, 0.0), blink=False, iris=None):
    if blink:
        c.set_source_rgba(*INK, al)
        c.set_line_width(max(3, r * 0.35))
        c.move_to(x - r, y)
        c.curve_to(x - r * 0.4, y + r * 0.5, x + r * 0.4, y + r * 0.5, x + r, y)
        c.stroke()
        return
    circle(c, x, y, r, (1, 1, 1), alpha=al, stroke=INK, lw=max(3, r * 0.28))
    px, py = x + look[0] * r, y + look[1] * r
    if iris:
        circle(c, px, py, r * 0.62, iris, alpha=al)
    circle(c, px, py, r * 0.42, INK, alpha=al)
    circle(c, px + r * 0.18, py - r * 0.22, r * 0.16, (1, 1, 1), alpha=al)


def _fill(c, col, al, lw=OUT, grad=None):
    if grad:
        x0, y0, x1, y1, top, bot = grad
        g = cairo.LinearGradient(x0, y0, x1, y1)
        g.add_color_stop_rgba(0, *top, al)
        g.add_color_stop_rgba(1, *bot, al)
        c.set_source(g)
    else:
        c.set_source_rgba(*col, al)
    c.fill_preserve()
    c.set_source_rgba(*INK, al)
    c.set_line_width(lw)
    c.stroke()


def _blinking(a, T, salt=9):
    t = a.t_now if a.t_now else T
    return _event(t, _seed(a), 2.6, 0.15, salt) >= 0


def _coyote(c, x, y, size, rot, a, T):
    """A coyote, side view facing left, drawn as one appealing cartoon character (owner 2026-12-29: "A proper
    animated coyote"): every part is drawn twice, outline first and fill second, so the head, neck, chest, belly,
    shoulders, thighs, legs and tail read as ONE body with one outline. A big expressive head with a short rounded
    muzzle, a fluffy cheek ruff, tall ears and a big amber eye with a brow; a thick neck flowing into the shoulders; a
    deep chest and tucked belly; legs that grow out of the shoulder and the thigh and bend at real joints; a thick
    fluffy tail with a black tip carried low. Real coyote colours: a grizzled grey back over tawny sides, white
    throat, belly and lips, cinnamon legs. It trots, sniffs, pants, flicks its ears and wags; after a face full of
    something it shakes its head, screws its eyes shut, sticks its tongue out and tucks its tail."""
    g = _coy_geom(a, T)
    k = size / 360.0
    al = a.alpha
    tawny, grey, white, cinna = (0.84, 0.66, 0.45), (0.62, 0.58, 0.54), (0.98, 0.95, 0.89), (0.80, 0.52, 0.31)
    LW = 13                                                    # the outline, twice the stroke that shows
    c.save()
    c.translate(x, y)
    c.scale(k, k)
    c.save()                                                   # a soft shadow on the ground
    c.translate(0, 126)
    c.scale(1.0, 0.14)
    c.arc(0, 0, 165, 0, 2 * math.pi)
    c.set_source_rgba(0, 0, 0, 0.16 * al)
    c.fill()
    c.restore()
    c.translate(0, g["bob"])
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)

    def blob(cx, cy, rx, ry, ang=0.0):
        c.save()
        c.translate(cx, cy)
        c.rotate(ang)
        c.scale(rx, ry)
        c.arc(0, 0, 1, 0, 2 * math.pi)
        c.restore()

    def leg_shapes(hip, knee, hock, foot, hind):
        """The leg as (kind, data): a shoulder or thigh blob that is part of the body, then tapering segments."""
        out = [("blob", (hip[0] + (6 if hind else 0), hip[1] + 6, 40 if hind else 32, 46 if hind else 40, 0.15 if hind else -0.1))]
        out += [("seg", (hip, knee, 30 if hind else 24)), ("seg", (knee, hock, 17)), ("seg", (hock, foot, 14)),
                ("paw", foot)]
        return out

    def draw_shapes(shapes, fill_col, outline):
        for kind_, d in shapes:
            if kind_ == "blob":
                blob(*d)
                if outline:
                    c.set_source_rgba(*INK, al)
                    c.set_line_width(LW)
                    c.stroke()
                else:
                    c.set_source_rgba(*fill_col, al)
                    c.fill()
            elif kind_ == "seg":
                p0, p1, w = d
                c.set_line_width(w + (LW if outline else 0))
                c.set_source_rgba(*(INK if outline else fill_col), al)
                c.move_to(*p0)
                c.line_to(*p1)
                c.stroke()
            elif kind_ == "paw":
                fx_, fy_ = d
                blob(fx_ - 6, fy_ - 2, 15, 9)
                if outline:
                    c.set_source_rgba(*INK, al)
                    c.set_line_width(LW * 0.7)
                    c.stroke()
                else:
                    c.set_source_rgba(0.36, 0.26, 0.20, al)
                    c.fill()

    far = [s_ for hip, knee, hock, foot, side in g["legs"] if side < 0
           for s_ in leg_shapes(hip, knee, hock, foot, hip[0] > 0)]
    near = [s_ for hip, knee, hock, foot, side in g["legs"] if side > 0
            for s_ in leg_shapes(hip, knee, hock, foot, hip[0] > 0)]
    farcol = tuple(v * 0.74 for v in cinna)
    draw_shapes(far, farcol, True)                             # the far legs, a shade darker, behind
    draw_shapes(far, farcol, False)

    tail_ang = 1.0 + g["tail_base"] * 0.45 + g["wag"] * 0.5

    def tail_path():
        c.save()
        c.translate(112, -30)
        c.rotate(tail_ang)
        for i in range(6):                                     # a fluffy tail: overlapping puffs
            u = i / 5
            blob(18 + 92 * u, 6 + 4 * math.sin(u * 3), 26 + 8 * math.sin(math.pi * u) - 4 * u, 22 + 6 * math.sin(math.pi * u))
            c.new_sub_path()
        c.restore()

    def body_path():
        c.move_to(-112, -64)                                   # back of the neck, back, rump, belly, chest
        c.curve_to(-90, -62, -60, -52, -30, -50)
        c.curve_to(20, -50, 70, -60, 106, -48)
        c.curve_to(140, -36, 146, 0, 128, 18)
        c.curve_to(110, 32, 84, 20, 60, 12)
        c.curve_to(30, 6, 0, 18, -40, 32)
        c.curve_to(-80, 46, -118, 34, -126, 8)
        c.curve_to(-132, -16, -142, -40, -150, -58)
        c.close_path()

    neck_ang = g["head"] * 0.5

    def neck_path():
        c.save()
        c.translate(-122, -52)
        c.rotate(neck_ang)
        c.move_to(30, -10)
        c.curve_to(14, -46, -16, -64, -40, -62)
        c.curve_to(-58, -40, -50, 0, -24, 26)
        c.curve_to(0, 34, 26, 20, 30, -10)
        c.close_path()
        c.restore()

    HX, HY = -150, -98                                         # the head's pivot (top of the neck)
    sn = g["snout"]
    opn = 8 * g["pant"] + (12 if g["yuck"] else 0)

    def head_xf():
        c.translate(HX, HY)
        c.rotate(g["head"])

    def ears_path(j):
        c.save()
        head_xf()
        ex_, tilt = ((20, 0.18), (-2, -0.02))[j]
        c.translate(ex_, -34)
        c.rotate(tilt + g["ears"] * (0.8 if j else 0.5))
        c.move_to(-19, 8)
        c.curve_to(-16, -28, -6, -58, 2, -70)
        c.curve_to(12, -58, 22, -28, 21, 8)
        c.close_path()
        c.restore()

    def head_path():
        c.save()
        head_xf()
        c.move_to(40, -6)                                      # a big round skull
        c.curve_to(44, -50, 0, -62, -26, -44)
        c.curve_to(-40, -34, -52, -22, -66 + sn, -14)          # a short, rounded muzzle
        c.curve_to(-84 + sn, -8, -86 + sn, 12, -70 + sn, 16)
        c.curve_to(-50, 22, -26, 28, -4, 28)
        for i in range(4):                                     # fluffy cheek ruff
            c.line_to(8 + i * 9, 30 - i * 8 + (8 if i % 2 else 0))
        c.curve_to(48, 12, 44, 4, 40, -6)
        c.close_path()
        c.restore()

    # outline pass, then fill pass: one silhouette
    for f_ in (lambda: ears_path(1), tail_path, neck_path, body_path, lambda: ears_path(0), head_path):
        f_()
        c.set_source_rgba(*INK, al)
        c.set_line_width(LW)
        c.stroke()
    draw_shapes(near, cinna, True)
    ears_path(1)
    c.set_source_rgba(*tuple(v * 0.8 for v in cinna), al)
    c.fill()
    c.save()                                                   # the tail: grey at the base, black at the tip
    c.translate(112, -30)
    c.rotate(tail_ang)
    gr = cairo.LinearGradient(0, 0, 135, 0)
    gr.add_color_stop_rgba(0, *grey, al)
    gr.add_color_stop_rgba(0.55, *tawny, al)
    gr.add_color_stop_rgba(0.78, (0.40, 0.33, 0.27)[0], 0.33, 0.27, al)
    gr.add_color_stop_rgba(0.86, 0.12, 0.10, 0.10, al)
    gr.add_color_stop_rgba(1, 0.12, 0.10, 0.10, al)
    c.restore()
    tail_path()
    c.save()
    c.translate(112, -30)
    c.rotate(tail_ang)
    c.set_source(gr)
    c.fill()
    c.restore()
    draw_shapes(near, cinna, False)
    body_g = cairo.LinearGradient(0, -64, 0, 40)
    body_g.add_color_stop_rgba(0, *grey, al)
    body_g.add_color_stop_rgba(0.55, *tawny, al)
    body_g.add_color_stop_rgba(1, *tawny, al)
    neck_path()
    c.set_source(body_g)
    c.fill()
    body_path()
    c.set_source(body_g)
    c.fill()
    for hip, knee, hock, foot, side in g["legs"]:              # the near shoulder and thigh, in the body colour
        if side > 0:
            blob(hip[0] + (6 if hip[0] > 0 else 0), hip[1] + 2, 36 if hip[0] > 0 else 28, 34 if hip[0] > 0 else 30,
                 0.15 if hip[0] > 0 else -0.1)
            c.set_source(body_g)
            c.fill()
    c.move_to(-118, 24)                                        # white chest and belly
    c.curve_to(-90, 40, -50, 34, -10, 22)
    c.curve_to(-50, 44, -96, 46, -118, 24)
    c.set_source_rgba(*white, al)
    c.fill()
    c.save()                                                   # white throat and chest tuft
    c.translate(-122, -52)
    c.rotate(neck_ang)
    c.move_to(-38, -40)
    c.curve_to(-44, -10, -36, 12, -18, 26)
    for i in range(3):
        c.line_to(-14 - i * 6, 26 + (6 if i % 2 == 0 else 0))
    c.curve_to(-30, 12, -36, -10, -38, -40)
    c.set_source_rgba(*white, al)
    c.fill()
    c.restore()
    c.set_source_rgba(0.34, 0.31, 0.30, al)                    # grizzled black-tipped guard hairs on the back
    c.set_line_width(3.5)
    for i in range(9):
        bx = -40 + i * 18
        by = -50 - 3 * math.sin(i * 0.5) - (4 if i > 6 else 0)
        c.move_to(bx, by)
        c.line_to(bx + 5, by + 7)
        c.stroke()
    ears_path(0)
    c.set_source_rgba(*cinna, al)
    c.fill()
    c.save()                                                   # the inner ears
    head_xf()
    for j, (ex_, tilt) in enumerate(((20, 0.18),)):
        c.translate(ex_, -34)
        c.rotate(tilt + g["ears"] * 0.5)
        c.move_to(-8, 2)
        c.curve_to(-6, -22, -1, -40, 2, -48)
        c.curve_to(6, -40, 11, -22, 11, 2)
        c.close_path()
        c.set_source_rgba(0.99, 0.90, 0.84, al)
        c.fill()
    c.restore()
    head_path()
    hg = cairo.LinearGradient(0, HY - 60, 0, HY + 30)
    hg.add_color_stop_rgba(0, *tawny, al)
    hg.add_color_stop_rgba(1, *cinna, al)
    c.set_source(hg)
    c.fill()
    c.save()                                                   # the face
    head_xf()
    c.move_to(-40, -26)                                        # pale mask round the eye
    c.curve_to(-20, -44, 8, -34, 4, -12)
    c.curve_to(-10, -2, -34, -8, -40, -26)
    c.set_source_rgba(0.97, 0.88, 0.74, al)
    c.fill()
    c.move_to(-72 + sn, 12)                                    # white muzzle and lips, edged in black
    c.curve_to(-50, 16 + opn, -14, 30, 10, 22)
    c.curve_to(-16, 40 + opn * 0.5, -56, 34 + opn, -72 + sn, 12)
    c.set_source_rgba(*white, al)
    c.fill_preserve()
    c.set_source_rgba(*INK, al)
    c.set_line_width(5)
    c.stroke()
    if opn > 2:                                                # tongue: panting, or out in disgust
        tl = 8 + 1.3 * opn
        c.move_to(-58, 18)
        c.curve_to(-64, 20 + tl, -42, 24 + tl, -40, 20)
        _fill(c, (0.94, 0.47, 0.54), al, 3)
    blob(-80 + sn, -2, 11, 9)                                  # big black nose
    c.set_source_rgba(0.08, 0.07, 0.07, al)
    c.fill()
    circle(c, -83 + sn, -5, 3, (1, 1, 1), alpha=0.6 * al)
    ex, ey = -14, -24
    shut = (g["yuck"] and abs(g["shake"]) > 0.05) or g["blink"]
    if shut:
        c.set_source_rgba(*INK, al)
        c.set_line_width(5)
        c.move_to(ex - 13, ey - 4)
        c.line_to(ex, ey + 4)
        c.line_to(ex + 13, ey - 4)
        c.stroke()
    else:                                                      # a big amber eye with a shine
        _eye(c, ex, ey, 19, al, look=(-0.35, 0.05), iris=(0.97, 0.72, 0.22))   # the fish-style eye he liked
    brow = -5 if g["yuck"] else (4 * g["sn"])                  # an expressive brow: curious, or scrunched
    c.set_source_rgba(*INK, al)
    c.set_line_width(6)
    c.move_to(ex - 18, ey - 16 + brow)
    c.curve_to(ex - 8, ey - 23, ex + 8, ey - 23, ex + 17, ey - 15 - brow)
    c.stroke()
    c.restore()
    c.restore()



def _pufferfish(c, x, y, size, rot, a, T):
    """A pufferfish facing right: a round yellow-tan body with brown spots, a pale belly, small fins that whirr,
    a little pursed mouth and big worried eyes. When it swells (squeeze, or a bigger size) the spines stand up."""
    k = size / 360.0
    al = a.alpha
    t = a.t_now or T
    puffed = clamp((a.size / a.base - 1) / 0.25) if a.base else 0.0
    puffed = max(puffed, getattr(a, "press", 0.0))
    c.save()
    c.translate(x, y)
    c.scale(k, k)
    r = 120 * (1 + 0.15 * puffed)
    tw = 0.35 * math.sin(t * 9)                                # tail fin flicks
    c.save()
    c.translate(-r * 0.92, 0)
    c.rotate(tw)
    c.move_to(0, 0)
    c.curve_to(-40, -40, -70, -46, -76, -30)
    c.line_to(-60, 0)
    c.line_to(-76, 30)
    c.curve_to(-70, 46, -40, 40, 0, 0)
    _fill(c, (0.93, 0.72, 0.30), al, 6)
    c.restore()
    for i in range(18):                                        # spines (stand up when puffed)
        ang = i * 2 * math.pi / 18
        ln = 10 + 30 * puffed
        bx, by = math.cos(ang) * r * 0.96, math.sin(ang) * r * 0.96
        tx, ty = math.cos(ang) * (r + ln), math.sin(ang) * (r + ln)
        c.move_to(bx - math.sin(ang) * 8, by + math.cos(ang) * 8)
        c.line_to(tx, ty)
        c.line_to(bx + math.sin(ang) * 8, by - math.cos(ang) * 8)
        c.close_path()
        _fill(c, (0.85, 0.66, 0.30), al, 3)
    c.save()
    c.scale(1.08 - 0.08 * puffed, 1.0)
    c.arc(0, 0, r, 0, 2 * math.pi)
    _fill(c, None, al, OUT, (0, -r, 0, r, (0.95, 0.80, 0.36), (0.99, 0.95, 0.82)))
    c.restore()
    for (sx_, sy_, sr) in ((-50, -50, 10), (-10, -70, 8), (20, -40, 9), (-70, -10, 8), (-30, -20, 7), (40, -70, 6)):
        circle(c, sx_ * r / 120, sy_ * r / 120, sr, (0.60, 0.42, 0.22), alpha=al)
    fl = math.sin(t * 22) * 0.6                                # side fin whirrs
    c.save()
    c.translate(10, 20)
    c.rotate(-0.4 + fl * 0.5)
    c.move_to(0, 0)
    c.curve_to(-20, 20, -40, 26, -46, 10)
    c.curve_to(-40, -4, -20, -6, 0, 0)
    _fill(c, (0.93, 0.72, 0.30), al, 4)
    c.restore()
    _eye(c, r * 0.48, -r * 0.30, 24, al, look=(0.3, 0.0), blink=_blinking(a, T))
    mo = 6 + 4 * math.sin(t * 6) + 10 * a.snap
    c.save()
    c.translate(r * 0.98, r * 0.08)
    c.scale(1, mo / 10)
    c.arc(0, 0, 10, 0, 2 * math.pi)
    c.restore()
    _fill(c, (0.65, 0.30, 0.25), al, 4)
    c.restore()


def _fish(c, x, y, size, rot, a, T):
    """A plain sea fish facing right (the big hunter or the little prey): a long blue-grey body with a silver belly,
    a forked tail that sweeps, fins, a big eye and a mouth that opens to bite."""
    k = size / 360.0
    al = a.alpha
    t = a.t_now or T
    c.save()
    c.translate(x, y)
    c.scale(k, k)
    sw = math.sin(t * 7) * (0.35 if not a.moving else 0.6)
    c.save()
    c.translate(-120, 0)
    c.rotate(sw)
    c.move_to(0, 0)
    c.line_to(-70, -56)
    c.curve_to(-54, -20, -54, 20, -70, 56)
    c.close_path()
    _fill(c, (0.36, 0.52, 0.70), al, 6)
    c.restore()
    c.move_to(-60, -46)                                        # dorsal fin
    c.curve_to(-30, -96, 30, -90, 50, -50)
    _fill(c, (0.36, 0.52, 0.70), al, 5)
    bite = a.snap
    c.move_to(-130, 0)                                         # body
    c.curve_to(-90, -70, 80, -78, 150, -14)
    c.line_to(160 + 6 * bite, 4 - 14 * bite)
    c.line_to(150, 16 + 14 * bite)
    c.curve_to(80, 70, -90, 70, -130, 0)
    c.close_path()
    _fill(c, None, al, OUT, (0, -78, 0, 70, (0.40, 0.58, 0.78), (0.92, 0.95, 0.97)))
    c.move_to(40, -40)                                          # gill line
    c.curve_to(56, -10, 56, 20, 40, 44)
    c.set_source_rgba(*INK, al)
    c.set_line_width(4)
    c.stroke()
    fl = math.sin(t * 9) * 0.4
    c.save()
    c.translate(10, 20)
    c.rotate(0.5 + fl)
    c.move_to(0, 0)
    c.curve_to(-30, 20, -56, 22, -60, 8)
    c.curve_to(-40, 0, -20, -4, 0, 0)
    _fill(c, (0.36, 0.52, 0.70), al, 4)
    c.restore()
    _eye(c, 98, -20, 18, al, look=(0.4, 0.0), blink=_blinking(a, T))
    c.restore()


def _crab(c, x, y, size, rot, a, T):
    """A red crab, front-on: a wide shell, two big claws that open and snap, eye stalks that look around, and
    four pairs of legs that scuttle."""
    k = size / 360.0
    al = a.alpha
    t = a.t_now or T
    red, dark = (0.90, 0.32, 0.22), (0.72, 0.22, 0.16)
    c.save()
    c.translate(x, y)
    c.scale(k, k)
    walk = a.moving or a.ax or a.dx
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    for side in (-1, 1):                                       # legs
        for i in range(4):
            ph = t * (14 if walk else 2) + i * 1.3 + (side > 0) * 1.5
            lift = 10 * math.sin(ph) if walk else 3 * math.sin(ph)
            bx, by = side * (60 + i * 16), 30 + i * 6
            kx, ky = side * (110 + i * 18), 10 + i * 10 - lift
            fx_, fy_ = side * (130 + i * 20), 80 + i * 6 - abs(lift)
            for w, cc in ((16, INK), (10, dark)):
                c.set_source_rgba(*cc, al)
                c.set_line_width(w)
                c.move_to(bx, by)
                c.line_to(kx, ky)
                c.line_to(fx_, fy_)
                c.stroke()
    snap = a.snap
    for side in (-1, 1):                                       # claws: open, snap shut
        op = 0.45 * (0.5 + 0.5 * math.sin(t * 3 + side)) * (1 - snap)
        c.save()
        c.translate(side * 92, -30)
        for w, cc in ((22, INK), (14, red)):
            c.set_source_rgba(*cc, al)
            c.set_line_width(w)
            c.move_to(-side * 20, 30)
            c.line_to(side * 30, -10)
            c.stroke()
        c.translate(side * 40, -30)
        c.rotate(-side * 0.3)
        c.move_to(0, 20)
        c.curve_to(side * 50, 30, side * 70, -10, side * 54, -46)
        c.curve_to(side * 40, -20, side * 20, -10, 0, -14)
        c.close_path()
        _fill(c, red, al, 6)
        c.save()
        c.rotate(-side * op)
        c.move_to(0, -14)
        c.curve_to(side * 14, -50, side * 34, -64, side * 46, -56)
        c.curve_to(side * 36, -40, side * 20, -24, 0, -14)
        _fill(c, red, al, 5)
        c.restore()
        c.restore()
    c.save()                                                   # shell
    c.scale(1.0, 0.62)
    c.arc(0, 10, 100, 0, 2 * math.pi)
    c.restore()
    _fill(c, None, al, OUT, (0, -60, 0, 70, (0.96, 0.42, 0.30), (0.80, 0.24, 0.16)))
    for i, (sx_, sy_) in enumerate(((-40, -10), (0, -24), (40, -10), (-20, 20), (24, 22))):
        circle(c, sx_, sy_, 6, (0.98, 0.70, 0.60), alpha=al)
    lk = 0.35 * math.sin(t * 1.7)
    for side in (-1, 1):                                       # eye stalks
        c.set_source_rgba(*INK, al)
        c.set_line_width(8)
        c.move_to(side * 22, -50)
        c.line_to(side * 28 + 10 * lk, -92)
        c.stroke()
        _eye(c, side * 28 + 10 * lk, -100, 13, al, look=(lk, 0.1), blink=_blinking(a, T, 11 + side))
    c.restore()


def _dog(c, x, y, size, rot, a, T):
    """A curious dog, side view facing right: a brown-and-white body, floppy ears that swing, a wagging tail, a
    snout that sniffs, legs that trot. After a hit it shakes its head and its ears flap."""
    k = size / 360.0
    al = a.alpha
    t = a.t_now or T
    brown, white = (0.70, 0.46, 0.26), (0.97, 0.94, 0.88)
    hurt = (t - a.flinch_t) if a.flinch_t is not None else 9.0
    shake = math.exp(-2 * hurt) * math.sin(hurt * 24) if 0 <= hurt < 1.8 else 0.0
    c.save()
    c.translate(x, y)
    c.scale(k, k)
    c.save()
    c.translate(0, 120)
    c.scale(1.0, 0.14)
    c.arc(0, 0, 150, 0, 2 * math.pi)
    c.set_source_rgba(0, 0, 0, 0.16 * al)
    c.fill()
    c.restore()
    walk = a.moving and a.step is not None
    ph = (a.step or 0) * 1.1
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    for i, (lx, pr, shade) in enumerate(((-70, 0, 0.8), (70, 1, 0.8), (-50, 1, 1.0), (90, 0, 1.0))):
        sw = math.sin(ph + pr * math.pi) if walk else 0.0
        for w, cc in ((26, INK), (18, tuple(v * shade for v in brown))):
            c.set_source_rgba(*cc, al)
            c.set_line_width(w)
            c.move_to(lx, 20)
            c.line_to(lx + 26 * sw, 112)
            c.stroke()
        circle(c, lx + 26 * sw + 6, 112, 12, white, alpha=al, stroke=INK, lw=4)
    wag = 0.5 * math.sin(t * (12 if not shake else 4))
    c.save()                                                   # tail wags
    c.translate(-110, -20)
    c.rotate(-0.8 + wag)
    c.move_to(0, 0)
    c.curve_to(-20, -30, -30, -60, -20, -80)
    c.set_source_rgba(*INK, al)
    c.set_line_width(20)
    c.stroke_preserve()
    c.set_source_rgba(*brown, al)
    c.set_line_width(12)
    c.stroke()
    c.restore()
    c.move_to(-120, -10)                                       # body
    c.curve_to(-120, -60, 100, -60, 120, -20)
    c.curve_to(130, 20, 100, 44, 60, 44)
    c.line_to(-80, 44)
    c.curve_to(-120, 44, -124, 20, -120, -10)
    c.close_path()
    _fill(c, brown, al)
    c.move_to(-60, 44)
    c.curve_to(-20, 20, 40, 20, 80, 44)
    c.set_source_rgba(*white, al)
    c.fill()
    c.save()                                                   # head
    c.translate(110, -50)
    c.rotate(0.45 * shake + 0.06 * math.sin(t * 1.3))
    c.save()
    c.scale(1.1, 0.95)
    c.arc(0, 0, 52, 0, 2 * math.pi)
    c.restore()
    _fill(c, brown, al)
    sn = 3 * math.sin(t * 30) if not walk else 0
    c.move_to(30, -6)                                          # snout
    c.curve_to(70, -12, 92 + sn, 0, 90 + sn, 22)
    c.curve_to(80, 36, 40, 36, 24, 26)
    c.close_path()
    _fill(c, white, al, 6)
    circle(c, 90 + sn, 4, 11, INK, alpha=al)
    c.save()                                                   # floppy ear swings
    c.translate(-16, -30)
    c.rotate(0.3 + 0.25 * math.sin(t * 4) + 0.8 * shake)
    c.move_to(0, 0)
    c.curve_to(-30, 10, -40, 60, -20, 76)
    c.curve_to(0, 70, 10, 30, 0, 0)
    _fill(c, (0.45, 0.28, 0.16), al, 6)
    c.restore()
    if abs(shake) > 0.05:
        c.set_source_rgba(*INK, al)
        c.set_line_width(5)
        c.move_to(6, -16)
        c.line_to(18, -8)
        c.line_to(30, -16)
        c.stroke()
    else:
        _eye(c, 18, -12, 14, al, look=(0.4, 0.0), blink=_blinking(a, T))
    c.restore()
    c.restore()


def _toad(c, x, y, size, rot, a, T):
    """A fat toad, side view facing right: a warty olive body, a pale belly, bent back legs, golden bulging eyes,
    a wide mouth and a throat that pumps. Its long sticky tongue flicks out when it lunges."""
    k = size / 360.0
    al = a.alpha
    t = a.t_now or T
    olive, pale = (0.52, 0.56, 0.28), (0.92, 0.88, 0.66)
    c.save()
    c.translate(x, y)
    c.scale(k, k)
    c.save()
    c.translate(0, 110)
    c.scale(1.0, 0.14)
    c.arc(0, 0, 150, 0, 2 * math.pi)
    c.set_source_rgba(0, 0, 0, 0.16 * al)
    c.fill()
    c.restore()
    c.move_to(-110, 40)                                        # back leg folded
    c.curve_to(-170, 30, -170, 110, -100, 110)
    c.line_to(-30, 110)
    c.curve_to(-40, 80, -70, 70, -110, 40)
    _fill(c, (0.46, 0.50, 0.24), al)
    c.move_to(-130, 30)                                        # body
    c.curve_to(-140, -60, 60, -90, 120, -30)
    c.curve_to(150, 10, 120, 70, 60, 80)
    c.curve_to(-20, 96, -120, 90, -130, 30)
    c.close_path()
    _fill(c, None, al, OUT, (0, -90, 0, 96, (0.58, 0.62, 0.30), (0.46, 0.50, 0.24)))
    for (wx, wy, wr) in ((-80, -30, 10), (-40, -50, 9), (0, -50, 8), (-60, 10, 8), (30, -30, 7), (-100, 0, 7)):
        circle(c, wx, wy, wr, (0.40, 0.42, 0.20), alpha=al)   # warts
    th = 8 + 8 * math.sin(t * 6)                              # throat pumps
    c.move_to(40, 60)
    c.curve_to(70, 80 + th, 110, 70 + th, 130, 40)
    c.curve_to(100, 50, 70, 60, 40, 60)
    _fill(c, pale, al, 5)
    for w, cc in ((22, INK), (14, (0.46, 0.50, 0.24))):       # front leg
        c.set_source_rgba(*cc, al)
        c.set_line_width(w)
        c.move_to(60, 60)
        c.line_to(70, 110)
        c.line_to(96, 112)
        c.stroke()
    lunge = clamp(abs(a.dx) / max(1.0, a.size * 0.1)) if a.dx else 0.0
    if lunge > 0.05 or a.snap > 0.05:                         # the tongue flicks out
        ln = 120 * max(lunge, a.snap)
        c.set_source_rgba(0.90, 0.45, 0.50, al)
        c.set_line_width(14)
        c.move_to(130, 10)
        c.line_to(130 + ln, 0)
        c.stroke()
        circle(c, 130 + ln, 0, 12, (0.90, 0.45, 0.50), alpha=al)
    c.move_to(80, 10)                                          # wide mouth
    c.curve_to(110, 22, 130, 18, 144, 0)
    c.set_source_rgba(*INK, al)
    c.set_line_width(5)
    c.stroke()
    circle(c, 76, -60, 30, (0.58, 0.62, 0.30), alpha=al, stroke=INK, lw=6)
    _eye(c, 80, -64, 20, al, look=(0.3, 0), blink=_blinking(a, T), iris=(0.95, 0.75, 0.25))
    c.restore()


def _seal(c, x, y, size, rot, a, T):
    """A harbour seal swimming, facing right, drawn like the fish he liked: a plump, smooth torpedo body in soft
    grey with dark spots and a pale belly, a ROUND head with a short dog-like snout, big dark eyes with a shine,
    nostrils and whiskers, small front flippers with claws that paddle, and two rear flippers that sweep together
    like a fan. Its mouth opens to bite."""
    k = size / 360.0
    al = a.alpha
    t = a.t_now or T
    top, bel, dark = (0.56, 0.58, 0.62), (0.88, 0.88, 0.86), (0.36, 0.38, 0.42)
    c.save()
    c.translate(x, y)
    c.scale(k, k)
    sw = math.sin(t * 5) * 0.35
    c.save()                                                    # two rear flippers sweep together
    c.translate(-140, 4)
    c.rotate(sw)
    for s_ in (-1, 1):
        c.move_to(0, 0)
        c.curve_to(-26, s_ * 8, -50, s_ * 22, -78, s_ * 34)
        c.curve_to(-70, s_ * 18, -74, s_ * 4, -82, s_ * 2)
        c.curve_to(-50, s_ * 2, -24, s_ * 6, 0, s_ * 12)
        c.close_path()
        _fill(c, None, al, 5, (0, -30, 0, 30, dark, top))
    c.restore()
    pf = math.sin(t * 6) * 0.45
    c.save()                                                    # far front flipper
    c.translate(44, 24)
    c.rotate(0.9 + pf)
    c.move_to(-8, 0)
    c.curve_to(-18, 30, -20, 56, -6, 62)
    c.curve_to(10, 58, 14, 30, 10, 0)
    _fill(c, dark, al, 5)
    c.restore()
    c.move_to(-146, 4)                                          # one smooth body that swells into the head
    c.curve_to(-100, -52, 0, -64, 60, -52)
    c.curve_to(96, -66, 150, -60, 168, -24)
    c.curve_to(176, -8, 172, 10, 160, 18)
    c.curve_to(130, 38, 100, 44, 60, 50)
    c.curve_to(0, 64, -110, 50, -146, 4)
    c.close_path()
    _fill(c, None, al, OUT, (0, -64, 0, 60, top, bel))
    c.set_source_rgba(1, 1, 1, 0.30 * al)                       # wet shine along the back
    c.set_line_width(9)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.move_to(-90, -34)
    c.curve_to(-40, -54, 20, -56, 70, -48)
    c.stroke()
    for (sx_, sy_, sr) in ((-70, -18, 7), (-36, -32, 6), (-6, -14, 7), (24, -34, 5), (-100, -4, 5), (44, -18, 5),
                           (-54, 4, 4), (10, 8, 4)):
        circle(c, sx_, sy_, sr, dark, alpha=al)
    pf2 = math.sin(t * 6 + 1.2) * 0.45
    c.save()                                                    # near front flipper, with little claws
    c.translate(70, 30)
    c.rotate(0.55 + pf2)
    c.move_to(-12, 0)
    c.curve_to(-24, 34, -24, 62, -6, 70)
    c.curve_to(14, 66, 18, 34, 14, 0)
    _fill(c, None, al, 5, (0, 0, 0, 70, top, dark))
    for j in range(3):
        c.move_to(-10 + j * 8, 64)
        c.line_to(-12 + j * 8, 74)
        c.set_source_rgba(*INK, al)
        c.set_line_width(3)
        c.stroke()
    c.restore()
    bite = a.snap
    c.move_to(171, 6)                                           # mouth, opens to bite
    c.curve_to(158, 14 + 12 * bite, 144, 16 + 12 * bite, 134, 10 + 6 * bite)
    c.set_source_rgba(*INK, al)
    c.set_line_width(5)
    c.stroke()
    c.move_to(150, -6)                                          # the muzzle pad
    c.curve_to(160, -16, 176, -10, 172, 4)
    c.set_source_rgba(*bel, al)
    c.set_line_width(14)
    c.stroke()
    circle(c, 170, -12, 6, INK, alpha=al)                       # nostril
    c.set_source_rgba(*INK, al)
    c.set_line_width(2.5)
    for j in range(3):                                          # whiskers
        c.move_to(156, 0 + j * 5)
        c.line_to(196, -10 + j * 10)
        c.stroke()
    _eye(c, 126, -30, 19, al, look=(0.35, 0.05), blink=_blinking(a, T), iris=(0.25, 0.20, 0.18))
    c.restore()



def _snail(c, x, y, size, rot, a, T):
    """A sea snail: a thick spiral shell (it cracks and breaks under the crack/break beats like a drawn shell),
    and a soft body that peeks out on the left with eye stalks, or hides when it is hit."""
    k = size / 360.0
    al = a.alpha
    t = a.t_now or T
    c.save()
    c.translate(x, y)
    c.scale(k, k)
    hide = 1.0 if (a.hit_t is not None) else 0.0
    out_ = (1 - hide) * (0.6 + 0.4 * math.sin(t * 1.1))
    hx = -70 - 70 * out_
    c.move_to(80, 96)                                          # soft foot, the head out in front
    c.line_to(hx + 10, 96)
    c.curve_to(hx - 30, 96, hx - 34, 40, hx + 6, 36)
    c.curve_to(hx + 40, 34, -40, 60, 40, 60)
    c.close_path()
    _fill(c, (0.88, 0.76, 0.66), al, 5)
    if out_ > 0.2:
        for j in (-1, 1):
            c.set_source_rgba(*INK, al)
            c.set_line_width(7)
            c.move_to(hx, 44)
            c.line_to(hx - 14 + j * 14, 44 - 60 * out_)
            c.stroke()
            circle(c, hx - 14 + j * 14, 44 - 60 * out_, 8, INK, alpha=al)
    c.arc(0, -10, 100, 0, 2 * math.pi)                        # shell
    _fill(c, None, al, OUT, (0, -100, 0, 100, (0.96, 0.80, 0.55), (0.80, 0.52, 0.32)))
    c.set_source_rgba(*INK, al)                                # spiral
    c.set_line_width(6)
    pts = [(math.cos(th) * (90 - th * 9), math.sin(th) * (90 - th * 9)) for th in [i * 0.25 for i in range(38)]]
    c.move_to(*pts[0])
    for p_ in pts[1:]:
        c.line_to(*p_)
    c.stroke()
    c.restore()


def _beetle(c, x, y, size, rot, a, T):
    """A bombardier beetle, side view facing right: a shiny dark-blue body with orange wing cases, an orange
    head with feelers that twitch, six jointed legs that scuttle."""
    k = size / 360.0
    al = a.alpha
    t = a.t_now or T
    c.save()
    c.translate(x, y)
    c.scale(k, k)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    walk = a.moving or a.ax
    for i in range(3):
        for side in (0, 1):
            ph = t * (18 if walk else 3) + i * 2.1 + side * math.pi
            sw = 14 * math.sin(ph)
            bx = -40 + i * 50
            c.set_source_rgba(*INK, al if side else al * 0.7)
            c.set_line_width(9)
            c.move_to(bx, 30)
            c.line_to(bx + sw + 14, 70)
            c.line_to(bx + sw + 4, 104)
            c.stroke()
    c.move_to(-130, 10)                                        # wing cases
    c.curve_to(-130, -70, 60, -80, 80, -10)
    c.curve_to(80, 40, -100, 60, -130, 10)
    _fill(c, None, al, OUT, (0, -80, 0, 50, (0.20, 0.28, 0.55), (0.06, 0.08, 0.20)))
    c.move_to(-120, -6)                                        # the seam between the wing cases
    c.curve_to(-60, -26, 20, -26, 76, -8)
    c.set_source_rgba(0.40, 0.55, 0.85, al)
    c.set_line_width(4)
    c.stroke()
    c.move_to(60, -50)                                         # orange thorax
    c.curve_to(96, -50, 104, 30, 66, 34)
    c.curve_to(76, 0, 74, -30, 60, -50)
    _fill(c, (0.95, 0.55, 0.18), al, 5)
    circle(c, -30, -36, 10, (1, 1, 1), alpha=0.45 * al)       # shine
    c.save()                                                   # head and feelers
    c.translate(110, 0)
    c.arc(0, 0, 40, 0, 2 * math.pi)
    _fill(c, (0.95, 0.55, 0.18), al)
    for j in (-1, 1):
        f = math.sin(t * 7 + j)
        c.set_source_rgba(*INK, al)
        c.set_line_width(5)
        c.move_to(26, -20)
        c.curve_to(60, -60 + 10 * f, 90, -60 + j * 10, 110, -40 + 12 * f + j * 8)
        c.stroke()
    _eye(c, 16, -8, 11, al, look=(0.4, 0), blink=_blinking(a, T))
    c.restore()
    c.restore()


def _octopus(c, x, y, size, rot, a, T):
    """A red octopus, front-on: a round head (mantle) that breathes, big eyes, a funnel at the side, and eight
    curling arms with suckers that wave in a ripple, each on its own."""
    k = size / 360.0
    al = a.alpha
    t = a.t_now or T
    c.save()
    c.translate(x, y)
    c.scale(k, k)
    col = (0.88, 0.36, 0.32)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    for i in (0, 7, 1, 6, 2, 5, 3, 4):                         # arms fan out and curl up at the tips
        u = (i - 3.5) / 3.5
        pts = []
        ang = math.pi / 2 - u * 1.15
        px, py = u * 70, 30
        for j in range(7):
            ang += 0.18 * math.sin(t * 2.4 + i * 0.9 + j * 0.7) - u * 0.16 * (j > 2)
            px, py = px + math.cos(ang) * 26, py + math.sin(ang) * 26
            pts.append((px, py))
        base = u * 70 / 0.6
        for w, cc in ((30, INK), (22, col if i % 2 else tuple(v * 0.88 for v in col))):
            c.set_source_rgba(*cc, al)
            c.set_line_width(w)
            c.move_to(base * 0.6, 30)
            for p_ in pts:
                c.line_to(*p_)
            c.stroke()
        for p_ in pts[:4:2]:
            circle(c, p_[0], p_[1], 4, (0.98, 0.80, 0.74), alpha=al)
    br = 1 + 0.04 * math.sin(t * 2.5)
    c.save()                                                   # mantle
    c.scale(br, br)
    c.move_to(-90, 40)
    c.curve_to(-110, -60, -60, -140, 0, -140)
    c.curve_to(60, -140, 110, -60, 90, 40)
    c.close_path()
    _fill(c, None, al, OUT, (0, -140, 0, 40, (0.95, 0.46, 0.40), (0.80, 0.30, 0.28)))
    c.restore()
    for (sx_, sy_) in ((-40, -100), (30, -110), (-10, -70), (50, -60)):
        circle(c, sx_, sy_, 7, (0.98, 0.70, 0.62), alpha=al)
    bl = _blinking(a, T)
    _eye(c, -36, -10, 22, al, look=(0, 0.2), blink=bl)
    _eye(c, 36, -10, 22, al, look=(0, 0.2), blink=bl)
    c.restore()


ANIMALS = {"coyote": _coyote, "pufferfish": _pufferfish, "fish": _fish, "crab": _crab, "dog": _dog, "toad": _toad,
           "seal": _seal, "snail": _snail, "beetle": _beetle, "octopus": _octopus}


LIVING_PTS = {"horned_lizard": lambda a, T: _liz_geom(a, T)["pts"], "coyote": lambda a, T: _coy_geom(a, T)["pts"],
              "coyote_l": lambda a, T: _coy_geom(a, T)["pts"]}


def _skunk(c, x, y, size, rot, a, T):
    """A striped skunk, side view facing right, drawn like the fish he liked: a round, glossy black body on short
    legs, a small head with a pointed snout, a black nose, small round ears, a white blaze down the forehead, a thick
    white stripe that runs from the head and splits into two down the back, and a huge fluffy black-and-white tail.
    The tail lies back and lifts straight up (act pose "tailup") before it sprays; the head looks round and it blinks."""
    k = size / 360.0
    al = a.alpha
    up = a.pose_k if a.pose == "tailup" else 0.0
    blk, blk2, wht = (0.20, 0.20, 0.24), (0.07, 0.07, 0.09), (0.98, 0.98, 0.97)
    c.save()
    c.translate(x, y)
    c.scale(k, k)
    c.save()                                                    # a soft shadow on the ground
    c.translate(0, 100)
    c.scale(1.0, 0.13)
    c.arc(0, 0, 150, 0, 2 * math.pi)
    c.set_source_rgba(0, 0, 0, 0.16 * al)
    c.fill()
    c.restore()
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    for lx, far in ((-62, 1), (54, 1), (-86, 0), (76, 0)):      # short legs, the far ones a shade lighter
        c.set_line_width(30)
        c.set_source_rgba(*INK, al)
        c.move_to(lx, 30)
        c.line_to(lx + 4, 92)
        c.stroke()
        c.set_line_width(20)
        c.set_source_rgba(*(blk if far else blk2), al)
        c.move_to(lx, 30)
        c.line_to(lx + 4, 92)
        c.stroke()
    tail_a = lerp(0.55, 1.45, ease(up)) + 0.06 * math.sin(T * 3)
    c.save()                                                    # the huge fluffy tail, behind the body
    c.translate(-112, -6)
    c.rotate(tail_a)
    c.scale(0.82, -0.9)
    c.move_to(0, 18)
    for i in range(9):                                          # a fluffy top edge
        u = (i + 1) / 9
        c.curve_to(-22 * u * 9 / 9 - 10, -30 - 40 * math.sin(math.pi * u * 0.9),
                   -26 * (i + 1) + 8, -44 - 46 * math.sin(math.pi * u * 0.9),
                   -26 * (i + 1), -26 - 38 * math.sin(math.pi * u * 0.9))
    c.curve_to(-262, 0, -250, 40, -220, 46)
    c.curve_to(-160, 64, -70, 58, 0, 40)
    c.close_path()
    g = cairo.LinearGradient(0, -80, 0, 60)
    g.add_color_stop_rgba(0, *blk, al)
    g.add_color_stop_rgba(1, *blk2, al)
    _fill(c, None, al, OUT, (0, -80, 0, 60, blk, blk2))
    c.move_to(-6, 6)                                            # white fur down the middle of the tail
    c.curve_to(-70, -40, -170, -48, -238, 8)
    c.curve_to(-180, -16, -80, -10, -6, 26)
    c.close_path()
    c.set_source_rgba(*wht, al)
    c.fill()
    c.restore()
    c.move_to(-128, 10)                                         # the round body
    c.curve_to(-128, -78, 96, -92, 132, -18)
    c.curve_to(150, 30, 90, 56, 0, 56)
    c.curve_to(-90, 56, -128, 44, -128, 10)
    c.close_path()
    _fill(c, None, al, OUT, (0, -90, 0, 56, blk, blk2))
    c.move_to(118, -46)                                         # the white stripe that splits in two down the back
    c.curve_to(60, -80, -20, -84, -122, -18)
    c.curve_to(-60, -62, 20, -60, 70, -44)
    c.curve_to(20, -46, -40, -36, -118, 6)
    c.curve_to(-40, -52, 60, -68, 118, -46)
    c.close_path()
    c.set_source_rgba(*wht, al)
    c.fill()
    hd = 0.06 * math.sin(T * 1.4)
    c.save()                                                    # the head
    c.translate(132, -24)
    c.rotate(hd)
    for ex_ in (-14, 8):                                        # small round ears
        circle(c, ex_, -44, 15, blk2, alpha=al, stroke=INK, lw=OUT)
        circle(c, ex_, -44, 7, (0.45, 0.36, 0.40), alpha=al)
    c.move_to(-40, 6)                                           # head with a pointed snout
    c.curve_to(-40, -50, 30, -56, 54, -14)
    c.curve_to(70, 0, 88, 4, 90, 14)
    c.curve_to(86, 28, 40, 34, 0, 30)
    c.curve_to(-30, 28, -40, 20, -40, 6)
    c.close_path()
    _fill(c, None, al, OUT, (0, -50, 0, 34, blk, blk2))
    c.move_to(-26, -44)                                         # the white blaze down the forehead
    c.curve_to(10, -50, 50, -26, 70, 2)
    c.curve_to(44, -14, 10, -26, -26, -44)
    c.set_source_rgba(*wht, al)
    c.fill()
    circle(c, 90, 12, 9, INK, alpha=al)                         # nose
    circle(c, 87, 9, 3, (1, 1, 1), alpha=0.6 * al)
    _eye(c, 26, -10, 15, al, look=(0.35, 0.05), blink=_blinking(a, T))
    c.restore()
    c.restore()



def _mantis_shrimp(c, x, y, size, rot, a, T):
    """A peacock mantis shrimp, side view facing right, drawn like the fish he liked: ONE smooth, shrimp-shaped
    body in bright green that tapers back to the tail, with a hard shell plate over the head and thin bands across
    the tail end, a fan-shaped tail with blue and orange paddles and eye spots, orange walking legs and swimming legs
    that paddle in a wave, two orange flap-like feelers (antennal scales), two thin antennae that flick, big round
    eyes on stalks that swivel on their own, and the pink-red striking club folded under its head. The club folds at
    rest, cocks back and locks (act "cock", or the crouch before a kick) and is flung straight out on a strike."""
    k = size / 360.0
    al = a.alpha
    strike = clamp(abs(a.dx) / max(1.0, a.size * 0.3)) if a.dx else 0.0
    cock = max(a.pose_k if a.pose == "cock" else 0.0, a.wind[0] if a.wind else 0.0) * (1 - strike)
    swim = 1.0 if a.moving or a.ax or a.ay else 0.0
    ph = a.step if a.step is not None else T * 3
    green, green2, orange, blue = (0.30, 0.78, 0.45), (0.12, 0.52, 0.36), (0.98, 0.56, 0.20), (0.25, 0.58, 0.86)
    c.save()
    c.translate(x, y)
    c.scale(k, k)
    wave = 4 + 10 * swim
    bend = wave * math.sin(T * (2 + 4 * swim))
    tail = 0.22 * math.sin(T * (2 + 5 * swim) + 0.6) + 0.35 * cock      # the tail fan flexes (and braces to strike)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.save()                                                    # the tail fan
    c.translate(-168, 4 + bend)
    c.rotate(tail)
    for j_, (ang, col) in enumerate(((-0.55, blue), (-0.2, orange), (0.2, orange), (0.55, blue))):
        c.save()
        c.rotate(ang)
        c.move_to(0, -10)
        c.curve_to(-30, -20, -66, -16, -72, 0)
        c.curve_to(-66, 16, -30, 20, 0, 10)
        c.close_path()
        _fill(c, col, al, 5)
        circle(c, -46, 0, 6, (0.10, 0.12, 0.30), alpha=al)      # eye spots on the paddles
        c.restore()
    c.move_to(0, -12)                                           # the middle plate
    c.curve_to(-28, -14, -50, -6, -54, 0)
    c.curve_to(-50, 6, -28, 14, 0, 12)
    _fill(c, green, al, 5)
    c.restore()
    for i in range(6):                                          # orange legs paddle in a wave down the body
        lx = -110 + i * 34
        sw = math.sin(ph * (1.6 if swim else 1.0) - i * 0.9) * (16 if swim else 6)
        for w_, col in ((15, INK), (8, orange)):
            c.set_source_rgba(*col, al)
            c.set_line_width(w_)
            c.move_to(lx, 30 + bend * (1 - i / 6))
            c.curve_to(lx + sw * 0.4, 50, lx - 6 + sw, 60, lx - 10 + sw * 1.2, 72)
            c.stroke()

    def body(dy):
        c.move_to(-170, -14 + bend)                             # one tapered body, tail at left, head at right
        c.curve_to(-120, -30 + bend * 0.8, -40, -50 + bend * 0.4, 40, -52)
        c.curve_to(100, -54, 150, -40, 162, -14)
        c.curve_to(170, 4, 160, 26, 130, 32)
        c.curve_to(60, 44, -60, 44, -120, 26 + bend * 0.8)
        c.curve_to(-150, 20 + bend, -170, 16 + bend, -172, 6 + bend)
        c.close_path()
    body(0)
    _fill(c, None, al, OUT, (0, -54, 0, 44, green, green2))
    c.set_source_rgba(*INK, al)                                 # thin bands across the tail end
    c.set_line_width(4)
    for i in range(6):
        bx = -140 + i * 26
        f = 1 - i / 6
        c.move_to(bx, -22 - 22 * (i / 6) + bend * f)
        c.curve_to(bx + 8, -4 + bend * f, bx + 8, 18 + bend * f, bx, 34 + 6 * (i / 6) + bend * f * 0.8)
        c.stroke()
    for i in range(6):                                          # bright spots along the bands
        circle(c, -128 + i * 26, -6 + bend * (1 - i / 6), 5, (0.98, 0.86, 0.30), alpha=al)
    c.move_to(30, -50)                                          # the hard shell plate over the head
    c.curve_to(90, -60, 150, -44, 160, -14)
    c.curve_to(130, 0, 70, 4, 22, -6)
    c.curve_to(18, -24, 20, -40, 30, -50)
    c.close_path()
    _fill(c, None, al, 5, (0, -60, 0, 4, (0.40, 0.86, 0.52), green))
    c.set_source_rgba(1, 1, 1, 0.35 * al)                       # the shell's shine
    c.set_line_width(8)
    c.move_to(50, -44)
    c.curve_to(90, -52, 130, -42, 146, -24)
    c.stroke()
    hx, hy = 150, -20
    for j in (-1, 1):                                           # the orange flap feelers at the front
        f = 0.15 * math.sin(T * 2.3 + j)
        c.save()
        c.translate(hx + 10, hy + 6)
        c.rotate(-0.25 + j * 0.18 + f)
        c.move_to(0, 0)
        c.curve_to(20, -14, 54, -12, 62, 0)
        c.curve_to(54, 12, 20, 14, 0, 0)
        _fill(c, orange, al, 4)
        c.restore()
    for j in (-1, 1):                                           # thin antennae flick
        f = math.sin(T * 3.1 + j * 1.7)
        c.set_source_rgba(*INK, al)
        c.set_line_width(4)
        c.move_to(hx + 10, hy - 10)
        c.curve_to(hx + 70, hy - 60 + 20 * f, hx + 130, hy - 50 + 30 * f, hx + 170, hy - 100 + 25 * f + j * 18)
        c.stroke()
    for j in (-1, 1):                                           # big round eyes on stalks, each swivelling on its own
        sa = -1.3 + 0.28 * math.sin(T * 1.3 + j * 2.1) + 0.25 * cock * j
        ex, ey = hx - 6 + 52 * math.cos(sa) + j * 10, hy - 26 + 52 * math.sin(sa)
        c.set_source_rgba(*INK, al)
        c.set_line_width(14)
        c.move_to(hx - 6, hy - 22)
        c.line_to(ex, ey)
        c.stroke_preserve()
        c.set_source_rgba(*green, al)
        c.set_line_width(8)
        c.stroke()
        c.save()
        c.translate(ex, ey - 10)
        c.scale(1.0, 1.2)
        c.arc(0, 0, 16, 0, 2 * math.pi)
        c.restore()
        _fill(c, None, al, 4, (ex, ey - 30, ex, ey + 10, (0.98, 0.55, 0.70), (0.70, 0.30, 0.55)))
        c.set_source_rgba(*INK, al)                             # the band across the eye
        c.set_line_width(4)
        c.move_to(ex - 15, ey - 4)
        c.line_to(ex + 15, ey - 4)
        c.stroke()
        circle(c, ex + 4, ey - 15, 7, INK, alpha=al)
        circle(c, ex + 6, ey - 18, 2.5, (1, 1, 1), alpha=al)
    # the club: two segments from the shoulder. rest: folded under the head; cock: raised and pulled back;
    # strike: flung straight forward
    sxh, syh = hx - 4, hy + 30
    a1 = lerp(lerp(0.75, -0.55, cock), 0.05, strike)
    a2 = a1 + lerp(lerp(-2.55, -2.95, cock), 0.0, strike)
    l1, l2 = 70, 64 + 120 * strike
    ex1, ey1 = sxh + l1 * math.cos(a1), syh + l1 * math.sin(a1)
    ex2, ey2 = ex1 + l2 * math.cos(a2), ey1 + l2 * math.sin(a2)
    if strike > 0.25:                                           # the blur of the strike
        for n in range(3):
            c.set_source_rgba(1, 1, 1, 0.35 * strike / (n + 1))
            c.set_line_width(10)
            c.arc(sxh, syh, l1 + l2 - n * 22, a2 - 1.2 * strike, a2 - 0.1)
            c.stroke()
    for w_, col in ((26, INK), (16, (0.96, 0.36, 0.42))):
        c.set_line_width(w_)
        c.set_source_rgba(*col, al)
        c.move_to(sxh, syh)
        c.line_to(ex1, ey1)
        c.line_to(ex2, ey2)
        c.stroke()
    circle(c, ex1, ey1, 22, (0.95, 0.25, 0.30), alpha=al, stroke=INK, lw=5)     # the hammer heel
    circle(c, ex1 - 6, ey1 - 7, 6, (1, 1, 1), alpha=0.5 * al)
    if cock > 0.5 and strike == 0:                              # locked: a little latch pin shows
        circle(c, sxh + 4, syh - 4, 9, YELLOW, alpha=al * (cock - 0.5) * 2, stroke=INK, lw=3)
    c.restore()



def _ink_blob(c, x, y, size, rot, a, T):
    """An octopus-shaped decoy of dark ink (a pseudomorph): a wobbling purple-black blob with stubby arms."""
    k = size / 360.0
    c.save()
    c.translate(x, y)
    c.scale(k, k)
    c.set_source_rgba(0.12, 0.08, 0.18, 0.92 * a.alpha)
    c.save()
    c.scale(1, 0.85)
    c.arc(0, -40, 120 + 6 * math.sin(T * 2), 0, 2 * math.pi)
    c.fill()
    c.restore()
    for j in range(6):
        bx = -100 + j * 40
        c.set_line_width(36)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.move_to(bx, 40)
        c.curve_to(bx + 10 * math.sin(T * 2 + j), 100, bx - 20, 140, bx + 15 * math.sin(T * 1.5 + j), 170)
        c.stroke()
    for j in range(5):                                       # wisps drifting off
        circle(c, -140 + j * 70 + 10 * math.sin(T + j), -150 - 20 * j % 60, 26, (0.20, 0.14, 0.28),
               alpha=0.5 * a.alpha)
    c.restore()


def _shark(c, x, y, size, rot, a, T):
    """A flat cartoon shark, side view, facing left: grey back, white belly, fins, teeth. While biting its jaws
    snap; with "gag" its mouth hangs open full of slime and it shakes its head."""
    gag = getattr(a, "gag", 0.0)
    snap = getattr(a, "snap", 0.0)
    L, Hh = size * 1.0, size * 0.34
    c.save()
    c.translate(x, y)
    c.rotate(rot * 0.3 + gag * 0.08 * math.sin(T * 22))
    grey, belly = (0.50, 0.58, 0.66), (0.95, 0.96, 0.97)
    c.set_line_join(cairo.LINE_JOIN_ROUND)

    def outline():
        c.set_source_rgba(*INK, a.alpha)
        c.set_line_width(max(4, size * 0.014))
        c.stroke()
    wag = 0.10 * math.sin(T * 6)
    c.move_to(L * 0.42, 0)                                   # tail
    c.line_to(L * 0.62, -Hh * (0.95 + wag))
    c.line_to(L * 0.55, 0)
    c.line_to(L * 0.62, Hh * (0.70 - wag))
    c.close_path()
    c.set_source_rgba(*grey, a.alpha)
    c.fill_preserve()
    outline()
    c.move_to(-L * 0.02, -Hh * 0.45)                         # dorsal fin
    c.line_to(L * 0.10, -Hh * 1.25)
    c.line_to(L * 0.20, -Hh * 0.42)
    c.close_path()
    c.set_source_rgba(*grey, a.alpha)
    c.fill_preserve()
    outline()
    c.move_to(-L * 0.50, 0)                                  # body
    c.curve_to(-L * 0.45, -Hh * 0.75, L * 0.10, -Hh * 0.62, L * 0.45, -Hh * 0.10)
    c.line_to(L * 0.45, Hh * 0.10)
    c.curve_to(L * 0.10, Hh * 0.62, -L * 0.45, Hh * 0.70, -L * 0.50, 0)
    c.close_path()
    c.set_source_rgba(*grey, a.alpha)
    c.fill_preserve()
    outline()
    c.move_to(-L * 0.46, Hh * 0.10)                          # white belly
    c.curve_to(-L * 0.30, Hh * 0.62, L * 0.15, Hh * 0.45, L * 0.40, Hh * 0.10)
    c.curve_to(L * 0.10, Hh * 0.25, -L * 0.25, Hh * 0.30, -L * 0.46, Hh * 0.10)
    c.set_source_rgba(*belly, a.alpha)
    c.fill()
    c.move_to(-L * 0.05, Hh * 0.35)                          # pectoral fin
    c.line_to(L * 0.05, Hh * 0.95)
    c.line_to(L * 0.12, Hh * 0.38)
    c.close_path()
    c.set_source_rgba(*grey, a.alpha)
    c.fill_preserve()
    outline()
    for k in range(3):                                       # gill slits
        gx = -L * (0.16 - 0.05 * k)
        c.move_to(gx, -Hh * 0.22)
        c.line_to(gx + 6, Hh * 0.12)
        c.set_source_rgba(*INK, a.alpha)
        c.set_line_width(4)
        c.stroke()
    jaw = max(gag * 0.9, abs(math.sin(snap * math.pi * 3)) * 0.7 if snap else 0.0)
    mx, my = -L * 0.38, Hh * 0.18                            # mouth: a wedge that opens
    c.move_to(mx + L * 0.16, my)
    c.line_to(mx - L * 0.02, my - Hh * 0.10 * (0.3 + jaw))
    c.line_to(mx - L * 0.02, my + Hh * 0.30 * (0.2 + jaw))
    c.close_path()
    c.set_source_rgba(0.35, 0.08, 0.12, a.alpha)
    c.fill()
    for k in range(4):                                       # teeth
        tx = mx + L * (0.13 - 0.035 * k)
        ty = my - Hh * 0.04 * (0.3 + jaw) * (1 - k / 4)
        c.move_to(tx, ty)
        c.line_to(tx - L * 0.012, ty + Hh * 0.10)
        c.line_to(tx - L * 0.024, ty)
        c.close_path()
        c.set_source_rgba(1, 1, 1, a.alpha)
        c.fill()
    if gag > 0:                                              # slime hanging out of its mouth
        for k in range(4):
            sx = mx + L * (0.02 + 0.03 * k)
            ln = Hh * (0.3 + 0.25 * k % 3) * gag
            circle(c, sx, my + Hh * 0.2 + ln, 10 + 4 * k % 3, (0.85, 0.97, 0.92), alpha=0.85 * gag)
            c.move_to(sx, my + Hh * 0.1)
            c.line_to(sx, my + Hh * 0.2 + ln)
            c.set_source_rgba(0.85, 0.97, 0.92, 0.85 * gag)
            c.set_line_width(9)
            c.stroke()
    ex, ey = -L * 0.30, -Hh * 0.20                           # eye
    if gag > 0.5:
        c.set_source_rgba(*INK, a.alpha)
        c.set_line_width(5)
        for d in (-1, 1):
            c.move_to(ex - 12, ey + d * 12)
            c.line_to(ex + 12, ey - d * 12)
        c.stroke()
    else:
        circle(c, ex, ey, size * 0.035, (1, 1, 1), alpha=a.alpha)
        circle(c, ex - 3, ey, size * 0.018, INK, alpha=a.alpha)
    c.restore()


POSES = ("sleep", "shiver", "lick", "cheer", "wave", "think", "stir", "yawn", "pull", "tailup", "cock")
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



def _mirrored(f, c, x, y, size, rot, a, T):
    c.save()
    c.translate(x, y)
    c.scale(-1, 1)
    c.translate(-x, -y)
    f(c, x, y, size, rot, a, T)
    c.restore()

DRAWN = {"starfish": lambda c, x, y, s, rot, a, T: _starfish(c, x, y, s, rot, a, T, "starfish"),
         "starfish_blue": lambda c, x, y, s, rot, a, T: _starfish(c, x, y, s, rot, a, T, "starfish_blue"),
         "soda_cup": _soda_cup, "popsicle": _popsicle, "mars": _mars,
         "archerfish": _archerfish, "eel": _eel, "hagfish": _hagfish, "kid": _kid, "shark": _shark,
         "sea_cucumber": _sea_cucumber, "horned_lizard": _horned_lizard, "coyote": _coyote, "skunk": _skunk,
         "mantis_shrimp": _mantis_shrimp, "ink_blob": _ink_blob, **ANIMALS}
for _k in list(DRAWN):                              # a kind ending in "_l" faces left (mirrored)
    DRAWN[_k + "_l"] = (lambda f: lambda c, x, y, s, rot, a, T: _mirrored(f, c, x, y, s, rot, a, T))(DRAWN[_k])


def _tag(c, st, a):
    if not a.tag or a.tag_p <= 0 or a.inside:
        return
    y = a.y + a.ay + a.size * 0.5 + 44 + getattr(a, "tag_dy", 0)
    size = fit_size(c, a.tag, 46, 400, "ExtraBold", 26, pad=1.1)
    e = text_size(c, a.tag, size, "ExtraBold")
    pw, ph = e.x_advance + size * 1.1, size * 1.6
    vis = 0.0 if a.moving else a.tag_p
    c.save()
    c.translate(a.x + a.ax, y)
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
    _PREV.clear()
    if not SAFE and st.t >= 1 / 30:
        _PREV.update(build(st, st.t - 1 / 30)[0])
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
        for a in actors.values():                    # slime clouds sit behind every animal
            if not a.inside:
                _goo(c, a.x + a.dx + a.shake, a.y + a.dy - a.base * 0.15, a.base, a.goo, st.T,   # where it is drawn
                     getattr(a, "goo_ink", False))
        for f in fx:
            if f[0] == "ooze":
                _ooze(c, *f[1:], st.T)
            elif f[0] == "tubes":
                _tubes(c, *f[1:], st.T)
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
            elif f[0] == "tubewrap":
                _tubewrap(c, *f[1:])
            elif f[0] == "jet":
                _jet(c, *f[1:])
            elif f[0] == "spray":
                _stain(c, *f[1:])
            elif f[0] == "measure":
                _measure(c, *f[1:])
            elif f[0] == "pressure":
                _pressure(c, *f[1:], st.T)
            elif f[0] == "zap":
                _zap(c, *f[1:])
            elif f[0] == "bubbles":
                _bubbles(c, *f[1:], st.T)
            elif f[0] == "arc":
                _, ax_, ay_, bx_, by_, p_, age_ = f
                ang = math.atan2(by_ - ay_, bx_ - ax_)
                ln = math.hypot(bx_ - ax_, by_ - ay_)
                seed = int(age_ * 14)
                for lw, col in ((16, (1.0, 0.75, 0.1)), (6, (1, 1, 0.85))):
                    c.set_source_rgba(*col, 0.95 * (1 - p_))
                    _bolt(c, ax_, ay_, ang, ln, seed * 17, lw)
            elif f[0] == "tongue":
                _, mx_, my_, px_, py_, sz_, v_ = f
                c.save()
                c.set_line_cap(cairo.LINE_CAP_ROUND)
                c.set_source_rgba(0.93, 0.36, 0.52, 1)
                c.set_line_width(sz_ * 0.06)
                c.move_to(mx_, my_)
                c.line_to(px_, py_)
                c.stroke()
                c.restore()
            elif f[0] == "slime":
                _slime(c, *f[1:])
            elif f[0] == "star":
                _, sx, sy, age = f
                for j in range(5):
                    a_ = j * 1.25
                    star(c, sx + math.cos(a_) * 90 * age * 2, sy + math.sin(a_) * 90 * age * 2, 26 * (1 - age * 2) + 6,
                         YELLOW, alpha=clamp(1 - age * 2))
        panels = [f for f in fx if f[0] == "panel"]
        if panels:                                       # the newest close-up window replaces the one before
            _panel(c, *panels[-1][1:])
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


def _pressure(c, x, y, size, p, T):
    """Pressure building inside a squeezing fish: its gill cover is pressed shut (arrows pushing in, a pulsing
    outline), held, then let go."""
    if p >= 1:
        return
    k = clamp(p / 0.25) if p < 0.75 else clamp((1 - p) / 0.25)
    if k <= 0:
        return
    c.save()
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    r = size * 0.22
    c.set_source_rgba(1.0, 0.40, 0.20, 0.95 * k)
    c.set_line_width(13)
    c.arc(x, y, r * (1 + 0.06 * math.sin(T * 30)), -1.1, 1.1)      # the gill cover, pressed shut
    c.stroke()
    for ang in (-0.9, 0.0, 0.9):                                    # arrows pushing in from outside
        ox, oy = x + math.cos(ang) * (r + 70 - 18 * k), y + math.sin(ang) * (r + 70 - 18 * k)
        ix, iy = x + math.cos(ang) * (r + 18), y + math.sin(ang) * (r + 18)
        c.move_to(ox, oy)
        c.line_to(ix, iy)
        c.move_to(ix, iy)
        c.line_to(ix + math.cos(ang + 0.5) * 18, iy + math.sin(ang + 0.5) * 18)
        c.move_to(ix, iy)
        c.line_to(ix + math.cos(ang - 0.5) * 18, iy + math.sin(ang - 0.5) * 18)
    c.set_line_width(10)
    c.stroke()
    c.restore()


def _panel(c, ev, age):
    """A round close-up window (white rim) that draws how something works, over its "dur"."""
    x, y, r = ev["x"], ev["y"], ev.get("r", 190)
    dur = ev.get("dur", DUR["panel"])
    if age > dur + 0.9:                              # the close-up closes after its "dur" (+ a short hold)
        return
    u = clamp(age / dur)
    pop = back_out(clamp(age / 0.35)) if age < dur + 0.6 else 1 - clamp((age - dur - 0.6) / 0.3)
    LY.add(c, f"panel {ev['kind']}", "emoji", x - r, y - r, x + r, y + r,
           vis=1.0 if 0.35 < age < dur + 0.6 else 0.0, group="panel")
    if ev.get("point") and pop > 0.5:                # a callout: the window points at what it shows close up
        px, py = ev["point"]
        ang = math.atan2(py - y, px - x)
        c.save()
        c.set_source_rgba(1, 1, 1, 0.95)
        c.move_to(x + math.cos(ang + 0.25) * r, y + math.sin(ang + 0.25) * r)
        c.line_to(px, py)
        c.line_to(x + math.cos(ang - 0.25) * r, y + math.sin(ang - 0.25) * r)
        c.close_path()
        c.fill()
        c.restore()
    c.save()
    c.translate(x, y)
    c.scale(pop, pop)
    c.arc(0, 0, r + 10, 0, 2 * math.pi)
    c.set_source_rgba(1, 1, 1, 1)
    c.fill()
    c.arc(0, 0, r, 0, 2 * math.pi)
    c.clip()
    c.set_source_rgba(0.93, 0.97, 1.0, 1)
    c.paint()
    PANELS[ev["kind"]](c, r, u, ev)
    c.restore()


def _panel_archer_mouth(c, r, u, ev):
    """Inside the archerfish's mouth, side view: it gulps water, its tongue presses up against a groove in the
    roof of its mouth, and the groove becomes a closed pipe that the water is pushed along."""
    g0, g1 = -r * 0.42 - 44, -r * 0.42                               # the groove: a channel along the roof
    c.set_source_rgb(0.80, 0.38, 0.45)                               # roof of the mouth
    c.rectangle(-r, -r, 2 * r, r * 0.58)
    c.fill()
    c.set_source_rgb(0.45, 0.14, 0.22)
    c.rectangle(-r, g0, 2 * r, g1 - g0)
    c.fill()
    water = clamp(u / 0.25)                                          # gulp: water fills the mouth
    c.set_source_rgba(0.45, 0.80, 1.0, 0.85 * water)
    c.rectangle(-r, g0, 2 * r, r * 2)
    c.fill()
    rise = ease(clamp((u - 0.25) / 0.35))                            # the tongue presses up under the groove
    ty = lerp(r * 0.60, g1, rise)
    c.set_source_rgb(0.98, 0.55, 0.62)
    c.move_to(-r, r)
    c.line_to(-r, ty + 6)
    c.curve_to(-r * 0.3, ty - 4 * (1 - rise), r * 0.3, ty - 4 * (1 - rise), r, ty + 6)
    c.line_to(r, r)
    c.close_path()
    c.fill()
    lab = lambda t, xx, yy, a: text(c, t, xx, yy, 36, fill=(1, 1, 1), sw=7, alpha=a)
    lab("ROOF", 0, -r * 0.78, 1.0)
    lab("TONGUE", 0, lerp(r * 0.80, g1 + 100, rise), clamp((u - 0.2) / 0.1))
    if rise > 0.98:                                                  # the pipe: water squeezed along the groove
        push = clamp((u - 0.6) / 0.4)
        c.set_source_rgb(0.10, 0.55, 1.0)
        c.rectangle(-r, g0 + 4, 2 * r, g1 - g0 - 8)
        c.fill()
        c.set_source_rgba(1, 1, 1, 0.95)
        c.set_line_width(6)
        for k in range(6):                                           # water flowing along the pipe
            xx = -r + ((k / 6 + push * 1.5) % 1) * 2 * r
            c.move_to(xx - 22, (g0 + g1) / 2)
            c.line_to(xx + 10, (g0 + g1) / 2)
        c.stroke()
        lab("= PIPE", 0, g1 + 46, clamp((u - 0.62) / 0.1))


def _panel_hag_threads(c, r, u, ev):
    """Hagfish slime up close: tiny balls of thread ("balls"), then they unroll like yarn and catch the water
    ("unroll"), the slime filling the window."""
    rng = random.Random(5)
    balls = [(rng.uniform(-0.55, 0.55) * r, rng.uniform(-0.55, 0.55) * r) for _ in range(6)]
    unroll = ev.get("step") == "unroll"
    k = ease(u) if unroll else 0.0
    if unroll:
        c.set_source_rgba(0.80, 0.95, 0.90, 0.55 * k)                # the water turning to slime
        c.paint()
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    for i, (bx, by) in enumerate(balls):
        if unroll:                                                   # a thread unrolls out of each ball
            ang = i * 1.05
            c.set_source_rgba(0.55, 0.30, 0.38, 0.95)
            c.set_line_width(11)
            c.move_to(bx, by)
            n = 24
            for j in range(1, n + 1):
                d = r * 1.3 * k * j / n
                c.line_to(bx + math.cos(ang) * d - math.sin(ang) * 14 * math.sin(j * 0.9),
                          by + math.sin(ang) * d + math.cos(ang) * 14 * math.sin(j * 0.9))
            c.stroke()
        if unroll:                                               # water caught in the net of threads
            for q in range(5):
                d = r * 1.1 * k * (q + 1) / 6
                circle(c, bx + math.cos(i * 1.05) * d, by + math.sin(i * 1.05) * d + 10 * math.sin(q),
                       14 * k, (0.25, 0.60, 1.0), alpha=0.9 * k)
        size = (0.20 * r) * (clamp(u / 0.15) if not unroll else 1 - 0.7 * k)
        circle(c, bx, by, size, (0.95, 0.80, 0.80), alpha=1)
        c.set_source_rgba(0.6, 0.35, 0.40, 0.9)
        c.set_line_width(3)
        for q in range(3):
            c.arc(bx, by, size * (0.35 + 0.25 * q), 0.3 * q, 0.3 * q + 4)
            c.stroke()


def _panel_jet_merge(c, r, u, ev):
    """The archerfish's trick up close: the water at the back of the jet flies faster than the water at the
    front, catches up, and they pile into one heavy blob that hits the bug."""
    c.set_source_rgb(0.70, 0.88, 1.0)
    c.paint()
    n = 6
    x0, x1 = -r * 0.85, r * 0.55
    k = ease(clamp(u / 0.8))
    for i in range(n):                                       # drop 0 is the front, drop n-1 the back
        start = x0 + (n - 1 - i) * 0 - i * r * 0.22
        speed = 1.0 + 0.6 * i                                # the back is faster
        x = min(x1, start + (x1 - x0 + i * r * 0.22) * min(1.0, k * speed / (1 + 0.6 * (n - 1)) * 1.6))
        circle(c, x, 0, r * 0.07, (0.10, 0.55, 1.0), alpha=1.0 if x < x1 - 2 else 0.0)
        if x < x1 - 2:                                       # speed streaks: longer behind faster drops
            c.set_source_rgba(1, 1, 1, 0.9)
            c.set_line_width(5)
            c.move_to(x - r * 0.08, 0)
            c.line_to(x - r * (0.12 + 0.05 * i), 0)
            c.stroke()
    blob = clamp((k - 0.55) / 0.45)
    if blob > 0:
        circle(c, x1, 0, r * (0.08 + 0.18 * blob), (0.10, 0.55, 1.0), alpha=1.0)
        circle(c, x1 - r * 0.05, -r * 0.06, r * 0.05 * blob, (1, 1, 1), alpha=0.8)
    text(c, "FAST", -r * 0.55, r * 0.50, 46, fill=(1, 1, 1), sw=7, alpha=1.0)
    text(c, "SLOW", r * 0.45, r * 0.50, 46, fill=(1, 1, 1), sw=7, alpha=1.0 - blob)
    text(c, "BLOB!", x1 - r * 0.05, -r * 0.42, 54, fill=(1, 1, 1), sw=8, alpha=blob)


def _lab(c, t, x, y, a=1.0, size=36):
    text(c, t, x, y, size * 0.8, fill=(1, 1, 1), sw=7, alpha=a)     # reviewers: labels were clipped by the window


def _panel_lizard_eye(c, r, u, ev):
    """The horned lizard's eye up close: the veins that drain the head squeeze shut (a clamp), blood pools in the
    small vessels round the eyelid, they swell (a pressure bar fills) and pop at the end."""
    c.set_source_rgb(0.86, 0.72, 0.50)                               # scaly skin
    c.paint()
    swell = ease(clamp(u / 0.8))
    for k in range(7):                                               # little vessels round the eye, swelling
        ang = -2.6 + k * 0.62
        x0, y0 = math.cos(ang) * r * 0.30, math.sin(ang) * r * 0.22
        x1, y1 = math.cos(ang) * r * 0.75, math.sin(ang) * r * 0.62
        c.set_source_rgba(0.80, 0.08, 0.12, 0.95)
        c.set_line_width(6 + 16 * swell)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.move_to(x0, y0)
        c.curve_to(lerp(x0, x1, 0.4) + 12, lerp(y0, y1, 0.4) - 10, lerp(x0, x1, 0.7) - 8, lerp(y0, y1, 0.7) + 6, x1, y1)
        c.stroke()
    c.save()                                                         # the eye
    c.scale(1.0, 0.62)
    c.arc(0, 0, r * 0.30, 0, 2 * math.pi)
    c.set_source_rgb(0.98, 0.86, 0.25)
    c.fill_preserve()
    c.set_source_rgb(*INK)
    c.set_line_width(6)
    c.stroke()
    c.restore()
    circle(c, 0, 0, r * 0.11, INK)
    # the drain vein squeezed shut: a clamp closes on it
    shut = ease(clamp(u / 0.3))
    c.set_source_rgb(0.55, 0.10, 0.20)
    c.rectangle(-r, r * 0.55, 2 * r, r * 0.16)
    c.fill()
    for side in (-1, 1):
        c.set_source_rgb(0.25, 0.25, 0.30)
        c.rectangle(-r * 0.10, r * 0.63 + side * lerp(r * 0.24, r * 0.08, shut) - r * 0.04, r * 0.20, r * 0.08)
        c.fill()
    _lab(c, "VEIN SHUT", 0, r * 0.88, clamp((u - 0.15) / 0.1), 32)
    bar = clamp((u - 0.25) / 0.6)                                    # pressure gauge
    c.set_source_rgb(1, 1, 1)
    _rr(c, -r * 0.55, -r * 0.86, r * 1.1, r * 0.12, r * 0.05)
    c.fill()
    c.set_source_rgb(0.90, 0.10, 0.12)
    _rr(c, -r * 0.55, -r * 0.86, r * 1.1 * bar + 1, r * 0.12, r * 0.05)
    c.fill()
    _lab(c, "PRESSURE", 0, -r * 0.60, clamp((u - 0.25) / 0.1), 32)
    pop = clamp((u - 0.86) / 0.14)
    if pop > 0:
        for j in range(8):
            ang = j * 0.79
            circle(c, math.cos(ang) * r * (0.35 + 0.4 * pop), math.sin(ang) * r * (0.25 + 0.3 * pop),
                   r * 0.05 * (1 - 0.5 * pop), (0.90, 0.06, 0.10))
        _lab(c, "POP!", r * 0.42, -r * 0.22, pop, 44)


def _panel_cucumber_tubes(c, r, u, ev):
    """Sea cucumber threads up close: folded white tubes fill with water (blue arrows) and stretch out long,
    a ruler counts up to 20x, and they turn sticky (shine) at the end."""
    c.set_source_rgb(0.10, 0.36, 0.55)
    c.paint()
    grow = ease(clamp((u - 0.15) / 0.65))
    for k in range(4):
        y0 = -r * 0.45 + k * r * 0.30
        length = lerp(r * 0.12, r * 1.75, grow)
        c.set_source_rgba(0.97, 0.97, 0.93, 1)
        c.set_line_width(16)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.move_to(-r * 0.85, y0)
        n = 20
        for j in range(1, n + 1):
            d = length * j / n
            c.line_to(-r * 0.85 + d, y0 + 8 * math.sin(j * 1.3 + k) * (1 - grow * 0.6))
        c.stroke()
        if grow < 0.98:
            circle(c, -r * 0.85 + length * 0.5, y0, 9, (0.40, 0.75, 1.0), alpha=0.95 * (1 - grow))
    _lab(c, "WATER IN", -r * 0.20, -r * 0.72, clamp(u / 0.1) * (1 - clamp((u - 0.5) / 0.1)), 34)
    _lab(c, "UP TO 20x LONGER", 0, r * 0.74, clamp((u - 0.2) / 0.1), 40)     # the number said, from the start
    if u > 0.82:
        _lab(c, "STICKY!", 0, -r * 0.72, clamp((u - 0.82) / 0.08), 44)


def _panel_beetle_tanks(c, r, u, ev):
    """Inside the bombardier beetle: two tanks (FUEL and TRIGGER) side by side with a valve between; on
    "mix" the valve opens, they flow into one chamber and it flashes hot."""
    c.set_source_rgb(0.20, 0.16, 0.12)
    c.paint()
    mix = ev.get("step") == "mix"
    for side, name, col in ((-1, "FUEL", (0.40, 0.75, 0.30)), (1, "TRIGGER", (0.95, 0.70, 0.20))):
        cx = side * r * 0.45
        _rr(c, cx - r * 0.30, -r * 0.55, r * 0.60, r * 0.80, r * 0.12)
        c.set_source_rgb(1, 1, 1)
        c.set_line_width(6)
        c.stroke_preserve()
        level = 1.0 - (ease(clamp(u / 0.6)) * 0.6 if mix else 0.0)
        c.save()
        c.clip()
        c.set_source_rgb(*col)
        c.rectangle(cx - r * 0.30, -r * 0.55 + r * 0.80 * (1 - level * clamp(u / 0.2 + (1 if mix else 0))),
                    r * 0.60, r * 0.80)
        c.fill()
        c.restore()
        _lab(c, name, cx, -r * 0.68, clamp(u / 0.15 + (1 if mix else 0)), 32)
    if mix:
        k = ease(clamp(u / 0.6))
        _rr(c, -r * 0.35, r * 0.35, r * 0.70, r * 0.42, r * 0.1)          # the reaction chamber
        c.set_source_rgb(lerp(0.4, 1.0, k), lerp(0.4, 0.45, k), lerp(0.4, 0.10, k))
        c.fill_preserve()
        c.set_source_rgb(1, 1, 1)
        c.stroke()
        for side in (-1, 1):                                          # flow down into it
            c.set_source_rgba(0.95, 0.85, 0.40, 0.9 * k)
            c.set_line_width(12)
            c.move_to(side * r * 0.45, r * 0.25)
            c.line_to(side * r * 0.18, r * 0.45)
            c.stroke()
        if u > 0.65:
            h = clamp((u - 0.65) / 0.35)
            for j in range(6):
                circle(c, math.cos(j) * r * 0.25 * h, r * 0.55 + math.sin(j) * r * 0.12 * h, r * 0.08 * (1 - h) + 6,
                       (1, 1, 1), alpha=0.8 * (1 - h))
            _lab(c, "100°C!", 0, r * 0.88, h, 44)
    else:
        _lab(c, "KEPT APART", 0, r * 0.62, clamp((u - 0.4) / 0.15), 38)


def _panel_eel_cells(c, r, u, ev):
    """Electric eel cells up close: flat cells like coins, each with a + and a - side; "one" shows a single cell
    with a tiny spark; "stack" lines them up in a row and a meter adds their charges up."""
    c.set_source_rgb(0.12, 0.14, 0.22)
    c.paint()
    stack = ev.get("step") == "stack"
    n = 7 if stack else 1
    show = n if not stack else max(1, int(1 + ease(clamp(u / 0.7)) * (n - 1)))
    w = r * 0.20
    x0 = -(n - 1) * w * 0.55
    for i in range(show):
        cx = x0 + i * w * 1.1 if stack else 0
        _rr(c, cx - w * 0.45, -r * 0.35, w * 0.9, r * 0.70, w * 0.2)
        c.set_source_rgb(0.98, 0.78, 0.30)
        c.fill_preserve()
        c.set_source_rgb(*INK)
        c.set_line_width(4)
        c.stroke()
        text(c, "+", cx, -r * 0.18, 34, fill=INK, sw=0)
        text(c, "-", cx, r * 0.22, 40, fill=INK, sw=0)
    if not stack:
        k = clamp((u - 0.3) / 0.4)
        _bolt(c, w * 0.6, -r * 0.1, -0.4, r * 0.25 * k + 1, 3, 4)
        _lab(c, "TINY CHARGE", 0, r * 0.62, clamp((u - 0.2) / 0.1), 38)
    else:
        _lab(c, "860 VOLTS", 0, r * 0.62, clamp((u - 0.80) / 0.1), 40)   # only the said figure, never a count


def _panel_mantis_spring(c, r, u, ev):
    """The mantis shrimp's arm up close: a saddle-shaped spring (a curved band) bends tighter and tighter as the
    club is cocked (a latch holds it), storing energy (a bar fills)."""
    c.set_source_rgb(0.10, 0.40, 0.48)
    c.paint()
    k = ease(clamp(u / 0.75))
    bend = lerp(0.15, 0.85, k)
    c.set_source_rgb(0.98, 0.45, 0.30)
    c.set_line_width(30)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.move_to(-r * 0.6, r * 0.10)
    c.curve_to(-r * 0.2, r * 0.10 - r * bend, r * 0.2, r * 0.10 - r * bend, r * 0.6, r * 0.10)
    c.stroke()
    _lab(c, "SADDLE SPRING", 0, r * 0.42, clamp(u / 0.15), 34)
    circle(c, r * 0.62, r * 0.10, r * 0.10, (0.25, 0.25, 0.30))       # the latch
    _lab(c, "LATCH", r * 0.62, -r * 0.08, clamp((u - 0.2) / 0.1), 28)
    c.set_source_rgb(1, 1, 1)
    _rr(c, -r * 0.55, -r * 0.80, r * 1.1, r * 0.12, r * 0.05)
    c.fill()
    c.set_source_rgb(1.0, 0.80, 0.15)
    _rr(c, -r * 0.55, -r * 0.80, r * 1.1 * k + 1, r * 0.12, r * 0.05)
    c.fill()
    _lab(c, "ENERGY STORED", 0, -r * 0.55, clamp((u - 0.1) / 0.1), 32)


def _panel_skunk_glands(c, r, u, ev):
    """Under the skunk's tail, up close: two round stink glands sit in black fur; muscle bands round them squeeze
    in (red arrows), the glands shrink and two jets of yellow-green spray shoot out through their nozzles."""
    c.set_source_rgb(0.10, 0.10, 0.12)                               # black fur
    c.paint()
    c.set_source_rgb(0.96, 0.96, 0.96)                               # the white stripe running down the tail
    c.rectangle(-r, -r, 2 * r, r * 0.28)
    c.fill()
    sq = ease(clamp((u - 0.25) / 0.35))                              # the muscles squeeze
    for side in (-1, 1):
        gx, gy = side * r * 0.36, r * 0.12
        gr = r * 0.24 * (1 - 0.28 * sq)
        c.set_source_rgb(0.85, 0.28, 0.30)                           # muscle band round the gland
        c.set_line_width(14 + 10 * sq)
        c.arc(gx, gy, gr + 16, 0, 2 * math.pi)
        c.stroke()
        circle(c, gx, gy, gr, SPRAY_COLORS["stink"][0], alpha=1.0)
        circle(c, gx - gr * 0.3, gy - gr * 0.3, gr * 0.25, (1, 1, 1), alpha=0.55)
        if 0 < sq < 1 or u > 0.3:                                    # squeeze arrows pointing in
            for a in (0.0, math.pi):
                ax = gx + math.cos(a) * (gr + 52)
                c.set_source_rgba(1.0, 0.35, 0.30, clamp((u - 0.2) / 0.1))
                c.set_line_width(8)
                c.move_to(ax, gy)
                c.line_to(ax - math.cos(a) * 26, gy)
                c.stroke()
        jet = clamp((u - 0.6) / 0.35)                                # the spray shoots out of the nozzle
        if jet > 0:
            for k in range(9):
                t = (k / 9 + u * 3) % 1 * jet
                circle(c, gx + side * 10 * t, gy - gr - 10 - t * r * 0.9, 11 * (1 - 0.5 * t) + 4,
                       SPRAY_COLORS["stink"][k % 3], alpha=0.95)
    _lab(c, "2 GLANDS", 0, r * 0.68, clamp(u / 0.1), 44)
    if u > 0.3:
        _lab(c, "SQUEEZE!", 0, -r * 0.58, clamp((u - 0.3) / 0.1), 44)


def _panel_puffer_stomach(c, r, u, ev):
    """Inside the pufferfish: water rushes in through the mouth (arrows) into a folded stomach that stretches
    into a big round balloon, pushing the body round with it."""
    c.set_source_rgb(0.20, 0.55, 0.85)                               # sea water
    c.paint()
    fill = ease(clamp((u - 0.15) / 0.7))
    br = r * (0.42 + 0.30 * fill)                                     # the body grows round
    circle(c, -r * 0.08, r * 0.05, br + 8, (0.20, 0.14, 0.08), alpha=1.0)
    circle(c, -r * 0.08, r * 0.05, br, (0.96, 0.84, 0.48), alpha=1.0)
    sr = br * (0.35 + 0.55 * fill)                                    # the stretchy stomach inside fills up
    circle(c, -r * 0.12, r * 0.08, sr, (0.95, 0.55, 0.62), alpha=1.0)
    circle(c, -r * 0.12, r * 0.08, sr * 0.82, (0.45, 0.80, 1.0), alpha=0.9 * fill)
    mx = -r * 0.08 + br                                              # the mouth, at the front
    for k in range(5):                                               # water rushing in
        t = (k / 5 + u * 2.5) % 1
        xx = lerp(r * 0.98, mx + 6, t)
        c.set_source_rgba(1, 1, 1, 0.9 * (1 - fill * 0.5))
        c.set_line_width(7)
        c.move_to(xx, r * 0.05 + (k - 2) * 10)
        c.line_to(xx - 26, r * 0.05 + (k - 2) * 10)
        c.stroke()
    _lab(c, "WATER IN", 0, -r * 0.62, clamp(u / 0.1), 44)
    if u > 0.35:
        _lab(c, "STOMACH", 0, r * 0.70, clamp((u - 0.35) / 0.1), 44)


PANELS = {"archer_mouth": _panel_archer_mouth, "hag_threads": _panel_hag_threads, "jet_merge": _panel_jet_merge,
          "lizard_eye": _panel_lizard_eye, "cucumber_tubes": _panel_cucumber_tubes, "beetle_tanks": _panel_beetle_tanks,
          "eel_cells": _panel_eel_cells, "mantis_spring": _panel_mantis_spring,
          "skunk_glands": _panel_skunk_glands, "puffer_stomach": _panel_puffer_stomach}
KEY_ACTIONS = ("shoot", "kick", "swallow", "spit", "blast", "zap", "lunge", "bite", "spray")


PAINTERS = {"g_stage": g_stage}
REQUIRED = {"g_stage": ("beats",)}
EVENT_KEYS = {"enter": ("id", "emoji", "x", "y"), "tag": ("id", "text"), "untag": ("id",),
              "move": ("id", "x", "y"), "lunge": ("id", "to"), "kick": ("id", "to", "x", "y"),
              "swallow": ("id", "by"), "blast": ("id",), "spit": ("id", "x", "y"), "spray": ("id", "x", "y"),
              "note": ("text", "x", "y"), "stamp": ("text", "on"), "eyes": ("id",), "eyesoff": ("id",),
              "wander": ("id", "x", "y"), "shoot": ("id", "to", "x", "y"), "zap": ("id",), "goo": ("id",), "ooze": ("id",),
              "tubes": ("id", "to"),
              "exit": ("id",), "sky": (), "squeeze": ("id",), "puff": ("id",), "measure": ("id", "to"), "bite": ("id", "to"), "dart": ("id", "to"), "gag": ("id",),
              "panel": ("kind", "x", "y"), "pickup": ("id", "item"), "drop": ("id", "item", "x", "y"), "act": ("id", "pose"),
              "crack": ("id",), "break": ("id",), "bubbles": ("id",)}


def emojis(sc) -> list:
    return [ev["emoji"] for ev in sc.get("beats", []) if ev.get("do") == "enter"]


# Owner 2026-12-29: "you're talking about it in words while you're showing it ... You have to show the shell crack ...
# what we are talking exactly is what the animation is doing." In a scene with "acting", every action word the
# narration says must be acted out on screen right there: a beat (not a text) lands on it or within 3 words of it.
ACTION_WORDS = set("""punch punches punched hit hits smash smashes smashed crack cracks cracked break breaks broke
fire fires fired shoot shoots shot spray sprays sprayed squirt squirts spit spits bite bites grab grabs grabbed wrap
wraps wrapped swallow swallows eat eats gulp gulps blow blows puff puffs inflates zap zaps shock shocks sting stings
jump jumps leap leaps swim swims swam run runs flee flees hide hides chase chases attack attacks throw throws knock
knocks flies fly pull pulls lock locks bend bends ooze oozes squeeze squeezes explode explodes pop pops rip rips strike
strikes launch launches choke chokes gag gags lift lifts aim aims slam slams snap snaps spin spins curl curls stick
sticks blast blasts burst bursts boil boils swell swells shrink shrinks escape escapes drop drops fall falls dive dives
lunge lunges flip flips shake shakes roll rolls tangle tangles clog clogs sneak sneaks""".split())
NOT_ACTION = ("tag", "untag", "note", "stamp", "measure", "sky")


def unacted(sc) -> list:
    """Action words this scene says with nothing acted out on them (scenes with "acting")."""
    misses = []
    acts = [b for b in sc.get("beats", []) if b.get("do") not in NOT_ACTION and b.get("say") and not b.get("_idle")]
    for line in sc.get("lines", []):
        if line.strip().endswith("?"):                # the question poses it; the story acts it out
            continue
        toks = sync.tokens(line)
        at = [i for b in acts for i, w in enumerate(toks) if sync.same_word(sync.tokens(b["say"].split("#")[0])[0], w)]
        for i, w in enumerate(toks):
            if w in ACTION_WORDS and not any(abs(i - j) <= 3 for j in at):
                misses.append(f"'{w}' in \"{line}\"")
    return misses


# Owner 2026-12-30, on the skunk and pufferfish Shorts: "the characters are jumping and not doing anything useful",
# "especially the two characters jumping, like shaking without anything and no additional animation". A "move" to
# (about) the same spot is a hop or a bob in place, not an action: it never counts as acting a narrated word, and a
# Short may bob a character in place at most IDLE_MAX times in all.
IDLE_PX, IDLE_MAX = 80, 1


def _mark_idle(script: dict) -> list:
    """Flag every in-place "move" (under IDLE_PX from where the actor stands) with _idle; return them."""
    pos, size, idle = {}, {}, []
    for idx, sc in enumerate(script["scenes"]):
        if sc.get("painter") != "g_stage":
            continue
        for ev in sc["beats"]:
            kind, who = ev.get("do"), ev.get("id")
            if kind == "enter" and "x" in ev:
                pos[who] = (ev["x"], ev["y"])
                size[who] = ev.get("size", 300)
            elif kind in ("move", "wander") and who in pos and "x" in ev:
                (x0, y0), (x1, y1) = pos[who], (ev["x"], ev["y"])
                grows = "size" in ev and abs(ev["size"] - size.get(who, ev["size"])) >= 0.15 * size.get(who, ev["size"])
                if abs(x1 - x0) + abs(y1 - y0) < IDLE_PX and not grows and not ev.get("spin"):
                    ev["_idle"] = True
                    idle.append(f"scene {idx}: {who} hops in place on '{ev.get('say') or ev.get('at')}'")
                pos[who] = (x1, y1)
                size[who] = ev.get("size", size.get(who, 300))
    return idle


def link(script: dict) -> None:
    """Check every beat and give each g_stage scene the beats of the g_stage scenes before it (the stage so far)."""
    prior = []
    ids = set()
    idle = _mark_idle(script)
    if len(idle) > IDLE_MAX:
        raise ValueError(f"g_stage: characters bob or jump in place instead of acting ({len(idle)} times; at most "
                         f"{IDLE_MAX}): {'; '.join(idle[:4])}. Give each line a real action (owner: \"the characters "
                         f"are jumping and not doing anything useful\")")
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
            if ev.get("say") and not sync.spoken_at(ev["say"].split("#")[0], said):
                raise ValueError(f"g_stage: scene {idx} beat {j}: '{ev['say']}' is never said in that scene")
            if kind in ("pickup", "drop") and ev["item"] not in ids:
                raise ValueError(f"g_stage: scene {idx} beat {j} ({kind}): no actor {ev['item']!r} to carry")
            if kind == "panel" and ev["kind"] not in PANELS:
                raise ValueError(f"g_stage: scene {idx} beat {j}: no close-up panel {ev['kind']!r}")
            if kind in KEY_ACTIONS:                         # owner 2026-12-28: "You showed it shooting 2 times"
                done = [b for b in prior + sc["beats"][:j] if b.get("do") == kind]
                if done:
                    raise ValueError(f"g_stage: scene {idx} beat {j}: the {kind!r} action happens twice; a key "
                                     f"action happens once per Short (no repeats)")
            if kind == "act" and ev["pose"] not in POSES:
                raise ValueError(f"g_stage: scene {idx} beat {j}: unknown pose {ev['pose']!r}")
            if kind in ("lunge", "kick", "shoot", "measure", "bite", "dart", "tubes") and ev["to"] not in ids:
                raise ValueError(f"g_stage: scene {idx} beat {j} ({kind}): no actor {ev['to']!r} to hit")
            if kind == "enter":
                ids.add(ev["id"])
                if ev["emoji"].startswith("draw:") and ev["emoji"][5:] not in DRAWN:
                    raise ValueError(f"g_stage: scene {idx} beat {j}: no drawn animal {ev['emoji']!r}")
            elif kind in ("tag", "untag", "move", "lunge", "kick", "swallow", "blast", "spit", "spray", "eyes",
                          "eyesoff", "wander", "shoot", "zap", "goo", "exit", "pickup", "drop", "act", "squeeze", "puff",
                          "measure", "bite", "dart", "gag", "ooze", "tubes", "crack", "break", "bubbles") and ev["id"] not in ids:
                raise ValueError(f"g_stage: scene {idx} beat {j} ({kind}): no actor {ev['id']!r} yet")
        if sc.get("acting") and unacted(sc):
            raise ValueError(f"g_stage: scene {idx}: the narration says an action the picture doesn't act out "
                             f"(owner: what we say is what the animation does): {'; '.join(unacted(sc)[:4])}")
        sc["_prior"] = list(prior)
        prior += sc["beats"]


def visual_texts(sc) -> list:
    return [ev["text"] for ev in sc.get("beats", []) if ev.get("do") in TEXT_EVENTS and ev.get("text")]
