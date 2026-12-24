"""Rank Gus Asks Why topic types (subjects) by views x retention. Free: reads files, no API, no Claude.

Score of one public Short (at least 2 days old):
  views relative to Shorts posted within 4 days of it (so the channel's own ups and downs and a
  video's age don't decide it), times its average % watched relative to the channel median
  (left at 1 when retention isn't pulled yet).
Score of a subject = median of its Shorts' scores. Then:
  winner  2+ Shorts, score >= 1.2   -> weight 3 (more new scripts, earlier in the queue)
  loser   3+ Shorts, score <  0.75  -> weight 0 (no new scripts; queued ones set aside while 10+ others wait)
  testing anything else             -> weight 1 (untested subjects still get tried)
Writes topics/ranking.json. Usage: python topics/rank.py"""
import datetime as dt, json, re, statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
T = ROOT / "topics"
OUT = T / "ranking.json"
SUBJECTS = ["weird animal defenses", "animals", "space", "food", "body", "history", "inventions", "places", "everyday things", "ships", "what if"]
WIN, LOSE, MIN_WIN_N, MIN_LOSE_N = 1.2, 0.75, 2, 3
# older Shorts have no subject saved: sort them by words in the title (first match wins)
KEYWORDS = [
    ("what if", r"\bwhat if\b|\bwhat would happen\b"),
    ("animals", r"\bwombats?|\bflamingos?|\bsnakes?|\brattlesnake|\btoads?|\bfrogs?|\bbeetle|\bchameleon|\bstarfish|\bants?\b"
                r"|\bmoles?\b|\bwater bears?|\bsloths?|\bshrimp|\banimal|\bbirds?\b|\bfish|\bcats?\b|\bdogs?\b|\bshark|\bowls?\b|\bbees?\b"
                r"|\bspider|\boctopus|\bwhale|\belephant|\bgiraffe|\bpenguin|\bbats?\b|\bsquid|\bcrab"),
    ("ships", r"\bships?\b|\bboats?\b|\bsail|\bport and starboard\b|\banchor|\bsubmarine|\blighthouse"),
    ("food", r"\bfood|\bpopcorn|\bonions?\b|\bhoney|\bbread|\bcheese|\bmicrowave|\bfruit|\bcandy|\bchocolate|\bpizza"),
    ("places", r"\bparis|\beiffel|\bgolden gate|\bstatue of liberty|\byellowstone|\bold faithful|\bpetrified|\bcrater lake"
               r"|\bhawaii|\bdeath valley|\buluru|\bocean\b|\blake\b|\bcave|\bdesert|\bvolcano|\bisland|\bnorth carolina|\bforest"),
    ("space", r"\bspace\b|\bastronaut|\bmoon\b|\bsun\b|\bstars?\b|\bplanets?\b|\bsolar\b|\bmars\b|\bgalax|\bcomet|\borbit"),
    ("body", r"\byour\b|\bfingers?\b|\bstomach|\byawn|\bears?\b|\bfeet\b|\bfever|\bshiver|\bcarsick|\bpaper cuts?\b"
             r"|\bbrain\b|\bhiccup|\bsneez|\bteeth|\bblood\b|\bskin\b|\btwitch|\bsick\b|\bcry\b"),
    ("inventions", r"\binvent|\broller coasters?\b|\bairplane|\bgolf balls?\b|\bvelcro|\bmachine|\bengine|\brobot|\bcomputer"),
    ("history", r"\bhistory|\bancient|\bsay hello\b|\bwhy do we say\b|\bpentagon|\bkings?\b|\bcastle|\bpyramid"),
    ("everyday things", r"\blightning|\bhail|\bclouds?\b|\bfog\b|\bquicksand|\bglow|\brain\b|\bsnow|\bwind\b|\bschool bus"
                        r"|\bpencil|\bmirror|\bice\b|\bbubbles?"),
]


# An animal Short whose hook is a strange way it attacks, escapes or defends itself (spray, guts, punch, throw up,
# venom, poop cubes...). Split from "animals" on 2026-12-24: these got 375-1,372 views while other animal facts
# sat lower, so they are ranked (and written) as their own subject.
DEFENSE = re.compile(r"\bshoots?\b|\bspray|\bguts\b|\bthrow up|\bvomit|\bpunch|\bvenom|\bpoison|\bsting|\bsquirt"
                     r"|\bslime|\bshocks?\b|\belectric|\bzaps?\b|\bsquirts? ink|\bplay(s|ing)? dead|\bexplod|\bescape|\bdefen|\bmiss(es)? this|\bpoop in cubes|\bstinks?\b")


def refine(subject: str, title: str) -> str:
    if subject == "animals" and DEFENSE.search(title.lower()):
        return "weird animal defenses"
    return subject


def classify(title: str) -> str:
    t = title.lower()
    for subject, pat in KEYWORDS:
        if re.search(pat, t):
            return refine(subject, title)
    return "other"


def load(p: Path) -> dict:
    try:
        return json.loads(p.read_text())
    except Exception:
        return {}


