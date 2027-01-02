"""inbox/publish_now.json makes a scheduled Short public now, once; a held video is never published."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shorts" / "daily"))
import publish_now  # noqa: E402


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
        return _Req(lambda: {"items": [{"id": id, "status": dict(self.vids[id])}] if id in self.vids else []})

    def update(self, part, body):
        self.calls.append(body)

        def apply():
            self.vids[body["id"]] = dict(body["status"])
        return _Req(apply)

    def delete(self, **k):
        raise AssertionError("never delete")


SCHED = {"privacyStatus": "private", "publishAt": "2027-01-02T17:00:00Z", "selfDeclaredMadeForKids": False,
         "containsSyntheticMedia": True}


def test_scheduled_short_goes_public_once_and_is_recorded(tmp_path, monkeypatch):
    monkeypatch.setattr(publish_now, "INBOX", tmp_path)
    yt = FakeYT({"a": dict(SCHED)})
    trig = {"videos": [{"id": "a", "reason": "owner: post now"}]}
    got = publish_now.run(trig, yt)
    assert got[0]["now"] == "public" and got[0]["was_publish_at"] == SCHED["publishAt"]
    assert yt.vids["a"]["privacyStatus"] == "public" and "publishAt" not in yt.vids["a"]
    assert yt.vids["a"]["containsSyntheticMedia"] is True and yt.vids["a"]["selfDeclaredMadeForKids"] is False
    assert publish_now.pending(trig) == [] and publish_now.run(trig, yt) == [] and len(yt.calls) == 1


@pytest.mark.parametrize("status", [{"privacyStatus": "private"},
                                    {"privacyStatus": "private", "publishAt": "2030-01-01T00:00:00Z"},
                                    {"privacyStatus": "unlisted"}])
def test_held_or_unscheduled_video_is_never_published(tmp_path, monkeypatch, status):
    monkeypatch.setattr(publish_now, "INBOX", tmp_path)
    yt = FakeYT({"h": dict(status)})
    assert publish_now.run({"videos": [{"id": "h"}]}, yt) == [] and yt.calls == []
    assert yt.vids["h"] == status


def test_already_public_is_only_recorded(tmp_path, monkeypatch):
    monkeypatch.setattr(publish_now, "INBOX", tmp_path)
    yt = FakeYT({"p": {"privacyStatus": "public"}})
    got = publish_now.run({"videos": [{"id": "p"}]}, yt)
    assert got[0]["was"] == "public" and yt.calls == []


def test_missing_video_fails_loudly(tmp_path, monkeypatch):
    monkeypatch.setattr(publish_now, "INBOX", tmp_path)
    with pytest.raises(SystemExit, match="no video"):
        publish_now.run({"videos": [{"id": "zz"}]}, FakeYT({}))


def test_inbox_runner_handles_the_trigger():
    src = (ROOT / "shorts" / "daily" / "claude_inbox.py").read_text()
    assert "publish_now.json" in src and "publish_now.run" in src


def test_read_back_waits_for_youtube_to_catch_up(tmp_path, monkeypatch):
    """Run 53307088292: the update took, but the first read still said private."""
    monkeypatch.setattr(publish_now, "INBOX", tmp_path)
    monkeypatch.setattr(publish_now.time, "sleep", lambda s: None)
    yt = FakeYT({"a": dict(SCHED)})
    reads = {"n": 0}
    real_list = yt.list

    def lagging(part, id):
        reads["n"] += 1
        if reads["n"] == 2:                          # the first read after the update is stale
            return _Req(lambda: {"items": [{"id": id, "status": dict(SCHED)}]})
        return real_list(part, id)
    yt.list = lagging
    got = publish_now.run({"videos": [{"id": "a"}]}, yt)
    assert got[0]["now"] == "public" and reads["n"] == 3


def test_state_files_exist_so_the_workflow_can_stage_records(tmp_path):
    import json
    import inbox_state
    assert sorted(inbox_state.ensure(tmp_path)) == ["buffer_posted.json", "instagram_posted.json"]
    assert json.loads((tmp_path / "instagram_posted.json").read_text()) == {"posted_video_ids": [], "daily_counts": {}}
    (tmp_path / "buffer_posted.json").write_text('{"v:c": "p"}')
    assert inbox_state.ensure(tmp_path) == [] and "v:c" in (tmp_path / "buffer_posted.json").read_text()
    wf = (ROOT / ".github" / "workflows" / "daily.yml").read_text()
    for name in inbox_state.EMPTY:
        assert f"inbox/{name}" in wf
    assert "inbox_state.ensure()" in (ROOT / "shorts" / "daily" / "claude_inbox.py").read_text()
