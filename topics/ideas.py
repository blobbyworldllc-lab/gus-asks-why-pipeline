"""One check every Short must pass: never make an idea that was already made (posted, held,
deleted) or one that is a near copy of it. Reads the same files as topics/build_db.py, so it is
always current. No Claude or network use.

  from topics.ideas import duplicate_of   # returns "" when the idea is new
  python topics/ideas.py                  # lists every queued script that would be refused
"""
from __future__ import annotations
import json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
T = ROOT / "topics"
MADE = {"posted", "scheduled", "held", "deleted"}
STOP = set("do you know why what if how which who when where the a an its it is are of to in on from "
           "for and or your you all just at by with this that does did can could would really".split())


def words(text: str) -> set[str]:
    out = set()
    for w in re.findall(r"[a-z]+", text.lower()):
        if w in STOP or len(w) < 3:
            continue
        out.add(w[:-1] if w.endswith("s") and len(w) > 4 else w)
    return out


def topic_of(name: str) -> str:
    """'08b-sloth-poop-answer.json' -> 'sloth-poop-answer'; used/2026-12-16-1830-x.json -> 'x'."""
    stem = Path(name).stem
    m = re.match(r"\d{4}-\d{2}-\d{2}-\d{4}-(.*)", stem)
    stem = m.group(1) if m else stem
    return re.sub(r"^\d+[a-z]?-", "", stem)


def made() -> list[dict]:
    """Every idea already turned into a video, with its status, date and video id."""
    out, seen = [], set()
    hist = json.loads((T / "history.json").read_text()).get("events", []) if (T / "history.json").exists() else []
    for ev in hist:
        p = T / ev["script"]
        title = json.loads(p.read_text()).get("title", "") if p.exists() else ""
        out.append({"topic": ev.get("topic") or topic_of(p.name), "title": title, "status": ev["status"],
                    "date": ev.get("date", ""), "video_id": ev.get("video_id", ""), "redo": ev.get("redo", "")})
        seen.add(ev["script"])
    for p in sorted((T / "used").glob("*.json")):
        if f"used/{p.name}" in seen:
            continue
        out.append({"topic": topic_of(p.name), "title": json.loads(p.read_text()).get("title", ""),
                    "status": "posted", "date": p.name[:10], "video_id": "", "redo": ""})
    for b in json.loads((T / "topic_bank.json").read_text()).get("blocked", []):
        out.append({"topic": b, "title": "", "status": "posted", "date": "", "video_id": "", "redo": ""})
    return out


def duplicate_of(topic: str, title: str, against: list[dict] | None = None) -> str:
    """'' if new; otherwise a short reason naming the earlier video it copies."""
    tw, iw = words(title), words(topic.replace("-", " "))
    for m in (made() if against is None else against):
        if m.get("redo") and m["redo"] == topic:
            continue  # owner-approved redo of a deleted Short
        mw = words(m["topic"].replace("-", " "))
        same_topic = m["topic"] == topic or (mw and len(mw & iw) / len(mw | iw) >= 0.5)
        if not m["title"] and mw and mw <= (iw | tw):  # bare blocked keyword like 'onion'
            same_topic = True
        mt = words(m["title"])
        same_title = mt and tw and len(mt & tw) / len(mt | tw) >= 0.6
        if same_topic or same_title:
            when = f" {m['date']}" if m["date"] else ""
            vid = f" {m['video_id']}" if m["video_id"] else ""
            return f"copies '{m['topic']}' ({m['status']}{when}{vid})"
    return ""


if __name__ == "__main__":
    bad = 0
    for p in sorted((T / "queue").glob("*.json")):
        why = duplicate_of(topic_of(p.name), json.loads(p.read_text()).get("title", ""))
        if why:
            bad += 1; print(f"REFUSE {p.name}: {why}")
    print(f"{bad} queued scripts would be refused")
