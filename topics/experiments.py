"""Self-testing for Gus Asks Why: every factor that could move views is tested on its own, automatically, at $0.

Runs inside the daily GitHub Actions build (called from topics/refill.py), no Claude.

Factors, each with its arms:
  slot    12:00 / 18:30            (observed: both slots post every day)
  length  short <=55 / medium 56-70 / long >70 spoken words
  hook    "do you know" question / direct question / fact first, then question   (the first line)
  title   why / how / do you know / what if / other                                (the title's pattern)
  topic   the subject from topics/rank.py (weird animal defenses, body, ships, ...); the queue's own rotation
          (rank.py weights) picks topics, and only a topic test overrides it
  voice   af_heart / af_bella      (Kokoro's two A-grade voices; written into the script as "narrator")

Score of a posted Short = topics/rank.py's score: views vs Shorts posted within 4 days x % watched vs the channel
median (1 until the analytics key allows it), public Shorts at least 2 days old.

Every day, for the next two Shorts:
  - exploit: each factor gets its best arm (highest median score, 2+ Shorts); an untested arm counts as best
    until it has 2 Shorts, so every arm gets tried.
  - test (about 1 in 5 Shorts): one factor at a time, rotating, gets its least-tried live arm. That keeps learning.
  - retire: an arm with 4+ Shorts scoring under 60% of the factor's best arm is never picked again.
  Scripts already in the queue are matched to those arms (best match moves to the front); the voice is set on
  the chosen script. Every pick is tagged in topics/experiment_tags.json.
View-drop alarm: median views of Shorts posted 2-8 days ago vs 9-15 days ago; down more than 30% -> alarm.
Results: topics/experiments.json and topics/EXPERIMENTS.md (rewritten daily). Usage: python topics/experiments.py"""
from __future__ import annotations

import datetime as dt
import json
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
T = ROOT / "topics"
sys.path.insert(0, str(T))
import rank  # noqa: E402

OUT, MD, TAGS = T / "experiments.json", T / "EXPERIMENTS.md", T / "experiment_tags.json"
VOICES = ["af_heart", "af_bella"]
DEFAULT_VOICE = "af_heart"
FACTORS = {
    "slot": ["12:00", "18:30"],
    "length": ["short", "medium", "long"],
    "hook": ["do you know question", "direct question", "fact first, then question"],
    "title": ["why", "how", "do you know", "what if", "other"],
    "topic": list(rank.SUBJECTS),
    "voice": VOICES,
}
OBSERVED = {"slot"}            # measured, not chosen
# arms a test may pick (the writer's rules allow these; "do you know" titles are banned by topics/refill.py)
TESTABLE = {"title": ["why", "how", "what if"]}
STYLE = {   # what topics/refill.py asks the writer for, so a test arm exists in the queue
    ("hook", "do you know question"): 'line 1 starts with "Do you know why/which/how ...?"',
    ("hook", "direct question"): 'line 1 IS the question, starting with Why or How, like "Why do wombats poop in cubes?"',
    ("hook", "fact first, then question"): 'line 1 opens with the weird fact as a short statement, then asks, like '
                                           '"Wombats poop perfect cubes. But why?"',
    ("length", "short"): "55 spoken words or fewer in total",
    ("length", "medium"): "56 to 70 spoken words in total",
    ("length", "long"): "71 to 85 spoken words in total",
    ("title", "why"): 'a title starting with "Why"', ("title", "how"): 'a title starting with "How"',
    ("title", "what if"): 'a title starting with "What if"',
}
TEST_EVERY, RETIRE_N, RETIRE_RATIO, MIN_N = 5, 4, 0.6, 2
DROP_ALARM = 0.30


def load(p: Path, default):
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return default


def strip_num(name: str) -> str:
    return re.sub(r"^\d+[a-z]?-", "", Path(name).stem)


def words(lines) -> int:
    return sum(len(str(x).split()) for x in lines or [])


def length_arm(n: int) -> str:
    return "short" if n <= 55 else "medium" if n <= 70 else "long"


def hook_arm(first: str) -> str:
    f = str(first).strip().lower()
    if f.startswith("do you know"):
        return "do you know question"
    if re.match(r"(why|how|what|when|where|which|who|can|do|does|is|are)\b", f):
        return "direct question"
    return "fact first, then question"


def title_arm(title: str) -> str:
    t = str(title).strip().lower()
    for arm, pat in (("what if", r"what if\b"), ("do you know", r"do you know\b"), ("why", r"why\b"), ("how", r"how\b")):
        if re.match(pat, t):
            return arm
    return "other"


