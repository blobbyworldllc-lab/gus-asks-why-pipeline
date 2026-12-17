"""Smooth scene motion and the render check (owner 2026-12-16: "never stutter or slow down",
"scenes ... out of sync ... make sure it's perfect").

render(): draws every frame of the whole Short in one pass at a constant 30 fps from the scene
pictures. Each scene starts on the exact frame its narration line starts, and its camera move is
planned for exactly that many frames (constant-speed zoom + drift, sub-pixel, no looping, no
trimming, no slow-down, no frame-rate conversion).

check(): reads the finished MP4 back and blocks upload when frames are dropped or duplicated,
the frame rate or timing drifts, video and narration lengths differ, or a scene cut is more than
one frame away from its narration line.
"""
from __future__ import annotations
import hashlib, json, math, subprocess, sys
from pathlib import Path

FPS = 30
W, H = 1080, 1920


def _pil():
    try:
        from PIL import Image
    except ImportError:                      # the run installs no Pillow; get it once
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pillow"], check=True)
        from PIL import Image
    return Image


def cut_frames(starts: list[float], total: float) -> list[int]:
    """Frame where each scene starts, plus the end frame."""
    return [round(s * FPS) for s in starts] + [round(total * FPS)]


def render(pictures: list[Path], starts: list[float], total: float, audio: Path, out: Path,
           captions: list[tuple[str, float, float]]) -> list[int]:
    Image = _pil()
    cuts = cut_frames(starts, total)
    srcs = []
    for p in pictures:                       # cover-fit to 1.2x the frame, so moves never show an edge
        im = Image.open(p).convert("RGB")
        s = max(W * 1.2 / im.width, H * 1.2 / im.height)
        srcs.append(im.resize((math.ceil(im.width * s), math.ceil(im.height * s)), Image.LANCZOS))
    draw = ""
    for txt, a, b in captions:
        txt = txt.replace("'", "").replace(":", " -").replace("%", " percent")
        draw += (f"{',' if draw else ''}drawtext=text='{txt}':fontsize=70:fontcolor=0xFFD400:borderw=7:"
                 f"bordercolor=black:x=(w-text_w)/2:y=180:enable='between(t\\,{a:.3f}\\,{b:.3f})'")
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-i", str(audio)]
    if draw:
        cmd += ["-vf", draw]
    cmd += ["-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-pix_fmt", "yuv420p", "-r", str(FPS), "-vsync", "cfr", "-c:a", "aac", "-b:a", "192k",
            "-shortest", "-movflags", "+faststart", str(out)]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i, im in enumerate(srcs):
        n = cuts[i + 1] - cuts[i]
        z0, z1 = (1.0, 1.15) if i % 2 == 0 else (1.15, 1.0)     # alternate push-in / pull-out
        dy = 60 if i % 2 == 0 else -60                            # gentle vertical drift
        for f in range(n):
            u = f / max(n - 1, 1)
            z = z0 * (z1 / z0) ** u                               # constant perceived speed
            cw, ch = W * 1.2 / z, H * 1.2 / z                     # source window (sub-pixel)
            cx = im.width / 2
            cy = im.height / 2 + dy * (u - 0.5) * (im.height / (H * 1.2))
            sx, sy = cw / W, ch / H
            frame = im.transform((W, H), Image.AFFINE,
                                 (sx, 0, cx - cw / 2, 0, sy, cy - ch / 2), Image.BICUBIC)
            ff.stdin.write(frame.tobytes())
    ff.stdin.close()
    if ff.wait():
        raise SystemExit("RENDER FAILED: ffmpeg could not encode the Short")
    return cuts


