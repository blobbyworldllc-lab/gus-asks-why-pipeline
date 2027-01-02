"""Where every Gus Asks Why video stopped gaining views, and where its viewers left (owner 2027-01-02:
"identifying which video stopped where with views ... continuously keep improving").

Free and daily, no Claude: called by topics/stats.py inside the daily GitHub Actions run.
- topics/view_history.json: one point a day per video (views, likes, comments), so a growth curve exists for
  every upload. The first 58 daily snapshots (2026-12-17 on) were rebuilt from the git history of
  topics/stats.json (`python topics/analytics.py --backfill`).
- growth(): the day a video stopped growing (every later day adds under 2% and under 5 views), the views it
  stalled at, how much came in the first 48 hours, and its tier (feed test failed / small pool / first-pool
  ceiling / broke out).
- With the channel key's yt-analytics.readonly permission (shorts/connect_channel.py), deep() also pulls for
  each video its audience retention curve (100 points), the second where the most viewers leave, how many are
  still watching at 3 seconds, and its traffic sources (Shorts feed, search, browse ...), into
  topics/retention.json. Until the key allows it, deep() records why and the growth curves still update.
- drop_line() ties the worst drop-off second to the script line (and story beat) being spoken at that moment.
Usage: python topics/analytics.py [--backfill]   (prints the stall report)"""
from __future__ import annotations

import datetime as dt
import json
import re
import statistics
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
T = ROOT / "topics"
HIST, RET = T / "view_history.json", T / "retention.json"
ANALYTICS_SCOPE = "https://www.googleapis.com/auth/yt-analytics.readonly"
STALL_PCT, STALL_MIN = 0.02, 5          # a day adding under 2% of the total and under 5 views is flat
TIERS = ((150, "feed test failed"), (700, "small pool"), (1500, "first-pool ceiling"))
BROKE_OUT = "broke out"
DEEP_MAX = 80                           # videos whose curve is pulled per run: every public Short (2 calls each, far under quota)
DEEP_EVERY_DAYS = 7                     # a curve is refreshed once a week; a new Short waits 3 days (data lag)


def load(p: Path, default):
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return default


def save(p: Path, data) -> None:
    p.write_text(json.dumps(data, indent=1, ensure_ascii=False, sort_keys=True) + "\n")


# ---------- view history ----------
def record(stats: dict, hist: dict | None = None, when: str | None = None) -> dict:
    """Add today's point for every video in a stats.json dict. One point a day: a later run the same day wins."""
    hist = hist if hist is not None else {"videos": {}}
    hist.setdefault("videos", {})
    day = (when or stats.get("checked") or dt.datetime.utcnow().strftime("%Y-%m-%d"))[:10]
    for vid, v in (stats.get("videos") or {}).items():
        h = hist["videos"].setdefault(vid, {"points": {}})
        h.update(title=v.get("title", h.get("title", "")), published=v.get("published", h.get("published", "")),
                 privacy=v.get("privacy", h.get("privacy", "")))
        if v.get("duration_s"):
            h["duration_s"] = v["duration_s"]
        h["points"][day] = [int(v.get("views", 0)), int(v.get("likes", 0)), int(v.get("comments", 0))]
    hist["updated"] = day
    return hist


def backfill_from_git(root: Path = ROOT) -> dict:
    """Rebuild view_history.json from every committed topics/stats.json (oldest first)."""
    log = subprocess.run(["git", "-C", str(root), "log", "--reverse", "--format=%H %cI", "--", "topics/stats.json"],
                         capture_output=True, text=True, check=True).stdout.split("\n")
    hist = load(HIST, {"videos": {}})
    for line in filter(None, log):
        sha, when = line.split()
        try:
            snap = json.loads(subprocess.run(["git", "-C", str(root), "show", f"{sha}:topics/stats.json"],
                                             capture_output=True, text=True, check=True).stdout)
        except (subprocess.CalledProcessError, ValueError):
            continue
        record(snap, hist, snap.get("checked") or when)
    return hist


# ---------- growth and stall ----------
def curve(h: dict) -> list[tuple[int, int]]:
    """[(age in days, views)] from a history entry, oldest first."""
    pub = h.get("published")
    if not pub:
        return []
    p0 = dt.date.fromisoformat(pub[:10])
    return [((dt.date.fromisoformat(d) - p0).days, int(x[0])) for d, x in sorted(h.get("points", {}).items())
            if dt.date.fromisoformat(d) >= p0]


def tier(views: int) -> str:
    for cap, name in TIERS:
        if views < cap:
            return name
    return BROKE_OUT


