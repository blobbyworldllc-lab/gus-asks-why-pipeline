"""Run the weekly long video from the daily job even on a day no Short is posted (owner 2026-12-29: "Build the
compilation"). Before this, weekly.run was only reached after a Short uploaded, so with Short posting paused at the
quality gates the weekly video never ran. Called from topics/next.py on the first slot; does nothing unless it is
Sunday (Monday catch-up) and this week's video is still due. Free: GitHub Actions, code-drawn, no Claude."""
from __future__ import annotations

import datetime as dt
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "topics"))


def main(now: dt.datetime | None = None) -> dict | None:
    import weekly
    now = now or dt.datetime.now(dt.timezone.utc)
    if not weekly.due(now.astimezone(weekly.ET).date()):
        return None
    if not (os.environ.get("GITHUB_ACTIONS") == "true" and os.environ.get("ALL_SECRETS")):
        print("weekly video due, but this is not the GitHub job: skipped")
        return None
    sys.path.insert(0, str(ROOT / "shorts"))
    sys.path.insert(0, str(ROOT))
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    from upload_short import channel_creds
    from shorts.daily.claude_inbox import make_video
    creds = channel_creds("Gus Asks Why")
    if not creds.valid:
        creds.refresh(Request())
    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
    return weekly.run(yt, now=now, make_video=make_video)


if __name__ == "__main__":
    print(main())
