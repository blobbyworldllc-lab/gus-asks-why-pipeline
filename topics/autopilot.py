"""The daily run keeps 2 Shorts a day posting with no Claude session (owner 2026-12-30: "Will the daily shots keep
posting, or should I be coming in doing your personal assistant?").

Why posting stopped on Dec 28: nothing in the daily run could ever pass the flow. The Gemini writer (refill.py) writes
scripts with no drawn stage, so they fail the storyboard check and are never reviewed; dead scripts kept the queue at
20, so the writer never wrote again; and the video gate needs a review of a rendered Short, which only a Claude
session ever made. This module closes each gap, free, inside topics/refill.py (no workflow file changes):

  prune()          moves scripts that can never pass (no sourced facts, no story template, a bad title, review rounds
                   used up, or the storyboard writer failed twice) to topics/reserve/dead-*.json, so the queue count
                   is only scripts that can still post, and the writer refills when it runs low
  add_stages()     Gemini writes the drawn, acted-out storyboard (topics/stage.py g_stage beats) for scripts that lack
                   one; each one must pass the same layout check the render uses (safe zones, steady camera, every
                   action word acted) or the error goes back to Gemini once
  review_renders() renders scripts that passed the script gate (Gate 1) and saves 18 keyframes for the free Gemini
                   video review (topics/ai_review.py video_run), so Gate 2 can pass without Claude
  status()         how many days of Shorts are ready to post; under 3 days is an alert in topics/health.json
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
Q, RESERVE = ROOT / "topics" / "queue", ROOT / "topics" / "reserve"
sys.path.insert(0, str(ROOT / "topics"))
import flow    # noqa: E402
import gates   # noqa: E402

STAGE_PER_RUN, RENDER_PER_RUN, STAGE_TRIES = 10, 3, 3  # never-fail: stage+render enough for 2/day + spares
BUDGET_S = 15 * 60            # per step: the day's two Shorts still need their share of the job's 70 minutes
RENDER_START_BY_S = 25 * 60   # no review render starts after this much of the run has gone
ALERT_DAYS, PER_DAY = 3, 2
EXAMPLES = ("skunk-spray", "pufferfish-balloon")   # reviewed 8.0+ by claude-final on both gates, Dec 30


def _load(p: Path) -> dict:
    return json.loads(p.read_text())


def _save(p: Path, spec: dict) -> None:
    p.write_text(json.dumps(spec, indent=1, ensure_ascii=False))


def story_base(spec: dict) -> list[str]:
    """Story-template problems that no storyboard can fix (before a stage exists, only the template itself counts;
    the stage-side beats such as the hook tag and the reset are checked once the storyboard is written)."""
    probs = flow.story_ok(spec)
    if flow.storyboard_ok(spec):
        probs = [x for x in probs if "story template" in x or "story beat" in x or "must be the first line" in x
                 or "problem:" in x or "build_up cannot" in x or "number:" in x or "payoff must" in x]
        # number: a digit no checked fact backs (2027-01-01 traffic-light 3, honey-badger 6, cart 20) can never
        # pass story_ok, so prune must see it or the script poisons every storyboard round forever
    return probs


def dead_reason(name: str, spec: dict, scores: dict) -> str:
    """Why this queued script can never post as it is, or '' when it still can."""
    if spec.get("pinned") or spec.get("film_cut"):
        return ""
    for label, probs in (("facts", flow.facts_ok(spec)), ("story", story_base(spec)), ("title", flow.title_ok(spec))):
        if probs:
            return f"{label}: {'; '.join(probs)}"
    # storyboard failures are NOT dead: add_stages() deterministic fallback_stage() rescues them
    # (2027-01-01 both slots lost: tries exhausted -> prune -> queue empty, no fallback existed)
    seen = scores.get("rounds", {}).get(gates.topic_key(name), [])
    if gates.graded_and_failed(name, scores, spec) and len(seen) >= 2:
        return "both review rounds used and it still scores under 8"
    return ""


def prune(queue: Path = Q, reserve: Path = RESERVE) -> list[str]:
    """Move dead scripts out of the queue (nothing is deleted). Returns the moved names."""
    reserve.mkdir(exist_ok=True)
    scores, moved = gates.load(), []
    for p in sorted(queue.glob("*.json")):
        why = dead_reason(p.name, _load(p), scores)
        if why:
            p.rename(reserve / f"dead-{gates.topic_key(p.name)}")
            moved.append(p.name)
            print(f"moved out of the queue ({why}): {p.name}")
    return moved


def ready(queue: Path = Q, scores: dict | None = None) -> list[str]:
    scores = scores or gates.load()
    return [p.name for p in sorted(queue.glob("*.json")) if flow.before_build(p.name, _load(p), scores)[0]]


def status(queue: Path = Q) -> dict:
    """Days of Shorts ready to post, and an alert when under ALERT_DAYS."""
    r = ready(queue)
    days = len(r) / PER_DAY
    out = {"ready": r, "ready_days": days, "queued": len(list(queue.glob("*.json")))}
    if days < ALERT_DAYS:
        out["alert"] = (f"only {len(r)} Short(s) ready to post ({days:g} days); the daily run is writing, drawing and "
                        "reviewing more, free")
    return out


# --- storyboard writer --------------------------------------------------------------------------------------------

def _vocab() -> str:
    sys.path.insert(0, str(ROOT / "codeart"))
    sys.path.insert(0, str(ROOT / "codeart" / "topics"))
    import stage    # noqa: E402
    keys = "; ".join(f"{k}({', '.join(v)})" for k, v in stage.EVENT_KEYS.items())
    return (f"Beat kinds and their required keys: {keys}.\n"
            f"An 'act' beat's pose must be exactly one of: {', '.join(stage.POSES)} — any other pose "
            f"word is rejected (2027-01-01: 'point', 'spin', 'arch', 'crouch', 'happy' all failed).\n"
            f"Drawn actors (emoji 'draw:NAME'; add '_l' to face left): {', '.join(sorted(n for n in stage.DRAWN if not n.endswith('_l')))}. "
            "Anything else enters as one plain emoji. "
            f"Close-up panels (do 'panel', kind): {', '.join(sorted(stage.PANELS))}; use one only for its own animal.")


def _example(name: str) -> dict | None:
    for d in ("queue", "used"):
        for p in sorted((ROOT / "topics" / d).glob(f"*{name}*.json")):
            s = _load(p)
            if s.get("stage"):
                return {k: s[k] for k in ("lines", "stage")}
    return None


def stage_prompt(spec: dict, error: str = "") -> str:
    n = len(spec["lines"])
    parts = ["hook"] + ["middle", "middle2", "middle3"][:n - 2] + ["payoff"]
    key_line = (spec.get("story") or {}).get("key_action", 1)
    key_part = flow._part_of(key_line if isinstance(key_line, int) else 1, n)
    ex = [e for e in (_example(x) for x in EXAMPLES) if e]
    return f"""You storyboard a vertical (1080x1920) cartoon YouTube Short for "Gus Asks Why". The characters act out
