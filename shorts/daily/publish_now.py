"""Publish a scheduled Short now instead of at its slot (owner 2027-01-02: "I need to post now").

Trigger inbox/publish_now.json {"videos": [{"id": ..., "reason": ...}]}. Only a video the pipeline already
built, gated and scheduled may go out early: it must read private WITH a publishAt time. A held video (private,
no publish time, or pushed to 2030 by shorts/hold.py) is never published here, and an already-public video is
only recorded. Each video is done once: inbox/done-publish-<id>.json records it, and the workflow commits it.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INBOX = ROOT / "inbox"


def done_path(vid: str) -> Path:
    return INBOX / f"done-publish-{vid}.json"


def pending(trig: dict) -> list[dict]:
    return [v for v in trig.get("videos", []) if v.get("id") and not done_path(v["id"]).exists()]


def scheduled(status: dict) -> bool:
    """Private with a real publish time: built and scheduled by the pipeline, not held."""
    at = status.get("publishAt") or ""
    return status.get("privacyStatus") == "private" and bool(at) and not at.startswith("2030")


def read_back(yt, vid: str, tries: int = 6, wait: float = 5.0) -> dict:
    """YouTube can still read private for a few seconds after the update (run 53307088292 read private,
    the next run 20 s later read public). Read again before calling it a failure."""
    for i in range(tries):
        now = yt.videos().list(part="status", id=vid).execute()["items"][0]["status"]
        if now.get("privacyStatus") == "public" or i == tries - 1:
            return now
        time.sleep(wait)
    return now


def run(trig: dict, yt) -> list[dict]:
    out = []
    for v in pending(trig):
        got = yt.videos().list(part="status", id=v["id"]).execute().get("items", [])
        if not got:
            raise SystemExit(f"PUBLISH NOW FAILED: no video {v['id']} on the channel")
        before = got[0]["status"]
        if before.get("privacyStatus") != "public" and not scheduled(before):
            print(f"{v['id']} not published early: reads {before.get('privacyStatus')} with no slot time (held)")
            continue
        if before.get("privacyStatus") != "public":
            status = {"privacyStatus": "public",
                      "selfDeclaredMadeForKids": before.get("selfDeclaredMadeForKids", False),
                      "embeddable": before.get("embeddable", True),
                      "license": before.get("license", "youtube"),
                      "publicStatsViewable": before.get("publicStatsViewable", True)}
            if "containsSyntheticMedia" in before:
                status["containsSyntheticMedia"] = before["containsSyntheticMedia"]
            yt.videos().update(part="status", body={"id": v["id"], "status": status}).execute()
        now = read_back(yt, v["id"])
        if now.get("privacyStatus") != "public":
            raise SystemExit(f"PUBLISH NOW FAILED: {v['id']} still reads {now.get('privacyStatus')}")
        rec = {"video_id": v["id"], "was": before.get("privacyStatus"), "was_publish_at": before.get("publishAt"),
               "now": "public", "url": f"https://youtube.com/shorts/{v['id']}", "reason": v.get("reason", "")}
        done_path(v["id"]).write_text(json.dumps(rec, indent=1))
        print(f"published now: {rec['url']} (was {rec['was']}, slot {rec['was_publish_at']})")
        out.append(rec)
    return out
