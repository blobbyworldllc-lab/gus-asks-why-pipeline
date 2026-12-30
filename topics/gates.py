"""The two quality gates (owner 2026-12-28; pass mark 8/10 since his "above 7.5 or 8"). Nothing is built or posted unless both pass.

Gate 1, the script: the topic and its script must score at least PASS (8/10) from at least two independent reviewers,
and every reviewer must score each line of TOPIC_RUBRIC (owner 2026-12-28: "the scorer for the script itself is
wrong. It did not look for all this"). A missing line, or any line under ITEM_MIN (7.5), fails the gate whatever the overall.
Gate 2, the video: the finished Short (this exact script, see script_hash) must score at least PASS from at
least two independent reviewers, each scoring every line of VIDEO_RUBRIC the same way. Reviewers see the
storyboard first; a full render happens only once the storyboard passes, and a Short gets at most 2 full
renders (AGENTS.md). The rubric lines and what each means are in topics/RUBRIC.md.

Scores live in topics/gate_scores.json, written by the review sessions:
  {"topic": {"<queue file>": {"lines_hash": "<lines_hash(spec)>", "date": "YYYY-MM-DD", "fix": [...],
                              "reviewers": {"<name>": {"overall": 9.6, "items": {"what": 9.5, ...}}, ...}}},
   "video": {"<script hash>": {"file": "<queue file>", "reviewers": {...same shape...}, "date": ..., "renders": n}}}
A topic score is for the exact narration it was given (lines_hash): change the lines and it must be scored again.
The daily build (topics/next.py) only picks a script whose topic AND video both pass; a script that has not
been reviewed waits (it is not built). A topic that was graded and failed gate 1 is set aside in
topics/gate1_failed/ with its scores and fixes, so it can be reworked and graded again.
"""
from __future__ import annotations

import hashlib
import re
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCORES = ROOT / "topics" / "gate_scores.json"
PASS = 8.0                   # owner 2026-12-28: "above 7.5 or 8 is a better number" (was 9.5)
MIN_REVIEWERS = 2
ITEM_MIN = 7.5               # every rubric line must reach this, or the gate fails whatever the overall
VIDEO_KEYS = ("title", "lines", "stage", "draw", "style")
# Each line is scored 0-10 by every reviewer. See topics/RUBRIC.md for what each one means and which
# specialist checklist (hook, fact checker, story, dialogue, storyboard) scores it.
TOPIC_RUBRIC = ("topic_potential", "hook", "what", "number", "how", "interesting", "clarity", "dialogue",
                "payoff_loop", "storyboard", "cold_open")
# cold_open is scored blind by its own reviewer, who sees only the first 5 seconds (topics/cold_view.py) and
# must say who the character is, what is happening and what question is asked; under 7.5 fails the Short.
VIDEO_RUBRIC = ("hook", "acting_motion", "steady_camera", "clarity", "pacing", "voice_sound", "payoff_loop",
                "title_frame0")


def load() -> dict:
    if SCORES.exists():
        return json.loads(SCORES.read_text())
    return {"topic": {}, "video": {}}


