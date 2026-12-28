"""Each Short gets its own scenes, one per spoken beat, so the picture changes every few seconds and shows what
is being said (owner 2026-12-27: "It's just a repeat of that shots ... won't even pass for a basic video").
Before: every Short was the same 4 shots (question, a 4 s channel opener, one middle picture, answer card), with
the answer card held back behind ~10 s of empty stage. Run: python -m pytest tests -q"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "codeart"))
import run  # noqa: E402
import sync  # noqa: E402

QUEUE = sorted((ROOT / "topics" / "queue").glob("*.json"))
SPECS = [json.loads(f.read_text()) for f in QUEUE]
SPECS = [s for s in SPECS if s.get("draw") and len(s.get("lines", [])) == 3]


def scenes_of(spec):
    return run.build_script(spec)["scenes"]


@pytest.mark.skipif(not SPECS, reason="empty queue")
@pytest.mark.parametrize("spec", SPECS, ids=[s.get("title", "")[:40] for s in SPECS])
def test_queued_short_has_its_own_scenes(spec):
    sc = scenes_of(spec)
    painters = [s["painter"] for s in sc]
    assert painters[0] in ("g_hook", "g_stage")                  # the question / story starts in the first second
    assert painters[-1] == "opener" and painters.count("opener") == 1   # channel promo only at the very end
    assert "g_payoff" in painters or "g_stage" in painters
    if "g_stage" not in painters:                                # a stage builds on itself across scenes
        assert all(a != b for a, b in zip(painters, painters[1:])), painters   # no shot repeats the one before
    assert sync.script_problems({"scenes": sc}) == []              # every on-screen word is said in its scene
    for s in sc:
        if s["painter"] in ("opener", "g_hook", "g_stage"):
            continue
        words = sum(len(x.split()) for x in s["lines"])
        assert words <= 26, (s["painter"], s["lines"])           # about 4 s of speech at most per shot


def test_a_beat_story_becomes_several_shots_and_the_answer_card_lands_on_the_answer():
    spec = {"title": "What if Earth stopped spinning?",
            "lines": ["What if Earth suddenly stopped spinning?",
                      "Right now the ground under you is zooming east... up to 1,000 miles an hour... "
                      "and wait, it suddenly stops...",
                      "Boom! Everything not stuck down keeps flying east, and one day would last a whole year: "
                      "six months of sun, six months of night. Now you know the secret speed you never feel!"],
            "draw": {"theme": "night", "hook": {"emoji": "🌍", "question": "EARTH STOPPED SPINNING?"},
                     "middle": {"painter": "g_chain", "steps": [{"emoji": "👀", "label": "GROUND UNDER YOU"},
                                                                {"emoji": "✨", "label": "SUDDENLY STOPS"}]},
                     "payoff": {"emoji": "⚡", "answer": "SPEED YOU NEVER FEEL"}}}
    sc = scenes_of(spec)
    painters = [s["painter"] for s in sc]
    assert len(sc) >= 7 and len(set(painters)) >= 4, painters
    assert any(s["painter"] == "g_stat" and s["value"] == 1000 for s in sc)    # the number gets its own card
    pay = next(s for s in sc if s["painter"] == "g_payoff")
    assert pay["lines"] == ["Now you know the secret speed you never feel!"]
    assert not any(s["lines"] == ["Boom!"] for s in sc)            # "Boom!" never gets an empty scene


def test_one_beat_middle_keeps_its_written_plan():
    spec = {"title": "t", "lines": ["Why do cats purr?", "A nerve makes their voice box twitch.",
                                    "Now you know why cats purr!"],
            "draw": {"hook": {"emoji": "🐱", "question": "CATS PURR?"},
                     "middle": {"painter": "g_labels", "emoji": "⚡", "labels": ["VOICE BOX TWITCH"]},
                     "payoff": {"emoji": "🐱", "answer": "WHY CATS PURR"}}}
    sc = scenes_of(spec)
    assert [s["painter"] for s in sc] == ["g_hook", "g_labels", "g_payoff", "opener"]
    assert sc[1]["labels"] == ["VOICE BOX TWITCH"]


def test_captions_light_up_the_words_the_picture_shows():
    spec = {"title": "t", "lines": ["Why do cats purr?", "A nerve makes the voice box twitch... and it buzzes...",
                                    "Now you know why cats purr!"],
            "draw": {"hook": {"emoji": "🐱", "question": "CATS PURR?"},
                     "middle": {"painter": "g_chain", "steps": [{"emoji": "⚡", "label": "VOICE BOX TWITCH"}]},
                     "payoff": {"emoji": "🐱", "answer": "WHY CATS PURR"}}}
    sc = scenes_of(spec)
    hook = sc[0]
    assert "cats" in hook["hi"] and "purr" in hook["hi"]
    assert all(s.get("hi") for s in sc if s["painter"] not in ("opener",))


STAGED = [s for s in SPECS if s.get("stage")]


@pytest.mark.skipif(not STAGED, reason="no staged scripts")
@pytest.mark.parametrize("spec", STAGED, ids=[s.get("title", "")[:40] for s in STAGED])
def test_staged_short_is_acted_out_on_one_drawn_stage(spec):
    """Drawn scenes: every beat is valid, lands on a word its scene says, and something new happens on the stage
    every few seconds (owner 2026-12-28: not too fast, not too slow)."""
    sys.path.insert(0, str(ROOT / "codeart"))
    from topics import generic  # noqa: F401  (loads stage.py after the helpers it imports)
    from topics import stage
    script = run.build_script(spec)
    assert not run.icon_only(script)
    stage.link(script)                                          # raises on a bad beat or an unspoken word
    for sc in script["scenes"]:
        if sc["painter"] == "g_stage":
            words = sum(len(x.split()) for x in sc["lines"])
            assert len(sc["beats"]) >= max(2, words // 12), (len(sc["beats"]), words)
            assert all(not b["emoji"].startswith("draw:") or b["emoji"][5:] in stage.DRAWN
                       for b in sc["beats"] if b["do"] == "enter")


def test_pacing_check():
    stage_sc = {"painter": "g_stage", "beats": [{}] * 3}
    assert run.pacing([stage_sc], [6.0]) == ([], [])
    assert run.pacing([stage_sc], [20.0])[0]                    # 3 beats in 20 s: sits still too long
    assert run.pacing([{"painter": "g_labels"}], [0.8])[0]       # too fast
    assert run.pacing([{"painter": "g_labels"}], [8.0])[1]       # long icon hold: warned, still posts


def test_staged_scripts_go_first():
    src = (ROOT / "topics" / "next.py").read_text()
    assert "queue = [p for p in queue if _staged(p)]" in src


def test_emoji_art_prefers_fluent_3d_then_twemoji(monkeypatch, tmp_path):
    import emoji as art                                           # codeart/emoji.py (the renderer's own module)
    monkeypatch.setenv("TWEMOJI_DIR", str(tmp_path))
    monkeypatch.setattr(art, "fluent_name", lambda ch: "globe showing europe-africa")
    monkeypatch.setattr(art, "_download", lambda url: b"\x89PNG\r\n\x1a\n" + b"0" * 600 if "/3D/" in url else None)
    assert art.fetch_fluent("🌍").name == "globe_showing_europe-africa.png"
    monkeypatch.setenv("FLUENT3D", "0")
    assert art.fetch_fluent("🌍") is None                        # switched off: the flat Twemoji is used
