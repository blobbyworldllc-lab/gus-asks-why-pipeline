"""Owner notes on the first film draft (2026-12-29): the horned lizard "looks like a drawn cartoon ... shaking and
trying to show as if they are moving", "an intro music at the start and end, and in between some transitions ...
I don't want music when you're talking", "that human feel, that freshness", "we can split those out into shorts"."""
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "codeart"), str(ROOT / "shorts")]
from topics import generic  # noqa: E402,F401  (loads topics.stage)
import music  # noqa: E402
import longform  # noqa: E402

stage = sys.modules["topics.stage"]
FIRST = ROOT / "topics/compilations/2027-01-03-animal-weapons"


def _actor(kind, **kw):
    a = stage.Actor({"id": "x", "emoji": f"draw:{kind}", "x": 900, "y": 600, "size": 360})
    for k, v in kw.items():
        setattr(a, k, v)
    return a


def test_living_characters_act_with_their_own_bodies_not_by_scooting():
    for kind in stage.LIVING:
        a = _actor(kind)
        moved = []
        for f in range(90):                                   # 3 s standing still between beats
            t = f / 30
            a.t_now = t
            b = _actor(kind, t_now=t - 1 / 30)
            pa, pb = stage.LIVING_PTS[kind](a, t), stage.LIVING_PTS[kind](b, t - 1 / 30)
            moved.append(max(math.hypot(u[0] - v[0], u[1] - v[1]) for u, v in zip(pa, pb)))
        assert max(moved) > 2.0, kind                         # legs, tail and head really move
        assert stage.LIVING_PTS[kind](_actor(kind, t_now=1.0), 1.0) == stage.LIVING_PTS[kind](_actor(kind, t_now=1.0), 1.0)


def test_living_characters_get_no_idle_scoot():
    st = type("S", (), {})()
    st.sc = {"acting": True, "_theme": "desert"}
    a = _actor("horned_lizard")
    stage._acting(st, 5.0, {"x": a}, {}, {}, {})
    assert a.ax == 0 and a.ay == 0


def test_a_lizard_can_puff_up():
    a = _actor("horned_lizard", puff=1.0, t_now=1.0)
    g = stage._liz_geom(a, 1.0)
    assert g["sx"] > 1.2 and g["sy"] > 1.2


def test_music_is_light_short_and_only_on_bumpers():
    for f, want in ((music.intro, longform.STING["intro"]), (music.outro, longform.STING["outro"]),
                    (lambda: music.transition(3), longform.STING["transition"])):
        x = f()
        assert abs(len(x) / music.SR - want) < 0.05
        assert np.max(np.abs(x)) <= music.PEAK + 1e-6                 # never loud
        assert np.sqrt(np.mean(x ** 2)) < 0.08                        # well under a voice's level
    plan = json.loads((FIRST / "plan.json").read_text())
    assert plan.get("stings") is True


def test_chapters_stand_alone_so_they_can_be_cut_into_shorts():
    names = [p.stem.split("-", 1)[1].replace("-", " ") for p in sorted((FIRST / "chapters").glob("*.json"))]
    for p in sorted((FIRST / "chapters").glob("*.json")):
        first = json.loads(p.read_text())["lines"][0]
        assert "?" in first and any(w in first.split("?")[0] for w in ("Why", "why", "How", "how")), p.name  # own question
        others = [n for n in names if n.split()[-1] not in p.stem]
        assert not any(n.split()[-1] in first.lower() for n in others), (p.name, first)   # no bridge line


def test_said_word_can_name_its_nth_time():
    sc = {"lines": ["Gulp! Gulp! Gulp!"], "beats": []}
    st = type("S", (), {})()
    st.sc, st.sstart = sc, [0.0]
    sc["sdur"] = [3.0]
    t1 = stage._when(st, {"say": "gulp#1"})
    t3 = stage._when(st, {"say": "gulp#3"})
    assert t3 > t1


def test_every_animal_is_drawn_not_an_emoji_sticker():
    """Owner 2026-12-29: "They should look like the real animal in a cartoon animated form"."""
    for f in [FIRST / "intro.json", FIRST / "outro.json"] + sorted((FIRST / "chapters").glob("*.json")):
        st = json.loads(f.read_text())["stage"]
        for part in st.values():
            if isinstance(part, dict):
                for b in part.get("beats", []):
                    if b["do"] == "enter":
                        assert b["emoji"].startswith("draw:"), (f.name, b["emoji"])
                        assert b["emoji"][5:] in stage.DRAWN, b["emoji"]


def test_drawn_animals_draw_and_face_both_ways():
    import cairo
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 400, 400)
    c = cairo.Context(s)
    for kind in stage.ANIMALS:
        for k in (kind, kind + "_l"):
            a = _actor(k, t_now=1.0)
            stage.DRAWN[k](c, 200, 200, 300, 0.0, a, 1.0)


def test_drawn_thumbnail_shows_the_words():
    plan = json.loads((FIRST / "plan.json").read_text())
    th = plan["thumb_hero"]
    assert 2 <= len(th["words"].replace("|", " ").split()) <= 4
    assert "BLOOD" in th["words"] and th.get("jet")            # the picture shows what the words say
