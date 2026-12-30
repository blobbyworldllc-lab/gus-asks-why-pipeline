"""The weekly "Why" compilation (topics/compilation.py): its gates, and that the weekly job picks it.
Owner 2026-12-29: "Build the compilation"; the Dec 27 long video was deleted as "just a repeat of that shots"."""
import copy
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "topics"))
sys.path.insert(0, str(ROOT / "codeart"))
sys.path.insert(0, str(ROOT / "shorts"))
import compilation  # noqa: E402
import weekly  # noqa: E402

FIRST = compilation.COMP / "2027-01-03-animal-weapons"


def _first():
    return compilation.load(FIRST)


def test_first_compilation_passes_its_code_checks():
    plan, specs = _first()
    assert len(specs) >= compilation.MIN_CH
    assert compilation.problems(plan, specs, used=set()) == []


def _passing(plan, specs):
    import gates
    items = {k: gates.ITEM_MIN + 0.5 for k in compilation.RUBRIC}
    return dict(plan, review={"hash": compilation.plan_hash(plan, specs),
                              "reviewers": {"a": {"overall": gates.PASS, "items": dict(items)},
                                            "b": {"overall": gates.PASS + 1, "items": dict(items)}}})


def test_first_compilation_is_held_until_two_reviewers_pass_it():
    """Dec 29 reviews scored it 6.6 and 5.2 (plan.json review_history): it must not post until it passes."""
    plan, specs = _first()
    assert not compilation.review_ok(plan, specs)[0]
    assert compilation.review_ok(_passing(plan, specs), specs)[0]


def test_every_chapter_is_a_drawn_stage_with_a_sourced_fact_and_a_number():
    _, specs = _first()
    for s in specs:
        assert s["chapter"] is True and s["stage"]
        assert any(f["source"].startswith("http") for f in s["facts"])
        assert any(ch.isdigit() for ch in " ".join(s["lines"]))


def test_each_chapter_stands_alone_and_the_cards_link_them():
    """Owner 2026-12-29: "if we make one videos like this, then we can split those out into shorts". Each chapter
    opens on its own question (no bridge line naming the last one's trick, so it cuts cleanly into a Short), and
    the film links them with music-only number cards instead (plan "stings")."""
    plan, specs = _first()
    words = ("blood", "sticky", "smell", "slime", "swallowed", "puffing", "eel", "octopus", "archerfish")
    for prev_word, s in zip(words, specs[1:]):
        assert "?" in s["lines"][0], s["id"]
        assert prev_word not in s["lines"][0].lower().split("?")[0], s["id"]
    assert plan.get("stings") is True


def test_gate_catches_repeats_backdrops_casts_and_missing_facts():
    plan, specs = _first()
    bad = copy.deepcopy(specs)
    bad[1]["stage"]["theme"] = bad[0]["stage"]["theme"]
    assert any("same backdrop" in p for p in compilation.problems(plan, bad, used=set()))
    bad = copy.deepcopy(specs)
    bad[2]["lines"][1] = bad[0]["lines"][1]
    assert any("said twice" in p for p in compilation.problems(plan, bad, used=set()))
    bad = copy.deepcopy(specs)
    bad[3]["facts"] = []
    assert any("no checked fact" in p for p in compilation.problems(plan, bad, used=set()))
    bad = copy.deepcopy(specs)
    bad[4]["stage"] = copy.deepcopy(bad[2]["stage"])
    assert any("same cast" in p for p in compilation.problems(plan, bad, used=set()))
    bad = copy.deepcopy(specs)
    del bad[0]["chapter"]
    assert any("drawn-stage chapter" in p for p in compilation.problems(plan, bad, used=set()))
    assert any("already in a posted" in p for p in compilation.problems(plan, specs, used={"skunk"}))
    assert any("chapters (needs" in p for p in compilation.problems(plan, specs[:3], used=set()))


