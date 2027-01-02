"""Pull every Gus Asks Why Short's views, likes, comments and retention into topics/stats.json.

Free and daily: runs inside the 6 AM ET GitHub Actions job (called from topics/refill.py). No Claude.
- Views, likes, comments: YouTube Data API (two calls per 50 videos).
- Retention (average % of the Short watched, average seconds watched): YouTube Analytics API, one call.
  It needs the channel key to include the yt-analytics.readonly permission. Until the key is re-made
  with shorts/connect_channel.py, retention is left out and stats.json says why; views still update.
- One line per day is added to topics/stats_daily.json (channel totals) so trends can be read back.
Never blocks the day's Shorts.
Usage (needs the channel login in ALL_SECRETS): python topics/stats.py"""
import datetime as dt, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "topics"))
OUT = ROOT / "topics" / "stats.json"
DAILY = ROOT / "topics" / "stats_daily.json"
ANALYTICS_SCOPE = "https://www.googleapis.com/auth/yt-analytics.readonly"


def analytics_creds(channel: str):
    """The read-only YouTube Analytics key (repo secret YT_ANALYTICS_<CHANNEL>), or None if it isn't saved."""
    import os
    import re
    raw = json.loads(os.environ.get("ALL_SECRETS", "{}")).get("YT_ANALYTICS_" + re.sub(r"[^A-Z0-9]", "_", channel.upper()))
    if not raw:
        return None
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    c = Credentials.from_authorized_user_info(json.loads(raw.lstrip("\ufeff")))
    if not c.valid:
        c.refresh(Request())
    return c


def retention(creds, start: str) -> tuple[dict, str]:
    """{video_id: {"avg_view_pct", "avg_view_s", "analytics_views"}} and a status line.

    Analytics data runs about 2-3 days behind, so a brand-new Short has no retention yet."""
    scopes = set(creds.scopes or [])
    if scopes and ANALYTICS_SCOPE not in scopes:
        return {}, "needs re-sign-in: channel key lacks yt-analytics.readonly (run shorts/connect_channel.py)"
    from googleapiclient.discovery import build
    try:
        ya = build("youtubeAnalytics", "v2", credentials=creds, cache_discovery=False)
        out = {}
        r = ya.reports().query(ids="channel==MINE", startDate=start, endDate=dt.date.today().isoformat(),
                               metrics="views,averageViewDuration,averageViewPercentage,subscribersGained",
                               dimensions="video", sort="-views", maxResults=200).execute()
        cols = [c["name"] for c in r.get("columnHeaders", [])]
        for row in r.get("rows", []) or []:
            d = dict(zip(cols, row))
            out[d["video"]] = {"avg_view_pct": round(float(d["averageViewPercentage"]), 1),
                               "avg_view_s": round(float(d["averageViewDuration"]), 1),
                               "analytics_views": int(d["views"]),
                               "subs_gained": int(d.get("subscribersGained") or 0)}
        return out, f"ok: {len(out)} videos"
    except Exception as e:  # missing permission or API not enabled: views still update
        msg = str(e)
        if "insufficient" in msg.lower() or "403" in msg:
            msg = "needs re-sign-in or YouTube Analytics API enabled: " + msg[:160]
        return {}, msg[:240]


def main() -> int:
    sys.path.insert(0, str(ROOT / "shorts"))
    from upload_short import channel_creds
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    creds = channel_creds("Gus Asks Why")
    if not creds.valid:
        creds.refresh(Request())
    acreds = analytics_creds("Gus Asks Why") or creds   # read-only analytics key, when saved (connect_channel --analytics-only)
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
        r = yt.videos().list(part="snippet,statistics,status,contentDetails", id=",".join(ids[k:k + 50])).execute()
        for v in r["items"]:
            s = v.get("statistics", {})
            vids[v["id"]] = {"title": v["snippet"]["title"], "published": v["snippet"]["publishedAt"][:10],
                             "privacy": v["status"]["privacyStatus"], "views": int(s.get("viewCount", 0)),
                             "description": v["snippet"].get("description", "")[:600],   # for the duplicate check
                             "likes": int(s.get("likeCount", 0)), "comments": int(s.get("commentCount", 0))}
            try:   # length, so a drop-off second can be tied to its script line (topics/analytics.py)
                import analytics
                d = analytics.parse_duration((v.get("contentDetails") or {}).get("duration"))
                if d:
                    vids[v["id"]]["duration_s"] = d
            except Exception:                                  # noqa: BLE001
                pass
    start = min([v["published"] for v in vids.values()] or [dt.date.today().isoformat()])
    ret, status = retention(acreds, start)
    for vid, extra in ret.items():
        if vid in vids:
            vids[vid].update(extra)
    now = dt.datetime.utcnow()
    subs = int(ch["statistics"].get("subscriberCount", 0))
    OUT.write_text(json.dumps({"checked": now.strftime("%Y-%m-%d %H:%MZ"),
                               "source": "YouTube Data API + YouTube Analytics API",
                               "retention": status, "subscribers": subs, "videos": vids}, indent=1) + "\n")
    # one row per day: channel totals, so the trend is kept even as per-video numbers change
    try:
        daily = json.loads(DAILY.read_text()) if DAILY.exists() else {}
    except Exception:
        daily = {}
    pub = [v for v in vids.values() if v["privacy"] == "public"]
    pcts = sorted(v["avg_view_pct"] for v in pub if "avg_view_pct" in v)
    daily[now.date().isoformat()] = {"subscribers": subs, "public_videos": len(pub),
                                     "views": sum(v["views"] for v in pub),
                                     "median_view_pct": pcts[len(pcts) // 2] if pcts else None}
    DAILY.write_text(json.dumps(dict(sorted(daily.items())), indent=1) + "\n")
    try:   # growth curve of every video and, with the analytics key, retention curves and drop-offs
        import analytics
        analytics.save(analytics.HIST, analytics.record(json.loads(OUT.read_text()), analytics.load(analytics.HIST, None)))
        status += " | deep: " + analytics.deep(acreds, vids)
    except Exception as e:                                     # noqa: BLE001 never blocks the day's Shorts
        print(f"analytics skipped: {e}")
    print(f"stats: {len(vids)} videos, retention {status}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as e:  # never block the day's Shorts
        print(f"stats skipped: {e}")
