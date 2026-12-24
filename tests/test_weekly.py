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
            "spec": {"title": f"Why {i}?", "lines": ["q?", "w", f"Boom! Answer {i}. Now you know."], "tags": ["kids", "t"]}}
           for i in range(3)]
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
