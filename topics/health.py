"""Daily health check for Gus Asks Why: heartbeat, health score, self-heal actions, and the revenue engine.

Free and automatic: runs at the end of each daily build (topics/refill.py) and after each upload
(shorts/daily/claude_inbox.py). No Claude, no paid API.

Heartbeat (topics/heartbeat.json), for the weekly Claude review and the VM merge watcher:
  state "ok" while a Short went public in the last 36 hours or one is scheduled in the next 24;
  "stale" otherwise: the build should be dispatched again (the daily run also fails loudly).
Health score 0-100 (topics/health.json, topics/HEALTH.md):
  posting 30   Shorts scheduled or posted in the last 3 days vs 6 expected (2 a day)
  key     15   the YouTube upload key works (shorts/token_health.py)
  queue   15   10+ scripts queued
  views   20   median views of Shorts 2-8 days old vs 9-15 days old: not down 10% = full, not down 30% = half
  data    10   retention (% watched) is being pulled
  scripts 10   3 or fewer scripts set aside by checks in the last 7 days
Each weak part names the automatic fix already in the pipeline, or what only the owner can do.
Revenue engine: subscribers and 90-day Shorts views against YouTube's thresholds (Fan Funding: 500 subscribers
and 3M Shorts views in 90 days; ads: 1,000 subscribers and 10M in 90 days, 20M for new applicants from
2027-02-01, per YouTube's Dec 2026 Partner Program update), with the days to each at the current pace.
Subscribers gained per view also feed topics/rank.py's score once the analytics key allows, so the queue
leans to the topics that grow the channel. Usage: python topics/health.py"""
from __future__ import annotations

import datetime as dt
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
T = ROOT / "topics"
OUT, MD, BEAT = T / "health.json", T / "HEALTH.md", T / "heartbeat.json"
STALE_H, PER_DAY, FLOOR = 36, 2, 10
GOALS = [("Fan Funding", 500, 3_000_000), ("Shorts ad revenue", 1000, 10_000_000)]


def load(p: Path, default):
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return default


def posts(now: dt.datetime) -> list[dt.datetime]:
    out = []
    for f in (ROOT / "inbox").glob("done-*.json"):
        at = load(f, {}).get("publish_at_et")
        if at:
            try:
                out.append(dt.datetime.fromisoformat(at).astimezone(dt.timezone.utc))
            except ValueError:
                pass
    return sorted(out)


def heartbeat(now: dt.datetime) -> dict:
    ps = posts(now)
    past = [p for p in ps if p <= now]
    future = [p for p in ps if p > now]
    hours = round((now - past[-1]).total_seconds() / 3600, 1) if past else None
    soon = bool(future and (future[0] - now).total_seconds() <= 24 * 3600)
    state = "ok" if (hours is not None and hours <= STALE_H) or soon else "stale"
    return {"updated": now.strftime("%Y-%m-%dT%H:%MZ"), "state": state,
            "last_public": past[-1].strftime("%Y-%m-%dT%H:%MZ") if past else None, "hours_since_last_public": hours,
            "next_scheduled": future[0].strftime("%Y-%m-%dT%H:%MZ") if future else None,
            "rule": f"stale = no Short public in {STALE_H} h and none scheduled in the next 24 h: dispatch auto_short.yml"}


def views_trend(stats: dict, today: dt.date) -> tuple[float | None, str]:
    vids = [v for v in stats.get("videos", {}).values()
            if v.get("privacy") == "public" and not str(v.get("title", "")).upper().startswith("PREVIEW")]
    age = lambda v: (today - dt.date.fromisoformat(v["published"])).days
    now = [v["views"] for v in vids if 2 <= age(v) <= 8]
    before = [v["views"] for v in vids if 9 <= age(v) <= 15]
    if len(now) < 3 or len(before) < 3 or not statistics.median(before):
        return None, "not enough Shorts yet"
    ch = statistics.median(now) / statistics.median(before) - 1
    return round(100 * ch, 1), f"{statistics.median(now):.0f} vs {statistics.median(before):.0f} median views"


def revenue(stats: dict, today: dt.date) -> dict:
    vids = [v for v in stats.get("videos", {}).values() if v.get("privacy") == "public"]
    age = lambda v: (today - dt.date.fromisoformat(v["published"])).days
    v90 = sum(v["views"] for v in vids if age(v) <= 90)        # lifetime views of Shorts posted in 90 days
    v14 = sum(v["views"] for v in vids if age(v) <= 14)
    pace = v14 / 14
    subs = int(stats.get("subscribers", 0))
    daily = load(T / "stats_daily.json", {})
    old = [daily[d]["subscribers"] for d in sorted(daily) if (today - dt.date.fromisoformat(d)).days >= 14]
    sub_pace = (subs - old[-1]) / 14 if old else None
    goals = []
    try:   # the thresholds change for new applicants on 2027-02-01 (topics/monetization.py)
        import monetization
        now_goals = [(g["goal"], g["subscribers"], g["shorts_views_90d"]) for g in monetization.goals(today)]
    except Exception:                                      # noqa: BLE001
        now_goals = GOALS
    for name, need_subs, need_views in now_goals:
        goals.append({"goal": name, "subscribers": f"{subs}/{need_subs}", "views_90d": f"{v90:,}/{need_views:,}",
                      "views_pct": round(100 * v90 / need_views, 2),
                      "days_at_pace": (round((need_views - v90) / pace) if pace else None),
                      "subs_days_at_pace": (round((need_subs - subs) / sub_pace) if sub_pace and sub_pace > 0 else None)})
    return {"subscribers": subs, "views_90d": v90, "views_per_day_14d": round(pace), "subs_per_day_14d": sub_pace,
            "goals": goals,
            "steering": "subscribers gained per view multiply each Short's score in topics/rank.py (needs % watched key)"}


