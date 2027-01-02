"""Run 53257628318 went red: the cow Short's last 0.3 s was not quiet (run.ending), and every Gemini call died on a
key that starts with a byte-order mark. Both fixed at the root; offline."""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "codeart"))
sys.path.insert(0, str(ROOT / "topics"))


def test_the_mix_fades_to_silence_at_the_end():
    import make_short
    a = np.ones(make_short.SR * 2, np.float32)
    out = make_short.end_fade(a)
    tail = out[-int(0.3 * make_short.SR):]
    assert float(np.max(np.abs(tail))) == 0.0                          # run.ending needs the last 0.3 s quiet
    assert out[0] == 1.0 and np.array_equal(a, np.ones_like(a))          # the start untouched, input not changed


def test_the_last_words_end_well_before_the_video(monkeypatch, tmp_path):
    import make_short
    monkeypatch.setattr(make_short.tts, "say", lambda text, **k: np.full(make_short.SR, 0.5, np.float32))
    monkeypatch.setattr(make_short.tts, "natural_pauses", lambda a, text: a)
    script = {"scenes": [{"lines": ["One line here."]}, {"lines": ["Last line here."]}]}
    scenes, total, voice = make_short.narrate(script, tmp_path)
    last = scenes[-1]
    voice_end = last["start"] + 0.10 + 1.0                                # lead + one second of speech
    assert total - voice_end >= make_short.END_TAIL - 1e-6
    assert make_short.END_TAIL > make_short.END_QUIET + make_short.END_FADE   # the fade never touches a word


def test_gemini_key_survives_a_byte_order_mark(monkeypatch):
    import refill
    monkeypatch.setenv("ALL_SECRETS", json.dumps({"GEMINI_API_KEY": "\ufeffAIzaTEST \n"}))
    assert refill.key() == "AIzaTEST"
    src = (ROOT / "topics" / "ai_review.py").read_text()
    assert src.count('.replace("\\ufeff", "").strip()') == 3


def test_a_real_mix_under_a_sea_bed_passes_the_ending_check(tmp_path):
    """End to end, as run 53258475514 built the cow Short: sea bed on, voice buffer 1 s longer than the video."""
    import importlib.util
    import subprocess
    import make_short
    spec = importlib.util.spec_from_file_location("codeart_run_t", ROOT / "codeart" / "run.py")
    run = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(run)
    total, sr = 6.0, make_short.SR
    voice = np.zeros(int(total * sr) + sr, np.float32)
    voice[sr:int(4.5 * sr)] = 0.3 * np.sin(np.arange(int(3.5 * sr)) / sr * 2 * np.pi * 220)
    painter = sorted(make_short.SEA_SCENES)[0]
    audio = make_short.mix(voice, total, [{"start": 0.0, "dur": total, "painter": painter}], [], tmp_path)
    vid = tmp_path / "v.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"color=c=blue:s=108x192:d={total}",
                    "-i", str(audio), "-c:v", "libx264", "-c:a", "aac", "-shortest", str(vid)], check=True)
    assert run.ending(vid) == []
    import soundfile as sf
    a, rate = sf.read(str(audio))
    assert abs(len(a) / rate - total) < 0.01            # the mix ends where the video ends, not 1 s later
    assert float(np.max(np.abs(a[-int(0.3 * rate):]))) < 1e-3   # so the video's own last 0.3 s is silent
