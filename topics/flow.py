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
  3 script       the story template (story_ok below: setup with the character  story_ok() + reviewer lines
                 named, the question, build-up, ONE key action, reveal, checked (TOPIC_RUBRIC, incl. the
                 number, payoff, loop back to the start); plain how-it-works     blind cold_open test)
  4 storyboard   every line has an acted visual on the drawn stage (look A)     storyboard_ok() + reviewer line
  5 voice/sound  natural voice, pacing, sound effects, no music, no swooshes,   codeart/run.py check()
                 no abrupt ending
  6 video        full acting, steady camera, no repeats, clean loop             steady.py + VIDEO_RUBRIC review
  7 title/frame0 keyword-first plain title, strong first frame                  title_ok() + reviewer line
  8 learn        after posting: predicted score vs real views                   topics/scorer_check.py
"""
from __future__ import annotations

import json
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


STORY_BEATS = ("setup", "problem", "build_up", "key_action", "reveal", "number", "payoff", "loop")
# Where each script line plays on the drawn stage (the same order as codeart/run.py stage_scenes).
PARTS = ("hook", "middle", "middle2", "middle3", "payoff")
KEY_ACTIONS = ("shoot", "kick", "swallow", "spit", "blast", "zap", "lunge", "bite", "spray")  # = stage.KEY_ACTIONS


def _part_of(i: int, n: int) -> str:
    return "hook" if i == 0 else "payoff" if i == n - 1 else PARTS[i]


def story_ok(spec: dict) -> list[str]:
    """Stage 3, the story template every script fills (owner 2026-12-28: "how can we make sure this is baked
    into every video? ... you keep missing something or the other"; on the hagfish: "the second video needs the
    plot intro"). spec["story"] maps each beat to the script line (0-based) that carries it:
      setup       line 0: who/where, the character NAMED (and tagged on screen in the hook) with one checked trait
      problem     line 0 or 1: the question the Short answers (a "?" in that line)
      build_up    line(s) showing how it works (the mechanism), never the last line
      key_action  the line where the key action first happens (shoot, bite, ...), in that line's scene and
                  never in the first line (set the character up first); no key action is acted twice
      reveal      the line that gives the answer
      number      the line saying the checked number (a digit that also appears in a fact's claim)
      payoff      the last line
      loop        true: the payoff scene ends by resetting the stage (a character comes back, or the threat leaves),
                  so the last frame leads into frame 0
    A missing or wrong beat blocks the build."""
    st, lines = spec.get("story"), spec.get("lines") or []
    n = len(lines)
    if not isinstance(st, dict):
        return ["no story template (story: setup, problem, build_up, key_action, reveal, number, payoff, loop)"]
    probs = [f"story beat {k!r} missing" for k in STORY_BEATS if k not in st]
    if probs:
        return probs

    def idx(k):
        v = st[k]
        vs = v if isinstance(v, list) else [v]
        if not vs or not all(isinstance(x, int) and 0 <= x < n for x in vs):
            probs.append(f"story beat {k!r} must point to script lines 0..{n - 1}")
            return []
        return vs
    setup, problem, build, key, reveal, number, payoff = (idx(k) for k in STORY_BEATS[:7])
    if probs:
        return probs
    stage = spec.get("stage") if isinstance(spec.get("stage"), dict) else {}
    hook_beats = (stage.get("hook") or {}).get("beats") or []
    tags = [b.get("text", "") for b in hook_beats if b.get("do") == "tag"]
    if setup != [0]:
        probs.append("setup must be the first line: introduce the character before anything happens")
    elif not tags:
        probs.append("setup: the character is not tagged on screen in the hook (a 'tag' beat with its name)")
    elif not any(t.lower() in lines[0].lower() for t in tags):
        probs.append(f"setup: the first line must say the character's name ({tags[0]}), not just 'this fish'")
    if problem and (problem[0] > 1 or "?" not in lines[problem[0]]):
        probs.append("problem: the question must be asked in line 0 or 1 (with a '?')")
    if n - 1 in build:
        probs.append("build_up cannot be the last line")
    if payoff != [n - 1]:
        probs.append("payoff must be the last line")
    acts = [(part, b) for part in PARTS for b in (stage.get(part) or {}).get("beats") or []
            if b.get("do") in KEY_ACTIONS]
    kinds = [b["do"] for _, b in acts]
    if not acts:
        probs.append("key_action: the stage acts no key action (shoot, bite, ...)")
    elif len(set(kinds)) != len(kinds):
        probs.append("key_action: a key action happens twice (" + ", ".join(kinds) + ")")
    elif key and acts[0][0] != _part_of(key[0], n):
        probs.append(f"key_action: the {acts[0][1]['do']} happens in '{acts[0][0]}', but the story puts it on "
                     f"line {key[0]} ('{_part_of(key[0], n)}')")
    elif acts[0][0] == "hook":
        probs.append("key_action happens in the first line: set up the character first")
    facts_text = " ".join(str(f.get("claim", "")) for f in spec.get("facts") or [] if isinstance(f, dict))
    if number:
        digits = re.findall(r"\d[\d,.]*", lines[number[0]])
        if not digits:
            probs.append("number: that line has no number written in digits")
        elif not any(d.rstrip(".,").replace(",", "") in facts_text.replace(",", "") for d in digits):
            probs.append(f"number: {digits[0]} is not in any checked fact's claim")
    if st.get("loop") is not True:
        probs.append("loop must be true (the ending leads back into frame 0)")
    else:
        pay = (stage.get("payoff") or {}).get("beats") or []
        if not pay or not any(b.get("do") in ("enter", "exit") for b in pay[-3:]):
            probs.append("loop: the payoff scene must end by resetting the stage (a character comes back, or the "
                         "threat leaves), so the last frame flows into frame 0")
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


_STOP = {"why", "how", "what", "does", "the", "and", "can", "its", "out", "into", "with", "for", "from", "this", "that",
         "they", "their", "when", "who", "are", "was", "has", "have"}


def posted_film_chapters() -> dict:
    """{animal: (film, the chapter question's own words)} for every chapter of every posted film."""
    from pathlib import Path as _P
    root = _P(__file__).resolve().parents[1]
    out = {}
    for rec in sorted((root / "inbox").glob("done-long-*.json")):
        film = rec.stem[len("done-long-"):]
        for ch in sorted((root / "topics" / "compilations" / film / "chapters").glob("*.json")):
            try:
                tags = json.loads(ch.read_text()).get("tags") or []
            except ValueError:
                continue
            if tags:
                title = json.loads(ch.read_text()).get("title", "").lower()
                out[str(tags[0]).lower()] = (film, set(re.findall(r"[a-z]{3,}", title)) - _STOP - set(str(tags[0]).lower().split()))
    return out


def film_chapter_of(spec: dict) -> str:
    """The posted film whose chapter this Short is (same animal and the same question), or ''. Another question about
    the same animal (an octopus's three hearts vs its ink) is a new topic."""
    t = (spec.get("title") or "").lower()
    words = set(re.findall(r"[a-z]{3,}", t))
    return next((film for animal, (film, key) in posted_film_chapters().items() if animal in t and key & words), "")


def film_cut_ok(spec: dict) -> tuple[bool, str]:
    """A Short cut from a posted film (owner 2026-12-30: "cut that specific portion and included it as part of
    shorts"): its film must be posted (inbox/done-long-<film>.json) and the chapter must exist. The chapter passed the
    film's gates and the owner's yes, so no new review is needed; its packaging (title, sources) is still checked."""
    from pathlib import Path as _P
    root = _P(__file__).resolve().parents[1]
    if not (root / "inbox" / f"done-long-{spec.get('film')}.json").exists():
        return False, f"film cut: the film {spec.get('film')!r} is not posted"
    if not (root / "topics" / "compilations" / str(spec.get("film")) / "chapters" / str(spec.get("film_chapter"))).exists():
        return False, f"film cut: no chapter {spec.get('film_chapter')!r} in {spec.get('film')!r}"
    probs = facts_ok(spec) + title_ok(spec)
    if probs:
        return False, "film cut: " + "; ".join(probs)
    return True, "cut from the posted film"


def before_build(name: str, spec: dict, scores: dict | None = None) -> tuple[bool, str]:
    """Stages 2, 1+3+4 (reviewed together on the script), 4 (code), 7, then 6 (the video review of this exact
    script). Returns (ok, the first stage that blocks)."""
    scores = scores or gates.load()
    if spec.get("film_cut"):     # cut from a posted film: it passed the long-video gate and Vijay's yes as a chapter
        return film_cut_ok(spec)
    film = film_chapter_of(spec)
    if film:                     # owner 2026-12-30: never draw a posted film's chapter again; cut it from the film
        return False, (f"film chapter: '{spec.get('title')}' is a chapter of the posted film {film}; queue the "
                       f"film cut (shorts/film_cut.py, spec film_cut) instead of drawing it again")
    for stage, probs in (("2 facts", facts_ok(spec)), ("4 storyboard", storyboard_ok(spec)),
                         ("3 story", story_ok(spec)),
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