the narration on ONE steady stage like a cartoon movie: every action the narrator says happens on screen right then.
{_vocab()}
Rules (a code check rejects the storyboard if any fails):
- Parts: {', '.join(parts)} (one per narration line, in order). Each part has "beats"; a beat fires on "say": one word
  of THAT part's line (lower case, as spoken), or "at": seconds into the part. Every action word in a line (fires,
  bites, swims, squeezes, cracks...) needs a beat on that word or within 3 words of it.
- No hopping or bobbing in place: a "move" must go somewhere (at least 80 px) or change size; a move to the same spot
  is idle shaking, it never counts as acting a word, and more than one in a Short fails (owner: "the characters are
  jumping and not doing anything useful"). Act the line instead: lunge, spray, puff, bite, dart, squeeze, exit.
  NEVER put a "hop" key on any beat, and never move an actor to (nearly) the x,y it already has — that is the
  single most common rejection (2027-01-01: nearly every storyboard died on hops in place). To show excitement
  use an 'act' pose like cheer or wave, or move the actor at least 150 px sideways.
- The stage opens (hook, at 0) with the main character entered, big (size 300-420), and tagged with its name.
- Actors stay between x 150 and 850 and y 650 and 1000. Nothing in y 176-330 (captions), nothing in the right 15% between
  y 1056 and 1632 (Shorts buttons), nothing over Gus (x 100-300, y 1180-1540) or the bottom 20%.
- Notes ("note"): short UPPERCASE text, at x 540 y 500 (top safe zone, below captions, above hero); payoff note with
  style "answer" that states the answer. No two actors or a panel and an actor overlap.
- True relative sizes: a predator bigger than its prey when that is true. Never repeat the same action twice.
- theme is one of sky, ocean, desert, forest, night, lab, city, snow, reef; set "acting": true.
- HARD story checks (flow.story_ok, 2027-01-01: every queued script died here because these were unstated):
  * hook has a "tag" beat whose text is a name word actually spoken in line 1 (e.g. tag "Anchor" when line 1
    says anchors; singular/plural of a spoken word is fine, an unspoken name fails).
  * EXACTLY ONE key-action beat in the whole Short, chosen from shoot/kick/swallow/spit/blast/zap/lunge/bite/spray,
    and it must be in the "{key_part}" part (the story's key_action line), never in the hook. For a thing, not an
    animal (anchor, calendar, propeller), act its reveal with "blast" (burst) or "lunge" toward its target there.
    No second key-action beat anywhere; use act/move/dart/puff/squeeze for every other action.
  * payoff ends by resetting the stage: an "enter" or "exit" beat among its last 3 beats, so it loops to frame 0.
Two storyboards that passed review:
{json.dumps(ex, ensure_ascii=False)}
{('Your last storyboard failed the code check with: ' + error + chr(10) + 'Fix exactly that.') if error else ''}
Narration lines: {json.dumps(spec['lines'], ensure_ascii=False)}
Reply with only JSON: {{"stage": {{"theme": "...", "acting": true, {', '.join(f'"{p}": {{"beats": [...]}}' for p in parts)}}}}}"""



_STOP = {"why","how","what","does","do","the","and","can","its","into","with","for","from","this","that","they",
         "their","when","who","are","was","has","have","weigh","every","times","each","inside","without"}

# Guaranteed geometry (run 79: hero overlapped payoff note "SO THE BEE/COW/CAMEL" scene 3, safe
# re-render same): caption band y176-330, note box centred (540,500), hero centre y860, tag under
# hero, Gus box x115-295/y1161-1536, Shorts buttons x>=918/y1056-1632, bottom zone y>=1536.
NOTE_X, NOTE_Y, HERO_Y = 540, 500, 860
def _box(cx, cy, w, h): return (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
def _overlap(a, b):  # codeart/layout.py::_overlap, verbatim depth rule
    return max(0.0, min(min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])))
def _note_box(b):
    return _box(b.get("x", NOTE_X), b.get("y", NOTE_Y), 460, 240) if b.get("style") == "answer" else _box(b.get("x", NOTE_X), b.get("y", NOTE_Y), 526, 96)
def geometry_problems(spec: dict) -> list[str]:
    """Simulate layout_check boxes per scene: actors+tags+notes+Gus vs each other/caption/UI/frame."""
    stage, probs, actors = spec.get("stage") or {}, [], {}
    parts = [p for p in ("hook", "middle", "middle2", "middle3", "payoff") if isinstance(stage.get(p), dict)]
    for part in parts:
        notes = []
        for b in stage[part].get("beats") or []:
            if b.get("do") in ("enter", "move") and b.get("id"):
                a = actors.setdefault(b["id"], {"x": 500, "y": HERO_Y, "size": 360, "tag": None})
                if isinstance(b.get("x"), (int, float)): a["x"] = b["x"]
                if isinstance(b.get("y"), (int, float)): a["y"] = b["y"]
                if isinstance(b.get("size"), (int, float)): a["size"] = b["size"]
            elif b.get("do") == "tag" and b.get("id") in actors: actors[b["id"]]["tag"] = b.get("text", "")
            elif b.get("do") == "untag" and b.get("id") in actors: actors[b["id"]]["tag"] = None
            elif b.get("do") == "exit": actors.pop(b.get("id"), None)
            elif b.get("do") == "note": notes.append(b)
        items = [("Gus", (115, 1161, 295, 1536))]
        for aid, a in actors.items():
            items.append((f"hero {aid}", _box(a["x"], a["y"], a["size"], a["size"])))
            if a.get("tag"):
                items.append((f"tag {a['tag']!r}", _box(a["x"], a["y"] + a["size"] / 2 + 44, min(450, 60 + 28 * len(a["tag"])), 74)))
        items += [(f"note {b.get('text','')!r}", _note_box(b)) for b in notes]
        for name, box in items:
            if name != "Gus":
                if box[0] < 8 or box[1] < 8 or box[2] > 1072 or box[3] > 1912: probs.append(f"{part} {name} leaves frame {box}")
                for zname, z in (("caption band", (0, 176, 1080, 330)), ("Shorts buttons", (918, 1056, 1080, 1632)), ("bottom zone", (0, 1536, 1080, 1920))):
                    if _overlap(box, z) > 2: probs.append(f"{part} {name} in {zname}")
        for i, (n1, b1) in enumerate(items):
            for n2, b2 in items[i + 1:]:
                if _overlap(b1, b2) > 2: probs.append(f"{part} {n1} overlaps {n2}")
    return probs

def repair_stage(spec: dict, st: dict) -> dict:
    """Deterministic fixes for the story checks Gemini keeps missing (2027-01-01: all 9 queued scripts stuck at
    stage 4). The writer is told the rules in stage_prompt; this repairs the mechanical ones in code instead of
    burning another model round: a spoken-name tag in the hook, exactly one key-action beat in the story's
    key_action part, and a payoff enter/exit reset. Quality gates (layout, reviewers) still judge the result."""
    import copy
    st = copy.deepcopy(st) if isinstance(st, dict) else {}
    lines = spec.get("lines") or []
    n = len(lines)
    parts = ["hook"] + ["middle", "middle2", "middle3"][:max(n - 2, 0)] + (["payoff"] if n > 1 else [])
    for part in parts:
        if not isinstance(st.get(part), dict) or not isinstance(st[part].get("beats"), list):
            st[part] = {"beats": []}
    beats = {part: [b for b in st[part]["beats"] if isinstance(b, dict) and b.get("do")] for part in parts}
    # 0. mechanical layout killers (2027-01-01 runs 70-74): hops/moves in place and invented poses
    #    (a pose key rides on any beat kind, not only 'act': run 74 'point'/'curl'/'sneeze'/'inflate')
    _pos = {}
    for part in parts:
        kept = []
        for b in beats[part]:
            b.pop("hop", None)
            if "pose" in b and b.get("pose") not in ("sleep", "shiver", "lick", "cheer", "wave",
                                                     "think", "stir", "yawn", "pull", "tailup", "cock"):
                b["pose"] = "cheer"
            if b["do"] in ("enter", "move") and b.get("id") and isinstance(b.get("x"), (int, float)) \
                    and isinstance(b.get("y"), (int, float)):
                old = _pos.get(b["id"])
                if b["do"] == "move" and old and abs(b["x"] - old[0]) < 80 and abs(b["y"] - old[1]) < 80:
                    continue   # a move to the same spot is idle bobbing: drop it, keep the story
                _pos[b["id"]] = (b["x"], b["y"])
            kept.append(b)
        beats[part] = kept
    _actor_ids = list(dict.fromkeys(b["id"] for part in parts for b in beats[part] if b["do"] == "enter" and b.get("id")))
    _slots = {1: [(500, 360)], 2: [(330, 260), (700, 260)], 3: [(260, 200), (540, 200), (800, 200)]}.get(len(_actor_ids), [(500, 360)])
    _slot = {aid: _slots[min(i, len(_slots) - 1)] for i, aid in enumerate(_actor_ids)}
    for part in parts:  # panels overlap actors: drop; guaranteed geometry for note/tag/hero (run 79)
        beats[part] = [b for b in beats[part] if b["do"] != "panel"]
        _seen_note = False
        kept = []
        for b in beats[part]:
            if b["do"] == "note":
                if _seen_note: continue  # one note per scene, in the top safe zone
                _seen_note = True
                b.update({"x": NOTE_X, "y": NOTE_Y, "max_w": 460, "size": 66 if b.get("style") == "answer" else 60})
                if b.get("style") == "question": b["style"] = "pop"
                b["text"] = " ".join(str(b.get("text", "")).split()[:3])[:18].rstrip()
            elif b["do"] in ("enter", "move") and b.get("id") in _slot:
                sx, ssize = _slot[b["id"]]
                # single hero may move a little for acting; box/tag stay clear of note/Gus/buttons
                b["x"] = min(max(b["x"], 420), 580) if len(_actor_ids) == 1 and isinstance(b.get("x"), (int, float)) else sx
                b["y"] = HERO_Y
                if b["do"] == "enter" or isinstance(b.get("size"), (int, float)): b["size"] = ssize
            elif isinstance(b.get("x"), (int, float)):
                b["x"] = min(max(b["x"], 200), 760)
                if isinstance(b.get("y"), (int, float)): b["y"] = min(max(b["y"], 680), 980)
            kept.append(b)
        beats[part] = kept
    actors = [b["id"] for part in parts for b in beats[part] if b["do"] == "enter" and b.get("id")]
    for part in parts:  # lunge/bite at a non-actor ('right', 2027-01-01 nail) -> blast reveal
        for b in beats[part]:
            if b["do"] in ("lunge", "bite", "kick") and b.get("to") not in actors:
                keep = {k: b[k] for k in ("say", "at") if k in b}
                b.clear(); b.update({"do": "blast", "id": actors[0] if actors else "hero", **keep})
    main = actors[0] if actors else "hero"
    if not actors:   # nothing entered: a big hero emoji in the hook beats an empty stage
        beats["hook"].insert(0, {"do": "enter", "id": main, "emoji": "⭐", "x": 500, "y": HERO_Y, "size": 360, "at": 0})
        actors = [main]
    # 1. hook tag: text must be a word spoken in line 1 (flow.story_ok)
    line0 = lines[0].lower() if lines else ""
    tags = [b for b in beats["hook"] if b["do"] == "tag"]
    if not any(str(b.get("text", "")).lower() in line0 for b in tags):
        words = [w.strip("?.!,") for w in line0.split()]
        cand = [w for w in words if len(w) >= 4 and w not in _STOP and w.isalpha()]
        name = (max(cand, key=len) if cand else "hero").rstrip("s").title() or "Hero"
        if tags:
            tags[0]["text"] = name
        else:
            beats["hook"].insert(1, {"do": "tag", "id": main, "text": name, "at": 0.4})
    # 2. exactly one key action, in the story's key_action part, never the hook
    key_line = (spec.get("story") or {}).get("key_action", 1)
    key_part = flow._part_of(key_line if isinstance(key_line, int) and 0 < key_line < n else 1, n)
    kept = False
    for part in parts:
        for b in beats[part]:
            if b["do"] in flow.KEY_ACTIONS:
                if part == key_part and not kept:
                    kept = True
                else:   # a second key action, or one in the wrong part: act it, don't repeat the key beat
                    b.clear(); b.update({"do": "act", "id": main, "pose": "cheer", "at": 1.0})
    if not kept:
        line = (lines[key_line] if isinstance(key_line, int) and 0 <= key_line < n else "").lower()
        if any(w in line for w in ("electric", "shock", "zap", "sting")):
            beat = {"do": "zap", "id": main}
        elif any(w in line for w in ("spray", "squirt", "water", "ink")):
            beat = {"do": "spray", "id": main, "x": 760, "y": HERO_Y}
        elif len(actors) > 1:
            beat = {"do": "lunge", "id": main, "to": actors[1]}
        else:
            beat = {"do": "blast", "id": main}   # the reveal burst for a thing (anchor, calendar, propeller)
        verb = next((w.strip("?.!,") for w in line.split()
                     if w.strip("?.!,") in ("dig", "drop", "pull", "push", "spin", "fight", "blink", "nest",
                                            "replace", "add", "hold", "resist", "trick", "because")), "")
        beat["say" if verb else "at"] = verb or 1.0
        beats[key_part].append(beat)
    # 3. payoff reset + answer note, so the last frame loops into frame 0
    pay = beats.get("payoff") or []
    if pay and not any(b["do"] in ("enter", "exit") for b in pay[-3:]):
        pay.append({"do": "exit", "id": actors[-1], "at": 4.5})
    if pay and not any(b["do"] == "note" and b.get("style") == "answer" for b in pay):
        ans = " ".join((lines[-1] if lines else "").split()[:2]).strip("?.!,").upper()[:18]
        if ans:
            pay.insert(0, {"do": "note", "text": ans, "x": NOTE_X, "y": NOTE_Y, "max_w": 460, "size": 66, "style": "answer", "at": 0.5})  # top safe zone (run 79)
    for part in parts:
        st[part]["beats"] = beats[part]
    st.setdefault("acting", True)
    st.setdefault("theme", "sky")
    return st

def fallback_stage(spec: dict) -> dict:
    """Deterministic layout-safe storyboard (Unseen Ledger never-fail pattern: proven template,
    not a fresh model gamble). One hero, no panels/second actor, safe-zone positions only.
    Still must pass layout_check + Gate1/Gate2 8.0 before posting."""
    lines = spec.get("lines") or []
    n = len(lines)
    parts = ["hook"] + ["middle", "middle2", "middle3"][:max(n - 2, 0)] + (["payoff"] if n > 1 else [])
    emoji = ((spec.get("draw") or {}).get("hook") or {}).get("emoji") or "⭐"
    st = {"theme": (spec.get("draw") or {}).get("theme") or "sky", "acting": True}
    _verbs = set("punch hit hits smash crack cracks break breaks fire fires shoot shoots spray sprays "
                 "squirt spit bite bites grab wrap swallow eat gulp blow puff zap sting jump leap swim run "
                 "flee hide chase attack throw knock flies fly pull lock bend ooze squeeze explode pop rip "
                 "strike launch choke gag lift aim slam snap spin curl stick blast burst boil swell shrink "
                 "escape drop fall dive lunge flip shake roll tangle clog sneak".split())
    for i, part in enumerate(parts):
        # hero/tag stay x<=620: tag under hero never reaches Shorts buttons (x>=918, run 76)
        if part == "hook":
            beats = [{"do": "enter", "id": "hero", "emoji": emoji, "x": 500, "y": HERO_Y, "size": 360, "at": 0},
                     {"do": "act", "id": "hero", "pose": "wave", "at": 1.2}]
        elif part == "payoff":
            beats = [{"do": "act", "id": "hero", "pose": "cheer", "at": 0.8},
                     {"do": "exit", "id": "hero", "at": 4.0},
                     {"do": "enter", "id": "hero", "emoji": emoji, "x": 500, "y": HERO_Y, "size": 360, "at": 4.6}]
        else:
            beats = [{"do": "move", "id": "hero", "x": 420 if i % 2 else 580, "y": HERO_Y, "at": 0.6},
                     {"do": "act", "id": "hero", "pose": "think" if i % 2 else "cheer", "at": 2.0}]
        line = lines[i] if i < len(lines) else ""
        if not line.strip().endswith("?"):  # act every narrated action word on that word
            for w in re.findall(r"[a-z']+", line.lower()):
                if w in _verbs and not any(b.get("say") == w for b in beats):
                    beats.append({"do": "act", "id": "hero", "pose": "cheer", "say": w})
        st[part] = {"beats": beats}
    return repair_stage(spec, st)


def layout_check(spec: dict, name: str) -> str:
    """'' when the storyboard passes the render's own layout check, else the error."""
    sys.path.insert(0, str(ROOT / "codeart"))
    import autoplan    # noqa: E402
    import run         # noqa: E402
    s = dict(spec, id=gates.topic_key(name).removesuffix(".json"))
    try:
        autoplan.ensure(s)
        script = run.build_script(s)
    except Exception as e:                          # noqa: BLE001 a bad storyboard is an error to fix, not a crash
        return f"{type(e).__name__}: {str(e)[:300]}"
    w = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "stage_check" / s["id"]
    w.mkdir(parents=True, exist_ok=True)
    (w / "code_script.json").write_text(json.dumps(script))
    try:
        r = subprocess.run([sys.executable, str(ROOT / "codeart" / "make_short.py"), str(w / "code_script.json"),
                            "--out", str(w / "code"), "--layout-check"], capture_output=True, text=True, timeout=240,
                           env=dict(os.environ, PYTHONPATH=str(ROOT / "codeart"), CODEART_SCALE="0.5"))
    except subprocess.TimeoutExpired:
        return "the layout check took over 4 minutes: use fewer, simpler beats"
    if r.returncode == 0:
        return ""
    lines = [ln for ln in (r.stdout + r.stderr).splitlines() if ln.strip()]
    hit = [ln for ln in lines if "layout" in ln.lower() or "error" in ln.lower()]
    return (hit or lines or ["layout check failed"])[-1][:400]


def add_stages(ask=None, queue: Path = Q, per_run: int = STAGE_PER_RUN, check=layout_check, t0: float | None = None) -> list[str]:
    """Write a checked storyboard for up to per_run queued scripts that lack one. ask(prompt) -> dict."""
    if ask is None:
        import refill
        k = refill.key()
        model = refill.pick_model(k)
        ask = lambda prompt: refill.ask(k, model, prompt)   # noqa: E731
    t0 = t0 or time.time()
    done = []
    # reserve first: a layout-failing non-reserve script never starves a ready seed
    _paths = sorted(queue.glob("*.json"),
                    key=lambda p: (0 if _load(p).get("reserve_seed") else 1, p.name))
    for p in _paths:
        if len(done) >= per_run or time.time() - t0 > BUDGET_S:
            break
        spec = _load(p)
        if not flow.storyboard_ok(spec):
            continue
        skip = flow.facts_ok(spec) + story_base(spec) + flow.title_ok(spec)
        if skip:   # never silent (2027-01-01 run 72: 4 scripts skipped, no reason in the log)
            print(f"storyboard skipped for {p.name}: {'; '.join(skip)[:200]}")
            continue
        if not 3 <= len(spec.get("lines", [])) <= 5:
            continue
        err = ""
        if spec.get("stage_error"):   # rescue first (nail/cone/pager): proven template, no model gamble
            st = fallback_stage(spec)
            ferr = "; ".join(flow.storyboard_ok(dict(spec, stage=st)) + flow.story_ok(dict(spec, stage=st)))
            ferr = ferr or check(dict(spec, stage=st), p.name)
            if not ferr:
                spec["stage"] = st; spec.pop("stage_tries", None)
                print(f"fallback storyboard rescued layout failure: {p.name}")
        for _ in range(0 if spec.get("stage") or spec.get("stage_tries", 0) >= STAGE_TRIES else 3):
            prompt = stage_prompt(spec, err)   # a code/import error here is ours: raise, never log as "no answer"
            try:
                st = (ask(prompt) or {}).get("stage")
            except Exception as e:                  # noqa: BLE001
                err = f"no answer: {type(e).__name__}: {str(e)[:160]}"
                st = None
            if not isinstance(st, dict):
                err = err or "the reply had no stage object"
                continue
            st = repair_stage(spec, st)
            err = "; ".join(flow.storyboard_ok(dict(spec, stage=st)) + flow.story_ok(dict(spec, stage=st)))
            err = err or check(dict(spec, stage=st), p.name)
            if not err:
                spec["stage"] = st
                spec.pop("stage_tries", None)
                break
        if not spec.get("stage"):  # never-fail fallback before giving up / pruning
            st = fallback_stage(spec)
            ferr = "; ".join(flow.storyboard_ok(dict(spec, stage=st)) + flow.story_ok(dict(spec, stage=st)))
            ferr = ferr or check(dict(spec, stage=st), p.name)
            if not ferr:
                spec["stage"] = st; spec.pop("stage_tries", None); err = ""
                print(f"fallback storyboard layout-checked: {p.name}")
            else:
                err = ferr
        if spec.get("stage"):
            spec.pop("stage_error", None)
            done.append(p.name)
            print(f"storyboard written and layout-checked: {p.name}")
        else:
            spec["stage_error"] = err[:300]   # kept in the file: run logs vanish, the next fixer needs the reason
            if not err.startswith("no answer"):   # a model/API outage is not the script's fault
                spec["stage_tries"] = spec.get("stage_tries", 0) + 1
            print(f"storyboard for {p.name} failed the check ({err[:160]})")
        _save(p, spec)
    return done


# --- render for the free video review ------------------------------------------------------------------------------

def review_renders(queue: Path = Q, per_run: int = RENDER_PER_RUN, make=None, t0: float | None = None) -> list[str]:
    """Render each script that passed Gate 1 but has no video review yet, and save its keyframes for video_run."""
    import ai_review
    t0 = t0 or time.time()
    scores, done = gates.load(), []
    for p in sorted(queue.glob("*.json")):
        if len(done) >= per_run or time.time() - t0 > BUDGET_S:
            break
        spec = _load(p)
        ok, _ = flow.before_build(p.name, spec, scores)
        if ok or not gates.topic(p.name, scores, spec)[0]:
            continue                                # already ready, or the script gate has not passed
        h = gates.script_hash(spec)
        if (scores.get("video", {}).get(h) or {}).get("reviewers"):
            continue                                # reviewed already (passed or failed)
        d = ai_review.VIDEO_DIR / gates.topic_key(p.name).removesuffix(".json")
        if (d / "packet.json").exists() and _load(d / "packet.json").get("script_hash") == h:
            continue
        try:
            mp4 = (make or _make)(spec, p.name)
            _keyframes(mp4, d)
            frame_probs = frame_pass(mp4, d)
        except Exception as e:                      # noqa: BLE001 one failed render never stops the day's Shorts
            print(f"review render of {p.name} failed: {type(e).__name__}: {str(e)[:200]}")
            continue
        (d / "packet.json").write_text(json.dumps({"script_hash": h, "title": spec.get("title"),
                                                   "lines": spec.get("lines"), "timeline": _timeline(mp4),
                                                   "frame_problems": frame_probs}, indent=1))
        done.append(p.name)
        print(f"rendered for the free video review: {p.name}")
    return done


def _frames():
    """rules/frames.py, loaded by path: rules/ never goes on sys.path, so a pack copy of gates.py or flow.py
    there can't shadow the live topics/ modules."""
    import importlib.util
    spec_ = importlib.util.spec_from_file_location("universal_frames", ROOT / "rules" / "frames.py")
    mod = importlib.util.module_from_spec(spec_)
    spec_.loader.exec_module(mod)
    return mod


def frame_pass(mp4: Path, d: Path) -> list[str]:
    """The universal frame pass (rules/frames.py, from the channel factory; owner 2026-12-30: "These kind of fixes
    are universal"): the free pixel checks (title on frame 0, no still stretch over 3 s) plus the every-second and
    first-5-seconds sheets the reviewers score for acting, true sizes, a used bottom third, hero size and a
    recognizable animal or place. Its problems go to the video reviewer with the keyframes."""
    frames = _frames()
    probs = frames.check(str(mp4))
    try:
        frames.sheets(str(mp4), str(d))
    except Exception as e:                          # noqa: BLE001 sheets help the reviewer; the check still counts
        print(f"frame sheets skipped: {type(e).__name__}")
    for x in probs:
        print(f"FRAME PROBLEM ({d.name}): {x}")
    return probs


def _make(spec: dict, name: str) -> Path:
    sys.path.insert(0, str(ROOT))
    os.environ.setdefault("UHD_SCALE", "0.5")
    from shorts.daily.claude_inbox import make_video
    sid = gates.topic_key(name).removesuffix(".json")
    return Path(make_video(dict(spec, id=sid), Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "review_render" / sid))


def _duration(mp4: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp4)],
                       capture_output=True, text=True)
    return float(r.stdout.strip() or 30)


