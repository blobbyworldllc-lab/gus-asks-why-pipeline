"""The fixed flow every Short goes through (owner 2026-12-28: "How are you going to carry all these learnings
into every video you generate ... Did I miss anything?"). Each stage is a gate; a Short that fails one stage
never reaches the next. topics/next.py runs stages 1-4 and 7 before building; the build (codeart/run.py) runs 5
and 6; shorts/daily/claude_inbox.py re-checks the gates before posting; stage 8 runs every day in
topics/refill.py. Pass mark for every scored stage: gates.PASS (8/10), every rubric line at least
gates.ITEM_MIN (7.5). Flowchart: AGENTS.md "The flow".

  1 topic        proven view potential (study + our own views), no repeats      reviewer line topic_potential
                                                                                 + ideas.duplicate_of / winner
  2 facts        verified what, number and how, each with its source saved       facts_ok() below + reviewer
                                                                                 lines what / number / how
  3 script       hook, build-up, reveal, twist, plain how-it-works, Gus lines,  reviewer lines (TOPIC_RUBRIC)
                 payoff, loop
  4 storyboard   every line has an acted visual on the drawn stage (look A)     storyboard_ok() + reviewer line
  5 voice/sound  natural voice, pacing, sound effects, no music, no swooshes,   codeart/run.py check()
                 no abrupt ending
  6 video        full acting, steady camera, no repeats, clean loop             steady.py + VIDEO_RUBRIC review
  7 title/frame0 keyword-first plain title, strong first frame                  title_ok() + reviewer line
  8 learn        after posting: predicted score vs real views                   topics/scorer_check.py
"""
from __future__ import annotations

import re

import gates

NUM = re.compile(r"\b(\d[\d,.]*|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|twenty|thirty|"
                 r"forty|fifty|sixty|hundred|thousand|million|billion|half)\b", re.I)


def facts_ok(spec: dict) -> list[str]:
    """Stage 2: at least one fact with a source link, and the script states a concrete number."""
    probs = []
    facts = [f for f in spec.get("facts") or [] if isinstance(f, dict) and f.get("claim")
             and str(f.get("source", "")).startswith("http")]
    if not facts:
        probs.append("no checked fact with a source link (facts: [{claim, source}])")
    if not any(NUM.search(line) for line in spec.get("lines", [])):
        probs.append("the script never says a concrete number (how far, how fast, how many)")
    return probs


def storyboard_ok(spec: dict) -> list[str]:
    """Stage 4: the Short is acted out on the drawn stage, with something happening in every part."""
    st = spec.get("stage")
    if not isinstance(st, dict):
        return ["no drawn stage (storyboard) yet"]
    parts = [st.get(k) for k in ("hook", "middle", "middle2", "middle3", "payoff") if isinstance(st.get(k), dict)]
    if not parts or any(not p.get("beats") for p in parts):
        return ["a stage part has no acted beats"]
    return []


def title_ok(spec: dict) -> list[str]:
    """Stage 7: a plain Why/How/What if question under 60 characters that names the subject (our 1K+ Shorts all
    had one; topics/winner.py holds the same rule), never 'Do you know'."""
    t = (spec.get("title") or "").strip()
    probs = []
    if not t:
        probs.append("no title")
    elif len(t) > 60:
        probs.append(f"title is {len(t)} characters (max 60)")
    elif t.lower().startswith(("do you know", "did you know")):
        probs.append("title starts with 'Do you know': start with Why/How")
    elif not (t.lower().startswith(("why ", "how ", "what if ")) and t.endswith("?")):
        probs.append("title must be one Why/How/What if question")
    return probs


def before_build(name: str, spec: dict, scores: dict | None = None) -> tuple[bool, str]:
    """Stages 2, 1+3+4 (reviewed together on the script), 4 (code), 7, then 6 (the video review of this exact
    script). Returns (ok, the first stage that blocks)."""
    scores = scores or gates.load()
    for stage, probs in (("2 facts", facts_ok(spec)), ("4 storyboard", storyboard_ok(spec)),
                         ("7 title", title_ok(spec))):
        if probs:
            return False, f"stage {stage}: " + "; ".join(probs)
    ok, why = gates.topic(name, scores, spec)
    if not ok:
        return False, "stages 1-4 (topic, facts, script, storyboard review): " + why
    ok, why = gates.video(spec, scores)
    if not ok:
        return False, "stage 6 (video review): " + why
    return True, "all stages passed"
