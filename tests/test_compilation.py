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


def test_each_chapter_links_to_the_one_before():
    """A story through-line, not a pile of clips: every chapter after the first opens by naming the last one's trick."""
    plan, specs = _first()
    words = ("blood", "sticky", "smell", "slime", "swallowed", "puffing", "eel", "octopus", "archerfish")
    for prev_word, s in zip(words, specs[1:]):
        assert prev_word in s["lines"][0].lower(), s["id"]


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
