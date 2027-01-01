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

STAGE_PER_RUN, RENDER_PER_RUN, STAGE_TRIES = 3, 1, 2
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
                 or "problem:" in x or "build_up cannot" in x]
    return probs


def dead_reason(name: str, spec: dict, scores: dict) -> str:
    """Why this queued script can never post as it is, or '' when it still can."""
    if spec.get("pinned") or spec.get("film_cut"):
        return ""
    for label, probs in (("facts", flow.facts_ok(spec)), ("story", story_base(spec)), ("title", flow.title_ok(spec))):
        if probs:
            return f"{label}: {'; '.join(probs)}"
    if flow.storyboard_ok(spec) and spec.get("stage_tries", 0) >= STAGE_TRIES:
        return f"storyboard writer failed {STAGE_TRIES} times"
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
- The stage opens (hook, at 0) with the main character entered, big (size 300-420), and tagged with its name.
- Actors stay between x 150 and 850 and y 650 and 1000. Nothing in y 176-330 (captions), nothing in the right 15% between
  y 1056 and 1632 (Shorts buttons), nothing over Gus (x 100-300, y 1180-1540) or the bottom 20%.
- Notes ("note"): short UPPERCASE text, at x 610 y 1320 (style "pop") or x 540 y 470; the payoff has one note with
  style "answer" that states the answer. No two actors or a panel and an actor overlap.
- True relative sizes: a predator bigger than its prey when that is true. Never repeat the same action twice.
- theme is one of sky, ocean, desert, forest, night, lab, city, snow, reef; set "acting": true.
Two storyboards that passed review:
{json.dumps(ex, ensure_ascii=False)}
{('Your last storyboard failed the code check with: ' + error + chr(10) + 'Fix exactly that.') if error else ''}
Narration lines: {json.dumps(spec['lines'], ensure_ascii=False)}
Reply with only JSON: {{"stage": {{"theme": "...", "acting": true, {', '.join(f'"{p}": {{"beats": [...]}}' for p in parts)}}}}}"""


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
    for p in sorted(queue.glob("*.json")):
        if len(done) >= per_run or time.time() - t0 > BUDGET_S:
            break
        spec = _load(p)
        if not flow.storyboard_ok(spec) or flow.facts_ok(spec) or story_base(spec) or flow.title_ok(spec):
            continue
        if not 3 <= len(spec.get("lines", [])) <= 5 or spec.get("stage_tries", 0) >= STAGE_TRIES:
            continue
        err = ""
        for _ in range(2):
            try:
                st = (ask(stage_prompt(spec, err)) or {}).get("stage")
            except Exception as e:                  # noqa: BLE001
                err = f"no answer: {type(e).__name__}: {str(e)[:160]}"
                st = None
            if not isinstance(st, dict):
                err = err or "the reply had no stage object"
                continue
            st.setdefault("acting", True)
            err = "; ".join(flow.storyboard_ok(dict(spec, stage=st)) + flow.story_ok(dict(spec, stage=st)))
            err = err or check(dict(spec, stage=st), p.name)
            if not err:
                spec["stage"] = st
                spec.pop("stage_tries", None)
                break
        if spec.get("stage"):
            done.append(p.name)
            print(f"storyboard written and layout-checked: {p.name}")
        else:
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
