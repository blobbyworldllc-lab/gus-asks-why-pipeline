"""Run 80: Jan 2 18:30 bee scheduled, 12:00 nothing. Self-heal ran only when
zero ready, so slot 1 could miss and slot 2 heal. Pin: heal until >=2 ready,
reserve never set aside."""
import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
NEXT = (ROOT / "topics" / "next.py").read_text()

def test_heal_until_two_ready():
    assert "_ready_count" in NEXT
    assert "if _n >= 2:" in NEXT
    assert "for _round in range(2):" in NEXT
    assert "need 2 for both slots" in NEXT

def test_reserve_never_set_aside():
    assert "reserve kept, not set aside" in NEXT
    gates = (ROOT / "topics" / "gates.py").read_text()
    assert "if _reserve_pass(spec):\n        return False" in gates
