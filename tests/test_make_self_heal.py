"""2027-01-01 run 68: make mode built nothing, all 9 queued scripts stage_error
"no answer: AttributeError: module 'numpy' has no attribute 'array'".
refill.gates() had stubbed empty numpy/soundfile modules into sys.modules for the
whole process, so the storyboard writer died on every script and the error was
logged as a model outage (tries never counted, retried forever)."""
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "topics"))
import refill  # noqa: E402


def test_gates_never_poisons_numpy(monkeypatch):
    # a fake claude_inbox so gates() does not import the real build module
    ci = types.ModuleType("shorts.daily.claude_inbox")
    ci.excitement_gate = ci.topic_gate = ci.answer_gate = lambda spec: None
    for name in ("shorts", "shorts.daily"):
        monkeypatch.setitem(sys.modules, name, types.ModuleType(name))
    monkeypatch.setitem(sys.modules, "shorts.daily.claude_inbox", ci)
    # simulate the old poison: an empty stub already sitting in sys.modules
    monkeypatch.setitem(sys.modules, "numpy", types.ModuleType("numpy"))
    refill.gates()
    import numpy
    assert hasattr(numpy, "array"), "gates() left an empty numpy stub for the storyboard writer"


def test_next_self_heals_before_slot():
    src = (ROOT / "topics" / "next.py").read_text()
    heal = src.index("add_stages()")
    scan = src.index("for p in queue:")
    assert heal < scan, "next.py must storyboard/review before deciding nothing can build"
    assert "ai_review" in src and "after_review" in src
