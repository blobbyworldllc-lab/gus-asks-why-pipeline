"""Run 79: hero overlapped payoff note SO THE BEE/COW/CAMEL scene 3; safe re-render same.
Simulate layout_check boxes (hero/tag/note/Gus/caption/UI) for all 14 reserve seeds, all scenes."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "topics"))
import autopilot, reserve_bank  # noqa: E402

def test_all_reserve_seeds_all_scenes_no_overlap():
    specs = reserve_bank.seed_specs()
    assert len(specs) == 14
    for spec in specs:
        assert autopilot.geometry_problems(spec) == [], (spec["reserve_seed"], autopilot.geometry_problems(spec))
        assert reserve_bank.deterministic_ok(spec) == [], spec["reserve_seed"]
        for part in ("hook", "middle", "payoff"):
            notes = [b for b in spec["stage"][part]["beats"] if b["do"] == "note"]
            assert all((b["x"], b["y"]) == (540, 500) for b in notes)

def test_repair_moves_overlapping_note_to_top_safe_zone():
    spec = reserve_bank.seed_specs()[0]
    st = {"hook": {"beats": [{"do": "enter", "id": "hero", "emoji": "x", "x": 460, "y": 820, "size": 380, "at": 0},
                             {"do": "tag", "id": "hero", "text": "Cow", "at": 0.4}]},
          "middle": {"beats": [{"do": "note", "text": "SO THE COW", "x": 460, "y": 1080, "style": "answer"}]},
          "payoff": {"beats": [{"do": "note", "text": "SO THE COW", "x": 460, "y": 1080, "style": "answer"},
                               {"do": "exit", "id": "hero", "at": 4.0}]}}
    fixed = dict(spec, stage=autopilot.repair_stage(spec, st))
    assert autopilot.geometry_problems(fixed) == [], autopilot.geometry_problems(fixed)

def test_build_retry_defaults_to_queue_length():
    src = (Path(__file__).resolve().parents[1] / "shorts/daily/claude_inbox.py").read_text()
    assert "max_tries: int | None = None" in src
    assert 'len(list((ROOT / "topics" / "queue").glob("*.json")))' in src
