"""Buffer cross-posting: every connected channel gets the Short with the video attached, and nothing is skipped
silently (owner 2026-12-27: Buffer posts the same video to Instagram, Facebook, TikTok; Dec 20-27 only Threads got a
text post because the code skipped every other service). Run: python -m pytest tests -q"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shorts"))
import crosspost  # noqa: E402

SCHEMA = {
    "CreatePostInput": [{"name": "assets", "type": {"kind": "INPUT_OBJECT", "name": "AssetsInput", "ofType": None}}],
    "AssetsInput": [{"name": "images", "type": {"kind": "LIST", "name": None, "ofType": {"kind": "INPUT_OBJECT", "name": "ImageAssetInput"}}},
                    {"name": "videos", "type": {"kind": "LIST", "name": None, "ofType": {"kind": "INPUT_OBJECT", "name": "VideoAssetInput"}}}],
    "VideoAssetInput": [{"name": "url", "type": {"kind": "SCALAR", "name": "String"}},
                        {"name": "thumbnailUrl", "type": {"kind": "SCALAR", "name": "String"}}],
}


class Resp:
    def __init__(self, data): self._d = data
    def json(self): return self._d


def fake_buffer(services, refuse=(), names=None):
    sent = []

    def post(url, json=None, headers=None, timeout=None, **k):
        q = json["query"]
        if "__type" in q:
            fields = SCHEMA.get(json["variables"]["n"])
            return Resp({"data": {"__type": {"inputFields": fields} if fields else None}})
        if "organizations" in q:
            return Resp({"data": {"account": {"organizations": [{"id": "org1"}]}}})
        if "channels(" in q:
            return Resp({"data": {"channels": [{"id": f"ch_{s}", "service": s, "name": (names or {}).get(s, f"gusaskswhy {s}")} for s in services]}})
        inp = json["variables"]["input"]
        sent.append(inp)
        svc = inp["channelId"][3:]
        if svc in refuse:
            return Resp({"data": {"createPost": {"message": "Channel needs reconnecting"}}})
        return Resp({"data": {"createPost": {"post": {"id": f"p_{svc}"}}}})
    return post, sent


def test_every_connected_channel_gets_the_video(monkeypatch, tmp_path):
    monkeypatch.setattr(crosspost, "STATE_FILE", tmp_path / "ig.json")
    monkeypatch.setattr(crosspost, "BUFFER_STATE", tmp_path / "buffer.json")
    monkeypatch.setattr(crosspost, "HEALTH_FILE", tmp_path / "health.json")
    post, sent = fake_buffer(["instagram", "facebook", "tiktok", "threads", "youtube"])
    monkeypatch.setattr(crosspost.requests, "post", post)
    rec = {"video_id": "abc", "title": "t", "video_url": "https://example.test/v.mp4"}
    out = crosspost.buffer_post({"BUFFER_GUS_TOKEN": "x"}, rec, "caption")
    assert set(out) == {"buffer_instagram", "buffer_facebook", "buffer_tiktok", "buffer_threads"}
    assert all(i["assets"]["videos"][0]["url"] == "https://example.test/v.mp4" for i in sent)
    assert not any(i["channelId"] == "ch_youtube" for i in sent)


def test_video_only_channels_skip_loudly_without_a_video(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(crosspost, "STATE_FILE", tmp_path / "ig.json")
    monkeypatch.setattr(crosspost, "BUFFER_STATE", tmp_path / "buffer.json")
    monkeypatch.setattr(crosspost, "HEALTH_FILE", tmp_path / "health.json")
    post, sent = fake_buffer(["tiktok", "threads"])
    monkeypatch.setattr(crosspost.requests, "post", post)
    out = crosspost.buffer_post({"BUFFER_GUS_TOKEN": "x"}, {"video_id": "abc"}, "caption")
    assert set(out) == {"buffer_threads"}
    assert "buffer skip tiktok" in capsys.readouterr().out


def test_refusal_is_printed_not_swallowed(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(crosspost, "STATE_FILE", tmp_path / "ig.json")
    monkeypatch.setattr(crosspost, "BUFFER_STATE", tmp_path / "buffer.json")
    monkeypatch.setattr(crosspost, "HEALTH_FILE", tmp_path / "health.json")
    post, _ = fake_buffer(["tiktok"], refuse=("tiktok",))
    monkeypatch.setattr(crosspost.requests, "post", post)
    out = crosspost.buffer_post({"BUFFER_GUS_TOKEN": "x"}, {"video_id": "a", "video_url": "u"}, "c")
    assert out == {}
    assert "buffer tiktok refused: Channel needs reconnecting" in capsys.readouterr().out


def test_list_shaped_assets_schema(monkeypatch):
    schema = {"CreatePostInput": [{"name": "assets", "type": {"kind": "LIST", "name": None, "ofType": {"kind": "INPUT_OBJECT", "name": "AssetInput"}}}],
              "AssetInput": [{"name": "image", "type": {"kind": "INPUT_OBJECT", "name": "Img"}},
                             {"name": "video", "type": {"kind": "INPUT_OBJECT", "name": "Vid"}}],
              "Vid": [{"name": "url", "type": {"kind": "SCALAR", "name": "String"}}]}

    def post(url, json=None, **k):
        f = schema.get(json["variables"]["n"])
        return Resp({"data": {"__type": {"inputFields": f} if f else None}})
    monkeypatch.setattr(crosspost.requests, "post", post)
    assert crosspost.buffer_assets({}, "img", "vid") == [{"video": {"url": "vid"}}]


def test_main_hosts_the_video_then_posts(monkeypatch, tmp_path):
    v = tmp_path / "s.mp4"; v.write_bytes(b"x")
    r = tmp_path / "r.json"; r.write_text(json.dumps({"video_id": "a", "title": "t", "privacy": "public"}))
    monkeypatch.setenv("CROSSPOST_ENABLED", "1")
    monkeypatch.setenv("ALL_SECRETS", json.dumps({"BUFFER_GUS_TOKEN": "x"}))
    seen = {}
    monkeypatch.setenv("CROSSPOST_BACKFILL", "0")
    monkeypatch.setattr(crosspost, "public_video_url", lambda sec, video, vid="": "https://host/v.mp4")
    monkeypatch.setattr(crosspost, "buffer_post", lambda sec, rec, text: seen.setdefault("rec", rec) and {})
    monkeypatch.setattr(crosspost, "meta_page_is_gus", lambda sec: False)
    assert crosspost.main([str(v), str(r)]) == 0
    assert seen["rec"]["video_url"] == "https://host/v.mp4"


def test_other_brand_accounts_are_never_posted_to(monkeypatch, tmp_path):
    monkeypatch.setattr(crosspost, "STATE_FILE", tmp_path / "ig.json")
    monkeypatch.setattr(crosspost, "BUFFER_STATE", tmp_path / "buffer.json")
    monkeypatch.setattr(crosspost, "HEALTH_FILE", tmp_path / "health.json")
    post, sent = fake_buffer(["facebook", "tiktok"], names={"facebook": "gusaskswhy", "tiktok": "unseenledger"})
    monkeypatch.setattr(crosspost.requests, "post", post)
    out = crosspost.buffer_post({"BUFFER_GUS_TOKEN": "x"}, {"video_id": "a", "video_url": "u"}, "c")
    assert set(out) == {"buffer_facebook"}
