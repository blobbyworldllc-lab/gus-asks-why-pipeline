"""The self-testing layer (topics/experiments.py): arms, exploit vs 1-in-5 tests, retiring, queue picks, alarm."""
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "topics"))
import experiments as e  # noqa: E402


def test_arms():
    assert e.hook_arm("Do you know why sloths poop on the ground?") == "do you know question"
    assert e.hook_arm("Why do wombats poop in cubes?") == "direct question"
    assert e.hook_arm("Wombats poop perfect cubes. But why?") == "fact first, then question"
    assert e.title_arm("What if the Moon vanished?") == "what if"
    assert e.length_arm(50) == "short" and e.length_arm(60) == "medium" and e.length_arm(80) == "long"


def _rows(arm_scores):
    return [{"score": s, "features": {"hook": a}} for a, ss in arm_scores.items() for s in ss]


def test_best_arm_exploited_and_loser_retired():
    tab = e.arm_table(_rows({"do you know question": [1.0, 1.2, 1.1, 0.9], "direct question": [0.3, 0.4, 0.5, 0.2]}))
    assert tab["hook"]["do you know question"]["status"] == "best"
    assert tab["hook"]["direct question"]["status"] == "retired"
    p = e.plan(tab, posted=0, k=4)          # Shorts 1-4: no test yet
    assert all(t["test_factor"] is None and t["want"]["hook"] == "do you know question" for t in p)


def test_every_fifth_short_tests_one_factor():
    tab = e.arm_table(_rows({"do you know question": [1.0, 1.2]}))
    p = e.plan(tab, posted=0, k=10)
    tests = [t for t in p if t["test_factor"]]
    assert [t["short"] for t in tests] == [5, 10]
    assert tests[0]["test_factor"] != tests[1]["test_factor"]      # one factor at a time, rotating
    hook_tests = [t for t in e.plan(tab, posted=0, k=60) if t["test_factor"] == "hook"]
    assert hook_tests and all(t["want"]["hook"] != "do you know question" for t in hook_tests)


def test_apply_moves_best_match_first_and_sets_voice(tmp_path, monkeypatch):
    q = tmp_path / "queue"
    q.mkdir()
    (q / "01-a.json").write_text(json.dumps({"title": "Why A?", "lines": ["Do you know why A?", "b", "c"]}))
    (q / "02-b.json").write_text(json.dumps({"title": "How B?", "lines": ["Why does B happen?", "b", "c"]}))
    monkeypatch.setattr(e, "T", tmp_path)
    monkeypatch.setattr(e, "TAGS", tmp_path / "tags.json")
    picked = e.apply([{"test_factor": "hook", "want": {"hook": "direct question", "voice": "af_bella"}}])
    assert picked == ["b"] and (q / "00a-b.json").exists() and not (q / "02-b.json").exists()
    assert json.loads((q / "00a-b.json").read_text())["narrator"]["voice"] == "af_bella"
    assert json.loads((tmp_path / "tags.json").read_text())["b"]["test_factor"] == "hook"


def test_view_drop_alarm(tmp_path, monkeypatch):
    today = dt.date(2026, 12, 24)
    vids = {}
    for i, v in enumerate([100, 110, 90, 40, 50, 45]):
        age = 10 + i if i < 3 else 3 + i
        vids[f"v{i}"] = {"title": "t", "privacy": "public", "views": v,
                         "published": (today - dt.timedelta(days=age)).isoformat()}
    monkeypatch.setattr(e, "T", tmp_path)
    (tmp_path / "stats.json").write_text(json.dumps({"videos": vids}))
    al = e.alarm(today)
    assert al["state"].startswith("ALARM") and al["change_pct"] < -30
