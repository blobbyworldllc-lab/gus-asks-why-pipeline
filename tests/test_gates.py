"""The quality gates and the fixed flow (owner 2026-12-28): pass mark 8/10 from at least two reviewers, every
rubric line scored and at least 7.5; what, number and how in every script; stages block in order."""
import pytest
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "topics"))
import flow  # noqa: E402
import gates  # noqa: E402


def _rev(overall, low=None, drop=None, rubric=gates.TOPIC_RUBRIC):
    items = {k: 8.5 for k in rubric}
    if low:
        items[low] = 7.0
    if drop:
        items.pop(drop)
    return {"overall": overall, "items": items}


SPEC = {"title": "How does the archerfish shoot bugs from 5 feet away?",
        "lines": ["How does the archerfish shoot bugs 5 feet away?", "How? It squeezes water through its mouth.",
                  "Smack! The bug falls in."],
        "facts": [{"claim": "about 5 feet (150 cm)", "source": "https://example.org/a"}],
        "stage": {"hook": {"beats": [{"do": "enter", "id": "fish"}, {"do": "tag", "id": "fish", "text": "ARCHERFISH"}]},
                  "middle": {"beats": [{"do": "squeeze", "id": "fish"}]},
                  "payoff": {"beats": [{"do": "shoot", "id": "fish"}, {"do": "enter", "id": "bug2"}]}},
        "story": {"setup": 0, "problem": 0, "build_up": [1], "key_action": 2, "reveal": 2, "number": 0, "payoff": 2,
                  "loop": True}}


def test_pass_mark_is_8_and_every_line_counts():
    assert gates.PASS == 8.0 and gates.ITEM_MIN == 7.5
    h = gates.lines_hash(SPEC)
    s = {"topic": {"a.json": {"lines_hash": h, "reviewers": {"r1": _rev(8.2), "r2": _rev(8.0)}},
                   "b.json": {"lines_hash": h, "reviewers": {"r1": _rev(9.0), "r2": _rev(7.9)}},
                   "c.json": {"lines_hash": h, "reviewers": {"r1": _rev(9.0, low="number"), "r2": _rev(9.0)}},
                   "d.json": {"lines_hash": h, "reviewers": {"r1": _rev(9.0, drop="how"), "r2": _rev(9.0)}},
                   "e.json": {"lines_hash": h, "reviewers": {"r1": _rev(9.0)}}}, "video": {}}
    assert gates.topic("a.json", s, SPEC)[0]
    assert not gates.topic("b.json", s, SPEC)[0] and gates.graded_and_failed("b.json", s, SPEC)
    assert not gates.topic("c.json", s, SPEC)[0]                     # one line under 7.5 caps it
    assert "did not score how" in gates.topic("d.json", s, SPEC)[1]  # a missing line fails it
    assert not gates.topic("e.json", s, SPEC)[0] and not gates.graded_and_failed("e.json", s, SPEC)


def test_topic_score_is_for_the_exact_lines():
    s = {"topic": {"a.json": {"lines_hash": gates.lines_hash(SPEC), "reviewers": {"r1": _rev(9), "r2": _rev(9)}}}}
    assert gates.topic("a.json", s, SPEC)[0]
    assert not gates.topic("a.json", s, dict(SPEC, lines=["changed"]))[0]


def test_video_gate_is_tied_to_the_exact_script():
    h = gates.script_hash(SPEC)
    v = {"r1": _rev(8.5, rubric=gates.VIDEO_RUBRIC), "r2": _rev(8.1, rubric=gates.VIDEO_RUBRIC)}
    s = {"topic": {}, "video": {h: {"reviewers": v}}}
    assert gates.video(SPEC, s)[0]
    assert not gates.video(dict(SPEC, lines=["a", "b", "changed"]), s)[0]


def test_flow_blocks_in_order():
    s = {"topic": {}, "video": {}}
    assert "stage 2 facts" in flow.before_build("x.json", dict(SPEC, facts=[]), s)[1]
    assert "number" in flow.before_build("x.json", dict(SPEC, lines=["It shoots far.", "How? ...", "Smack!"]), s)[1]
    assert "stage 3 story" in flow.before_build("x.json", dict(SPEC, story=None), s)[1]
    assert "stage 4 storyboard" in flow.before_build("x.json", dict(SPEC, stage=None), s)[1]
    assert "stage 7 title" in flow.before_build("x.json", dict(SPEC, title="Do you know this fish?"), s)[1]
    assert "stages 1-4" in flow.before_build("x.json", SPEC, s)[1]
    h = gates.lines_hash(SPEC)
    s["topic"]["x.json"] = {"lines_hash": h, "reviewers": {"r1": _rev(8.5), "r2": _rev(8.5)}}
    assert "stage 6" in flow.before_build("x.json", SPEC, s)[1]
    s["video"][gates.script_hash(SPEC)] = {"reviewers": {"r1": _rev(8.5, rubric=gates.VIDEO_RUBRIC),
                                                         "r2": _rev(8.5, rubric=gates.VIDEO_RUBRIC)}}
    assert flow.before_build("x.json", SPEC, s)[0]


