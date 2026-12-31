"""Owner 2026-12-30, on the skunk and pufferfish Shorts drawn again for Dec 30: "Why did you create a new video? ...
You could have taken that from the 7-minute video we have posted and cut that specific portion", and "the two
characters jumping, like shaking without anything and no additional animation". Two fixes:
1. a chapter of a posted film posts as the film's own footage (a 9:16 cut), never drawn again;
2. characters that only hop or bob in place fail the storyboard check before any render."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "codeart"))
sys.path.insert(0, str(ROOT / "topics"))
import flow  # noqa: E402
import run  # noqa: E402
from topics import generic  # noqa: E402,F401  (loads topics.stage)

stage = sys.modules["topics.stage"]
USED = ROOT / "topics" / "used"


def test_a_drawn_short_of_a_posted_film_chapter_is_refused():
    ok, why = flow.before_build("x.json", {"title": "How Does an Electric Eel Knock Out Fish Without Touching?"})
    assert not ok and "film chapter" in why


def test_another_question_about_the_same_animal_is_a_new_topic():
    assert flow.film_chapter_of({"title": "Why does an octopus have three hearts and blue blood?"}) == ""


def test_queued_film_cuts_pass_and_their_clip_is_9x16():
    queued = [(p.name, json.loads(p.read_text())) for p in (ROOT / "topics" / "queue").glob("*.json")]
    queued = [(q, s) for q, s in queued if s.get("film_cut")]
    if not queued:
        pytest.skip("no film cut queued")
    q, spec = queued[0]
    assert flow.before_build(q, spec) == (True, "cut from the posted film")
    info = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                           "stream=width,height", "-of", "csv=p=0", str(ROOT / spec["film_cut"])],
                          capture_output=True, text=True).stdout.strip()
    assert info == "1080,1920"


def test_a_film_cut_of_an_unposted_film_waits():
    ok, why = flow.film_cut_ok({"film": "nope", "film_chapter": "x.json", "title": "Why?"})
    assert not ok and "not posted" in why


def _scene(beats, lines=("The dog sneaks up on the skunk.",)):
    return {"scenes": [{"painter": "g_stage", "lines": list(lines), "beats": beats}]}


def test_hopping_in_place_fails_the_storyboard_check():
    beats = [{"do": "enter", "id": "dog", "emoji": "🐕", "x": 300, "y": 900, "say": "dog"}]
    beats += [{"do": "move", "id": "dog", "x": 310 + i, "y": 900, "say": w} for i, w in enumerate(("sneaks", "skunk"))]
    with pytest.raises(ValueError, match="bob or jump in place"):
        stage.link(_scene(beats))


def test_a_real_move_is_acting_not_idle():
    beats = [{"do": "enter", "id": "dog", "emoji": "🐕", "x": 200, "y": 900, "say": "dog"},
             {"do": "move", "id": "dog", "x": 700, "y": 900, "say": "sneaks"}]
    assert stage._mark_idle(_scene(beats)) == []


@pytest.mark.parametrize("name,least", [("2026-12-30-1200-00a-skunk-spray.json", 5),
                                         ("2026-12-30-1830-00b-pufferfish-balloon.json", 2)])
def test_dec_30_drawn_skunk_and_pufferfish_now_fail(name, least):
    """Proof on the two Shorts Vijay called out: their storyboards bob the characters in place."""
    spec = json.loads((USED / name).read_text())
    spec["id"] = name
    script = run.build_script(spec)
    assert len(stage._mark_idle(script)) > max(least, stage.IDLE_MAX)
    with pytest.raises(ValueError, match="bob or jump in place"):
        stage.link(script)


def test_film_cut_skips_the_draw_plan(tmp_path, monkeypatch):
    """Run #59 (2026-12-31): the octopus film cut (5 narration lines) died in gemini_scenes
    because autoplan demanded the drawn shape's 3 lines. A film cut posts as-is."""
    sys.path.insert(0, str(ROOT / "shorts"))
    import gemini_scenes as gs
    (tmp_path / "topics").mkdir()
    spec = {"title": "Why Does an Octopus Squirt Ink?", "film_cut": "media/film_cuts/octopus-ink.mp4",
            "lines": ["one", "two", "three", "four", "five"]}
    (tmp_path / "topics" / "NEXT.json").write_text(json.dumps(spec))
    monkeypatch.setattr(gs, "ROOT", tmp_path)
    assert gs.main([]) == 0
    out = json.loads((tmp_path / "inbox" / "latest.json").read_text())
    assert out["film_cut"] == spec["film_cut"] and "draw" not in out
