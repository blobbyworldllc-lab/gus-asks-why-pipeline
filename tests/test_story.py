import pytest
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from scripts_lookup import find_script  # noqa: E402


def _queued(name):
    """A real script by topic name: queued first, then posted (see scripts_lookup)."""
    return find_script(name)
sys.path.insert(0, str(ROOT / "topics"))
sys.path.insert(0, str(ROOT / "codeart" / "topics"))
import flow  # noqa: E402


def _spec():
    return json.loads((_queued("hagfish-slime")).read_text())


def test_both_rebuilt_shorts_fill_the_template():
    for f in ("01-archerfish", "12-hagfish-slime"):
        assert flow.story_ok(json.loads(_queued(f.split("-", 1)[1]).read_text())) == []


def test_missing_template_blocks():
    s = _spec(); s.pop("story")
    assert flow.story_ok(s)
    ok, why = flow.before_build("x.json", s, {})
    assert not ok and "story" in why


def test_unnamed_character_blocks():
    s = _spec(); s["lines"][0] = "A hungry shark spots this fish. Easy meal, right?"
    assert any("name" in p for p in flow.story_ok(s))


def test_action_in_the_first_line_blocks():
    s = _spec(); s["story"]["key_action"] = 0
    s["stage"]["hook"]["beats"] += s["stage"]["middle"]["beats"][:1]
    s["stage"]["middle"]["beats"] = s["stage"]["middle"]["beats"][1:]
    assert any("first line" in p or "key_action" in p for p in flow.story_ok(s))


def test_number_must_be_checked():
    s = _spec(); s["lines"][3] = s["lines"][3].replace("10,000", "20,000")
    assert any("number" in p for p in flow.story_ok(s))


def test_no_loop_blocks():
    s = _spec()
    s["stage"]["payoff"]["beats"] = [b for b in s["stage"]["payoff"]["beats"] if b["do"] not in ("enter", "exit")]
    assert any("loop" in p for p in flow.story_ok(s))


def test_key_actions_match_the_stage():
    import stage
    assert set(flow.KEY_ACTIONS) == set(stage.KEY_ACTIONS)


def test_cold_view_words():
    import cold_view
    tl = [{"start": 0, "dur": 4, "lines": ["one two three four"]}, {"start": 4, "dur": 4, "lines": ["five six seven eight"]}]
    assert cold_view.words_in_first(tl, 5) == "one two three four five"


def test_ooze_is_a_reaction_not_a_second_key_action():
    src = (ROOT / "codeart" / "topics" / "stage.py").read_text()
    assert '"ooze": 1.4' in src and "ooze" not in flow.KEY_ACTIONS


def test_next_keeps_a_short_for_its_promised_slot():
    src = (ROOT / "topics" / "next.py").read_text()
    assert 'spec_g.get("slot") and spec_g["slot"] != a.slot' in src


@pytest.fixture(autouse=True)
def _no_posted_film(monkeypatch):
    """These test the drawn flow; the sample archerfish is also a posted film chapter (film cuts: test_film_cut_and_idle)."""
    monkeypatch.setattr(flow, "posted_film_chapters", lambda: {})
