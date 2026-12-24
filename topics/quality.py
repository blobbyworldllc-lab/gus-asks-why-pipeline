"""Pre-publish quality grade for a Gus Asks Why script, 0-100. Free: reads the script and the database, no API.

YouTube pays on engaged views: a Short counts once someone keeps watching past its first seconds
(blog.youtube, "engaged views explained"). So the grade weighs what holds a viewer early:
  hook      25  line 1 asks the question fast (the "?" within 16 words; within 22 = half)
  answer    20  the Short answers itself: no dodge, a "why" gets a reason word (same rule as answer_gate)
  length    15  45-75 spoken words (about 20-28 s); 35-85 = half
  captions  10  on-screen words short enough to read in a swipe (hook question <= 28 characters, answer <= 30)
  visual    15  the drawn hook and payoff show what is said (a shared content word with line 1 and line 3)
  novelty   15  title not close to a posted one (word overlap <= 40%; <= 60% = half)
topics/next.py skips a script under PASS (moves it to topics/rejected with the reason) and picks the next one.
Usage: python topics/quality.py topics/queue/01-x.json"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PASS = 70
STOP = set("a an the of to in on is are do does did you your why how what which can it its and or for with this that "
           "know so be at by from as was were they them their our we us".split())
DODGES = ("still argue", "no one knows", "nobody knows", "nobody is sure", "no one is sure", "is a mystery",
          "still a mystery", "still unknown", "scientists still", "we don't know", "we do not know", "nobody really knows")


def content(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]+", str(text).lower()) if len(w) > 2 and w not in STOP}


def posted_titles() -> list[str]:
    try:
        db = json.loads((ROOT / "topics" / "database.json").read_text()).get("scripts", [])
    except (OSError, ValueError):
        return []
    return [s.get("title", "") for s in db if s.get("video_id")]


def grade(spec: dict, posted: list[str] | None = None) -> dict:
    lines = [str(x) for x in spec.get("lines") or []]
    if len(lines) < 3:
        return {"score": 0, "parts": {}, "problems": ["needs 3 narration lines"]}
    parts, probs = {}, []
    first = lines[0]
    q = first.find("?")
    n_to_q = len(first[:q].split()) if q >= 0 else 99
    parts["hook"] = 25 if n_to_q <= 16 else 12 if n_to_q <= 22 else 0
    if parts["hook"] < 25:
        probs.append(f"hook: the question comes after {n_to_q} words (keep it within 16)")
    text = " ".join(lines).lower()
    dodge = any(d in text for d in DODGES)
    reason = re.search(r"\b(because|so|to|helps?|makes?|means|that's why|that is why|which is why|is why)\b",
                       " ".join(lines[1:]).lower())
    parts["answer"] = 0 if dodge or ("why" in first.lower() and not reason) else 20
    if not parts["answer"]:
        probs.append("answer: the Short does not state its answer")
    w = sum(len(x.split()) for x in lines)
    parts["length"] = 15 if 45 <= w <= 75 else 7 if 35 <= w <= 85 else 0
    if parts["length"] < 15:
        probs.append(f"length: {w} spoken words (best 45-75)")
    d = spec.get("draw") or {}
    hq = str((d.get("hook") or {}).get("question", ""))
    ans = str((d.get("payoff") or {}).get("answer", ""))
    parts["captions"] = 10 if d and len(hq) <= 28 and len(ans) <= 30 else 5 if not d else 0
    if d and parts["captions"] == 0:
        probs.append("captions: on-screen hook or answer too long to read in a swipe")
    if d:
        ok1, ok3 = bool(content(hq) & content(first)), bool(content(ans) & content(lines[2]))
        parts["visual"] = 15 if ok1 and ok3 else 7 if ok1 or ok3 else 0
        if parts["visual"] < 15:
            probs.append("visual: the drawn hook or answer doesn't show what is said")
    else:
        parts["visual"] = 10       # no draw plan yet: codeart/autoplan.py builds one from the narration itself
    tw = content(spec.get("title", ""))
    worst = max((len(tw & content(t)) / max(1, len(tw | content(t))) for t in (posted if posted is not None else posted_titles())),
                default=0)
    parts["novelty"] = 15 if worst <= 0.4 else 7 if worst <= 0.6 else 0
    if parts["novelty"] < 15:
        probs.append(f"novelty: title overlaps a posted one ({worst:.0%})")
    score = sum(parts.values())
    return {"score": score, "parts": parts, "problems": probs, "pass": score >= PASS}


if __name__ == "__main__":
    for p in sys.argv[1:]:
        print(p, json.dumps(grade(json.loads(Path(p).read_text()))))
