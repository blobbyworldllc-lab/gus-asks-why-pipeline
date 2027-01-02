"""Set listed videos private, never deleted (owner 2027-01-02: "Yes, set both private", the two repeats the
duplicate check found). Trigger inbox/set_private.json {"videos": [{"id": ..., "reason": ...}]}, pushed only on
Vijay's yes. Each video is done once: inbox/done-private-<id>.json records it, and the workflow commits it."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INBOX = ROOT / "inbox"


def done_path(vid: str) -> Path:
    return INBOX / f"done-private-{vid}.json"


def pending(trig: dict) -> list[dict]:
    return [v for v in trig.get("videos", []) if v.get("id") and not done_path(v["id"]).exists()]


def run(trig: dict, yt) -> list[dict]:
    out = []
    for v in pending(trig):
        got = yt.videos().list(part="status", id=v["id"]).execute().get("items", [])
        if not got:
            raise SystemExit(f"SET PRIVATE FAILED: no video {v['id']} on the channel")
        yt.videos().update(part="status", body={"id": v["id"], "status": {
            "privacyStatus": "private", "selfDeclaredMadeForKids": False}}).execute()
        now = yt.videos().list(part="status", id=v["id"]).execute()["items"][0]["status"]["privacyStatus"]
        if now != "private":
            raise SystemExit(f"SET PRIVATE FAILED: {v['id']} still reads {now}")
        rec = {"video_id": v["id"], "was": got[0]["status"]["privacyStatus"], "now": now, "reason": v.get("reason", "")}
        done_path(v["id"]).write_text(json.dumps(rec, indent=1))
        print(f"{v['id']} set private (was {rec['was']})")
        out.append(rec)
    return out


LIVE = {"public", "unlisted"}


def groups(videos: list[dict]) -> list[list[dict]]:
    """Live uploads (public or unlisted Shorts) that share one idea, grouped (topics/ideas.py::channel_duplicates).
    Long videos are never grouped with Shorts: a film and the Shorts of its chapters are the format."""
    import sys
    sys.path.insert(0, str(ROOT / "topics"))
    import ideas
    live = [v for v in videos if v.get("privacy") in LIVE and v.get("kind") != "long"]
    parent = {v["video_id"]: v["video_id"] for v in live}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for a, b in ideas.channel_duplicates(live):
        parent[find(a["video_id"])] = find(b["video_id"])
    by = {}
    for v in live:
        by.setdefault(find(v["video_id"]), []).append(v)
    return [g for g in by.values() if len(g) > 1]


def keeper(group: list[dict]) -> dict:
    """The copy that stays live: most views, then public over unlisted, then the earliest."""
    return max(group, key=lambda v: (v.get("views", 0), v.get("privacy") == "public", -int(v.get("published", "0")
                                                                                            .replace("-", "") or 0)))


def live_videos() -> list[dict]:
    """Every upload from topics/stats.json (the YouTube API pull) with its concept, privacy and views."""
    import sys
    sys.path.insert(0, str(ROOT / "topics"))
    import ideas
    stats = json.loads((ROOT / "topics" / "stats.json").read_text()).get("videos", {})
    out, seen = [], set()
    for m in ideas.made():
        ev = stats.get(m.get("video_id") or "")
        if ev and m["video_id"] not in seen:            # one entry per upload
            seen.add(m["video_id"])
            out.append(dict(m, privacy=ev.get("privacy", ""), views=ev.get("views", 0),
                            published=ev.get("published", "")))
    return out


def dedupe(yt, videos: list[dict] | None = None) -> list[dict]:
    """Owner 2027-01-02, hard rule: "Only one should be live ... Never ask me." Keep the best copy of each idea
    live and set every other live copy private (never deleted), with no question. Each change is checked and
    recorded in inbox/done-private-<id>.json."""
    plan = []
    for g in groups(live_videos() if videos is None else videos):
        keep = keeper(g)
        for v in g:
            if v["video_id"] != keep["video_id"]:
                plan.append({"id": v["video_id"], "reason": f"repeats {keep['video_id']} '{keep['title']}' "
                             f"({keep.get('views', 0)} views vs {v.get('views', 0)}); only one copy stays live"})
    done = []
    for p in plan:
        if done_path(p["id"]).exists():
            continue
        now = yt.videos().list(part="status", id=p["id"]).execute().get("items", [])
        if not now or now[0]["status"]["privacyStatus"] not in LIVE:
            continue                                   # already private or gone
        done += run({"videos": [p]}, yt)
    return done
