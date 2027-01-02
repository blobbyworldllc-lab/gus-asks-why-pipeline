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
           "for and or your you all just at by with this that does did can could would really "
           "was were has have had been they them their there than then much more most very".split())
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


# Words that say nothing about a concept (packaging, hashtags, the question form).
CONCEPT_STOP = set("new every day shorts short science fact facts animal animals full film wild weapon weapons "
                   "channel our why how what one get make makes made like really actually".split())


def core_words(title: str, desc: str = "", lines: list | None = None) -> set[str]:
    """A video's concept: its question plus the first sentence that answers it (owner 2027-01-02: "check all
    the existing videos. Make sure you're not posting duplicate ones" - the idea, not just the title)."""
    first = re.split(r"(?<=[.!?])\s|\n", (desc or "").strip())[0] if desc else ""
    first = "" if first.strip().rstrip("?!.").lower() == (title or "").strip().rstrip("?!.").lower() else first
    hook = str(lines[0]) if lines else ""
    return {w for w in words(f"{title} {first} {hook}") if w not in CONCEPT_STOP and not w.isdigit()}


def _script_index() -> dict:
    """title (lower) -> (description, lines), from every script the pipeline wrote."""
    idx = {}
    db = T / "database.json"
    if db.exists():
        for sc in json.loads(db.read_text()).get("scripts", []):
            if sc.get("title"):
                idx.setdefault(sc["title"].strip().lower(), (sc.get("description", ""), sc.get("lines") or []))
    for d in ("used", "queue", "reserve"):
        for p in sorted((T / d).glob("*.json")):
            try:
                sp = json.loads(p.read_text())
            except ValueError:
                continue
            if isinstance(sp, dict) and sp.get("title"):
                idx[sp["title"].strip().lower()] = (sp.get("description", ""), sp.get("lines") or [])
    return idx


def long_ids() -> set[str]:
    """Video ids of posted long videos (inbox/done-long-<film>.json)."""
    out = set()
    for p in (ROOT / "inbox").glob("done-long-*.json"):
        try:
            out.add(json.loads(p.read_text()).get("video_id", ""))
        except ValueError:
            continue
    return out - {""}


def topic_of(name: str) -> str:
    stem = Path(name).stem
    m = re.match(r"\d{4}-\d{2}-\d{2}-\d{4}-(.*)", stem)
    stem = m.group(1) if m else stem
    stem = re.sub(r"^\d+[a-z]?-", "", stem)
    return re.sub(r"^((dead|setaside|short)-)+", "", stem)     # reserve file prefixes are not part of the idea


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
    idx, longs = _script_index(), long_ids()
    stats_desc = {}
    if stats_p.exists():
        stats_desc = {vid: ev.get("description", "") for vid, ev in
                      (json.loads(stats_p.read_text()).get("videos") or {}).items()}
    for m in out:
        desc, lines = idx.get(m["title"].strip().lower(), ("", []))
        m["core"] = sorted(core_words(m["title"], stats_desc.get(m["video_id"]) or desc, lines))
        m["kind"] = "long" if m["video_id"] in longs else "short"
    return out


def title_df(against: list[dict], extra: list[str] = ()) -> dict:
    """How many different titles each word is in (the channel, the queue and the candidate)."""
    df = {}
    for t in {m["title"].strip().lower() for m in against if m.get("title")} | {x.strip().lower() for x in extra}:
        for w in words(t):
            df[w] = df.get(w, 0) + 1
    return df


def subject(title: str, df: dict) -> set[str]:
    """The title's subject: its rarest concept words (skunk, eel, Uluru), not the question form (change, color)."""
    ws = [w for w in words(title) if w not in CONCEPT_STOP]
    if not ws:
        return set()
    low = min(df.get(w, 1) for w in ws)
    return {w for w in ws if df.get(w, 1) == low}


def same_concept(a: set[str], b: set[str], subj: set[str]) -> bool:
    """Same subject and the same question: they share a subject word and at least two concept words, which make up
    more than half of the smaller concept. An octopus's three hearts and its ink share only "octopus"; Uluru and a
    chameleon both "change color" but share no subject."""
    shared = a & b
    return bool(shared & subj) and len(shared) >= 2 and len(shared) / max(1, min(len(a), len(b))) > 0.5


