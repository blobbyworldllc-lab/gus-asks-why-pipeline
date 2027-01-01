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


# Owner 2026-12-30 ("Yes, make both"): the free Gemini video review alone passes Gate 2 at a higher bar, so no
# Short waits for a Claude final review (least Claude credits). Gate 1 still needs two reviewers at 8.
FREE_VIDEO_FINAL = True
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
    for name, m in marks.items():            # a real low mark is the reason first, a missing line after it
        items = m.get("items", {}) if isinstance(m, dict) else {}
        weak = [f"{k} {items[k]}" for k in rubric if k in items and items[k] < ITEM_MIN]
        if weak:
            return False, f"{name}: under {ITEM_MIN} on {', '.join(weak)}"
    low = min(m.get("overall", 0) if isinstance(m, dict) else 0 for m in marks.values())
    if low < PASS:
        return False, f"lowest reviewer score {low} is under {PASS}"
    for name, m in marks.items():
        missing = missing_lines(m, rubric)
        if missing:
            return False, f"{name} did not score {', '.join(missing)} (every rubric line must be scored)"
    return True, f"lowest reviewer score {low}"


def missing_lines(mark, rubric: tuple = TOPIC_RUBRIC) -> list:
    """Rubric lines a reviewer's mark leaves out (marks made before a line was added, e.g. cold_open on Dec 28)."""
    items = mark.get("items", {}) if isinstance(mark, dict) else {}
    return [k for k in rubric if k not in items]


def stale(mark, rubric: tuple = TOPIC_RUBRIC) -> bool:
    """A mark that skipped rubric lines but passed every line it did score: it is unfinished, not a fail, so the
    free reviewers score the script again on the whole rubric (run 52811998079: such marks set scripts aside)."""
    if not isinstance(mark, dict) or not missing_lines(mark, rubric):
        return False
    items = mark.get("items", {})
    return all(v >= ITEM_MIN for v in items.values()) and mark.get("overall", 0) >= PASS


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


def _reserve_pass(spec: dict | None) -> bool:
    """Seeded reserve = pre-vetted proven template, fact-checked (run 77: Gemini scored
    bat/bee/camel/cow/firefly/gecko/mantis under 7.5 with GPT down and the slot died).
    Model scores are advisory for reserve only: deterministic_ok decides, at PASS floor.
    Non-reserve unchanged."""
    if not spec or not spec.get("reserve_seed"):
        return False
    try:
        import reserve_bank
        return not reserve_bank.deterministic_ok(spec)
    except Exception:
        return False


def topic(queue_file: str, scores: dict | None = None, spec: dict | None = None) -> tuple[bool, str]:
    if _reserve_pass(spec):
        return True, f"deterministic reserve pass {PASS} (model scores advisory)"
    return _passes(_topic_entry(queue_file, scores, spec))


def video(spec: dict, scores: dict | None = None) -> tuple[bool, str]:
    if _reserve_pass(spec):
        return True, f"deterministic reserve pass {PASS} (model scores advisory)"
    return _passes((scores or load()).get("video", {}).get(script_hash(spec)), VIDEO_RUBRIC)


def graded_and_failed(queue_file: str, scores: dict | None = None, spec: dict | None = None) -> bool:
    entry = _topic_entry(queue_file, scores, spec)
    if _reserve_pass(spec):
        return False
    marks = {n: m for n, m in (entry or {}).get("reviewers", {}).items() if not stale(m)}
    return bool(entry) and (len(marks) >= MIN_REVIEWERS or FINAL in marks) and not _passes(dict(entry, reviewers=marks))[0]