def test_review_must_be_for_this_exact_plan_and_at_the_pass_mark():
    plan, specs = _first()
    plan = _passing(plan, specs)
    changed = copy.deepcopy(specs)
    changed[0]["lines"][0] += " Really."
    assert not compilation.review_ok(plan, changed)[0]          # edited after review: must be reviewed again
    low = copy.deepcopy(plan)
    name = next(iter(low["review"]["reviewers"]))
    low["review"]["reviewers"][name]["items"]["pacing"] = 7.0
    assert not compilation.review_ok(low, specs)[0]              # any rubric line under 7.5 fails
    one = copy.deepcopy(plan)
    one["review"]["reviewers"] = dict(list(one["review"]["reviewers"].items())[:1])
    assert not compilation.review_ok(one, specs)[0]              # needs two independent reviewers


def test_a_chapter_never_loops_back_to_its_first_frame():
    import run
    _, specs = _first()
    for s in specs:
        script = run.build_script(copy.deepcopy(s))
        assert "loop" not in script                              # no repeated opening shot inside the long video
        assert all(sc.get("painter") == "g_stage" for sc in script["scenes"])
    short = copy.deepcopy(specs[0])
    del short["chapter"]
    assert run.build_script(short).get("loop") is True           # the same story as a Short still loops


def test_weekly_job_builds_the_ready_compilation_first(tmp_path, monkeypatch):
    plan, specs = _first()
    monkeypatch.setattr(weekly, "WEEKLY", tmp_path)
    monkeypatch.setattr(compilation, "WEEKLY", tmp_path)
    monkeypatch.setattr(compilation, "DONE_LONG", tmp_path)     # as if it had not been posted on his yes yet
    seen = {}

    def fake_run(yt, rec, ready, publish_at, make_video, say, style, work):
        seen["slug"] = ready[1]["slug"]
        seen["publish_at"] = publish_at
        return dict(rec, status="uploaded", video_id="abc", compilation=ready[1]["slug"])

    monkeypatch.setattr(compilation, "run", fake_run)
    monkeypatch.setattr(compilation, "review_ok", lambda p, s: (True, ""))
    monkeypatch.setattr(weekly, "pick", lambda *a, **k: (_ for _ in ()).throw(AssertionError("old path ran")))
    now = dt.datetime(2027, 1, 3, 11, 0, tzinfo=dt.timezone.utc)      # Sunday 6 AM ET
    rec = weekly.run(None, now=now, make_video=lambda *a: None)
    assert rec["video_id"] == "abc" and seen["slug"] == plan["slug"]
    assert seen["publish_at"] == "2027-01-03T16:00:00Z"                # Sunday 11 AM ET
    assert json.loads((tmp_path / "2027-01-03.json").read_text())["compilation"] == plan["slug"]
    assert weekly.run(None, now=now, make_video=lambda *a: None) is None   # once a week
    assert compilation.posted_slugs() == {plan["slug"]}
    assert compilation.next_ready() is None or compilation.next_ready()[1]["slug"] != plan["slug"]  # never twice


def test_weekly_job_posts_nothing_new_while_the_compilation_is_held(tmp_path, monkeypatch):
    monkeypatch.setattr(weekly, "WEEKLY", tmp_path)
    monkeypatch.setattr(compilation, "WEEKLY", tmp_path)
    assert compilation.next_ready() is None                       # held: review below the pass mark


def test_weekly_hook_runs_from_the_daily_job_without_a_short(monkeypatch):
    src = (ROOT / "topics" / "next.py").read_text()
    head = src.split("if record(a.date, a.slot).exists()")[0]
    assert "weekly_hook" in head                                     # before any early exit for the slot
    import weekly_hook
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    assert weekly_hook.main(dt.datetime(2026, 12, 30, 12, tzinfo=dt.timezone.utc)) is None   # Wednesday: nothing


