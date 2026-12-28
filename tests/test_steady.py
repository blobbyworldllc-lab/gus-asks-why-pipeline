"""Steady camera (owner 2026-12-28: "I asked for animation, not to shake the video"): motion comes from the
characters; the whole frame never shakes, zoom-punches, bounces or flashes. steady.py fails any render that does."""
import math
import sys
from pathlib import Path

import cairo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "codeart"))
import steady  # noqa: E402
from scenes import SceneTime, camera  # noqa: E402


def _track(zoom_x):
    """zoom_x: [(zoom, x0)] per frame -> a one-scene track."""
    return [(i, 0, [("camera", k, x, 0.0)]) for i, (k, x) in enumerate(zoom_x)]


def test_slow_push_and_pan_pass():
    n = 150
    e = [(i / n) ** 2 * (3 - 2 * i / n) for i in range(n)]
    assert steady.check(_track([(1 + 0.06 * u, -40 * u) for u in e])) == []


def test_zoom_punch_fails():
    zs = [1 + 0.0004 * i + (0.035 * math.sin(math.pi * (i - 40) / 9) if 40 <= i < 49 else 0) for i in range(120)]
    assert steady.check(_track([(z, 0.0) for z in zs]))


def test_shake_fails():
    xs = [14 * math.exp(-(i - 30) / 6) * math.sin((i - 30) * 2) if i >= 30 else 0.0 for i in range(90)]
    assert steady.check(_track([(1.0, x) for x in xs]))


def test_sudden_jump_fails():
    assert steady.check(_track([(1.0, 0.0)] * 10 + [(1.0, 60.0)] * 10))


def test_check_works_on_every_third_frame_too():
    zs = [1 + (0.035 * math.sin(math.pi * (i - 40) / 9) if 40 <= i < 49 else 0) for i in range(0, 120, 3)]
    track = [(i * 3, 0, [("camera", z, 0.0, 0.0)]) for i, z in enumerate(zs)]
    assert steady.check(track, step=3)


def test_white_flash_fails_but_a_cut_does_not():
    flat = [80.0] * 60
    flash = flat[:30] + [200.0, 150.0, 110.0] + flat[33:]
    cut = [80.0] * 30 + [160.0] * 30
    assert steady.flashes(flash)
    assert steady.flashes(cut) == []
    assert steady.flashes(flat) == []


def test_scene_camera_has_no_punch_on_spoken_beats():
    """The old camera() added a zoom punch on every new sentence: the Shorts looked like they shook."""
    sc = {}
    track = []
    for i in range(0, 180):
        t = i / 30
        st = SceneTime(t=t, dur=6.0, sent=0, sp=0, sstart=[0.0, 1.5, 3.0, 4.5], talk=0, T=t, sc=sc)
        c = cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, 4, 4))
        steady.reset()
        camera(c, st, push=0.06, pan=12)
        track.append((i, 0, list(steady.CAM)))
    assert steady.check(track) == []
