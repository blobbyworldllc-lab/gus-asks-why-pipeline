"""Pull every Gus Asks Why Short's views, likes and comments into topics/stats.json.

Free: two YouTube Data API calls per 50 videos, run inside the daily GitHub Actions job
(called from topics/refill.py). No Claude. Never blocks the day's Shorts.
Usage (needs the channel login in ALL_SECRETS): python topics/stats.py"""
import datetime as dt, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "topics" / "stats.json"


def main() -> int:
    sys.path.insert(0, str(ROOT / "shorts"))
    from upload_short import channel_creds
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    creds = channel_creds("Gus Asks Why")
    if not creds.valid:
        creds.refresh(Request())
    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
    ch = yt.channels().list(part="contentDetails,statistics", mine=True).execute()["items"][0]
    uploads = ch["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, tok = [], None
    while True:
        r = yt.playlistItems().list(part="contentDetails", playlistId=uploads, maxResults=50, pageToken=tok).execute()
        ids += [i["contentDetails"]["videoId"] for i in r["items"]]
        tok = r.get("nextPageToken")
        if not tok:
            break
    vids = {}
    for k in range(0, len(ids), 50):
        r = yt.videos().list(part="snippet,statistics,status", id=",".join(ids[k:k + 50])).execute()
        for v in r["items"]:
            s = v.get("statistics", {})
            vids[v["id"]] = {"title": v["snippet"]["title"], "published": v["snippet"]["publishedAt"][:10],
                             "privacy": v["status"]["privacyStatus"], "views": int(s.get("viewCount", 0)),
                             "likes": int(s.get("likeCount", 0)), "comments": int(s.get("commentCount", 0))}
    OUT.write_text(json.dumps({"checked": dt.datetime.utcnow().strftime("%Y-%m-%d %H:%MZ"), "source": "YouTube Data API",
                               "subscribers": int(ch["statistics"].get("subscriberCount", 0)), "videos": vids},
                              indent=1) + "\n")
    print(f"stats: {len(vids)} videos")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as e:  # never block the day's Shorts
        print(f"stats skipped: {e}")
