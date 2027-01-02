"""Progress to YouTube Partner Program money for Gus Asks Why, with a projected date (owner 2027-01-02: "getting
monetizing value out of these channels is the goal").

Free and daily, no Claude: called by topics/refill.py after topics/health.py. Writes topics/MONETIZATION.md
and topics/monetization.json.

Thresholds (YouTube, checked 2027-01-02 on blog.youtube "YouTube Partner Program updates 2027"):
- Fan Funding (memberships, Super Thanks): 500 subscribers, 3 public uploads in 90 days, and 3,000 public
  watch hours in 365 days or 3M public Shorts views in 90 days. Unchanged in 2027.
- Ad revenue sharing: 1,000 subscribers and 4,000 watch hours in 365 days or 10M Shorts views in 90 days; for
  channels applying from 2027-02-01: 8,000 watch hours or 20M Shorts views. Channels already in the Partner
  Program keep their place, but from 2027-02-01 earn on Shorts only in 90 days with 10M+ Shorts views.
Inputs: subscribers and views from topics/stats.json; Shorts views gained in the last 90 days from
topics/view_history.json (views now minus views 90 days ago; a Short posted inside the window counts whole);
long-video watch hours from topics/retention.json when the analytics key allows, otherwise estimated from each
long video's views x its length x 40% watched, and marked as an estimate.
Usage: python topics/monetization.py"""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
T = ROOT / "topics"
sys.path.insert(0, str(T))
import analytics  # noqa: E402

OUT, MD = T / "monetization.json", T / "MONETIZATION.md"   # topics/ is what the daily run commits
NEW_TERMS = dt.date(2027, 2, 1)
EST_WATCHED = 0.40
LONG_MIN_S = 180                 # anything over 3 minutes is a long video for watch hours


def load(p: Path, default):
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return default


def goals(today: dt.date) -> list[dict]:
    ads = (8000, 20_000_000) if today >= NEW_TERMS else (4000, 10_000_000)
    return [{"goal": "Fan Funding", "subscribers": 500, "watch_hours": 3000, "shorts_views_90d": 3_000_000},
            {"goal": "Ad revenue (Partner Program)", "subscribers": 1000, "watch_hours": ads[0],
             "shorts_views_90d": ads[1]}]


def views_at(points: dict, day: dt.date) -> int:
    past = [v[0] for d, v in sorted(points.items()) if dt.date.fromisoformat(d) <= day]
    return past[-1] if past else 0


def shorts_views_90d(hist: dict, stats: dict, today: dt.date, longs: set) -> int:
    start = today - dt.timedelta(days=90)
    total = 0
    for vid, v in stats.get("videos", {}).items():
        if vid in longs or v.get("privacy") != "public":
            continue
        pts = hist.get("videos", {}).get(vid, {}).get("points", {})
        total += int(v.get("views", 0)) - (views_at(pts, start) if pts else 0)
    return total


def gained(daily: dict, hist: dict, today: dt.date, days: int, longs: set) -> tuple[float | None, float | None]:
    """(Shorts views a day, subscribers a day) over the last `days` days."""
    past = today - dt.timedelta(days=days)
    subs_then = [daily[d]["subscribers"] for d in sorted(daily) if dt.date.fromisoformat(d) <= past]
    subs_now = [daily[d]["subscribers"] for d in sorted(daily) if dt.date.fromisoformat(d) <= today]
    sub_pace = (subs_now[-1] - subs_then[-1]) / days if subs_then and subs_now else None
    v = 0
    for vid, h in hist.get("videos", {}).items():
        if vid in longs or not h.get("points"):
            continue
        v += views_at(h["points"], today) - views_at(h["points"], past)
    return round(v / days, 1), (round(sub_pace, 3) if sub_pace is not None else None)


def watch_hours(stats: dict, ret: dict, longs: set) -> tuple[float, bool]:
    hours, est = 0.0, False
    for vid, v in stats.get("videos", {}).items():
        dur = float(v.get("duration_s") or 0)
        if v.get("privacy") != "public" or not (vid in longs or dur >= LONG_MIN_S):
            continue
        r = ret.get("videos", {}).get(vid, {})
        if r.get("minutes_watched") is not None:
            hours += r["minutes_watched"] / 60
        else:
            dur = dur or 447.0                            # the first film is 7:27
            hours += int(v.get("views", 0)) * dur * EST_WATCHED / 3600
            est = True
    return round(hours, 1), est