def growth(h: dict, today: dt.date | None = None) -> dict:
    """When a video stopped gaining views and at what level. stall_day None = still growing (or no data)."""
    c = curve(h)
    if not c:
        return {"points": 0}
    final = c[-1][1]
    flat = max(STALL_MIN, STALL_PCT * final)
    stall_day = stall_views = stalled_by = None
    for i, (age, v) in enumerate(c):
        if final - v <= flat and i < len(c) - 1:
            if i == 0 and age > 2:        # first seen already flat: it stopped some time before that day
                stalled_by, stall_views = age, v
            else:
                stall_day, stall_views = age, v
            break
    at = lambda days: max([v for a, v in c if a <= days], default=None)
    first_seen = c[0][0]
    out = {"points": len(c), "views": final, "first_seen_day": first_seen,
           "day1": at(1) if first_seen <= 1 else None, "day2": at(2) if first_seen <= 2 else None,
           "day7": at(7) if first_seen <= 7 else None,
           "stall_day": stall_day, "stalled_by": stalled_by, "stall_views": stall_views, "tier": tier(final),
           "still_growing": stall_day is None and stalled_by is None and len(c) > 1}
    if out["day2"] is not None and final:
        out["share_48h"] = round(out["day2"] / final, 3)
    return out


def stall_report(hist: dict, today: dt.date | None = None) -> dict:
    """Channel-wide: where public Shorts stop, and which ones got furthest and least far."""
    rows = []
    for vid, h in hist.get("videos", {}).items():
        if h.get("privacy") != "public" or str(h.get("title", "")).upper().startswith("PREVIEW"):
            continue
        g = growth(h, today)
        if g.get("points", 0) >= 3:
            rows.append(dict(g, id=vid, title=h.get("title", "")))
    if not rows:
        return {"videos": 0}
    tiers = {}
    for r in rows:
        tiers[r["tier"]] = tiers.get(r["tier"], 0) + 1
    shares = [r["share_48h"] for r in rows if r.get("share_48h") is not None]
    stalls = [r["stall_day"] for r in rows if r.get("stall_day") is not None]
    ceiling = [r["views"] for r in rows if r["tier"] in ("first-pool ceiling", BROKE_OUT)]
    rows.sort(key=lambda r: -r["views"])
    return {"videos": len(rows), "tiers": tiers,
            "median_share_48h": statistics.median(shares) if shares else None,
            "median_stall_day": statistics.median(stalls) if stalls else None,
            "ceiling_range": [min(ceiling), max(ceiling)] if ceiling else None,
            "still_growing": [r["id"] for r in rows if r["still_growing"]],
            "best": [{k: r.get(k) for k in ("id", "title", "views", "day1", "stall_day", "tier")} for r in rows[:5]],
            "worst": [{k: r.get(k) for k in ("id", "title", "views", "day1", "stall_day", "tier")} for r in rows[-5:]],
            "by_video": {r["id"]: {k: r.get(k) for k in ("views", "day1", "day2", "stall_day", "stall_views",
                                                         "share_48h", "tier")} for r in rows}}


# ---------- retention and drop-off (needs yt-analytics.readonly) ----------
def parse_duration(iso: str) -> float | None:
    """ISO 8601 duration from the Data API (PT1M5S) -> seconds."""
    m = re.fullmatch(r"P(?:\d+D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?", str(iso or ""))
    if not m or not any(m.groups()):
        return None
    h, mi, s = m.groups()
    return int(h or 0) * 3600 + int(mi or 0) * 60 + float(s or 0)


def drop_point(points: list[tuple[float, float]], duration: float) -> dict:
    """points: [(elapsed ratio 0-1, audienceWatchRatio)]. The steepest fall after the opening second, in seconds,
    and how many are still there at 3 s (ratio of the start, where 1.0 = everyone who started)."""
    pts = sorted((float(r), float(w)) for r, w in points)
    if len(pts) < 3 or not duration:
        return {}
    start = pts[0][1] or 1.0
    kept_3s = next((w for r, w in pts if r * duration >= 3), pts[-1][1]) / start
    skip = 1.0 / duration                       # ignore the first second (everyone's thumb is still moving)
    worst, at = 0.0, None
    for (r0, w0), (r1, w1) in zip(pts, pts[1:]):
        if r0 < skip:
            continue
        fall = (w0 - w1) / start
        if fall > worst:
            worst, at = fall, (r0 + r1) / 2
    return {"kept_3s": round(kept_3s, 3), "drop_s": round(at * duration, 1) if at is not None else None,
            "drop_fall": round(worst, 3), "end_ratio": round(pts[-1][1] / start, 3)}


