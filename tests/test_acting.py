"""Animation level and words-to-action (owner 2026-12-29: "the animations are still pictures that are moving a
little bit here and there", "You have to show the shell crack ... what we are talking exactly is what the
animation is doing"), and the 4K / safe-zone rule ("Save it as universal rule for shorts and videos")."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "codeart"))
import acting  # noqa: E402
import run  # noqa: E402
from topics import generic  # noqa: E402,F401  (loads topics.stage)

stage = sys.modules["topics.stage"]
FIRST = ROOT / "topics/compilations/2027-01-03-animal-weapons"


def _track(px_per_frame):
    return [(i, 0, [], [("a", m)]) for i, m in enumerate(px_per_frame)]


def test_a_picture_that_only_drifts_fails():
    probs, lv = acting.check(_track([0.8] * 300))          # breathing and drifting: under 1 px a frame
    assert probs and lv["share"] == 0.0


def test_a_long_hold_fails_even_when_the_rest_moves():
    frames = [8.0] * 120 + [0.5] * 100 + [8.0] * 120           # a 3.3 s still in the middle
    probs, lv = acting.check(_track(frames))
    assert any("stand still" in p for p in probs) and lv["still_s"] > acting.MAX_STILL_S


def test_characters_that_keep_acting_pass():
    frames = ([9.0] * 24 + [1.0] * 24) * 8                    # a move every 1.6 s
    assert acting.check(_track(frames))[0] == []


def test_a_said_action_with_nothing_acted_out_fails():
    sc = {"acting": True, "lines": ["The club flies out at full speed and then cracks the shell!"],
          "beats": [{"do": "kick", "id": "s", "to": "n", "x": 1, "y": 1, "say": "flies"}]}
    assert any("cracks" in m for m in stage.unacted(sc))
    sc["beats"].append({"do": "crack", "id": "n", "say": "cracks"})
    assert stage.unacted(sc) == []


def test_a_text_on_the_word_is_not_acting_it_out():
    sc = {"acting": True, "lines": ["The fish swallows the bug."],
          "beats": [{"do": "note", "text": "SWALLOWS", "x": 1, "y": 1, "say": "swallows"}]}
    assert stage.unacted(sc)


def test_every_chapter_acts_out_every_action_it_says():
    names = [p for p in sorted((FIRST / "chapters").glob("*.json"))] + [FIRST / "intro.json", FIRST / "outro.json"]
    for f in names:
        spec = json.loads(f.read_text())
        assert spec["stage"].get("acting"), f.name
        for sc in run.stage_scenes(spec):
            assert stage.unacted(sc) == [], (f.name, stage.unacted(sc))


def test_the_mantis_shrimp_shell_cracks_then_breaks():
    spec = json.loads((FIRST / "chapters/10-mantis-shrimp.json").read_text())
    kinds = [b["do"] for part in spec["stage"].values() if isinstance(part, dict) for b in part["beats"]
             if b.get("id") == "snail"]
    assert kinds.index("crack") < kinds.index("break")
    assert "bubbles" in kinds


def test_render_fast_then_upscale_the_approved_video_to_4k():
    src = (ROOT / "codeart/run.py").read_text()
    assert 'os.environ.get("UHD_SCALE", "1")' in src        # owner: keep GitHub Actions minutes low
    sys.path.insert(0, str(ROOT / "shorts"))
    import longform
    assert (longform.UW, longform.UH) == (3840, 2160) and callable(longform.upscale)


def test_wide_text_stays_in_the_safe_zone():
    import layout
    assert layout.SAFE16 == 0.10
