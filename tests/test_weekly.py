"""Weekly long video (topics/weekly.py + shorts/longform.py): when it runs, what goes in, and a real build."""
import datetime as dt
import json
import shutil
import subprocess
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "topics"))
sys.path.insert(0, str(ROOT / "shorts"))
import longform  # noqa: E402
import weekly  # noqa: E402

FF = shutil.which("ffmpeg") is not None


def test_due_on_sunday_and_monday_only(tmp_path, monkeypatch):
    monkeypatch.setattr(weekly, "WEEKLY", tmp_path)
    sun = dt.date(2026, 12, 27)
    assert weekly.target_sunday(dt.date(2026, 12, 29)) == sun
    assert weekly.due(sun) == sun and weekly.due(sun + dt.timedelta(days=1)) == sun
    assert weekly.due(sun + dt.timedelta(days=2)) is None and weekly.due(sun - dt.timedelta(days=1)) is None
    (tmp_path / f"{sun}.json").write_text(json.dumps({"video_id": "x"}))
    assert weekly.due(sun) is None                                   # done once a week
    (tmp_path / f"{sun}.json").write_text(json.dumps({"status": "failed", "tries": 1}))
    assert weekly.due(sun) == sun                                    # one retry
    (tmp_path / f"{sun}.json").write_text(json.dumps({"status": "failed", "tries": 2}))
    assert weekly.due(sun) is None                                   # then it stops


def test_pick_takes_the_weeks_posted_shorts_best_first(tmp_path, monkeypatch):
    monkeypatch.setattr(weekly, "TOPICS", tmp_path)
    rows = []
    for i, (date, views, status) in enumerate([("2026-12-21", 50, "posted"), ("2026-12-26", 900, "posted"),
                                               ("2026-12-20", 5000, "posted"), ("2026-12-24", 10, "held")]):
        (tmp_path / f"s{i}.json").write_text(json.dumps({"title": f"Why {i}?", "lines": ["a?", "b", "Boom! c. Now you know."]}))
        rows.append({"file": f"s{i}.json", "status": status, "video_id": f"v{i}", "date": date, "views": str(views)})
    got = weekly.pick(dt.date(2026, 12, 27), {"scripts": rows})
    assert [c["video_id"] for c in got] == ["v1", "v0"]              # in the week, posted, most viewed first


def test_titles_answers_and_chapter_lines():
    assert weekly.answer_of({"lines": ["q", "w", "Boom! Their gut makes the cubes. Now you know why."]}) == \
        "Their gut makes the cubes."
    chs = [{"title": "Why do wombats poop in cubes?"}] * 4
    assert weekly.title_for(chs) == "Why do wombats poop in cubes? + 3 More Weird Science Answers"
    lines = longform.chapter_lines([(0, "Intro"), (12, "A"), (15, "B"), (40, "C")]).splitlines()
    assert lines == ["0:00 Intro", "0:12 A", "0:40 C"]                # starts at 0:00, 10 s apart
    now = dt.datetime(2026, 12, 27, 11, 0, tzinfo=dt.timezone.utc)   # 6 AM ET
    assert weekly.publish_time(now) == "2026-12-27T16:00:00Z"         # 11 AM ET
    assert weekly.publish_time(now.replace(hour=16)) is None          # too late to schedule: post now


def _clip(path, hz):
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=1080x1920:rate=30", "-f", "lavfi",
                    "-i", f"sine=frequency={hz}:sample_rate=48000", "-t", "4", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", str(path)], check=True)
    return path


