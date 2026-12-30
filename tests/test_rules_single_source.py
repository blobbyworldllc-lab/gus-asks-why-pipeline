"""One source for every gate: the posting run reads topics/gates.py and topics/gate_scores.json, so the universal
pack's copies must not sit in rules/ where they could drift or shadow the live modules."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COPIES = ("gates.py", "flow.py", "steady.py", "calibrate.py", "scorer_check.py", "gate_scores.json")


def test_no_gate_copies_in_rules():
    assert not [n for n in COPIES if (ROOT / "rules" / n).exists()]


def test_live_code_never_puts_rules_on_the_import_path():
    for p in list((ROOT / "topics").glob("*.py")) + list((ROOT / "shorts").rglob("*.py")):
        assert 'ROOT / "rules"))' not in p.read_text(), p


def test_agents_points_to_the_live_scores_file():
    text = (ROOT / "AGENTS.md").read_text()
    assert "topics/gate_scores.json" in text and "rules/gate_scores.json" not in text
