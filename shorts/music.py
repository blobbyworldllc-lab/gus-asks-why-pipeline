"""Short music stings for the long films, written here as code: an original tune, so it is ours to use in
monetized videos with no licence and no Content ID claim (owner 2026-12-29: "an intro music at the start and end,
and in between some transitions ... I don't want music when you're talking"; "enticing, but not too overbearing
or overjarring").

Rules (AGENTS.md rule 12): music plays only on the intro and outro bumpers and the short transitions between
chapters, never under narration. It is light and short: soft marimba-like plucks, a gentle kick, a soft pad, and
it sits well under the voice level (peak -8 dBFS, mastered about 8 LU under the voice).
"""
from __future__ import annotations

import math

import numpy as np

SR = 48000
PEAK = 0.40                      # about -8 dBFS peak, around 8 LU under the voice: present, never loud


def _t(sec: float) -> np.ndarray:
    return np.arange(int(sec * SR)) / SR


def _note(name: str) -> float:
    names = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
    n, octv = names[name[0]] + (1 if "#" in name else 0), int(name[-1])
    return 440.0 * 2 ** ((n + 12 * (octv + 1) - 69) / 12)


def _pluck(f: float, dur: float = 0.9, bright: float = 1.0) -> np.ndarray:
    """A soft marimba-like note: a sine with a quick FM sparkle that fades, and a gentle attack."""
    t = _t(dur)
    env = np.exp(-t * 6.0) * (1 - np.exp(-t * 900))
    mod = bright * 1.6 * np.exp(-t * 14) * np.sin(2 * np.pi * 4 * f * t)
    return env * (np.sin(2 * np.pi * f * t + mod) + 0.25 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t * 9))


def _pad(freqs: list[float], dur: float) -> np.ndarray:
    """A soft chord that swells in and fades out (detuned sines, no buzz)."""
    t = _t(dur)
    env = np.minimum(1, t / 0.25) * np.minimum(1, np.maximum(0, (dur - t) / 0.6))
    out = sum(np.sin(2 * np.pi * f * t) + 0.6 * np.sin(2 * np.pi * f * 1.004 * t + 1) for f in freqs)
    return env * out / (len(freqs) * 1.6)


def _kick(dur: float = 0.35) -> np.ndarray:
    t = _t(dur)
    f = 50 + 70 * np.exp(-t * 30)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 11)