@pytest.mark.skipif(not FF, reason="needs ffmpeg")
def test_run_builds_uploads_and_records(tmp_path, monkeypatch):
    import numpy as np
    monkeypatch.setattr(weekly, "WEEKLY", tmp_path / "weekly")
    monkeypatch.setattr(weekly, "ROOT", tmp_path)
    chs = [{"video_id": f"v{i}", "title": f"Why does thing {i} happen?", "views": 10 - i, "file": f"x-{i}.json",
            "spec": {"title": f"Why {i}?", "lines": [q, m, a], "tags": ["kids", "t"]}}
           for i, (q, m, a) in enumerate([("Why do fireflies glow?", "Two chemicals meet oxygen in the tail.",
                                           "Boom! Cold light from a reaction."),
                                          ("Why is the sea salty?", "Rivers carry minerals from rocks.",
                                           "Boom! Water leaves, salt stays."),
                                          ("Why do cats purr?", "A nerve makes the voice box twitch.",
                                           "Boom! It may help bones heal.")])]
    monkeypatch.setattr(weekly, "quality_gate", lambda c: [])      # build path only; the gate has its own tests
    monkeypatch.setattr(weekly, "pick", lambda sun: chs)
    monkeypatch.setattr(weekly, "extras", lambda c: {"intro": "Three questions.", "outro": "Bye.", "source": "test",
                                                     "bonus": {"v0": "A true bonus fact about thing zero."}})
    monkeypatch.setattr(weekly, "tts_say", lambda t: (np.zeros(12000, np.float32), 24000))
    made = lambda spec, work: _clip(Path(work).with_suffix(".mp4"), 440)  # noqa: E731
    sent = {}
    http = types.ModuleType("googleapiclient.http")
    http.MediaFileUpload = lambda *a, **k: a[0]
    monkeypatch.setitem(sys.modules, "googleapiclient", types.ModuleType("googleapiclient"))
    monkeypatch.setitem(sys.modules, "googleapiclient.http", http)

    class Req:
        def next_chunk(self):
            return None, {"id": "LONG1"}

        def execute(self):
            raise RuntimeError("channel not verified")

    class YT:
        def videos(self):
            return types.SimpleNamespace(insert=lambda **k: sent.update(k) or Req())

        def thumbnails(self):
            return types.SimpleNamespace(set=lambda **k: Req())

    now = dt.datetime(2026, 12, 27, 11, 0, tzinfo=dt.timezone.utc)
    rec = weekly.run(YT(), now=now, make_video=made)
    assert rec["video_id"] == "LONG1" and rec["status"] == "uploaded", rec
    body = sent["body"]
    assert body["status"]["selfDeclaredMadeForKids"] is False and body["status"]["publishAt"] == "2026-12-27T16:00:00Z"
    assert "0:00 Intro" in body["snippet"]["description"] and "youtube.com/shorts/v0" in body["snippet"]["description"]
    assert "kids" not in body["snippet"]["tags"]
    assert rec["thumbnail"].startswith("not set") and rec["seconds"] > 30
    assert json.loads((tmp_path / "weekly" / "2026-12-27.json").read_text())["video_id"] == "LONG1"
    assert weekly.run(YT(), now=now, make_video=made) is None         # not twice in a week


# Owner 2026-12-27: the first weekly video re-read every Short's answer right after the Short said it, with the
# same words on screen. Nothing in a long video may be said twice, and no card may show what is being read out.

def test_similar_catches_restated_answers():
    assert weekly.similar("Boom! The lizard squirts blood to scare off coyotes.", "It squirts blood to scare off coyotes.")
    assert weekly.similar("Their gut squeezes the poop into cubes.", "The poop gets squeezed into cubes by their gut.")
    assert not weekly.similar("Honey has almost no water, so germs can't grow.", "Sloths climb down once a week.")