def test_layout_skips_shorts_buttons_only_for_chapters(monkeypatch):
    import layout
    fr = layout.Frame("t", 0, 0, None)
    fr.items.append({"name": "note", "kind": "text", "box": (950, 1200, 1060, 1260), "vis": 1, "group": "a"})
    monkeypatch.delenv("CODEART_CHAPTER", raising=False)
    assert any("Shorts buttons" in p for p in fr.problems())
    monkeypatch.setenv("CODEART_CHAPTER", "1")
    assert not any("Shorts buttons" in p for p in fr.problems())


def test_first_compilation_is_one_wide_animated_film():
    """Owner 2026-12-29: "Needs to be animated more not a copy of the shorts joined together"."""
    plan, specs = _first()
    assert plan["film"] is True
    assert plan["_intro"]["wide"] and plan["_outro"]["wide"]          # intro and recap are drawn scenes, not cards
    assert all(s["wide"] for s in specs)
    bad = copy.deepcopy(specs)
    del bad[3]["wide"]
    assert any("not drawn wide" in p for p in compilation.problems(plan, bad, used=set()))
    changed = copy.deepcopy(plan)
    changed["_outro"]["lines"][0] += " Wow."
    assert compilation.plan_hash(changed, specs) != compilation.plan_hash(plan, specs)


def test_each_chapter_has_its_own_set_and_real_drawn_animals():
    import importlib
    themes = [s["stage"]["theme"] for s in _first()[1]]
    assert len(set(themes)) >= 8                                       # not one reef set five times
    sys.path.insert(0, str(ROOT / "codeart" / "topics"))
    import stage
    import generic
    for name in ("horned_lizard", "coyote", "skunk", "mantis_shrimp", "ink_blob", "sea_cucumber"):
        assert name in stage.DRAWN
    for t in ("seagrass", "deepsea", "coral", "kelp", "rubble", "river"):
        assert t in generic.BACKDROPS and t in generic.UNDERWATER or t == "river"
    used = {b.get("emoji") for s in _first()[1] for part in s["stage"].values() if isinstance(part, dict)
            for b in part.get("beats", []) if b.get("do") == "enter"}
    assert {"draw:horned_lizard", "draw:coyote", "draw:skunk", "draw:mantis_shrimp", "draw:ink_blob"} <= used


def test_wide_frames_are_16_by_9(monkeypatch):
    import importlib
    import subprocess as sp
    out = sp.run([sys.executable, "-c", "import draw; print(draw.W, draw.H)"], cwd=str(ROOT / "codeart"),
                 env={**__import__("os").environ, "CODEART_WIDE": "1"}, capture_output=True, text=True)
    assert out.stdout.split() == ["1920", "1080"]
    out = sp.run([sys.executable, "-c", "import draw; print(draw.W, draw.H)"], cwd=str(ROOT / "codeart"),
                 env={k: v for k, v in __import__("os").environ.items() if k != "CODEART_WIDE"}, capture_output=True,
                 text=True)
    assert out.stdout.split() == ["1080", "1920"]                    # Shorts stay vertical


def test_film_joins_scenes_with_no_cards(tmp_path):
    import shutil
    import subprocess as sp
    import longform
    if not shutil.which("ffmpeg"):
        return
    vids = []
    for i, col in enumerate(("red", "blue")):
        v = tmp_path / f"v{i}.mp4"
        sp.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"color={col}:s=1920x1080:d=11:r=30",
                "-f", "lavfi", "-i", "sine=frequency=440:duration=11", "-shortest", "-c:v", "libx264", "-c:a", "aac",
                str(v)], check=True)
        vids.append(v)
    built = longform.film([{"title": "Intro", "video": str(vids[0])}, {"title": "Why?", "video": str(vids[1])}],
                          tmp_path / "out", [(vids[0], 1.0), (vids[1], 1.0)], "Weapons that sound fake", {})
    assert [m[1] for m in built["chapters"]] == ["Intro", "Why?"] and built["chapters"][1][0] >= 10
    assert 21.5 <= built["seconds"] <= 22.5                            # the two scenes and nothing else
    assert Path(built["thumb"]).exists()