def _keyframes(mp4: Path, d: Path) -> None:
    d.mkdir(parents=True, exist_ok=True)
    step = max(_duration(mp4) / 18, 0.5)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(mp4), "-vf",
                    f"fps=1/{step:.3f},scale=240:-1,tile=6x3", "-frames:v", "1", str(d / "sheet.jpg")], check=True)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", "0.3", "-i", str(mp4), "-frames:v", "1", "-vf",
                    "scale=540:-1", str(d / "frame0.jpg")], check=True)


def _timeline(mp4: Path) -> dict:
    return {"seconds": round(_duration(mp4), 1)}


def main() -> dict:
    t0 = time.time()
    out = {"pruned": [], "staged": [], "rendered": []}
    for key, fn in (("pruned", prune), ("staged", lambda: add_stages(t0=t0))):
        try:
            out[key] = fn()
        except (Exception, SystemExit) as e:        # noqa: BLE001 never blocks the day's Shorts
            print(f"autopilot {key} skipped: {type(e).__name__}: {e}")
    return out


def after_review(run_start: float | None = None) -> dict:
    """Runs after the free script review: render what passed Gate 1, then the free video review of it."""
    t0 = time.time()
    out = {}
    try:
        late = run_start is not None and t0 - run_start > RENDER_START_BY_S
        out["rendered"] = [] if late else review_renders(t0=t0)
        import ai_review
        out["video_reviewed"] = ai_review.video_run()
    except (Exception, SystemExit) as e:            # noqa: BLE001
        print(f"autopilot review render skipped: {type(e).__name__}: {e}")
    try:
        s = status()
        print(f"ready to post: {len(s['ready'])} Short(s), {s['ready_days']:g} days" + (f"; ALERT {s['alert']}" if s.get("alert") else ""))
        out["status"] = s
    except (Exception, SystemExit) as e:            # noqa: BLE001
        print(f"autopilot status skipped: {e}")
    return out


if __name__ == "__main__":
    main()
    after_review()
