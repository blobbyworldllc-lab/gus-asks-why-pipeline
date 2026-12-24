"""Owner 2026-12-24: no swoosh sound effects, ever. Run: python -m pytest tests -q"""
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "codeart"))
make_short = pytest.importorskip("make_short")   # needs pycairo, like the renderer


@pytest.mark.parametrize("name", ["whoosh", "swoosh", "swish", "woosh", "paint", "WHOOSH", "soft_whoosh"])
def test_sfx_makes_no_swoosh(name):
    assert make_short.is_swoosh(name)
    assert make_short.sfx(name, np.random.default_rng(1)).size == 0


@pytest.mark.parametrize("name", ["pop", "slap", "bubble", "bell0", "sting"])
def test_other_sounds_still_play(name):
    assert not make_short.is_swoosh(name)
    assert make_short.sfx(name, np.random.default_rng(1)).size > 0


def test_mix_drops_every_swoosh(tmp_path, monkeypatch):
    """A mix asked for swooshes sounds exactly like the same mix without them, and sfx.json lists none."""
    monkeypatch.setattr(make_short.subprocess, "run", lambda *a, **k: type("R", (), {"stderr": "{}"})())
    sr = make_short.SR
    voice = np.zeros(sr * 3, np.float32)
    scenes = [{"painter": "g_hook", "start": 0.0, "dur": 1.5}, {"painter": "g_payoff", "start": 1.5, "dur": 1.5}]
    got = {}

    def capture(path, a, sr=sr):
        got[Path(path).name] = a.copy()
    monkeypatch.setattr(make_short, "write_wav", capture)
    for label, cues in (("with", [(0.2, "whoosh"), (0.5, "pop"), (1.0, "swoosh"), (1.2, "paint")]),
                        ("without", [(0.5, "pop")])):
        try:
            make_short.mix(voice, 3.0, scenes, list(cues), tmp_path)
        except Exception:
            pass   # loudnorm is stubbed out; the raw mix is already written
        got[label] = got.pop("mix_raw.wav")
        assert all(not make_short.is_swoosh(n) for n in
                   __import__("json").loads((tmp_path / "sfx.json").read_text()))
    assert np.array_equal(got["with"], got["without"])


def test_render_runs_the_swoosh_precheck():
    src = (ROOT / "codeart" / "run.py").read_text()
    assert "no_swoosh_precheck()" in src.split("def render(")[1]
    import run
    run.no_swoosh_precheck()