def days_to(need: float, have: float, pace: float | None) -> int | None:
    if have >= need:
        return 0
    return round((need - have) / pace) if pace and pace > 0 else None


def build(today: dt.date | None = None) -> dict:
    today = today or dt.date.today()
    stats = load(T / "stats.json", {})
    hist = load(analytics.HIST, {})
    ret = load(analytics.RET, {})
    daily = load(T / "stats_daily.json", {})
    longs = {load(p, {}).get("video_id") for p in (ROOT / "inbox").glob("done-long-*.json")} - {None}
    subs = int(stats.get("subscribers", 0))
    sv90 = shorts_views_90d(hist, stats, today, longs)
    hours, est = watch_hours(stats, ret, longs)
    vpd, spd = gained(daily, hist, today, 14, longs)
    out = []
    for g in goals(today):
        d_subs = days_to(g["subscribers"], subs, spd)
        # a rolling 90-day window: at a steady pace it holds at most 90 days of views, so a pace under
        # need/90 never gets there however long it runs
        d_views = (0 if sv90 >= g["shorts_views_90d"] else
                   round(g["shorts_views_90d"] / vpd) if vpd and vpd * 90 >= g["shorts_views_90d"] else None)
        when = max(d_subs, d_views) if d_subs is not None and d_views is not None else None
        out.append(dict(g, have_subscribers=subs, have_shorts_views_90d=sv90, have_watch_hours=hours,
                        days_for_subscribers=d_subs, days_for_shorts_views=d_views,
                        projected=(today + dt.timedelta(days=when)).isoformat() if when is not None else None,
                        views_a_day_needed=round(g["shorts_views_90d"] / 90),
                        subscribers_pct=round(100 * subs / g["subscribers"], 1),
                        shorts_views_pct=round(100 * sv90 / g["shorts_views_90d"], 2),
                        watch_hours_pct=round(100 * hours / g["watch_hours"], 2)))
    return {"updated": today.isoformat(), "subscribers": subs, "shorts_views_90d": sv90, "watch_hours": hours,
            "watch_hours_estimated": est, "shorts_views_a_day_14d": vpd, "subscribers_a_day_14d": spd,
            "terms": "new applicant terms (from 2027-02-01)" if today >= NEW_TERMS else
                     "current terms; applications from 2027-02-01 need 8,000 hours or 20M Shorts views",
            "goals": out}


def write(m: dict) -> None:
    OUT.write_text(json.dumps(m, indent=1) + "\n")
    md = [f"# Gus Asks Why: road to monetization (updated {m['updated']}, written daily by topics/monetization.py)", "",
          f"Subscribers **{m['subscribers']:,}**; Shorts views in the last 90 days **{m['shorts_views_90d']:,}**; "
          f"long-video watch hours **{m['watch_hours']:,}**{' (estimate until the analytics key allows)' if m['watch_hours_estimated'] else ''}.",
          f"Pace over the last 14 days: {m['shorts_views_a_day_14d']} Shorts views a day, "
          f"{m['subscribers_a_day_14d']} subscribers a day. Terms: {m['terms']}.", "",
          "| goal | subscribers | Shorts views (90 days) | watch hours (365 days) | views a day needed | projected at this pace |",
          "|---|---|---|---|---|---|"]
    for g in m["goals"]:
        md.append(f"| {g['goal']} | {g['have_subscribers']:,}/{g['subscribers']:,} ({g['subscribers_pct']}%) | "
                  f"{g['have_shorts_views_90d']:,}/{g['shorts_views_90d']:,} ({g['shorts_views_pct']}%) | "
                  f"{g['have_watch_hours']:,}/{g['watch_hours']:,} ({g['watch_hours_pct']}%) | "
                  f"{g['views_a_day_needed']:,} | {g['projected'] or 'not at this pace'} |")
    md += ["", "What moves these numbers, automatically: topics/learn.py feeds the patterns our viewers reward into "
           "the writer and the queue; the weekly long film (topics/compilation.py) adds watch hours; subscribers "
           "gained per view weigh each subject in topics/rank.py once retention is pulled."]
    MD.write_text("\n".join(md) + "\n")


def main(today: dt.date | None = None) -> dict:
    m = build(today)
    write(m)
    print("monetization: " + "; ".join(f"{g['goal']} {g['shorts_views_pct']}% views, {g['subscribers_pct']}% subs, "
                                       f"projected {g['projected']}" for g in m["goals"]))
    return m


if __name__ == "__main__":
    main()
