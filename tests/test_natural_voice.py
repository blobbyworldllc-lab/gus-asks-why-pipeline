"""Owner 2026-12-30: "The voice ... is either too fast or sounding unnatural ... more natural with pauses,
punctuations. Not too slow, not too fast, the right balance. Natural." """
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "codeart"))
import make_short as ms  # noqa: E402
import tts  # noqa: E402


def _speech(seconds):
    t = np.arange(int(seconds * tts.SR)) / tts.SR
    return (0.3 * np.sin(2 * np.pi * 180 * t)).astype(np.float32)


def test_commas_get_a_real_breath():
    gap = np.zeros(int(0.08 * tts.SR), np.float32)
    a = np.concatenate([_speech(0.6), gap, _speech(0.6)])
    out = tts.natural_pauses(a, "It's small, and slow.")
    assert len(out) - len(a) >= int((tts.COMMA_PAUSE - 0.1) * tts.SR)
    assert len(tts.natural_pauses(a, "No commas here.")) == len(a)


def test_pauses_follow_punctuation_and_reveals():
    assert ms.pause_after("Why?") > ms.pause_after("It runs.") > ms.pause_after("and then,")
    assert ms.pause_after("It runs.", "So the eel fires.") > ms.pause_after("It runs.", "The eel fires.")


def test_pace_check_flags_too_fast_and_too_slow():
    script = {"scenes": [{"lines": ["word " * 90]}]}
    assert ms.pace(script, 33)["verdict"] == "ok"
    assert ms.pace(script, 25)["verdict"] == "too fast" and ms.pace(script, 25)["fails"]
    assert ms.pace(script, 50)["verdict"] == "too slow" and ms.pace(script, 50)["fails"]


def test_narrator_pace_is_the_validated_one():
    assert tts.SPEED <= 0.95
