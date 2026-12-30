"""Universal template (channel factory). The fixed story flow every Short and long video goes through, shared with Gus Asks Why (topics/flow.py there;
owner 2026-12-30: "Is it not a universal rule? ... make sure it's perfectly aligned"). Keep the two in step.

  1 topic        proven view potential, no repeats                      reviewer line topic_potential
  2 facts        what, number and how, each with a source link          facts_ok() + reviewer lines what/number/how
  3 script       the story shape (story_ok): question -> tension ->     story_ok() + TOPIC_RUBRIC (blind cold_open)
                 how, step by step -> aha -> payoff that closes the loop
  4 storyboard   every line acted on the drawn place, place readable     storyboard_ok() + lines storyboard, place
  5 voice/sound  natural voice, no music, no abrupt ending              make_short qc
  6 video        acting, steady camera (steady.py), no repeats, loop    VIDEO_RUBRIC review
  7 title        a plain Why/How/What question under 60 characters      title_ok()
  8 learn        after posting: predicted score vs real views           stats.py (daily)

Owner's story rule (2026-12-30, Unseen Ledger): "How should it explain? ... And then here is the aha idea behind
it. It should build up correctly, cohesively." No quote dumps, no names without saying who they are, no lists of
numbers, no dangling last line ("remember:").
"""
from __future__ import annotations

import re

import gates

NUM = re.compile(r"\b(\d[\d,.]*|one|two|three|four|five|six|seven|eight|nine|ten|half|hundred|thousand|million|"
                 r"billion)\b", re.I)
BEATS = ("question", "tension", "how", "aha", "number", "payoff")
ACTS = ("pick", "strike", "stack", "crown", "coins", "xmark")      # acted once per Short (never shown twice)


def facts_ok(spec: dict) -> list[str]:
    probs = []
    facts = [f for f in spec.get("facts") or [] if isinstance(f, dict) and f.get("claim")
             and str(f.get("source", "")).startswith("http")]
    if not facts:
        probs.append("no checked fact with a source link (facts: [{claim, source}])")
    if not any(NUM.search(ln) for ln in gates.lines_of(spec)):
        probs.append("the script never says a concrete number")
    return probs


def story_ok(spec: dict) -> list[str]:
    """spec["story"] maps each beat to the script line (0-based, counted across scenes) that carries it."""
    st, lines = spec.get("story"), gates.lines_of(spec)
    n = len(lines)
    if not isinstance(st, dict):
        return ["no story map (story: question, tension, how, aha, number, payoff, loop)"]
    probs = [f"story beat {k!r} missing" for k in BEATS if k not in st]
    if probs:
        return probs

    def idx(k):
        v = st[k]
        vs = v if isinstance(v, list) else [v]
        if not vs or not all(isinstance(x, int) and 0 <= x < n for x in vs):
            probs.append(f"story beat {k!r} must point to script lines 0..{n - 1}")
            return [0]
        return vs
    q, ten, how, aha, num, pay = (idx(k) for k in BEATS)
    if probs:
        return probs
    if q[0] > 1 or "?" not in lines[q[0]]:
        probs.append("question: ask it in line 0 or 1, with a '?'")
    if min(ten) <= q[0]:
        probs.append("tension comes after the question")
    if min(how) <= max(ten):
        probs.append("how comes after the tension, built step by step")
    if aha[0] <= min(how):
        probs.append("aha comes after the how starts")
    if n - 1 in how or n - 1 in aha:
        probs.append("the last line is the payoff, not the how or aha")
    if pay != [n - 1]:
        probs.append("payoff must be the last line")
    last = lines[-1].strip()
    if last.endswith((":", ",")) or re.search(r"\bremember\W*$", last, re.I):
        probs.append("the last line dangles: end on the answer")
    facts = " ".join(str(f.get("claim", "")) for f in spec.get("facts") or [] if isinstance(f, dict))
    digits = re.findall(r"\d[\d,.]*", lines[num[0]])
    if not digits:
        probs.append("number: that line has no number written in digits")
    elif not any(d.rstrip(".,").replace(",", "") in facts.replace(",", "") for d in digits):
        probs.append(f"number: {digits[0]} is not in any checked fact's claim")
    if st.get("loop") is not True:
        probs.append("loop must be true (the payoff leads back into the first frame)")
    return probs


def storyboard_ok(spec: dict) -> list[str]:
    probs = []
    seen = set()
    for i, sc in enumerate(spec.get("scenes") or []):
        acts = [b for b in sc.get("beats") or [] if (b.get("do") or b.get("kind")) not in ("cam", "note")]
        if not acts:
            probs.append(f"scene {i + 1} has no acted beat")
        for b in acts:
            key = (b.get("do"), b.get("who") or b.get("id"))
            if b.get("do") in ACTS:
                if key in seen:
                    probs.append(f"scene {i + 1}: {key[0]} by {key[1]} again (never show an action twice)")
                seen.add(key)
    if not (spec.get("world") or {}).get("place"):
        probs.append('world.place missing: name the real place it must look like (e.g. "warehouse club")')
    return probs


def title_ok(spec: dict) -> list[str]:
    t = (spec.get("title") or "").strip()
    if not t:
        return ["no title"]
    if len(t) > 60:
        return [f"title is {len(t)} characters (max 60)"]
    if t.lower().startswith(("do you know", "did you know")):
        return ["title starts with 'Do you know': start with Why/How"]
    if not (t.lower().startswith(("why ", "how ", "what ")) and t.endswith("?")):
        return ["title must be one plain Why/How/What question ending in '?' (no emoji, no hashtags)"]
    return []


def structure(spec: dict) -> list[str]:
    """Stages 2, 3, 4 and 7, the parts code can check."""
    out = []
    for stage, probs in (("2 facts", facts_ok(spec)), ("3 story", story_ok(spec)),
                         ("4 storyboard", storyboard_ok(spec)), ("7 title", title_ok(spec))):
        out += [f"stage {stage}: {p}" for p in probs]
    return out


def before_build(spec: dict, scores: dict | None = None) -> tuple[bool, str]:
    probs = structure(spec)
    if probs:
        return False, "; ".join(probs)
    ok, why = gates.topic(spec, scores)
    if not ok:
        return False, "gate 1 (script review): " + why
    ok, why = gates.video(spec, scores)
    if not ok:
        return False, "gate 2 (video review): " + why
    return True, "all stages passed"
