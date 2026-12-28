"""The two 9.5 gates (owner 2026-12-28). Nothing is built or posted unless both pass.

Gate 1, the topic: the topic and the one reason it explains must score at least 9.5/10 from at least two
independent reviewers (curiosity, clarity for a 10-year-old on first listen, can be shown on screen, a type
the top Shorts got huge views on, not a repeat). Measured against docs/TOP_SHORTS_STUDY.md.
Gate 2, the video: the finished Short (this exact script, see script_hash) must score at least 9.5/10 from at
least two independent reviewers (hook, sound-off clarity, acting and motion, composition, pacing, payoff,
ending/loop, rewatch, title). Reviewers see the storyboard first; a full render happens only once the
storyboard scores 9.5, and a Short gets at most 2 full renders (AGENTS.md).

Scores live in topics/gate_scores.json, written by the review sessions:
  {"topic": {"<queue file>": {"reviewers": {"<name>": overall, ...}, "date": "YYYY-MM-DD", "fix": [...]}},
   "video": {"<script hash>": {"file": "<queue file>", "reviewers": {...}, "date": ..., "renders": n}}}
The daily build (topics/next.py) only picks a script whose topic AND video both pass; a script that has not
been reviewed waits (it is not built). A topic that was graded and failed gate 1 is set aside in
topics/gate1_failed/ with its scores and fixes, so it can be reworked and graded again.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCORES = ROOT / "topics" / "gate_scores.json"
PASS = 9.5
MIN_REVIEWERS = 2
VIDEO_KEYS = ("title", "lines", "stage", "draw", "style")


def load() -> dict:
    if SCORES.exists():
        return json.loads(SCORES.read_text())
    return {"topic": {}, "video": {}}


def script_hash(spec: dict) -> str:
    """What decides the picture and sound: the same hash means the same Short."""
    blob = json.dumps({k: spec.get(k) for k in VIDEO_KEYS}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


def _passes(entry: dict | None) -> tuple[bool, str]:
    if not entry:
        return False, "not reviewed yet"
    marks = entry.get("reviewers", {})
    if len(marks) < MIN_REVIEWERS:
        return False, f"only {len(marks)} reviewer(s), needs {MIN_REVIEWERS}"
    low = min(marks.values())
    if low < PASS:
        return False, f"lowest reviewer score {low} is under {PASS}"
    return True, f"lowest reviewer score {low}"


def topic(queue_file: str, scores: dict | None = None) -> tuple[bool, str]:
    return _passes((scores or load()).get("topic", {}).get(queue_file))


def video(spec: dict, scores: dict | None = None) -> tuple[bool, str]:
    return _passes((scores or load()).get("video", {}).get(script_hash(spec)))


def graded_and_failed(queue_file: str, scores: dict | None = None) -> bool:
    entry = (scores or load()).get("topic", {}).get(queue_file)
    return bool(entry) and len(entry.get("reviewers", {})) >= MIN_REVIEWERS and not _passes(entry)[0]
