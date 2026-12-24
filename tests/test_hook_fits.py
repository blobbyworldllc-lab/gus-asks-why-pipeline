"""Hook questions must stay inside the frame (LayoutError 2026-12-23: "question leaves the frame").
Runs the engine's own frame-by-frame layout check (silent voice, no video). Run: python -m pytest tests -q"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytest.importorskip("cairo")

QUESTIONS = ["SLOTHS CLIMB?", "WHY?", "WWWWWWWWWWWWW?", "ANIMAL SHOOTS ITS OWN GUTS?",
             "WHY DO MOMS WEAR MMMMM?", "OXYGEN ON EARTH VANISHED?", "MMMMMMMMMMMMMMMMMMMMMMMMMMM?"]


@pytest.mark.parametrize("safe", ["", "1"])
@pytest.mark.parametrize("q", QUESTIONS)
def test_hook_question_stays_in_frame(q, safe, tmp_path):
    sys.path.insert(0, str(ROOT / "codeart"))
    import run
    spec = {"id": "hooktest", "title": "Why test?", "description": "test", "tags": [],
            # long first sentence, short second: the question pops late, at the strongest camera push
            # (the real failure: "Do you know why sloths climb all the way down a tree just to poop? ...")
            "lines": [f"Do you know why {q.lower().rstrip('?')} climb all the way down a tall tree just to poop? "
                      "It's a secret trick!", "First it moves... then it stops...",
                      "Boom! Now you know it moves and stops!"],
            "draw": {"theme": "sky", "hook": {"emoji": "🦥", "question": q},
                     "middle": {"painter": "g_chain", "steps": [{"emoji": "👀", "label": "IT MOVES"},
                                                                {"emoji": "⚡", "label": "IT STOPS"}]},
                     "payoff": {"emoji": "💡", "answer": "IT MOVES AND STOPS"}}}
    sp = tmp_path / "s.json"
    sp.write_text(json.dumps(run.build_script(spec), ensure_ascii=False))
    r = subprocess.run([sys.executable, str(ROOT / "codeart" / "make_short.py"), str(sp), "--out",
                        str(tmp_path / "o"), "--layout-check"], capture_output=True, text=True,
                       env=dict(os.environ, PYTHONPATH=str(ROOT / "codeart"), CODEART_SAFE=safe))
    out = r.stdout + r.stderr
    assert "layout check passed" in out, out[-1500:]
