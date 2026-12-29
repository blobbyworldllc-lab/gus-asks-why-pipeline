"""Animation level (owner 2026-12-29: "Needs to be animated more", "the animations are still pictures that are
moving a little bit here and there. We just want to increase the animation level").

The characters must act: their bodies travel, crouch, squash, stretch and react. A picture that only drifts or
breathes is not animation. How it is measured: every frame, the stage (topics/stage.py) notes how far each
character's body moved since the frame before (position plus squash, stretch and turn, in pixels). make_short
collects the notes and check() fails a video (scripts with "acting") where the characters stand still too long or
act too little of the time. Camera moves don't count: only the characters' own motion does.
"""
from __future__ import annotations

MOTION: list = []                    # this frame's characters: (id, pixels moved since the frame before)

LIVE = 3.0                           # px a frame (90 px/s at 30 fps): a body really moving, not drifting or breathing
MAX_STILL_S = 2.5                    # nobody may stand still longer than this
MIN_SHARE = 0.45                     # and the characters must be moving at least this share of the time
SKIP_S = 0.6                         # the very first moment of a video (the hook frame) may be still


def reset() -> None:
    MOTION.clear()


def note(aid: str, px: float) -> None:
    MOTION.append((aid, round(float(px), 2)))


def level(track: list, fps: int = 30, step: int = 1) -> dict:
    """track: [(frame, scene, cams, moves), ...] in frame order. Returns the share of lively frames and the
    longest stretch with no character moving, in seconds."""
    frames = [(t[0], max([m for _, m in t[3]] or [0.0])) for t in track if len(t) > 3]
    frames = [(f, m) for f, m in frames if f / fps >= SKIP_S]
    if not frames:
        return {"share": 0.0, "still_s": 0.0, "at": 0.0, "frames": 0}
    live = [m >= LIVE for _, m in frames]
    best, run, start, at = 0, 0, 0, 0
    for (f, _), ok in zip(frames, live):
        if ok:
            run = 0
        else:
            if run == 0:
                start = f
            run += step
            if run > best:
                best, at = run, start
    return {"share": round(sum(live) / len(live), 3), "still_s": round(best / fps, 2), "at": round(at / fps, 2),
            "frames": len(frames)}


def check(track: list, fps: int = 30, step: int = 1) -> tuple[list, dict]:
    lv = level(track, fps, step)
    probs = []
    if lv["still_s"] > MAX_STILL_S:
        probs.append(f"the characters stand still for {lv['still_s']} s from {lv['at']} s (max {MAX_STILL_S} s): "
                     f"act it out, don't hold a picture")
    if lv["share"] < MIN_SHARE:
        probs.append(f"the characters move only {lv['share']:.0%} of the time (need {MIN_SHARE:.0%}): too stiff")
    return probs, lv
