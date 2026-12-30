"""Post an approved long video now (owner 2026-12-30: "finish posting it. It should launch now").

A trigger file inbox/post_long.json {"slug": "<compilation folder>", "hash": "<plan hash Vijay approved>"} is pushed
only after Vijay's yes. The daily workflow runs on that push; this renders the film from its code at the speed he
approved (720p), upscales it to 4K with free ffmpeg, and uploads it public with the plan's title, description and
the drawn thumbnail he picked (thumbnail.png in the compilation folder). It posts once: inbox/done-long-<slug>.json
records the video and is committed by the workflow, and the weekly job skips a slug recorded there."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INBOX = ROOT / "inbox"


def done_path(slug: str) -> Path:
    return INBOX / f"done-long-{slug}.json"


def run(trig: dict, yt) -> dict:
    sys.path[:0] = [str(ROOT / "topics"), str(ROOT / "shorts"), str(ROOT)]
    import compilation
    import longform
    import packaging
    import weekly
    from shorts.daily.claude_inbox import make_video
    slug = trig["slug"]
    if done_path(slug).exists():
        print(f"long video {slug} already posted - skipping")
        return json.loads(done_path(slug).read_text())
    d = compilation.COMP / slug
    plan, specs = compilation.load(d)
    h = compilation.plan_hash(plan, specs)
    if trig.get("hash") != h:
        raise SystemExit(f"POST HELD: {slug} changed since Vijay approved it (plan hash {h}, approved "
                         f"{trig.get('hash')})")
    bad = compilation.problems(plan, specs, used=set())
    if bad:
        raise SystemExit("POST HELD: " + "; ".join(bad))
    os.environ.setdefault("UHD_SCALE", "0.6667")          # the speed the approved draft was rendered at
    work = ROOT / "daily" / f"long-{slug}"
    built = compilation.build(d, plan, specs, work, make_video, weekly.tts_say, weekly.STYLE)
    big = longform.upscale(Path(built["mp4"]), work / "long4k.mp4")
    thumb = d / "thumbnail.png" if (d / "thumbnail.png").exists() else Path(built["thumb"])
    desc = compilation.description(plan, specs, built["chapters"])
    bad = packaging.description_problems(desc, long=True)
    if bad:
        raise SystemExit("POST HELD: " + "; ".join(bad))
    up = longform.upload(yt, str(big), str(thumb), plan["title"], desc, plan.get("tags", []), None,
                         privacy="public", made_for_kids=False)
    rec = {"compilation": slug, "video_id": up["video_id"], "title": up["title"], "thumbnail": up["thumbnail"],
           "seconds": built["seconds"], "privacy": "public"}
    done_path(slug).write_text(json.dumps(rec, indent=1))
    print(f"long video posted: https://youtube.com/watch?v={up['video_id']}")
    return rec


def retry_thumbnail(yt) -> list[str]:
    """YouTube refuses custom thumbnails until the channel is phone-verified. Every daily run tries again for a
    posted long video whose thumbnail is not set yet, so it goes on by itself once the channel is verified."""
    from googleapiclient.http import MediaFileUpload
    sys.path[:0] = [str(ROOT / "topics")]
    import compilation
    out = []
    for f in sorted(INBOX.glob("done-long-*.json")):
        rec = json.loads(f.read_text())
        thumb = compilation.COMP / rec["compilation"] / "thumbnail.png"
        if rec.get("thumbnail") == "set" or not thumb.exists():
            continue
        try:
            yt.thumbnails().set(videoId=rec["video_id"], media_body=MediaFileUpload(str(thumb), mimetype="image/png")).execute()
            rec["thumbnail"] = "set"
            f.write_text(json.dumps(rec, indent=1))
            out.append(rec["video_id"])
        except Exception as e:                                   # noqa: BLE001 not verified yet: try tomorrow
            print(f"thumbnail for {rec['video_id']} still not set: {str(e)[:120]}")
    return out
