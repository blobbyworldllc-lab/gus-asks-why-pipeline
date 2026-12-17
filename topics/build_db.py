"""Build the Gus Asks Why database: every topic idea and every screenplay, with status.

Writes topics/DATABASE.md (easy to read) and topics/database.json (for scripts and agents) from:
  topics/topic_bank.json  approved ideas and blocked (already posted or weak) topics
  topics/queue/           ready scripts in posting order (status queued, planned date and slot)
  topics/used/            scripts already made and scheduled (video id from inbox/done-*.json)
  topics/reserve/         scripts kept for later
  topics/history/ + topics/history.json   past Shorts and events (posted, held, deleted)
No Claude or network use. Runs by itself after each Short (used.py) and each refill (refill.py).
Usage: python topics/build_db.py   (duplicate check: topics/ideas.py)
"""
from __future__ import annotations
import datetime as dt, json
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
T = ROOT / "topics"
SLOTS = ["12:00", "18:30"]


def load(p: Path) -> dict:
    try:
        return json.loads(p.read_text())
    except Exception:
        return {}


def video_for(date: str, slot: str) -> str:
    rec = ROOT / "inbox" / (f"done-{date}.json" if slot == "18:30" else f"done-{date}-{slot.replace(':', '')}.json")
    return load(rec).get("video_id", "") if rec.exists() else ""


def entry(path: Path, status: str, **extra) -> dict:
    s = load(path)
    return {"file": str(path.relative_to(T)), "title": s.get("title", ""), "status": status,
            "lines": s.get("lines", []),
            "scenes": [{"caption": sc.get("caption", ""), "seconds": sc.get("seconds")} for sc in s.get("scenes", [])],
            "tags": s.get("tags", []), "facts": s.get("facts", []), "why_views": s.get("why_views", ""),
            "subject": s.get("subject", ""), **extra}