def _probe(path: Path, stream: str, entries: str) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", stream, "-count_frames",
                        "-show_entries", entries, "-of", "json", str(path)],
                       capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def check(out: Path, starts: list[float], total: float, audio_seconds: float) -> None:
    """Block upload unless the video is smooth and in sync. Margins: one frame for cuts, 50 ms for length."""
    problems = []
    v = _probe(out, "v:0", "stream=r_frame_rate,avg_frame_rate,nb_read_frames")["streams"][0]
    want = round(total * FPS)
    if v["r_frame_rate"] != f"{FPS}/1" or v["avg_frame_rate"] != f"{FPS}/1":
        problems.append(f"frame rate {v['r_frame_rate']} / {v['avg_frame_rate']} (want steady {FPS})")
    if abs(int(v["nb_read_frames"]) - want) > 1:
        problems.append(f"{v['nb_read_frames']} frames, planned {want} (dropped or extra frames)")
    pts = [float(f["pts_time"]) for f in _probe(out, "v:0", "frame=pts_time")["frames"]]
    bad = [i for i in range(1, len(pts)) if abs(pts[i] - pts[i - 1] - 1 / FPS) > 0.002]
    if bad:
        problems.append(f"uneven frame timing at {len(bad)} frames (first at {pts[bad[0]]:.2f}s)")
    a = _probe(out, "a:0", "stream=duration")["streams"][0]
    if abs(float(a["duration"]) - len(pts) / FPS) > 0.05 or abs(audio_seconds - len(pts) / FPS) > 0.05:
        problems.append(f"video {len(pts)/FPS:.2f}s vs narration {audio_seconds:.2f}s")
    # duplicated or frozen frames: two identical frames in a row is a visible stutter
    md5 = subprocess.run(["ffmpeg", "-v", "error", "-i", str(out), "-map", "0:v", "-f", "framemd5", "-"],
                         capture_output=True, text=True, check=True).stdout
    hashes = [ln.rsplit(",", 1)[1].strip() for ln in md5.splitlines() if ln and not ln.startswith("#")]
    dups = [i for i in range(1, len(hashes)) if hashes[i] == hashes[i - 1]]
    if dups:
        problems.append(f"{len(dups)} duplicated frames (first at {dups[0]/FPS:.2f}s)")
    # Picture changes, read from the video itself (small grey frames): each scene cut must be the
    # biggest change near its line start and sit within one frame of it, and inside a scene the
    # picture must move evenly (a sudden jump means a loop restart or a skipped stretch).
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(out), "-map", "0:v", "-vf",
                          "scale=108:192,format=gray", "-f", "rawvideo", "-"],
                         capture_output=True, check=True).stdout
    import numpy as np
    fr = np.frombuffer(raw, np.uint8).reshape(-1, 192, 108).astype(np.int16)
    fr = fr[:, 40:, :]                                   # leave out the caption band at the top
    diff = np.abs(np.diff(fr, axis=0)).mean(axis=(1, 2))  # diff[k] = change into frame k+1
    cuts = cut_frames(starts, total)
    for s, c in zip(starts[1:], cuts[1:-1]):
        lo, hi = max(c - 6, 1), min(c + 6, len(diff))
        got = lo + int(np.argmax(diff[lo - 1:hi - 1])) if hi > lo else -1
        if got < 0 or abs(got / FPS - s) > 1 / FPS + 0.001:
            problems.append(f"scene for the line at {s:.2f}s changes at "
                            f"{'none' if got < 0 else f'{got / FPS:.2f}s'} (off by more than a frame)")
    for i in range(len(starts)):
        seg = diff[cuts[i]:cuts[i + 1] - 1]              # changes inside scene i only
        if len(seg) > 10:
            base = float(np.median(seg)) + 0.05
            jumps = np.nonzero(seg > 6 * base + 1.0)[0]
            still = np.nonzero(seg < 0.15 * float(np.median(seg)))[0]
            if len(still):
                problems.append(f"scene {i+1} repeats a frame at {(cuts[i] + still[0] + 1) / FPS:.2f}s "
                                f"({len(still)} near-duplicate frames: slowed or frozen motion)")
            if len(jumps):
                problems.append(f"scene {i+1} jumps at {(cuts[i] + jumps[0] + 1) / FPS:.2f}s "
                                "(uneven motion, looks like a stutter)")
    if problems:
        raise SystemExit("SMOOTH/SYNC CHECK FAILED - not uploading:\n  " + "\n  ".join(problems))
    print(f"smooth/sync check: ok ({len(pts)} frames at {FPS} fps, {len(starts)} cuts on their lines)")