def _shaker(dur: float = 0.08, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    t = _t(dur)
    n = rng.standard_normal(len(t))
    n = n - np.convolve(n, np.ones(4) / 4, mode="same")          # keep the hiss, drop the rumble
    return n * np.exp(-t * 60) * 0.25


def _whoosh(dur: float = 0.5, seed: int = 1) -> np.ndarray:
    rng = np.random.default_rng(seed)
    t = _t(dur)
    n = np.convolve(rng.standard_normal(len(t)), np.ones(24) / 24, mode="same")
    return n * np.sin(np.pi * t / dur) ** 2 * 0.9


def _add(buf: np.ndarray, x: np.ndarray, at: float, gain: float = 1.0) -> None:
    i = int(at * SR)
    j = min(len(buf), i + len(x))
    if j > i:
        buf[i:j] += gain * x[: j - i]


def _room(x: np.ndarray) -> np.ndarray:
    """A small, soft room: a few quiet echoes so it doesn't sound dry and robotic."""
    out = x.copy()
    for d, g in ((0.043, 0.22), (0.071, 0.16), (0.113, 0.11), (0.167, 0.07)):
        k = int(d * SR)
        out[k:] += g * x[:-k]
    return out


def _master(x: np.ndarray, fade_out: float = 0.25) -> np.ndarray:
    x = _room(x)
    n = int(fade_out * SR)
    x[-n:] *= np.linspace(1, 0, n)
    x[: int(0.01 * SR)] *= np.linspace(0, 1, int(0.01 * SR))
    peak = float(np.max(np.abs(x))) or 1.0
    x = x / peak * PEAK
    left = x
    right = np.concatenate([np.zeros(int(0.004 * SR)), x[: -int(0.004 * SR)]])       # a touch of width
    return np.stack([left, right], 1).astype(np.float32)


BEAT = 60 / 124                  # a light, bouncy tempo


def transition(n: int = 1, dur: float = 3.2) -> np.ndarray:
    """About 3 s between chapters: a whoosh into a rising four-note run, a bright landing chord, then a soft little
    groove that lets the viewer breathe before the next chapter. The run climbs a little higher for each chapter,
    so the countdown feels like it builds. A longer one (dur) works as the halfway breather."""
    buf = np.zeros(int(dur * SR))
    _add(buf, _whoosh(0.45), 0.0, 0.10)
    roots = ["C", "D", "F", "G", "A"]
    r = roots[(n - 1) % len(roots)]
    scale = {"C": ["C5", "E5", "G5", "C6"], "D": ["D5", "F#5", "A5", "D6"], "F": ["F5", "A5", "C6", "F6"],
             "G": ["G4", "B4", "D5", "G5"], "A": ["A4", "C#5", "E5", "A5"]}[r]
    s16 = BEAT / 4
    for i, nm in enumerate(scale):
        _add(buf, _pluck(_note(nm), 0.7), 0.30 + i * s16, 0.55)
    land = 0.30 + 4 * s16
    _add(buf, _kick(), land, 0.55)
    for nm in scale[:3]:
        _add(buf, _pluck(_note(nm) / 2, 1.2, 0.6), land, 0.35)
    _add(buf, _pad([_note(nm) / 2 for nm in scale[:3]], dur - land), land, 0.30)
    beats = int((dur - land - 0.5) / BEAT)
    for b in range(1, beats + 1):                       # a light groove under the card
        t0 = land + b * BEAT
        if b % 2 == 0:
            _add(buf, _kick(), t0, 0.35)
        _add(buf, _shaker(seed=b + n), t0 + BEAT / 2, 0.45)
        _add(buf, _pluck(_note(scale[(b * 2) % 4]), 0.5, 0.7), t0, 0.30)
    return _master(buf, 0.6)


def _groove(buf: np.ndarray, start: float, bars: int) -> None:
    for b in range(bars * 4):
        t0 = start + b * BEAT
        if b % 2 == 0:
            _add(buf, _kick(), t0, 0.45)
        _add(buf, _shaker(seed=b), t0 + BEAT / 2, 0.5)


MOTIF = [("G4", 0, 0.5), ("C5", 0.5, 0.5), ("E5", 1.0, 0.5), ("G5", 1.5, 1.0), ("E5", 2.5, 0.5), ("A5", 3.0, 1.0)]


def intro() -> np.ndarray:
    """About 2.8 s at the start: a cheerful little motif over a light groove, ending on a bright chord."""
    dur = 2.9
    buf = np.zeros(int(dur * SR))
    _groove(buf, 0.0, 1)
    for nm, at, ln in MOTIF:
        _add(buf, _pluck(_note(nm), 0.6 + ln * 0.4), at * BEAT / 2 + 0.05, 0.6)
    land = 2.0 * BEAT + 0.05
    _add(buf, _pad([_note("C4"), _note("E4"), _note("G4")], dur - land), land, 0.35)
    _add(buf, _kick(), land, 0.5)
    _add(buf, _pluck(_note("C6"), 1.2), land, 0.45)
    return _master(buf, 0.5)


def outro() -> np.ndarray:
    """About 4 s at the end: the motif again, then a warm F - G - C finish that fades out."""
    dur = 4.2
    buf = np.zeros(int(dur * SR))
    _groove(buf, 0.0, 2)
    for nm, at, ln in MOTIF:
        _add(buf, _pluck(_note(nm), 0.6 + ln * 0.4), at * BEAT / 2 + 0.05, 0.55)
    for i, ch in enumerate((["F4", "A4", "C5"], ["G4", "B4", "D5"], ["C4", "E4", "G4", "C5"])):
        at = 2.0 * BEAT + i * BEAT
        ln = BEAT if i < 2 else dur - at
        _add(buf, _pad([_note(n) for n in ch], ln + 0.2), at, 0.35)
        _add(buf, _pluck(_note(ch[-1]), 1.0), at, 0.45)
    return _master(buf, 1.2)