def score(now: dt.datetime) -> dict:
    today = now.date()
    stats = load(T / "stats.json", {})
    parts, fixes = {}, []
    recent = [p for p in posts(now) if 0 <= (now - p).total_seconds() <= 3 * 86400 or p > now]
    parts["posting"] = round(30 * min(1, len(recent) / (3 * PER_DAY)))
    if parts["posting"] < 30:
        fixes.append(f"posting: {len(recent)} Shorts in the last 3 days (6 expected). Auto: a failing script is set "
                     "aside and the next one built (claude_inbox.run_with_retry); a late run moves to the next slot.")
    try:
        sys.path.insert(0, str(ROOT / "shorts"))
        import token_health
        key = token_health.check("Gus Asks Why")
    except Exception as e:                                   # noqa: BLE001
        key = {"state": "unknown", "reason": str(e)}
    parts["key"] = 15 if key["state"] in ("ok", "unknown") else 0
    if not parts["key"]:
        fixes.append(f"key: {key['reason']} OWNER: one YouTube sign-in (shorts/connect_channel.py).")
    q = len(list((T / "queue").glob("*.json")))
    parts["queue"] = 15 if q >= FLOOR else round(15 * q / FLOOR)
    if q < FLOOR:
        fixes.append(f"queue: {q} scripts. Auto: topics/refill.py writes more at the next daily run.")
    try:   # days of Shorts that passed every gate (topics/autopilot.py): under 3 days is an alert, not an email
        import autopilot
        ready = autopilot.status()
    except Exception as e:                                   # noqa: BLE001
        ready = {"ready_days": None, "error": str(e)[:160]}
    if ready.get("alert"):
        parts["queue"] = min(parts["queue"], round(15 * ready["ready_days"] / 3))
        fixes.append("ALERT ready: " + ready["alert"])
    ch, why = views_trend(stats, today)
    parts["views"] = 20 if ch is None or ch > -10 else 10 if ch > -30 else 0
    if parts["views"] < 20:
        fixes.append(f"views: {ch}% ({why}). Auto: ranking drops losing topics, experiments test one factor in 5.")
    ret = str(stats.get("retention", ""))
    parts["data"] = 10 if ret.startswith("ok") else 0
    if not parts["data"]:
        fixes.append("data: % watched not pulled. OWNER: one YouTube sign-in with the analytics permission.")
    rej = 0
    for f in (T / "rejected").glob("*.json"):
        w = str(load(f, {}).get("rejected_why", ""))[:10]
        try:
            rej += (today - dt.date.fromisoformat(w)).days <= 7
        except ValueError:
            pass
    parts["scripts"] = 10 if rej <= 3 else 5 if rej <= 6 else 0
    if parts["scripts"] < 10:
        fixes.append(f"scripts: {rej} set aside in 7 days. Auto: the writer's rules and prompts follow the gates.")
    return {"score": sum(parts.values()), "parts": parts, "fixes": fixes, "key": key, "views_change_pct": ch,
            "ready_days": ready.get("ready_days"), "ready": ready.get("ready", [])}


def main(now: dt.datetime | None = None) -> dict:
    now = now or dt.datetime.now(dt.timezone.utc)
    beat = heartbeat(now)
    BEAT.write_text(json.dumps(beat, indent=1) + "\n")
    h = score(now)
    rev = revenue(load(T / "stats.json", {}), now.date())
    OUT.write_text(json.dumps({"updated": beat["updated"], "heartbeat": beat, "health": h, "revenue": rev},
                              indent=1) + "\n")
    md = [f"# Gus Asks Why health ({beat['updated']}, written by topics/health.py)", "",
          f"Heartbeat: **{beat['state']}** (last public {beat['last_public']}, next {beat['next_scheduled']})",
          f"Health score: **{h['score']}/100** " + ", ".join(f"{k} {v}" for k, v in h["parts"].items()), ""]
    md += ["## Fixes"] + ([f"- {f}" for f in h["fixes"]] or ["- none needed"]) + [""]
    md += ["## Revenue", f"Subscribers {rev['subscribers']}, Shorts views in 90 days {rev['views_90d']:,}, "
           f"{rev['views_per_day_14d']:,} views a day lately.", "| goal | subscribers | 90-day views | % of views | days at this pace |",
           "|---|---|---|---|---|"]
    md += [f"| {g['goal']} | {g['subscribers']} | {g['views_90d']} | {g['views_pct']}% | {g['days_at_pace'] or '-'} |"
           for g in rev["goals"]]
    MD.write_text("\n".join(md) + "\n")
    if beat["state"] == "stale":
        print(f"::error title=Gus Asks Why: no Short in {STALE_H} hours::nothing public since {beat['last_public']} "
              "and nothing scheduled; dispatch auto_short.yml", flush=True)
    print(f"health {h['score']}/100, heartbeat {beat['state']}, subscribers {rev['subscribers']}")
    return {"heartbeat": beat, "health": h, "revenue": rev}


if __name__ == "__main__":
    main()
