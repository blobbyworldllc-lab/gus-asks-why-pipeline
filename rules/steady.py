"""Steady camera, shared with Gus Asks Why (codeart/steady.py there; owner 2026-12-28: "I asked for animation,
not to shake the video"). Keep the two in step.

Motion comes from the characters and objects acting. The whole frame never shakes, never zoom-punches, never
bounces and never flashes white. The camera may only push in or pan slowly and smoothly.

How it is enforced here: topics/iso.py cam_track() gives the place camera of every frame (a cut between scenes
is allowed; inside a scene the camera may only push or pan slowly), and make_short fails the render before any
frame is drawn when check() finds:
  - a jump: the frame's zoom or position changes faster than a slow push or pan ever does,
  - a shake, bounce or punch: the frame's zoom or position speeds up or turns round more sharply than a slow,
    eased camera move ever does,
  - a flash: the whole picture brightens and darkens again within a few frames.
"""
from __future__ import annotations

CAM: list = []                       # this frame's whole-frame transforms: (label, zoom, x0, y0)

MAX_DK = 0.006                       # per frame, relative zoom: a slow push changes zoom ~0.001 a frame
MAX_DXY = 25.0                       # px per frame: a smooth pan or follow
MAX_AK = 0.0004                      # per frame squared, relative zoom: how sharply the zoom may speed up or slow down
MAX_AXY = 3.0                        # px per frame squared: how sharply the picture's motion may change
FLASH = 14.0                         # mean brightness (0-255) up and back down by this much = a flash
FLASH_FRAMES = 6


def reset() -> None:
    CAM.clear()


def note(c, label: str) -> None:
    from draw import SCALE
    xx, _, _, _, x0, y0 = (v / SCALE for v in c.get_matrix())
    CAM.append((label, round(xx, 5), round(x0, 2), round(y0, 2)))


def check(track: list, step: int = 1) -> list[str]:
    """track: [(frame, scene, [(label, zoom, x0, y0), ...]), ...] in frame order. step = frames between entries."""
    series: dict = {}
    for f, scene, cams, *_ in track:
        seen: dict = {}
        for label, k, x0, y0 in cams:
            n = seen.get(label, 0)
            seen[label] = n + 1
            series.setdefault((scene, label, n), []).append((f, k, x0, y0))
    probs = []
    for (scene, label, _), pts in sorted(series.items()):
        prev_v = None
        for (f0, k0, x0, y0), (f1, k1, x1, y1) in zip(pts, pts[1:]):
            if f1 - f0 != step:
                prev_v = None
                continue
            v = ((k1 - k0) / k0 / step, (x1 - x0) / step, (y1 - y0) / step)    # per frame
            if abs(v[0]) > MAX_DK or max(abs(v[1]), abs(v[2])) > MAX_DXY:
                probs.append(f"frame {f1} (scene {scene}, {label}): the whole picture jumps "
                             f"(zoom {v[0]:+.4f}, move {v[1]:+.1f},{v[2]:+.1f} px a frame)")
                break
            if prev_v is not None:
                ak = abs(v[0] - prev_v[0]) / step
                axy = max(abs(v[1] - prev_v[1]), abs(v[2] - prev_v[2])) / step
                if ak > MAX_AK or axy > MAX_AXY:
                    probs.append(f"frame {f1} (scene {scene}, {label}): the whole picture shakes, bounces or "
                                 f"zoom-punches (zoom jerk {ak:.5f}, move jerk {axy:.1f} px)")
                    break
            prev_v = v
    return probs


def flashes(luma: list, fps: int = 30) -> list[str]:
    """luma: mean brightness of every frame. A white flash brightens the whole picture and drops back fast."""
    probs = []
    w = FLASH_FRAMES
    i = w
    while i < len(luma) - w:
        y = luma[i]
        if y - luma[i - w] > FLASH and y - luma[i + w] > FLASH:
            probs.append(f"frame {i} ({i / fps:.2f}s): the whole picture flashes")
            i += 2 * w
        else:
            i += 1
    return probs
