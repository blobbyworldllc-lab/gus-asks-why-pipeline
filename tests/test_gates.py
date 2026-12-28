"""The two 9.5 gates (owner 2026-12-28): a topic must pass before anything is made, the finished video must pass
before it posts, each from at least two independent reviewers."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "topics"))
import gates  # noqa: E402


def test_topic_gate_needs_two_reviewers_at_9_5():
    s = {"topic": {"a.json": {"reviewers": {"r1": 9.6, "r2": 9.5}},
                   "b.json": {"reviewers": {"r1": 9.9, "r2": 9.4}},
                   "c.json": {"reviewers": {"r1": 10.0}}}, "video": {}}
    assert gates.topic("a.json", s)[0]
    assert not gates.topic("b.json", s)[0] and gates.graded_and_failed("b.json", s)
    assert not gates.topic("c.json", s)[0] and not gates.graded_and_failed("c.json", s)   # waits for reviewer 2
    assert not gates.topic("new.json", s)[0] and not gates.graded_and_failed("new.json", s)


def test_video_gate_is_tied_to_the_exact_script():
    spec = {"title": "T", "lines": ["a", "b", "c"], "stage": {"x": 1}}
    h = gates.script_hash(spec)
    s = {"topic": {}, "video": {h: {"reviewers": {"r1": 9.5, "r2": 9.7}}}}
    assert gates.video(spec, s)[0]
    changed = dict(spec, lines=["a", "b", "changed"])
    assert not gates.video(changed, s)[0]                       # any script change needs a new review


def test_build_and_post_paths_enforce_both_gates():
    nxt = (ROOT / "topics" / "next.py").read_text()
    assert "gates.topic(" in nxt and "gates.video(" in nxt and "sys.exit(3)" in nxt
    inbox = (ROOT / "shorts" / "daily" / "claude_inbox.py").read_text()
    assert "gates.topic(" in inbox and "gates.video(" in inbox
    assert gates.PASS == 9.5 and gates.MIN_REVIEWERS == 2


def test_scores_file_is_valid():
    d = json.loads((ROOT / "topics" / "gate_scores.json").read_text())
    assert set(d) == {"topic", "video"}