def test_no_answer_card_without_a_new_fact_and_no_repeated_fact(tmp_path):
    shorts = [("Why do fireflies glow?", "Inside their tails two chemicals meet oxygen.",
               "Boom! Fireflies glow because a chemical reaction makes cold light."),
              ("Why is the ocean salty?", "Rivers wash minerals from rocks into the sea.",
               "Boom! Water evaporates but the salt stays behind."),
              ("Why do cats purr?", "A nerve signal makes the voice box muscles twitch.",
               "Boom! Purring may even help their bones heal.")]
    chs = [{"video_id": f"v{i}", "title": q, "views": 1, "file": f"x-{i}.json", "spec": {"lines": [q, m, a]}}
           for i, (q, m, a) in enumerate(shorts)]
    ex = {"intro": "Three odd questions this week.", "outro": "Subscribe for the next why.",
          "bonus": {"v0": "Fireflies glow because a chemical reaction makes cold light.",   # restates the Short: dropped
                    "v1": "The Dead Sea is so salty that people float on it without trying."}}
    clean = weekly.clean_bonus(chs, ex)
    assert clean["bonus"] == {"v1": ex["bonus"]["v1"]}
    assert weekly.no_repeats(weekly.spoken_lines(chs, clean)) == []
    assert weekly.no_repeats(["The answer is cubes.", "The answer is cubes!"])      # the guard itself fires


def test_every_long_video_script_is_free_of_repeats(tmp_path, monkeypatch):
    """Any long video script the builder can produce from the real queue scripts has no repeated line."""
    files = sorted((ROOT / "topics").rglob("*.json"))
    specs = []
    for f in files:
        try:
            d = json.loads(f.read_text())
        except Exception:
            continue
        if (isinstance(d, dict) and isinstance(d.get("lines"), list) and len(d["lines"]) >= 3
                and not d.get("film_cut") and d["lines"] not in [x["lines"] for x in specs]):
            specs.append(d)        # a film cut is its film chapter's own script, and weekly.pick leaves it out
    if len(specs) < 3:
        pytest.skip("no scripts in the repo")
    chs = [{"video_id": f"v{i}", "title": s.get("title", f"q{i}"), "spec": s} for i, s in enumerate(specs[:8])]
    ex = weekly.clean_bonus(chs, {"intro": "This week's questions.", "outro": "Subscribe for more.",
                                  "bonus": {c["video_id"]: weekly.answer_of(c["spec"]) for c in chs}})
    assert ex["bonus"] == {}                                   # an answer recap is never accepted as a bonus
    between = [(a, b) for i, c in enumerate(chs) for o in chs[i + 1:]
               for a in [c["spec"]["lines"][-1]] for b in [o["spec"]["lines"][-1]] if weekly.similar(a, b)]
    assert between == [], "two Shorts in one week give the same answer"


def test_cards_never_show_the_sentence_being_read():
    assert not weekly.screen_ok("The lizard squirts blood to scare coyotes.", "It squirts blood to scare coyotes.")
    assert weekly.screen_ok("Why does this lizard squirt blood?", "Some ants copy the trick with acid sprays.")


def test_gate_holds_a_week_of_same_template_shorts():
    tpl = {"hook": {}, "middle": {"painter": "g_chain"}, "payoff": {}}
    chs = [{"video_id": f"v{i}", "title": f"q{i}", "spec": {"draw": tpl, "lines": [f"a{i} b{i} c{i}", f"d{i} e{i}", f"f{i} g{i}"]}}
           for i in range(4)]
    got = weekly.quality_gate(chs)
    assert any("same shot sequence" in g for g in got) and any("template" in g for g in got)


def test_held_week_builds_nothing_and_does_not_retry(tmp_path, monkeypatch):
    monkeypatch.setattr(weekly, "WEEKLY", tmp_path)
    tpl = {"middle": {"painter": "g_chain"}}
    chs = [{"video_id": f"v{i}", "title": f"q{i}", "views": 1, "file": "x.json",
            "spec": {"draw": tpl, "lines": [f"alpha{i} one", f"beta{i} two", f"gamma{i} three"]}} for i in range(3)]
    monkeypatch.setattr(weekly, "pick", lambda sun: chs)
    monkeypatch.setattr(weekly, "extras", lambda c: (_ for _ in ()).throw(AssertionError("must not build")))
    now = dt.datetime(2026, 12, 27, 11, 0, tzinfo=dt.timezone.utc)
    rec = weekly.run(None, now=now, make_video=lambda *a: None)
    assert rec["status"] == "held" and "video_id" not in rec
    assert weekly.due(dt.date(2026, 12, 28)) is None
