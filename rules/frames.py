"""Frame pass, before any video reviewer: the step that took Unseen Ledger's Planet Fitness Short from 6.4-6.8 to
8.0-8.1 (Dec 30, 2026). Free (ffmpeg + numpy), no AI.

  python rules/frames.py <video.mp4> [out_dir]   exit 0 = passed, 3 = failed

1. Automatic checks: the title is already on frame 0 (text edges in the top band), and no stretch over
   MAX_STILL_S seconds where nothing moves in the middle of the frame.
2. Writes the sheets the frame reviewers must score (UNIVERSAL_RULES.md 7): every_second.jpg (one frame a second)
   and first_5s.jpg (4 a second). Pixels can't tell an idle character from an acting one, or 7,000 from 300, so
   acting, numbers-to-scale, a used bottom third, hero size and a recognizable place are judged by people or
   reviewers on these sheets, never skipped."""
from __future__ import annotations

import subprocess
import sys

import numpy as np

W, H = 270, 480                 # analysis size (9:16); 16:9 videos are squeezed, which keeps the ratios
FPS = 4
MAX_STILL_S = 3.0
MOTION_MIN = 0.6                # mean absolute change per pixel (0-255) between frames 0.25 s apart
TITLE_EDGES_MIN = 0.15          # share of strong edges in the 6-22% band of frame 0 (no title: ~0.10, title: ~0.27)


def frames(path: str) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-vf", f"fps={FPS},scale={W}:{H}",
                          "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, H, W).astype(np.float32)


def edges(img: np.ndarray) -> float:
    gx = np.abs(np.diff(img, axis=1))[:-1, :]
    gy = np.abs(np.diff(img, axis=0))[:, :-1]
    return float(((gx + gy) > 60).mean())


def check(path: str) -> list[str]:
    f = frames(path)
    probs = []
    if edges(f[0][int(H * 0.06): int(H * 0.22)]) < TITLE_EDGES_MIN:
        probs.append("title_frame0: frame 0 has no readable title near the top (show it at 0.0 s)")
    mid = f[:, int(H * 0.22): int(H * 0.62)]
    motion = np.abs(np.diff(mid, axis=0)).mean(axis=(1, 2))
    run = 0
    for i, m in enumerate(motion):
        run = run + 1 if m < MOTION_MIN else 0
        if run / FPS > MAX_STILL_S:
            probs.append(f"still: nothing moves for over {MAX_STILL_S:.0f} s around {i / FPS:.1f} s "
                         "(give every line an action)")
            run = -10 ** 6
    return probs


def sheets(path: str, out: str) -> list[str]:
    import os
    os.makedirs(out, exist_ok=True)
    a, b = os.path.join(out, "every_second.jpg"), os.path.join(out, "first_5s.jpg")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", path, "-vf", "fps=1,scale=270:480,tile=8x8",
                    "-frames:v", "1", a], check=True)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", path, "-vf", "fps=4,scale=270:480,tile=5x4",
                    "-frames:v", "1", b], check=True)
    return [a, b]


if __name__ == "__main__":
    p = check(sys.argv[1])
    if len(sys.argv) > 2:
        for x in sheets(sys.argv[1], sys.argv[2]):
            print("review sheet:", x)
    for x in p:
        print("FRAME PROBLEM:", x)
    print("frame check passed" if not p else f"frame check failed ({len(p)})")
    sys.exit(3 if p else 0)
