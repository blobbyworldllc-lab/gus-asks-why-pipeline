"""Cold-viewer test (owner 2026-12-28: "I don't know how it got rated at 7.6 when the intro itself is
confusing"). The script reviewers read the whole script, so they already know the story and miss a confusing
start. This makes the packet for a SEPARATE blind reviewer: six frames from the first 5 seconds and only the
words spoken in those 5 seconds, nothing else (no title, no script, no facts).

The blind reviewer must say, in its own words: who the character is, what is happening, and what question the
Short is asking. It scores the rubric line `cold_open` (topics/gates.py TOPIC_RUBRIC) 0-10; if it cannot answer
all three, the score is under 7.5 and the Short fails gate 1 whatever its other scores. The cold_open score is
added to each reviewer entry in topics/gate_scores.json (same score in both: one blind reviewer per script).

  python topics/cold_view.py topics/queue/12-hagfish-slime.json /tmp/cold/hagfish
  -> /tmp/cold/hagfish/first5s.png, first5s.txt (the words), PROMPT.txt (what to give the blind reviewer)
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SECONDS = 5.0
PROMPT = """You are a viewer scrolling YouTube Shorts. You know nothing about this video: no title, no script.
Look ONLY at first5s.png (six frames, 0 to 5 seconds, left to right, top to bottom) and first5s.txt (the only
words said in those 5 seconds). Answer in your own words, one line each:
1. Who is the main character (what animal or thing)?
2. What is happening?
3. What question is this Short going to answer?
Then score cold_open 0-10: 10 = all three are obvious at once; under 7.5 = any of them is unclear or you had to
guess. Reply as JSON: {"who": "", "happening": "", "question": "", "cold_open": x}"""


def words_in_first(timeline: list, secs: float = SECONDS) -> str:
    """The words spoken before `secs`, spreading each scene's words evenly over its time (close enough to show
    a reviewer what a viewer has heard)."""
    out = []
    for sc in timeline:
        start, dur = float(sc.get("start", 0)), float(sc.get("dur", 0)) or 1.0
        words = " ".join(sc.get("lines") or []).split()
        for i, w in enumerate(words):
            if start + dur * i / max(1, len(words)) < secs:
                out.append(w)
    return " ".join(out)


def main(queue_file: str, out_dir: str) -> int:
    sys.path.insert(0, str(ROOT / "codeart"))
    import run   # noqa: E402
    from PIL import Image   # noqa: E402
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    spec = json.loads(Path(queue_file).read_text())
    spec.setdefault("id", Path(queue_file).stem.split("-", 1)[-1])
    script = out / "script.json"
    script.write_text(json.dumps(run.build_script(spec), ensure_ascii=False))
    times = ",".join(str(round(SECONDS * i / 5, 2)) for i in range(6))
    subprocess.run([sys.executable, str(ROOT / "codeart" / "make_short.py"), str(script), "--out", str(out / "r"),
                    "--stills", times], check=True, env={**__import__("os").environ, "PYTHONPATH": str(ROOT / "codeart")},
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    stills = sorted((out / "r").glob("still_*.png"))[:6]
    w, h = 360, 640
    sheet = Image.new("RGB", (w * 3, h * 2))
    for i, f in enumerate(stills):
        sheet.paste(Image.open(f).convert("RGB").resize((w, h)), ((i % 3) * w, (i // 3) * h))
    sheet.save(out / "first5s.png")
    tl = json.loads((out / "r" / "timeline.json").read_text())
    (out / "first5s.txt").write_text(words_in_first(tl) + "\n")
    (out / "PROMPT.txt").write_text(PROMPT + "\n")
    script.unlink()
    print(out / "first5s.png", "|", (out / "first5s.txt").read_text().strip())
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