def line_times(spec: dict, duration: float) -> list[tuple[float, float]]:
    """(start, end) second of each spoken line: from the scene seconds when there is one scene per line,
    otherwise in proportion to each line's words over the video's length."""
    lines = [str(x) for x in spec.get("lines") or []]
    if not lines or not duration:
        return []
    scenes = spec.get("scenes") or []
    if len(scenes) == len(lines) and all(s.get("seconds") for s in scenes):
        lens = [float(s["seconds"]) for s in scenes]
    else:
        lens = [max(1, len(x.split())) for x in lines]
    k = duration / sum(lens)
    out, t = [], 0.0
    for n in lens:
        out.append((round(t, 2), round(t + n * k, 2)))
        t += n * k
    return out


def drop_line(spec: dict, second: float | None, duration: float) -> dict:
    """The script line (and its story beat) being spoken when most viewers left."""
    if second is None:
        return {}
    times = line_times(spec, duration)
    for i, (a, b) in enumerate(times):
        if a <= second < b or i == len(times) - 1:
            beats = [k for k, v in (spec.get("story") or {}).items()
                     if v == i or (isinstance(v, list) and i in v)]
            return {"line": i, "text": spec["lines"][i][:160], "beat": beats[0] if beats else
                    ("hook" if i == 0 else "payoff" if i == len(times) - 1 else "middle")}
    return {}


def scripts_by_video() -> dict:
    return {s["video_id"]: s for s in load(T / "database.json", {}).get("scripts", []) if s.get("video_id")}


def deep(creds, vids: dict, today: dt.date | None = None, build=None) -> str:
    """Retention curve, drop-off second and line, and traffic sources per video, into topics/retention.json.
    Returns a status line; never raises (the day's Shorts must not wait on analytics)."""
    today = today or dt.date.today()
    ret = load(RET, {"videos": {}})
    ret.setdefault("videos", {})
    scopes = set(getattr(creds, "scopes", None) or [])
    if scopes and ANALYTICS_SCOPE not in scopes:
        ret["status"] = "blocked: channel key lacks yt-analytics.readonly (owner: one sign-in, shorts/connect_channel.py)"
        save(RET, ret)
        return ret["status"]
    try:
        if build is None:
            from googleapiclient.discovery import build
        ya = build("youtubeAnalytics", "v2", credentials=creds, cache_discovery=False)
        scripts = scripts_by_video()
        due = []
        for vid, v in vids.items():
            age = (today - dt.date.fromisoformat(v["published"][:10])).days
            last = ret["videos"].get(vid, {}).get("pulled")
            if v.get("privacy") == "public" and age >= 3 and (
                    not last or (today - dt.date.fromisoformat(last)).days >= DEEP_EVERY_DAYS):
                due.append((last or "", -v.get("views", 0), vid))
        done = 0
        for _, _, vid in sorted(due)[:DEEP_MAX]:
            v = vids[vid]
            q = dict(ids="channel==MINE", startDate=v["published"][:10], endDate=today.isoformat(),
                     filters=f"video=={vid}")
            r = ya.reports().query(metrics="audienceWatchRatio,relativeRetentionPerformance",
                                   dimensions="elapsedVideoTimeRatio", **q).execute()
            pts = [(row[0], row[1]) for row in r.get("rows") or []]
            rel = [row[2] for row in r.get("rows") or [] if len(row) > 2]
            src = ya.reports().query(metrics="views,estimatedMinutesWatched", dimensions="insightTrafficSourceType",
                                     **q).execute()
            traffic = {row[0]: int(row[1]) for row in src.get("rows") or []}
            minutes = sum(float(row[2]) for row in src.get("rows") or [] if len(row) > 2)
            dur = float(v.get("duration_s") or 0)
            dp = drop_point(pts, dur)
            entry = {"pulled": today.isoformat(), "duration_s": dur, "curve": pts, "traffic": traffic, **dp,
                     "minutes_watched": round(minutes, 1),
                     "relative_retention": round(statistics.median(rel), 3) if rel else None}
            if vid in scripts and dp.get("drop_s") is not None:
                entry["drop_line"] = drop_line(scripts[vid], dp["drop_s"], dur)
            ret["videos"][vid] = entry
            done += 1
        ret["status"] = f"ok: {done} curves pulled, {len(ret['videos'])} on file"
    except Exception as e:                                   # noqa: BLE001 permission, quota, API off
        ret["status"] = f"failed: {str(e)[:200]}"
    save(RET, ret)
    return ret["status"]


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if "--backfill" in argv:
        save(HIST, backfill_from_git())
    rep = stall_report(load(HIST, {}))
    print(json.dumps({k: rep.get(k) for k in ("videos", "tiers", "median_share_48h", "median_stall_day",
                                              "ceiling_range", "best", "worst")}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