def features(spec: dict, slot: str | None = None, voice: str | None = None) -> dict:
    subj = rank.refine((spec.get("subject") or rank.classify(spec.get("title", ""))).strip().lower(), spec.get("title", ""))
    f = {"length": length_arm(words(spec.get("lines"))), "hook": hook_arm((spec.get("lines") or [""])[0]),
         "title": title_arm(spec.get("title", "")), "topic": subj,
         "voice": voice or (spec.get("narrator") or {}).get("voice") or DEFAULT_VOICE}
    if slot:
        f["slot"] = slot
    return f


def rows(today: dt.date | None = None) -> list[dict]:
    """Every scored public Short with its factor arms."""
    stats = load(T / "stats.json", {})
    db = {s.get("video_id"): s for s in load(T / "database.json", {}).get("scripts", []) if s.get("video_id")}
    tags = load(TAGS, {})
    out = []
    for v in rank.score_videos(stats.get("videos", {}), today):
        s = db.get(v["id"])
        if s:
            tag = tags.get(strip_num(s.get("topic") or s.get("file", "")), {})
            f = features(s, s.get("slot"), tag.get("voice"))
        else:   # older Shorts have no saved script: only what the title shows
            f = {"title": title_arm(v["title"]), "topic": v.get("subject") or rank.refine(rank.classify(v["title"]), v["title"])}
        out.append({"id": v["id"], "title": v["title"], "published": v["published"], "views": v["views"],
                    "score": v["score"], "features": f})
    return out


def arm_table(rs: list[dict]) -> dict:
    tab = {}
    for f, arms in FACTORS.items():
        tab[f] = {}
        for a in arms + sorted({r["features"].get(f) for r in rs if r["features"].get(f)} - set(arms)):
            sc = [r["score"] for r in rs if r["features"].get(f) == a]
            tab[f][a] = {"n": len(sc), "median": round(statistics.median(sc), 3) if sc else None}
        tested = [x for x in tab[f].values() if x["n"] >= MIN_N]
        best = max((x["median"] for x in tested), default=None)
        for a, x in tab[f].items():
            x["status"] = ("retired" if best and x["n"] >= RETIRE_N and x["median"] < RETIRE_RATIO * best
                           else "untested" if x["n"] == 0 else "testing" if x["n"] < MIN_N
                           else "best" if x["median"] == best else "live")
    return tab


