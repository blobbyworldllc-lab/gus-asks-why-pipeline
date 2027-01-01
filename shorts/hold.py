"""Hold a Gus Asks Why Short: make/keep it private and clear its publish time.
The video itself is kept. Usage: python shorts/hold.py <video_id>
With "delete:<video_id>" the video is deleted from the channel for good (owner's own ask only).
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))


def hold_attempts(before: dict) -> list:
    """publishAt extras to try, in order, when making this video private.

    publishAt is only valid on a private, scheduled video. Sending it (null or
    a future time) for an already-public video fails with YouTube 400
    invalidPublishAt (daily.yml hold run #26, TCNaS3OJams), so a public or
    unlisted video is made private with no publishAt at all. Only a private
    video that still carries a publish time gets it cleared, with the 2030
    push-out as fallback if clearing does not stick.
    """
    if before.get("privacyStatus") == "private" and before.get("publishAt"):
        return [{"publishAt": None}, {"publishAt": "2030-01-01T00:00:00Z"}]
    return [{}]


def held(after: dict) -> bool:
    return (after.get("privacyStatus") == "private"
            and (not after.get("publishAt")
                 or after["publishAt"].startswith("2030")))


def main(video_id: str) -> int:
    if video_id.startswith("preview:"):            # unlisted preview of a queued Short, not scheduled
        from preview import main as preview
        return preview(video_id.split(":", 1)[1].strip())
    from upload_short import channel_creds
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    creds = channel_creds("Gus Asks Why")
    if not creds.valid:
        creds.refresh(Request())
    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
    if video_id.startswith("delete:"):
        vid = video_id.split(":", 1)[1].strip()
        if not yt.videos().list(part="id", id=vid).execute().get("items"):
            raise SystemExit(f"{vid}: not found on the Gus Asks Why channel")
        yt.videos().delete(id=vid).execute()
        if yt.videos().list(part="id", id=vid).execute().get("items"):
            raise SystemExit(f"DELETE FAILED: {vid} is still on the channel")
        print(f"DELETED {vid}: no longer on the channel"); return 0
    got = yt.videos().list(part="status", id=video_id).execute().get("items", [])
    if not got:
        raise SystemExit(f"{video_id}: not found on the Gus Asks Why channel")
    before = got[0]["status"]
    print(f"before: {before}")
    status = {"privacyStatus": "private",
              "selfDeclaredMadeForKids": before.get("selfDeclaredMadeForKids", False),
              "embeddable": before.get("embeddable", True),
              "license": before.get("license", "youtube"),
              "publicStatsViewable": before.get("publicStatsViewable", True)}
    if "containsSyntheticMedia" in before:
        status["containsSyntheticMedia"] = before["containsSyntheticMedia"]
    for extra in hold_attempts(before):
        yt.videos().update(part="status", body={"id": video_id, "status": {**status, **extra}}).execute()
        after = yt.videos().list(part="status", id=video_id).execute()["items"][0]["status"]
        print(f"after {extra}: {after}")
        if held(after):
            when = "publish time moved to 2030" if after.get("publishAt") else "no publish time"
            print(f"HELD {video_id}: private, {when}"); return 0
    raise SystemExit("HOLD FAILED: video is not private without a near publish time")


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
