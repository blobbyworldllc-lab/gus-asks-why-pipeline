"""Make sure every file daily.yml's commit step names exists, so its one `git add` can stage the records.

daily.yml runs `git add inbox/done-*.json inbox/buffer_posted.json inbox/instagram_posted.json || true`.
One missing path makes git add stage NOTHING, so a run that cross-posts nothing lost its done-*.json record
(run 53307127867: done-publish-_-goPID1ml4.json never reached main). Both state files are created empty, in the
shape their readers expect (shorts/crosspost.py load_state and buffer_post), before any trigger runs.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INBOX = ROOT / "inbox"
EMPTY = {"buffer_posted.json": {}, "instagram_posted.json": {"posted_video_ids": [], "daily_counts": {}}}


def ensure(inbox: Path | None = None) -> list[str]:
    inbox = inbox or INBOX
    made = []
    for name, empty in EMPTY.items():
        p = inbox / name
        if not p.exists():
            p.write_text(json.dumps(empty, indent=2), encoding="utf-8")
            made.append(name)
    return made
