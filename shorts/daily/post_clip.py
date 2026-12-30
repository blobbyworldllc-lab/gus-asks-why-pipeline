"""Post Shorts cut from a posted film, and take down the versions they replace (owner 2026-12-30: "Why did you
create a new video? I asked you to cut it from the existing ... video"; on the live skunk Short: "Even this one, I
need you to replace").

Trigger: inbox/post_clip.json {"clips": [{"key", "clip" (repo path of the 9:16 cut, shorts/film_cut.py),
"title", "description", "tags", "publish_at" (UTC ISO, or null to post public now), "replaces" (old video id)}]}.
Each clip posts once (inbox/done-clip-<key>.json). The video it replaces is set to private, never deleted, so it
can be brought back."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INBOX = ROOT / "inbox"


def done_path(key: str) -> Path:
    return INBOX / f"done-clip-{key}.json"


def pending(trig: dict) -> list[dict]:
    return [c for c in trig.get("clips", []) if not done_path(c["key"]).exists()]


def run(trig: dict, yt) -> list[dict]:
    from googleapiclient.http import MediaFileUpload
    out = []
    for c in pending(trig):
        status = {"privacyStatus": "private" if c.get("publish_at") else "public", "selfDeclaredMadeForKids": False,
                  "containsSyntheticMedia": True}
        if c.get("publish_at"):
            status["publishAt"] = c["publish_at"]
        body = {"snippet": {"title": c["title"][:100], "description": c["description"][:4900],
                            "tags": c.get("tags", [])[:15], "categoryId": "27"}, "status": status}
        req = yt.videos().insert(part="snippet,status", body=body,
                                 media_body=MediaFileUpload(str(ROOT / c["clip"]), mimetype="video/mp4", resumable=True))
        resp = None
        while resp is None:
            _, resp = req.next_chunk()
        rec = {"key": c["key"], "video_id": resp["id"], "publish_at": c.get("publish_at"), "replaced": None}
        old = c.get("replaces")
        if old:                                    # take the old version down: private, not deleted
            yt.videos().update(part="status", body={"id": old, "status": {
                "privacyStatus": "private", "selfDeclaredMadeForKids": False}}).execute()
            rec["replaced"] = old
        done_path(c["key"]).write_text(json.dumps(rec, indent=1))
        print(f"posted https://youtube.com/shorts/{resp['id']} "
              f"({'scheduled ' + c['publish_at'] if c.get('publish_at') else 'public now'})"
              + (f"; {old} set to private" if old else ""))
        out.append(rec)
    return out