def duplicate_of(topic: str, title: str, against: list[dict] | None = None,
                 exclude_video_ids: set[str] | None = None, spec: dict | None = None) -> str:
    """'' if new; otherwise a short reason naming the earlier video it copies.
    exclude_video_ids: the one video a swap replaces; every other copy still blocks.
    spec: the script, so its concept (question plus answer) is compared, not only its title. A Short cut from a
    posted film (spec film_cut) is not a copy of that film, but it is a copy of a Short of the same chapter."""
    tw, iw = words(title), words(topic.replace("-", " "))
    against = made() if against is None else against
    spec = spec or {}
    cw = core_words(title, spec.get("description", ""), spec.get("lines"))
    df = title_df(against, [title])
    mine = subject(title, df)
    for m in against:
        if exclude_video_ids and m.get("video_id") in exclude_video_ids:
            continue
        if spec.get("film_cut") and m.get("kind") == "long":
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
        mc = set(m.get("core") or core_words(m["title"]))
        concept = bool(m["title"]) and same_concept(cw, mc, mine | subject(m["title"], df))
        if same_topic or same_title or reprise or concept:
            when = f" {m['date']}" if m["date"] else ""
            vid = f" {m['video_id']}" if m["video_id"] else ""
            return f"copies '{m['title'] or m['topic']}' ({m['status']}{when}{vid})"
    return ""


def long_duplicates(slug: str, title: str, chapters: list[dict]) -> list[str]:
    """A long video may not repeat another long video: not its question, and not one of its chapters (each
    chapter's concept against every chapter of every other posted film). Chapters repeating the channel's own
    Shorts are the format of a compilation and are allowed."""
    films = []
    for rec in sorted((ROOT / "inbox").glob("done-long-*.json")):
        other = rec.stem[len("done-long-"):]
        if other == slug:
            continue
        r = json.loads(rec.read_text())
        chs = []
        for ch in sorted((T / "compilations" / other / "chapters").glob("*.json")):
            c = json.loads(ch.read_text())
            chs.append({"title": c.get("title", ""), "core": core_words(c.get("title", ""), "", c.get("lines"))})
        films.append((other, r.get("title", ""), r.get("video_id", ""), chs))
    pool = [{"title": t} for _, t, _, _ in films] + [c for *_, chs in films for c in chs] + \
           [{"title": c.get("title", "")} for c in chapters] + [{"title": title}]
    df = title_df(pool)
    out = []
    for other, ot, vid, chs in films:
        if same_concept(core_words(title), core_words(ot), subject(title, df) | subject(ot, df)) or \
                words(title) == words(ot):
            out.append(f"the long video repeats '{ot}' ({vid})")
        for c in chapters:
            cc = core_words(c.get("title", ""), "", c.get("lines"))
            for o in chs:
                if same_concept(cc, o["core"], subject(c.get("title", ""), df) | subject(o["title"], df)):
                    out.append(f"chapter '{c.get('title')}' repeats '{o['title']}' from {ot} ({vid})")
    return out


def channel_duplicates(against: list[dict] | None = None) -> list[tuple[dict, dict]]:
    """Pairs of different uploads on the channel with the same concept (public, private, scheduled)."""
    vids = [m for m in (made() if against is None else against) if m.get("video_id") and m.get("title")]
    df = title_df(vids)
    out = []
    for i, a in enumerate(vids):
        for b in vids[i + 1:]:
            if a["video_id"] == b["video_id"] or "long" in (a.get("kind"), b.get("kind")):
                continue
            if same_concept(set(a["core"]), set(b["core"]), subject(a["title"], df) | subject(b["title"], df)) or \
                    a["title"].strip().lower() == b["title"].strip().lower():
                out.append((a, b))
    return out


def queue_duplicates() -> list[tuple[str, str]]:
    """Queued or reserve scripts that copy a made video or another queued script."""
    out, seen, base = [], [], made()
    for d in ("queue", "reserve"):
        for p in sorted((T / d).glob("*.json")):
            sp = json.loads(p.read_text())
            if not isinstance(sp, dict) or not sp.get("title"):
                continue
            why = duplicate_of(topic_of(p.name), sp["title"], against=base + seen, spec=sp)
            if why:
                out.append((f"{d}/{p.name}", why))
            seen.append({"topic": topic_of(p.name), "title": sp["title"], "status": f"in {d}", "date": "",
                         "video_id": "", "redo": "",
                         "core": sorted(core_words(sp["title"], sp.get("description", ""), sp.get("lines"))),
                         "kind": "short"})
    return out


if __name__ == "__main__":
    dq = queue_duplicates()
    for name, why in dq:
        print(f"REFUSE {name}: {why}")
    print(f"{len(dq)} queued or reserve scripts would be refused")
    for a, b in channel_duplicates():
        print(f"ON CHANNEL: {a['video_id']} ({a['status']}) '{a['title']}' = {b['video_id']} ({b['status']}) '{b['title']}'")