def build() -> dict:
    bank = load(T / "topic_bank.json")
    hist = load(T / "history.json").get("events", [])
    scripts, seen = [], set()
    for ev in hist:
        p = T / ev["script"]
        scripts.append(entry(p, ev["status"], date=ev.get("date", ""), slot=ev.get("slot", ""),
                             video_id=ev.get("video_id", ""), note=ev.get("note", ""), topic=ev.get("topic", "")))
        seen.add(ev["script"])
    for p in sorted((T / "used").glob("*.json")):
        rel = f"used/{p.name}"
        if rel in seen:
            continue
        date, hhmm = p.name[:10], p.name[11:15]
        slot = f"{hhmm[:2]}:{hhmm[2:]}"
        scripts.append(entry(p, "posted", date=date, slot=slot, video_id=video_for(date, slot),
                             topic=p.stem[16:], note="Uploaded with a publish time; goes public at the slot."))
    # queued: planned two a day from the next run, if every run succeeds
    now = dt.datetime.now(ZoneInfo("America/New_York"))
    day = now.date() if now.hour < 6 else now.date() + dt.timedelta(days=1)
    for k, p in enumerate(sorted((T / "queue").glob("*.json"))):
        d = day + dt.timedelta(days=k // 2)
        scripts.append(entry(p, "queued", order=k + 1, planned_date=d.isoformat(), slot=SLOTS[k % 2],
                             topic=p.stem.split("-", 1)[1]))
    for p in sorted((T / "reserve").glob("*.json")):
        scripts.append(entry(p, "reserve", topic=p.stem))
    # one row per idea: its status comes from its newest script (made beats queued), else "new"
    rank = {"posted": 0, "held": 1, "deleted": 2, "queued": 3, "reserve": 4}
    ideas, by_topic = [], {}
    for s in scripts:
        t = s.get("topic") or Path(s["file"]).stem
        cur = by_topic.get(t)
        if cur is None or rank.get(s["status"], 9) < rank.get(cur["status"], 9):
            by_topic[t] = s
    bank_ids = {a["id"]: a for a in bank.get("approved", [])}
    for x in scripts:
        a = bank_ids.get(x.get("topic", ""), {})
        if not x.get("why_views") and a:
            x["why_views"] = ", ".join(v for v in (a.get("why") or a.get("pattern", ""),
                                                   f"like {a['like']}" if a.get("like") else "") if v)
    for t, s in by_topic.items():
        a = bank_ids.get(t, {})
        ideas.append({"id": t, "title": s["title"], "status": s["status"],
                      "date": s.get("date") or s.get("planned_date", ""), "video_id": s.get("video_id", ""),
                      "why": a.get("why") or a.get("pattern", ""), "proof": a.get("like", ""),
                      "scripts": [x["file"] for x in scripts if (x.get("topic") or "") == t]})
    for a in bank.get("approved", []):
        if a["id"] not in by_topic:
            ideas.append({"id": a["id"], "title": a.get("title", ""), "status": "new", "date": "", "video_id": "",
                          "why": a.get("why") or a.get("pattern", ""), "proof": a.get("like", ""), "scripts": []})
    for b in bank.get("blocked", []):
        if b not in by_topic:
            ideas.append({"id": b, "title": "", "status": "posted (before tracking) or weak", "date": "",
                          "video_id": "", "why": "", "proof": "", "scripts": []})
    order = ["posted", "held", "deleted", "queued", "reserve", "new"]
    ideas.sort(key=lambda i: (order.index(i["status"]) if i["status"] in order else 9, i["date"], i["id"]))
    stats = load(T / "stats.json")
    views = {v: d.get("views") for v, d in stats.get("videos", {}).items()}
    for x in scripts + ideas:
        if x.get("video_id") in views:
            x["views"] = views[x["video_id"]]
    counts = {}
    for s in scripts:
        counts[s["status"]] = counts.get(s["status"], 0) + 1
    return {"updated": now.strftime("%Y-%m-%d %H:%M ET"), "counts": counts,
            "ideas": ideas, "scripts": scripts, "channel": stats}


def md(db: dict) -> str:
    out = ["# Gus Asks Why database", "",
           f"Updated {db['updated']} by `topics/build_db.py` (runs by itself after every Short and refill).", "",
           "| Status | Scripts |", "|---|---|"]
    out += [f"| {k} | {v} |" for k, v in sorted(db["counts"].items())]
    order = ["posted", "held", "deleted", "queued", "reserve"]
    nxt = [x for x in db["scripts"] if x["status"] == "queued"]
    nxt.sort(key=lambda x: x.get("order", 0))
    out += ["", "## Next to generate (in order)", "",
            "The daily run makes these from the top, two a day (12:00 PM and 6:30 PM ET). Before a new idea is "
            "added it is checked against every idea below and above, so nothing repeats.", "",
            "| # | Planned | Slot (ET) | Subject | Title | Why it should get views | File |", "|---|---|---|---|---|---|---|"]
    for x in nxt:
        out.append(f"| {x['order']} | {x['planned_date']} | {x['slot']} | {x.get('subject', '')} | {x['title']} | {x.get('why_views', '')} | `{x['file']}` |")
    vids = db.get("channel", {}).get("videos", {})
    if vids:
        allv = sorted(vids.items(), key=lambda kv: -kv[1].get("views", 0))
        out += ["", "## Channel results", "",
                f"Views read {db['channel'].get('checked', '')} ({db['channel'].get('source', '')}). Refreshed by itself every day.", "",
                "| Views | Title | Video |", "|---|---|---|"]
        out += [f"| {d.get('views', 0):,} | {d['title']} | [{v}](https://youtube.com/shorts/{v}) |" for v, d in allv]
    out += ["", "## Scripts at a glance", "",
            "| # | Status | Date | Slot (ET) | Title | Video | File |", "|---|---|---|---|---|---|---|"]
    rows = sorted(db["scripts"], key=lambda s: (order.index(s["status"]) if s["status"] in order else 9,
                                                s.get("date") or s.get("planned_date") or "", s.get("order", 0)))
    for i, s in enumerate(rows, 1):
        vid = f"[{s['video_id']}](https://youtube.com/shorts/{s['video_id']})" if s.get("video_id") else ""
        date = s.get("date") or (f"planned {s['planned_date']}" if s.get("planned_date") else "")
        out.append(f"| {i} | {s['status']} | {date} | {s.get('slot', '')} | {s['title']} | {vid} | `{s['file']}` |")
    out += ["", "## Screenplays", ""]
    for i, s in enumerate(rows, 1):
        out += [f"### {i}. {s['title']}", "",
                f"**Status:** {s['status']}"
                + (f" · **Date:** {s.get('date') or s.get('planned_date')}" if (s.get("date") or s.get("planned_date")) else "")
                + (f" · **Slot:** {s['slot']} ET" if s.get("slot") else "")
                + (f" · **Video:** {s['video_id']}" if s.get("video_id") else "")
                + f" · **File:** `{s['file']}`", ""]
        if s.get("note"):
            out += [f"_{s['note']}_", ""]
        if s.get("views") is not None:
            out += [f"**Views:** {s['views']:,}", ""]
        out += ["| Scene | Narration | Caption |", "|---|---|---|"]
        for n, line in enumerate(s["lines"]):
            cap = s["scenes"][n]["caption"] if n < len(s["scenes"]) else ""
            out.append(f"| {n + 1} | {line.replace('|', '/')} | {cap.replace('|', '/')} |")
        out.append("")
        if s.get("facts"):
            out += ["**Facts:**"] + [f"- {f}" for f in s["facts"]] + [""]
    out += ["## Every idea", "",
            "No idea marked posted, held or deleted is ever made again, and neither is a near copy "
            "(`topics/ideas.py`, checked before every video).", "",
            "| Idea | Status | Date | Video | Why it gets views | Scripts |", "|---|---|---|---|---|---|"]
    for a in db["ideas"]:
        vid = f"[{a['video_id']}](https://youtube.com/shorts/{a['video_id']})" if a["video_id"] else ""
        out.append(f"| {a['title'] or a['id']} | {a['status']} | {a['date']} | {vid} | {a['why']} | "
                   f"{', '.join(f'`{x}`' for x in a['scripts'])} |")
    return "\n".join(out) + "\n"


def main() -> int:
    db = build()
    (T / "database.json").write_text(json.dumps(db, indent=1) + "\n")
    (T / "DATABASE.md").write_text(md(db))
    print(f"database: {db['counts']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