def script_hash(spec: dict) -> str:
    """What decides the picture and sound: the same hash means the same Short."""
    blob = json.dumps({k: spec.get(k) for k in VIDEO_KEYS}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


def lines_hash(spec: dict) -> str:
    """The narration a topic score was given: a topic score only counts for these exact lines."""
    return hashlib.sha256(json.dumps(spec.get("lines"), ensure_ascii=False).encode()).hexdigest()[:16]


FINAL = "claude-final"   # owner 2026-12-28 ("reduce the number of reviews and tokens"): free reviewers do the rounds;
# Claude reviews once at the end. When the free reviewers are down, that one Claude final review is enough, so
# posting never stalls on them. A failing free reviewer still fails the Short.


def topic_key(name: str) -> str:
    """Scores follow the topic, not its queue number: the daily run renumbers queue files (12-x -> 26-x)."""
    return re.sub(r"^\d+[a-z]?-", "", name)


# Owner's choice, off until he says (asked 2026-12-30): let the free Gemini video review alone pass Gate 2, at a
# higher bar, so no Short waits for the one Claude final review. Gate 1 already passes on two free reviewers.
FREE_VIDEO_FINAL = False
FREE_VIDEO_PASS, FREE_VIDEO_ITEM_MIN = 8.5, 8.0


def _free_video_ok(marks: dict) -> bool:
    m = marks.get("gemini") if isinstance(marks.get("gemini"), dict) else None
    if not FREE_VIDEO_FINAL or not m or len(marks) != 1:
        return False
    items = m.get("items", {})
    return (all(k in items and items[k] >= FREE_VIDEO_ITEM_MIN for k in VIDEO_RUBRIC)
            and m.get("overall", 0) >= FREE_VIDEO_PASS)


def _passes(entry: dict | None, rubric: tuple = TOPIC_RUBRIC) -> tuple[bool, str]:
    if not entry:
        return False, "not reviewed yet"
    marks = entry.get("reviewers", {})
    if rubric == VIDEO_RUBRIC and _free_video_ok(marks):
        return True, f"free video review {marks['gemini']['overall']} (at least {FREE_VIDEO_PASS})"
    if len(marks) < MIN_REVIEWERS and FINAL not in marks:
        return False, f"only {len(marks)} reviewer(s), needs {MIN_REVIEWERS}"
    for name, m in marks.items():
        items = m.get("items", {}) if isinstance(m, dict) else {}
        missing = [k for k in rubric if k not in items]
        if missing:
            return False, f"{name} did not score {', '.join(missing)} (every rubric line must be scored)"
        weak = [f"{k} {items[k]}" for k in rubric if items[k] < ITEM_MIN]
        if weak:
            return False, f"{name}: under {ITEM_MIN} on {', '.join(weak)}"
    low = min(m["overall"] for m in marks.values())
    if low < PASS:
        return False, f"lowest reviewer score {low} is under {PASS}"
    return True, f"lowest reviewer score {low}"


def find(topics: dict, queue_file: str, spec: dict | None = None) -> dict | None:
    """The saved topic score for this queue file, whatever queue number it was saved under (the daily run
    renumbers the queue, e.g. 14-life-jacket-orange.json -> 00a-life-jacket-orange.json). Scores are stored under
    the topic name (store() below); older entries saved under a queue number still count. With a spec, an entry
    for these exact lines wins over one for older lines."""
    k = topic_key(queue_file)
    hits = [e for name, e in topics.items() if topic_key(name) == k and isinstance(e, dict)]
    if not hits:
        return None
    if spec is not None:
        h = lines_hash(spec)
        same = [e for e in hits if e.get("lines_hash") == h]
        if same:
            hits = same
    return max(hits, key=lambda e: (str(e.get("date") or ""), len(e.get("reviewers") or {})))


def store(scores: dict, queue_file: str, entry: dict) -> None:
    """Save a topic score under its topic name, so renumbering the queue never loses it."""
    topics = scores.setdefault("topic", {})
    k = topic_key(queue_file)
    for name in [n for n in topics if topic_key(n) == k and n != k]:
        del topics[name]
    topics[k] = entry


def _topic_entry(queue_file: str, scores: dict | None, spec: dict | None):
    entry = find((scores or load()).get("topic", {}), queue_file, spec)
    if entry and spec is not None and entry.get("lines_hash") != lines_hash(spec):
        return None                                  # the script changed since it was scored
    return entry


def topic(queue_file: str, scores: dict | None = None, spec: dict | None = None) -> tuple[bool, str]:
    return _passes(_topic_entry(queue_file, scores, spec))


def video(spec: dict, scores: dict | None = None) -> tuple[bool, str]:
    return _passes((scores or load()).get("video", {}).get(script_hash(spec)), VIDEO_RUBRIC)


def graded_and_failed(queue_file: str, scores: dict | None = None, spec: dict | None = None) -> bool:
    entry = _topic_entry(queue_file, scores, spec)
    marks = (entry or {}).get("reviewers", {})
    return bool(entry) and (len(marks) >= MIN_REVIEWERS or FINAL in marks) and not _passes(entry)[0]