def subject_of_videos() -> dict:
    """video_id -> subject saved with its script (topics/database.json), if any."""
    out = {}
    for s in load(T / "database.json").get("scripts", []):
        if s.get("video_id") and s.get("subject"):
            out[s["video_id"]] = s["subject"].strip().lower()
    return out


def score_videos(videos: dict, today: dt.date | None = None) -> list[dict]:
    today = today or dt.date.today()
    saved = subject_of_videos()
    pub = [dict(v, id=k) for k, v in videos.items()
           if v.get("privacy") == "public" and not v.get("title", "").upper().startswith("PREVIEW")
           and (today - dt.date.fromisoformat(v["published"])).days >= 2]
    if not pub:
        return []
    all_views = statistics.median(v["views"] for v in pub) or 1
    pcts = [v["avg_view_pct"] for v in pub if v.get("avg_view_pct")]
    med_pct = statistics.median(pcts) if pcts else None
    spv = [v["subs_gained"] / max(v["views"], 1) for v in pub if "subs_gained" in v]
    med_spv = statistics.median(spv) if spv and statistics.median(spv) > 0 else None
    for v in pub:
        d = dt.date.fromisoformat(v["published"])
        near = [w["views"] for w in pub if w["id"] != v["id"]
                and abs((dt.date.fromisoformat(w["published"]) - d).days) <= 4]
        base = statistics.median(near) if len(near) >= 3 else all_views
        v["rel_views"] = round(v["views"] / max(base, 1), 3)
        v["rel_retention"] = round(v["avg_view_pct"] / med_pct, 3) if med_pct and v.get("avg_view_pct") else 1.0
        # subscribers gained per 1,000 views vs the channel median (revenue engine: subscribers unlock the Partner
        # Program); 1 until the analytics key allows it, kept between 0.5 and 2 so one lucky Short can't decide
        v["rel_subs"] = (round(min(2.0, max(0.5, (v["subs_gained"] / max(v["views"], 1)) / med_spv)), 3)
                         if med_spv and "subs_gained" in v else 1.0)
        v["score"] = round(v["rel_views"] * v["rel_retention"] * v["rel_subs"], 3)
        v["subject"] = refine(saved.get(v["id"]) or classify(v["title"]), v["title"])
    return pub


def rank(videos: dict, today: dt.date | None = None) -> dict:
    scored = score_videos(videos, today)
    subjects = {}
    for s in SUBJECTS + sorted({v["subject"] for v in scored} - set(SUBJECTS)):
        mine = [v for v in scored if v["subject"] == s]
        n = len(mine)
        idx = round(statistics.median(v["score"] for v in mine), 2) if mine else None
        if n >= MIN_WIN_N and idx >= WIN:
            status, weight = "winner", 3
        elif n >= MIN_LOSE_N and idx < LOSE:
            status, weight = "loser", 0
        else:
            status, weight = ("untested" if n == 0 else "testing"), 1
        best = max(mine, key=lambda v: v["score"]) if mine else None
        subjects[s] = {"n": n, "score": idx, "status": status, "weight": weight,
                       "views": sum(v["views"] for v in mine),
                       "avg_view_pct": round(statistics.median([v["avg_view_pct"] for v in mine if v.get("avg_view_pct")]), 1)
                       if any(v.get("avg_view_pct") for v in mine) else None,
                       "best": best["title"] if best else ""}
    if "other" in subjects:   # titles the word list can't place: never steer the queue by them
        subjects["other"].update(status="unplaced", weight=0)
    # never drop so much that fewer than 3 subjects are left to write
    live = [s for s in SUBJECTS if subjects[s]["weight"] > 0]
    for s in sorted((s for s in SUBJECTS if subjects[s]["weight"] == 0), key=lambda s: -(subjects[s]["score"] or 0)):
        if len(live) >= 3:
            break
        subjects[s].update(status="testing", weight=1); live.append(s)
    return {"subjects": subjects,
            "videos": {v["id"]: {k: v[k] for k in ("title", "subject", "views", "rel_views", "rel_retention", "score")}
                       for v in sorted(scored, key=lambda v: -v["score"])}}


def weights() -> dict:
    """subject -> weight from topics/ranking.json (1 for every subject if there is no ranking yet)."""
    r = load(OUT).get("subjects", {})
    return {s: r.get(s, {}).get("weight", 1) for s in SUBJECTS}


def scores() -> dict:
    """subject -> score from topics/ranking.json (None when untested)."""
    return {s: v.get("score") for s, v in load(OUT).get("subjects", {}).items()}


def main() -> dict:
    stats = load(T / "stats.json")
    out = rank(stats.get("videos", {}))
    out = {"checked": stats.get("checked", ""), "retention": stats.get("retention", "not pulled"),
           "method": "views vs Shorts posted within 4 days x avg % watched vs channel median; "
                     f"winner {MIN_WIN_N}+ Shorts and score >= {WIN}, loser {MIN_LOSE_N}+ and < {LOSE}", **out}
    OUT.write_text(json.dumps(out, indent=1) + "\n")
    print("ranking:", ", ".join(f"{s} {v['status']} ({v['n']}, {v['score']})" for s, v in out["subjects"].items()))
    return out


if __name__ == "__main__":
    main()
