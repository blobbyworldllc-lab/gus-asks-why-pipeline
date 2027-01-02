"""Instagram cross-posting (owner 2027-01-02: "Why Instagram did not post ... Old videos now even one").

Root cause found in the Jan 1-2 run logs: the only Buffer keys in this repo (BUFFER_ACCOUNT_1/2_TOKEN) reach
Blobby World channels only, so brand separation (rightly) skipped every channel and nothing ever posted; the Meta
path has no Instagram account linked to the Gus Page. These tests pin the fixes:
  - a run that reaches no Gus channel says so loudly and writes inbox/crosspost_health.json
  - Instagram posts carry Buffer's required reel metadata (type reel, shouldShareToFeed)
  - hidden characters (BOM, zero-width, quotes, newlines) are stripped from Buffer keys
  - a post for a Short scheduled on YouTube goes out on Buffer at the same time (customScheduled + dueAt)
  - old Shorts are backfilled, best first, paced (Instagram cap per day), one copy per idea, no long films
  - the state files exist so the daily workflow's `git add` never fails
  - set_buffer_gus_secret.py finds the key that reaches Gus's channels and never prints it
Run: python -m pytest tests -q
"""
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shorts"))
import crosspost  # noqa: E402
import buffer_backfill  # noqa: E402
import set_buffer_gus_secret  # noqa: E402

NN = lambda t: {"kind": "NON_NULL", "name": None, "ofType": t}  # noqa: E731
SCHEMA = {
    "CreatePostInput": [
        {"name": "assets", "type": {"kind": "LIST", "name": None, "ofType": {"kind": "INPUT_OBJECT", "name": "AssetInput"}}},
        {"name": "metadata", "type": {"kind": "INPUT_OBJECT", "name": "PostInputMetaData", "ofType": None}},
        {"name": "dueAt", "type": {"kind": "SCALAR", "name": "DateTime", "ofType": None}},
    ],
    "AssetInput": [{"name": "video", "type": {"kind": "INPUT_OBJECT", "name": "VideoAssetInput"}}],
    "VideoAssetInput": [{"name": "url", "type": {"kind": "SCALAR", "name": "String"}}],
    "PostInputMetaData": [{"name": "instagram", "type": {"kind": "INPUT_OBJECT", "name": "InstagramPostMetadataInput", "ofType": None}}],
    "InstagramPostMetadataInput": [
        {"name": "type", "type": NN({"kind": "ENUM", "name": "PostType", "ofType": None})},
        {"name": "shouldShareToFeed", "type": NN({"kind": "SCALAR", "name": "Boolean", "ofType": None})},
    ],
}
ENUMS = {"PostType": ["post", "story", "reel"]}


class Resp:
    def __init__(self, data): self._d = data
    def json(self): return self._d


def fake_buffer(channels, schema=SCHEMA):
    """channels: list of (service, name). Returns (post, sent)."""
    sent = []

    def post(url, json=None, headers=None, timeout=None, **k):
        q = json["query"]
        if "enumValues" in q:
            vals = ENUMS.get(json["variables"]["n"])
            return Resp({"data": {"__type": {"enumValues": [{"name": v} for v in vals]} if vals else None}})
        if "__type" in q:
            if schema is None:
                return Resp({"errors": [{"message": "introspection disabled"}]})
            f = schema.get(json["variables"]["n"])
            return Resp({"data": {"__type": {"inputFields": f} if f else None}})
        if "organizations" in q:
            return Resp({"data": {"account": {"organizations": [{"id": "org1"}]}}})
        if "channels(" in q:
            return Resp({"data": {"channels": [{"id": f"ch_{s}", "service": s, "name": n} for s, n in channels]}})
        inp = json["variables"]["input"]
        sent.append(inp)
        return Resp({"data": {"createPost": {"post": {"id": f"p_{inp['channelId']}"}}}})
    return post, sent


def _iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def isolate(monkeypatch, tmp_path):
    monkeypatch.setattr(crosspost, "STATE_FILE", tmp_path / "ig.json")
    monkeypatch.setattr(crosspost, "BUFFER_STATE", tmp_path / "buffer.json")
    monkeypatch.setattr(crosspost, "HEALTH_FILE", tmp_path / "health.json")


def test_instagram_post_carries_reel_metadata(monkeypatch, tmp_path):
    isolate(monkeypatch, tmp_path)
    post, sent = fake_buffer([("instagram", "gusaskswhy"), ("twitter", "GusAsksWhy")])
    monkeypatch.setattr(crosspost.requests, "post", post)
    out = crosspost.buffer_post({"BUFFER_GUS_TOKEN": "k"}, {"video_id": "v1", "video_url": "https://h/v.mp4"}, "c")
    assert set(out) == {"buffer_instagram", "buffer_twitter"}
    ig = next(i for i in sent if i["channelId"] == "ch_instagram")
    assert ig["metadata"] == {"instagram": {"type": "reel", "shouldShareToFeed": True}}
    tw = next(i for i in sent if i["channelId"] == "ch_twitter")
    assert "metadata" not in tw


