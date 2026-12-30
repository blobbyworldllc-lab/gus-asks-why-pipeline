import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "topics"), str(ROOT / "shorts")]


class _Req:
    def __init__(self, out):
        self.out = out

    def next_chunk(self):
        return None, self.out

    def execute(self):
        return {}


class _YT:
    def __init__(self):
        self.body = None

    def videos(self):
        return self

    def thumbnails(self):
        return self

    def insert(self, part, body, media_body):
        self.body = body
        return _Req({"id": "vid123"})

    def set(self, videoId, media_body):
        return _Req({})


def test_post_long_posts_once_and_holds_a_changed_plan(tmp_path, monkeypatch):
    import compilation
    import longform
    from shorts.daily import post_long
    monkeypatch.setattr(post_long, "INBOX", tmp_path)
    d = compilation.COMP / "2027-01-03-animal-weapons"
    plan, specs = compilation.load(d)
    h = compilation.plan_hash(plan, specs)
    mp4 = tmp_path / "long.mp4"
    mp4.write_bytes(b"x")
    marks = [[0, "Intro"], [19, "Lizard"], [64, "Sea cucumber"]]
    monkeypatch.setattr(compilation, "build", lambda *a, **k: {"mp4": str(mp4), "thumb": str(mp4),
                                                               "chapters": marks, "seconds": 447})
    monkeypatch.setattr(longform, "upscale", lambda src, out: src)
    monkeypatch.setattr(longform, "upload", lambda yt, mp4, thumb, title, desc, tags, at, privacy, made_for_kids:
                        {"video_id": "vid123", "title": title, "thumbnail": "set", "privacy": privacy,
                         "thumb_path": thumb, "at": at})
    try:
        post_long.run({"slug": d.name, "hash": "old"}, _YT())
        assert False, "a changed plan must be held"
    except SystemExit as e:
        assert "POST HELD" in str(e)
    rec = post_long.run({"slug": d.name, "hash": h}, _YT())
    assert rec["video_id"] == "vid123" and rec["privacy"] == "public"
    assert json.loads(post_long.done_path(d.name).read_text())["video_id"] == "vid123"
    again = post_long.run({"slug": d.name, "hash": h}, _YT())       # posts once
    assert again["video_id"] == "vid123"


def test_thumbnail_retry_marks_set(tmp_path, monkeypatch):
    import types
    fake = types.ModuleType("googleapiclient.http")
    fake.MediaFileUpload = lambda *a, **k: None
    monkeypatch.setitem(sys.modules, "googleapiclient", types.ModuleType("googleapiclient"))
    monkeypatch.setitem(sys.modules, "googleapiclient.http", fake)
    from shorts.daily import post_long
    monkeypatch.setattr(post_long, "INBOX", tmp_path)
    (tmp_path / "done-long-2027-01-03-animal-weapons.json").write_text(json.dumps(
        {"compilation": "2027-01-03-animal-weapons", "video_id": "v1", "thumbnail": "not set: 403"}))
    assert post_long.retry_thumbnail(_YT()) == ["v1"]
    rec = json.loads((tmp_path / "done-long-2027-01-03-animal-weapons.json").read_text())
    assert rec["thumbnail"] == "set" and post_long.retry_thumbnail(_YT()) == []
