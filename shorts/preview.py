"""Preview one queued Short before it goes on the schedule (owner 2026-12-16: "Show me the video first").

Makes the real scenes (Gemini), narration and smooth render with every check, then uploads it
UNLISTED (watchable by link only, never scheduled, never cross-posted) and prints the link.
Writes no done record, so the normal schedule is untouched.
Usage: python shorts/preview.py <queue file stem, e.g. 01-bombardier-beetle>
Run on GitHub: daily.yml, mode hold, video_id preview:<stem>
"""
from __future__ import annotations
import datetime as dt, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shorts")); sys.path.insert(0, str(ROOT / "shorts" / "daily"))


def main(stem: str) -> int:
    q = ROOT / "topics" / "queue" / f"{stem}.json"
    if not q.exists():
        raise SystemExit(f"no queued script {q.name}")
    spec = json.loads(q.read_text())
    day = dt.date.today().isoformat()
    spec.update({"id": f"{stem.split('-', 1)[1]}-{day}-preview", "date": day,
                 "publish_time_et": "00:01", "queue_file": q.name})
    (ROOT / "topics" / "NEXT.json").write_text(json.dumps(spec, indent=1))
    import gemini_scenes
    gemini_scenes.main([])
    import claude_inbox as ci
    spec = json.loads((ROOT / "inbox" / "latest.json").read_text())
    ci.excitement_gate(spec); ci.answer_gate(spec); ci.clean_gate(spec); ci.topic_gate(spec); ci.winner_gate(spec)
    out = ci.make_video(spec, ROOT / "daily" / "preview")
    from upload_short import channel_creds
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    creds = channel_creds("Gus Asks Why")
    if not creds.valid:
        creds.refresh(Request())
    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
    body = {"snippet": {"title": ("PREVIEW " + spec["title"])[:100],
                        "description": "Preview for review only. Not scheduled.", "categoryId": "27"},
            "status": {"privacyStatus": "unlisted", "selfDeclaredMadeForKids": False,
                       "containsSyntheticMedia": True}}
    req = yt.videos().insert(part="snippet,status", body=body,
                             media_body=MediaFileUpload(str(out), mimetype="video/mp4", resumable=True))
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    print(f"PREVIEW READY (unlisted, not scheduled): https://youtube.com/shorts/{resp['id']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