def test_reel_metadata_even_when_schema_cannot_be_read(monkeypatch, tmp_path):
    isolate(monkeypatch, tmp_path)
    post, sent = fake_buffer([("instagram", "gusaskswhy")], schema=None)
    monkeypatch.setattr(crosspost.requests, "post", post)
    crosspost.buffer_post({"BUFFER_GUS_TOKEN": "k"}, {"video_id": "v1", "video_url": "https://h/v.mp4"}, "c")
    assert sent[0]["metadata"] == {"instagram": {"type": "reel", "shouldShareToFeed": True}}


def test_buffer_keys_lose_hidden_characters():
    toks = crosspost.buffer_tokens({"BUFFER_GUS_TOKEN": "\ufeff 'abc\u200b'\r\n", "BUFFER_TOKEN": "abc"})
    assert toks == [("BUFFER_GUS_TOKEN", "abc")]


def test_no_gus_channel_is_reported_loudly(monkeypatch, tmp_path, capsys):
    isolate(monkeypatch, tmp_path)
    post, sent = fake_buffer([("instagram", "blobbyworldofficial"), ("twitter", "BlobbyWorlz0vd")])
    monkeypatch.setattr(crosspost.requests, "post", post)
    out = crosspost.buffer_post({"BUFFER_ACCOUNT_1_TOKEN": "k"}, {"video_id": "v1", "video_url": "u"}, "c")
    assert out == {} and sent == []
    assert "ACTION NEEDED" in capsys.readouterr().out
    h = json.loads((tmp_path / "health.json").read_text())
    assert h["gus_channels"] == [] and h["keys_checked"] == ["BUFFER_ACCOUNT_1_TOKEN"]


def test_health_lists_gus_channels_when_reached(monkeypatch, tmp_path):
    isolate(monkeypatch, tmp_path)
    post, _ = fake_buffer([("instagram", "gusaskswhy"), ("tiktok", "gus.asks.why")])
    monkeypatch.setattr(crosspost.requests, "post", post)
    crosspost.buffer_post({"BUFFER_GUS_TOKEN": "k"}, {"video_id": "v1", "video_url": "u"}, "c")
    h = json.loads((tmp_path / "health.json").read_text())
    assert sorted(h["gus_channels"]) == ["instagram gusaskswhy", "tiktok gus.asks.why"]


def test_scheduled_youtube_short_is_scheduled_on_buffer_too(monkeypatch, tmp_path):
    isolate(monkeypatch, tmp_path)
    post, sent = fake_buffer([("instagram", "gusaskswhy")])
    monkeypatch.setattr(crosspost.requests, "post", post)
    when = dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=5)
    crosspost.buffer_post({"BUFFER_GUS_TOKEN": "k"},
                          {"video_id": "v1", "video_url": "u", "publish_at": when.isoformat()}, "c")
    assert sent[0]["mode"] == "customScheduled"
    assert sent[0]["dueAt"].startswith(when.strftime("%Y-%m-%dT%H:%M"))


def test_past_publish_time_posts_now(monkeypatch, tmp_path):
    isolate(monkeypatch, tmp_path)
    post, sent = fake_buffer([("instagram", "gusaskswhy")])
    monkeypatch.setattr(crosspost.requests, "post", post)
    when = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=1)
    crosspost.buffer_post({"BUFFER_GUS_TOKEN": "k"},
                          {"video_id": "v1", "video_url": "u", "publish_at": when.isoformat()}, "c")
    assert sent[0]["mode"] == "shareNow" and "dueAt" not in sent[0]


def test_state_files_exist_so_daily_commit_never_fails():
    for name in ("buffer_posted.json", "instagram_posted.json"):
        json.loads((ROOT / "inbox" / name).read_text(encoding="utf-8"))


STATS = {"videos": {
    "old_low": {"title": "a", "privacy": "public", "views": 50, "duration_s": 30, "published": "2026-12-01"},
    "old_top": {"title": "b", "privacy": "public", "views": 900, "duration_s": 30, "published": "2026-12-02"},
    "film": {"title": "c", "privacy": "public", "views": 5000, "duration_s": 420, "published": "2026-12-30"},
    "repeat": {"title": "d", "privacy": "private", "views": 3000, "duration_s": 30, "published": "2026-12-03"},
    "done_ig": {"title": "e", "privacy": "public", "views": 800, "duration_s": 30, "published": "2026-12-04"},
}}