def test_calibration_measures_ranking():
    import calibrate
    assert calibrate.auc([9, 8], [1, 2]) == 1.0 and calibrate.auc([1], [9]) == 0.0
    cal = json.loads((ROOT / "topics" / "calibration.json").read_text())
    assert cal["ours"] and cal["anchors"] and all("views" in c for c in cal["ours"])


def test_queued_scores_use_the_new_rubric():
    s = gates.load()
    for name, e in s["topic"].items():
        want = {"v2": set(gates.TOPIC_RUBRIC) - {"cold_open"}, "v3": set(gates.TOPIC_RUBRIC)}.get(e.get("rubric"))
        if want:   # v3 (from 2026-12-28 late) adds the blind cold_open line; v2 entries now fail the gate on it
            for m in e["reviewers"].values():
                assert want <= set(m["items"]), name


def test_one_claude_final_review_is_enough_and_scores_follow_the_topic():
    h = gates.lines_hash(SPEC)
    s = {"topic": {"archerfish.json": {"lines_hash": h, "reviewers": {gates.FINAL: _rev(8.2)}}}, "video": {}}
    assert gates.topic("15-archerfish.json", s, SPEC)[0]          # renumbered queue file, same topic
    s["topic"]["archerfish.json"]["reviewers"]["gpt-4.1"] = _rev(7.0)
    assert not gates.topic("15-archerfish.json", s, SPEC)[0]      # a failing free reviewer still fails it
    s["video"][gates.script_hash(SPEC)] = {"reviewers": {gates.FINAL: _rev(8.1, rubric=gates.VIDEO_RUBRIC)}}
    assert gates.video(SPEC, s)[0]


def test_next_sets_aside_a_failed_topic_scored_under_its_topic_name():
    src = (ROOT / "topics" / "next.py").read_text()
    assert 'scores["topic"][p.name]' not in src      # a renumbered queue file must not crash the daily run


def test_scores_survive_queue_renumbering():
    """Dec 29: every saved score was lost when the daily run renumbered the queue (14-life-jacket-orange.json ->
    00a-life-jacket-orange.json), because scores were saved under the old queue number. They follow the topic."""
    h = gates.lines_hash(SPEC)
    s = {"topic": {"14-life-jacket-orange.json": {"lines_hash": h, "reviewers": {gates.FINAL: _rev(8.2)}}}}
    assert gates.topic("00a-life-jacket-orange.json", s, SPEC)[0]         # old number, new number: same topic
    gates.store(s, "03-life-jacket-orange.json", {"lines_hash": h, "reviewers": {gates.FINAL: _rev(5.0)}})
    assert list(s["topic"]) == ["life-jacket-orange.json"]                # saved once, under the topic name
    assert gates.graded_and_failed("27-life-jacket-orange.json", s, SPEC)


def test_free_review_saves_under_the_topic_name(tmp_path, monkeypatch):
    import ai_review
    q = tmp_path / "queue"; q.mkdir()
    (q / "05-x.json").write_text(json.dumps(SPEC))
    monkeypatch.setattr(gates, "SCORES", tmp_path / "scores.json")
    import tokens
    monkeypatch.setattr(tokens, "LOG", tmp_path / "tokens.json")
    rev = lambda prompt: {"overall": 8.4, "items": {k: 8.4 for k in gates.TOPIC_RUBRIC}, "fixes": []}  # noqa: E731
    assert ai_review.run(q, revs={"gemini": rev}) == ["05-x.json"]
    (q / "05-x.json").rename(q / "01-x.json")                              # the daily run renumbers the queue
    saved = gates.load()
    assert "x.json" in saved["topic"] and "x.json" in saved["rounds"]
    assert ai_review.run(q, revs={"gemini": rev}) == []                    # already scored: no second review
    assert gates.find(saved["topic"], "01-x.json", SPEC)["reviewers"]["gemini"]["overall"] == 8.4


def test_saved_scores_are_kept_under_topic_names():
    for name in gates.load()["topic"]:
        assert gates.topic_key(name) == name, name


@pytest.fixture(autouse=True)
def _no_posted_film(monkeypatch):
    """These test the drawn flow; the sample archerfish is also a posted film chapter (film cuts: test_film_cut_and_idle)."""
    monkeypatch.setattr(flow, "posted_film_chapters", lambda: {})
