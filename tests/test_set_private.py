"""inbox/set_private.json sets a video private once, checks it reads private, and never deletes."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shorts" / "daily"))
import set_private  # noqa: E402


class _Req:
    def __init__(self, fn):
        self.fn = fn

    def execute(self):
        return self.fn()


class FakeYT:
    def __init__(self, vids):
        self.vids, self.calls = vids, []

    def videos(self):
        return self

    def list(self, part, id):
        return _Req(lambda: {"items": [{"id": id, "status": {"privacyStatus": self.vids[id]}}] if id in self.vids else []})

    def update(self, part, body):
        self.calls.append(("update", body["id"], body["status"]["privacyStatus"]))
        return _Req(lambda: self.vids.__setitem__(body["id"], body["status"]["privacyStatus"]))

    def delete(self, **k):
        raise AssertionError("never delete")


def test_sets_private_once_and_records(tmp_path, monkeypatch):
    monkeypatch.setattr(set_private, "INBOX", tmp_path)
    yt = FakeYT({"a": "public", "b": "unlisted"})
    trig = {"videos": [{"id": "a", "reason": "repeat"}, {"id": "b"}]}
    got = set_private.run(trig, yt)
    assert [r["was"] for r in got] == ["public", "unlisted"] and yt.vids == {"a": "private", "b": "private"}
    assert set_private.pending(trig) == [] and set_private.run(trig, yt) == []
    assert len(yt.calls) == 2


def test_missing_video_fails_loudly(tmp_path, monkeypatch):
    monkeypatch.setattr(set_private, "INBOX", tmp_path)
    import pytest
    with pytest.raises(SystemExit, match="no video"):
        set_private.run({"videos": [{"id": "zz"}]}, FakeYT({}))


def _v(vid, title, views, privacy="public", published="2026-12-11", kind="short"):
    sys.path.insert(0, str(ROOT / "topics"))
    import ideas
    return {"video_id": vid, "title": title, "views": views, "privacy": privacy, "published": published,
            "kind": kind, "status": "posted", "topic": "x", "date": "", "redo": "",
            "core": sorted(ideas.core_words(title))}


CHANNEL = [_v("WbiczkweaKs", "Why do people get carsick when reading?", 126),
           _v("Zx2-y9X8Bt8", "Why reading in a car makes you sick", 23, published="2026-12-14"),
           _v("YRtxTZx8lV8", "Why does this beetle shoot boiling spray from its bottom?", 377),
           _v("OorvwlTnkDE", "PREVIEW Do you know which beetle shoots a boiling explosion from its bottom?", 4,
              privacy="unlisted"),
           _v("T5_wVW3emI0", "Why Does an Octopus Squirt Ink?", 50),
           _v("x1", "Why does an octopus have three hearts and blue blood?", 10),
           _v("_E6Uf1nRtbo", "Why Does a Lizard Squirt Blood at Coyotes? 10 Wild Animal Weapons", 90, kind="long"),
           _v("ZNjbeBJUEtM", "Why does this lizard squirt blood from its eyes?", 40),
           _v("p1", "Why do hungry predators leave the skunk alone?", 5, privacy="private")]


def test_only_one_copy_of_an_idea_stays_live_without_asking(tmp_path, monkeypatch):
    monkeypatch.setattr(set_private, "INBOX", tmp_path)
    yt = FakeYT({v["video_id"]: v["privacy"] for v in CHANNEL})
    got = set_private.dedupe(yt, CHANNEL)
    assert {r["video_id"] for r in got} == {"Zx2-y9X8Bt8", "OorvwlTnkDE"}      # the weaker copies
    assert yt.vids["WbiczkweaKs"] == "public" and yt.vids["YRtxTZx8lV8"] == "public"   # best ones stay live
    assert yt.vids["x1"] == "public" and yt.vids["_E6Uf1nRtbo"] == "public"       # new idea, the film: untouched
    assert set_private.dedupe(yt, CHANNEL) == []                                  # once only


def test_keeper_is_the_most_viewed_copy():
    g = [c for c in CHANNEL if c["video_id"] in ("WbiczkweaKs", "Zx2-y9X8Bt8")]
    assert set_private.keeper(g)["video_id"] == "WbiczkweaKs"


def test_the_real_channel_plan_is_the_two_known_repeats():
    plan = {v["video_id"] for g in set_private.groups(set_private.live_videos())
            for v in g if v is not set_private.keeper(g)}
    assert {"Zx2-y9X8Bt8", "OorvwlTnkDE"} <= plan and "WbiczkweaKs" not in plan and "YRtxTZx8lV8" not in plan