def test_backfill_candidates_best_first_one_copy_no_films():
    state = {"done_ig:ch_instagram": {"service": "instagram"}}
    c = buffer_backfill.candidates(STATS, state)
    assert [v for v, _ in c] == ["old_top", "old_low"]


def test_backfill_is_paced_per_day(monkeypatch, tmp_path):
    isolate(monkeypatch, tmp_path)
    monkeypatch.setattr(buffer_backfill, "load_stats", lambda: STATS)
    monkeypatch.setattr(buffer_backfill, "video_url_for", lambda sec, vid: f"https://h/{vid}.mp4")
    posted = []

    def fake_post(sec, rec, text):
        posted.append(rec["video_id"])
        st = json.loads(crosspost.BUFFER_STATE.read_text()) if crosspost.BUFFER_STATE.exists() else {}
        st[f"{rec['video_id']}:ch_instagram"] = {"service": "instagram"}
        crosspost.BUFFER_STATE.write_text(json.dumps(st))
        return {"buffer_instagram": "p"}
    monkeypatch.setattr(crosspost, "buffer_post", fake_post)
    assert buffer_backfill.backfill({"BUFFER_GUS_TOKEN": "k"}) == crosspost.BACKFILL_PER_DAY
    assert buffer_backfill.backfill({"BUFFER_GUS_TOKEN": "k"}) == 0      # today's backfill allowance used
    assert posted == ["old_top", "done_ig", "old_low"][:crosspost.BACKFILL_PER_DAY]


def test_backfill_skips_a_short_with_no_video_and_remembers(monkeypatch, tmp_path):
    isolate(monkeypatch, tmp_path)
    monkeypatch.setattr(buffer_backfill, "load_stats", lambda: STATS)
    monkeypatch.setattr(buffer_backfill, "video_url_for", lambda sec, vid: "" if vid == "old_top" else "https://h/x.mp4")
    seen = []
    monkeypatch.setattr(crosspost, "buffer_post", lambda sec, rec, text: seen.append(rec["video_id"]) or {"buffer_instagram": "p"})
    buffer_backfill.backfill({"BUFFER_GUS_TOKEN": "k"}, limit=1)
    assert seen == ["done_ig"]
    assert "old_top" in json.loads(crosspost.STATE_FILE.read_text())["no_video"]


def test_instagram_daily_cap_leaves_room_for_backfill():
    assert crosspost.MAX_REELS_PER_DAY >= 2 + crosspost.BACKFILL_PER_DAY
    assert crosspost.MAX_REELS_PER_DAY <= 5          # paced: Instagram flags bursts as spam


def test_secret_helper_picks_the_gus_key_and_never_prints_it(monkeypatch, tmp_path, capsys):
    (tmp_path / "a").mkdir(); (tmp_path / "b").mkdir()
    (tmp_path / "a" / ".env").write_text("BUFFER_ACCOUNT_1_TOKEN=blobbykey\nOTHER=1\n", encoding="utf-8")
    (tmp_path / "b" / ".env").write_text("\ufeffBUFFER_GUS_TOKEN=\"guskey\"\r\n", encoding="utf-8")

    def channels(tok):
        return {"blobbykey": [("instagram", "blobbyworldofficial")],
                "guskey": [("instagram", "gusaskswhy"), ("twitter", "GusAsksWhy")]}[tok]
    monkeypatch.setattr(set_buffer_gus_secret, "channels_for", channels)
    calls = []
    monkeypatch.setattr(set_buffer_gus_secret, "run", lambda args, **k: calls.append((args, k)) or 0)
    rc = set_buffer_gus_secret.main(["--roots", str(tmp_path), "--repo", "o/r"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "guskey" not in out and "blobbykey" not in out
    secret_call = next(c for c in calls if c[0][:3] == ["gh", "secret", "set"])
    assert secret_call[0][3] == "BUFFER_GUS_TOKEN" and secret_call[1]["input"] == "guskey"


def test_secret_helper_sets_nothing_without_a_gus_key(monkeypatch, tmp_path, capsys):
    (tmp_path / ".env").write_text("BUFFER_TOKEN=blobbykey\n", encoding="utf-8")
    monkeypatch.setattr(set_buffer_gus_secret, "channels_for", lambda tok: [("instagram", "blobbyworldofficial")])
    calls = []
    monkeypatch.setattr(set_buffer_gus_secret, "run", lambda args, **k: calls.append(args) or 0)
    assert set_buffer_gus_secret.main(["--roots", str(tmp_path), "--repo", "o/r"]) == 2
    assert not calls
    assert "no Buffer key here reaches a Gus channel" in capsys.readouterr().out
