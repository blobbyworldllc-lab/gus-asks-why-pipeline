"""One check every Short must pass: never make an idea that was already made (posted, held,
deleted) or one that is a near copy of it. Reads the same files as topics/build_db.py, so it is
always current. No Claude or network use.

  from topics.ideas import duplicate_of   # returns "" when the idea is new
  python topics/ideas.py                  # lists every queued script that would be refused

Owner 2027-01-01 (duplicate electric-eel Short): the check used to read only history.json,
topics/used/ and the blocked list, so an upload with no script record (QP5IQKfpfqM, same title
as the Dec 31 film cut TCNaS3OJams) was invisible to it. made() now also reads the channel
itself (topics/stats.json, every video incl. private/orphan uploads) and every inbox done
record, and words() folds synonyms/stems so a reworded reprise (carsick vs reading in a car)
still matches. Fails closed: an unreadable stats/history file raises instead of passing.
"""
from __future__ import annotations
import json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
T = ROOT / "topics"
MADE = {"posted", "scheduled", "held", "deleted"}
STOP = set("do you know why what if how which who when where the a an its it is are of to in on from "
           "for and or your you all just at by with this that does did can could would really".split())
SYNONYMS = {
    "carsick": ("car", "sick"), "seasick": ("sea", "sick"), "airsick": ("air", "sick"),
    "motion": ("sick",), "nausea": ("sick",), "nauseous": ("sick",),
    "poop": ("poop",), "poops": ("poop",), "feces": ("poop",), "dung": ("poop",),
    "squirt": ("spray",), "squirts": ("spray",), "shoot": ("spray",), "shoots": ("spray",),
    "sprays": ("spray",), "spraying": ("spray",),
    "knock": ("stun",), "knocks": ("stun",), "stuns": ("stun",), "shock": ("stun",),
    "shocks": ("stun",), "electrocute": ("stun",),
    "grow": ("regrow",), "grows": ("regrow",), "regrows": ("regrow",), "regenerate": ("regrow",),
    "land": ("land",), "lands": ("land",), "landing": ("land",),
}


def _stem(w: str) -> str:
    if len(w) > 5 and w.endswith("ies"):
        w = w[:-3] + "y"
    elif len(w) > 6 and w.endswith("ing"):
        w = w[:-3]
    elif len(w) > 5 and w.endswith("ed"):
        w = w[:-2]
    elif w.endswith("s") and len(w) > 4 and not w.endswith("ss"):
        w = w[:-1]
    return w


def words(text: str) -> set[str]:
    out = set()
    for w in re.findall(r"[a-z]+", text.lower()):
        if w in STOP or len(w) < 3:
            continue
        out.update(SYNONYMS.get(w, (_stem(w),)))
    return out


def topic_of(name: str) -> str:
    stem = Path(name).stem
    m = re.match(r"\d{4}-\d{2}-\d{2}-\d{4}-(.*)", stem)
    stem = m.group(1) if m else stem
    return re.sub(r"^\d+[a-z]?-", "", stem)


def _slug(title: str) -> str:
    return "-".join(sorted(words(title)))


def made() -> list[dict]:
    """Every idea already turned into a video: the channel itself (stats.json, every upload
    incl. private/orphans), inbox done records, history, used scripts, blocked list.
    A present-but-unreadable stats file raises: never pass a duplicate check blind."""
    out, seen_ids = [], set()
    stats_p = T / "stats.json"
    if stats_p.exists():
        for vid, ev in (json.loads(stats_p.read_text()).get("videos") or {}).items():
            title = ev.get("title", "")
            if not title:
                continue
            out.append({"topic": _slug(title), "title": title,
                        "status": "posted" if ev.get("privacy") == "public" else ev.get("privacy", "posted"),
                        "date": ev.get("published", ""), "video_id": vid, "redo": ""})
            seen_ids.add(vid)
    for p in sorted((ROOT / "inbox").glob("done*.json")):
        try:
            rec = json.loads(p.read_text())
        except ValueError:
            continue
        vid = rec.get("video_id", "")
        if vid and vid not in seen_ids:
            out.append({"topic": topic_of(rec.get("key", p.stem)), "title": rec.get("title", ""),
                        "status": "posted", "date": rec.get("date", ""), "video_id": vid, "redo": ""})
            seen_ids.add(vid)
    seen = set()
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


def duplicate_of(topic: str, title: str, against: list[dict] | None = None,
                 exclude_video_ids: set[str] | None = None) -> str:
    """'' if new; otherwise a short reason naming the earlier video it copies.
    exclude_video_ids: the one video a swap replaces; every other copy still blocks."""
    tw, iw = words(title), words(topic.replace("-", " "))
    for m in (made() if against is None else against):
        if exclude_video_ids and m.get("video_id") in exclude_video_ids:
            continue
        if m.get("redo") and m["redo"] == topic:
            continue
        mw = words(m["topic"].replace("-", " "))
        same_topic = m["topic"] == topic or (mw and iw and len(mw & iw) / len(mw | iw) >= 0.5)
        if not m["title"] and mw and mw <= (iw | tw):
            same_topic = True
        mt = words(m["title"])
        same_title = mt and tw and len(mt & tw) / len(mt | tw) >= 0.6
        shared = mt & tw
        reprise = len(shared) >= 3 and len(shared) / max(1, min(len(mt), len(tw))) >= 0.75
        if same_topic or same_title or reprise:
            when = f" {m['date']}" if m["date"] else ""
            vid = f" {m['video_id']}" if m["video_id"] else ""
            return f"copies '{m['title'] or m['topic']}' ({m['status']}{when}{vid})"
    return ""


if __name__ == "__main__":
    bad = 0
    for p in sorted((T / "queue").glob("*.json")):
        why = duplicate_of(topic_of(p.name), json.loads(p.read_text()).get("title", ""))
        if why:
            bad += 1; print(f"REFUSE {p.name}: {why}")
    print(f"{bad} queued scripts would be refused")