def plan(tab: dict, posted: int, k: int = 2) -> list[dict]:
    """Target arms for the next k Shorts. Short number posted+i is a test Short every TEST_EVERY."""
    chosen = [f for f in FACTORS if f not in OBSERVED]
    out = []
    for i in range(k):
        n = posted + i
        test = n % TEST_EVERY == TEST_EVERY - 1
        test_factor = chosen[(n // TEST_EVERY) % len(chosen)] if test else None
        want = {}
        for f in chosen:
            live = {a: x for a, x in tab[f].items() if x["status"] != "retired" and a in FACTORS[f]}
            if not live:
                want[f] = FACTORS[f][0]
                continue
            tested = [a for a in live if live[a]["n"] >= MIN_N]
            # exploit: the best tested arm; with none tested yet, the arm used most so far (today's style)
            best = (max(tested, key=lambda a: live[a]["median"]) if tested
                    else max(live, key=lambda a: (live[a]["n"], -FACTORS[f].index(a))))
            if f == "topic" and f != test_factor:
                continue       # topics already take turns by rank.py's weights (topics/rotate.py); only tests pick one
            if f == test_factor:   # test: the least-tried other arm the pipeline can make
                others = [a for a in live if a != best and a in TESTABLE.get(f, FACTORS[f])] or [best]
                want[f] = min(others, key=lambda a: (live[a]["n"], FACTORS[f].index(a)))
            else:
                want[f] = best
        out.append({"short": n + 1, "test_factor": test_factor, "want": want})
    return out


def writer_hint() -> str:
    """One line for topics/refill.py's writer prompt: the style the next test needs, so the queue has it."""
    for t in load(OUT, {}).get("next", []):
        f = t.get("test_factor")
        style = STYLE.get((f, t.get("want", {}).get(f))) if f else None
        if style:
            return f"For a style test, write 2 of these scripts with {style}. All other rules still apply."
    return ""


def match(spec: dict, want: dict) -> int:
    f = features(spec)
    weight = {"topic": 3, "length": 2, "hook": 2, "title": 1}
    base = sum(w for k, w in weight.items() if f.get(k) == want.get(k))
    try:   # what our own numbers reward or skip (topics/learn.py): favored scripts post first
        import learn
        return base + learn.bonus(spec)
    except Exception:                                          # noqa: BLE001
        return base


def apply(targets: list[dict]) -> list[str]:
    """Move the best-matching queued scripts to the front (00a-, 00b-) and set their voice. Returns their names."""
    q = T / "queue"
    files = sorted(q.glob("*.json"))
    tags, picked = load(TAGS, {}), []
    for slot_i, t in enumerate(targets):
        left = [p for p in files if strip_num(p.name) not in picked]
        if not left:
            break
        best = max(left, key=lambda p: (match(load(p, {}), t["want"]), -files.index(p)))
        spec = load(best, {})
        spec["narrator"] = {"tts": "kokoro", "voice": t["want"]["voice"]}
        name = strip_num(best.name)
        dst = q / f"00{'ab'[slot_i] if slot_i < 2 else 'z'}-{name}.json"
        dst.write_text(json.dumps(spec, indent=1, ensure_ascii=False) + "\n")
        if dst != best:
            best.unlink()
        tags[name] = {"voice": t["want"]["voice"], "want": t["want"], "test_factor": t["test_factor"],
                      "matched": match(spec, t["want"]), "on": dt.date.today().isoformat()}
        picked.append(name)
    TAGS.write_text(json.dumps(tags, indent=1, ensure_ascii=False) + "\n")
    return picked


def alarm(today: dt.date | None = None) -> dict:
    today = today or dt.date.today()
    vids = [v for v in load(T / "stats.json", {}).get("videos", {}).values()
            if v.get("privacy") == "public" and not str(v.get("title", "")).upper().startswith("PREVIEW")]
    age = lambda v: (today - dt.date.fromisoformat(v["published"])).days
    now = [v["views"] for v in vids if 2 <= age(v) <= 8]
    before = [v["views"] for v in vids if 9 <= age(v) <= 15]
    if len(now) < 3 or len(before) < 3:
        return {"state": "not enough Shorts yet", "last7": len(now), "prior7": len(before)}
    m1, m0 = statistics.median(now), statistics.median(before)
    drop = 1 - m1 / m0 if m0 else 0
    return {"state": "ALARM: views down" if drop > DROP_ALARM else "ok", "median_last7": m1, "median_prior7": m0,
            "change_pct": round(-100 * drop, 1)}


def report(tab: dict, targets: list[dict], al: dict, picked: list[str], n_rows: int) -> None:
    OUT.write_text(json.dumps({"updated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%MZ"),
                               "scored_shorts": n_rows, "alarm": al, "factors": tab, "next": targets,
                               "picked": picked}, indent=1, ensure_ascii=False) + "\n")
    md = [f"# Gus Asks Why experiments (updated {dt.date.today().isoformat()}, written by topics/experiments.py)", "",
          f"View check: **{al['state']}**" + (f" (median views last 7 days {al.get('median_last7')}, prior 7 days "
                                              f"{al.get('median_prior7')}, {al.get('change_pct')}%)" if "change_pct" in al else ""),
          f"Scored Shorts: {n_rows}. Retention: {load(T / 'stats.json', {}).get('retention', 'not pulled')}", ""]
    for f, arms in tab.items():
        md += [f"## {f}", "| arm | Shorts | median score | status |", "|---|---|---|---|"]
        md += [f"| {a} | {x['n']} | {x['median'] if x['median'] is not None else '-'} | {x['status']} |" for a, x in arms.items()]
        md.append("")
    md += ["## Next Shorts"] + [f"- Short {t['short']}: {'TEST ' + t['test_factor'] if t['test_factor'] else 'best arms'}"
                                f" -> {', '.join(f'{k}={v}' for k, v in t['want'].items())}" for t in targets]
    if picked:
        md.append(f"- Queued first: {', '.join(picked)}")
    MD.write_text("\n".join(md) + "\n")


def main() -> dict:
    rs = rows()
    tab = arm_table(rs)
    posted = len([s for s in load(T / "database.json", {}).get("scripts", []) if s.get("video_id")])
    targets = plan(tab, posted)
    picked = apply(targets)
    al = alarm()
    report(tab, targets, al, picked, len(rs))
    if al["state"].startswith("ALARM"):
        print(f"::warning title=Gus Asks Why views down::{al['change_pct']}% median views vs the week before "
              "(see topics/EXPERIMENTS.md)")
    print("experiments:", "; ".join(f"Short {t['short']} {'TEST ' + t['test_factor'] if t['test_factor'] else 'best'}"
                                    for t in targets), "| picked", picked, "| views", al["state"])
    return {"factors": tab, "next": targets, "alarm": al}


if __name__ == "__main__":
    main()
