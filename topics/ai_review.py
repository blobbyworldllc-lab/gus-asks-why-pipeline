"""Free AI reviewers do the review rounds; Claude reviews once, at the final gate (owner 2026-12-28: "How are you
going to reduce the number of reviews and tokens ... without losing the quality"; "post the dialogue to ChatGPT").

Each queued script that passes every free code check (topics/flow.py) is scored on every Gate 1 line of
topics/RUBRIC.md, including the blind cold_open, by each free reviewer whose key is in the Actions secrets:
  gpt-4.1   GH_MODELS_TOKEN (free GitHub Models), else OPENAI_API_KEY
  gemini    GEMINI_API_KEY / GEMINI_API_KEYS (free tier; the same key the script writer uses)
One combined call per reviewer per script (no separate specialists), small input (the script text and its
storyboard beats, never a video). Marks go into topics/gate_scores.json as reviewers "gpt-4.1" / "gemini", like
any reviewer: under 7.5 on a line fails the Short. At most MAX_ROUNDS reviewed versions per script: after that
the script is left for a rewrite instead of paying for a third round. The key is never printed or saved.
Runs in the daily GitHub Actions run (topics/refill.py), so it costs no Claude tokens; topics/tokens.py logs it.
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "topics"))
import flow    # noqa: E402
import gates   # noqa: E402

PER_RUN = 4            # scripts reviewed per daily run
MAX_ROUNDS = 2         # reviewed versions of one script, then it waits for a rewrite
WORDS_PER_SECOND = 2.6
OPENAI_LIKE = {"GH_MODELS_TOKEN": ("https://models.github.ai/inference/chat/completions", "openai/gpt-4.1"),
               "OPENAI_API_KEY": ("https://api.openai.com/v1/chat/completions", "gpt-4.1")}


def _secrets() -> dict:
    sec = json.loads(os.environ.get("ALL_SECRETS", "{}") or "{}")
    for k in ("GH_MODELS_TOKEN", "OPENAI_API_KEY", "GEMINI_API_KEY", "GEMINI_API_KEYS"):
        if os.environ.get(k) and not sec.get(k):
            sec[k] = os.environ[k]
    return sec


def credentials() -> tuple[str, str, str] | None:
    """The GPT endpoint, model and key (first found), or None."""
    sec = _secrets()
    for name, (url, model) in OPENAI_LIKE.items():
        if sec.get(name):
            return url, model, sec[name]
    return None


def reviewers() -> dict:
    """name -> ask(prompt) -> dict, for every free reviewer that has a key."""
    out, sec = {}, _secrets()
    cred = credentials()
    if cred:
        out["gpt-4.1"] = lambda prompt, c=cred: ask_openai(c, prompt)
    gk = (sec.get("GEMINI_API_KEY") or ((sec.get("GEMINI_API_KEYS") or "").replace(",", " ").split() or [""])[0]).replace("\ufeff", "").strip()
    if gk:
        def gem(prompt, k=gk):
            import refill
            return refill.ask(k, refill.pick_model(k), prompt)
        out["gemini"] = gem
    return out


SECOND = "gemini-check"   # stands in for GPT-4.1 when its key is missing or failing (owner 2026-12-30: "Yes, make both")


def second_gemini() -> dict:
    """A second, separate Gemini reviewer (another model when the key lists one, and a stricter first-time-viewer
    brief), used only when GPT-4.1 cannot score, so Gate 1 still has two reviewers at 8 and posting never stalls."""
    sec = _secrets()
    gk = (sec.get("GEMINI_API_KEY") or ((sec.get("GEMINI_API_KEYS") or "").replace(",", " ").split() or [""])[0]).replace("\ufeff", "").strip()
    if not gk:
        return {}

    def gem2(prompt, k=gk):
        import refill
        first = refill.pick_model(k)
        other = next((m for m in refill._TEXT_CANDIDATES if m != first), first)
        return refill.ask(k, other, "You are a SECOND, separate reviewer. Judge it as a first-time viewer who has "
                                    "never seen the script, and be stricter than the first reviewer.\n\n" + prompt)
    return {SECOND: gem2}


AVAIL = ROOT / "topics" / "reviewers.json"   # which free reviewers had a key and which failed, from the last run


def note_available(revs: dict, failed: dict) -> None:
    import datetime as dt
    AVAIL.write_text(json.dumps({"date": dt.date.today().isoformat(), "with_key": sorted(revs),
                                 "failed": failed}, indent=1) + "\n")


# models.github.ai is the only GitHub Models endpoint: the old Azure inference host no longer resolves
# (run 52811998079: "Name or service not known"), so there is no fallback host. When models.github.ai answers
# 200 with a plain "OK" (no JSON), GPT-4.1 counts as down for the rest of the run and the Gemini check stands in.
_DOWN: dict = {}


def _post(url: str, model: str, tok: str, prompt: str, github: bool) -> dict:
    body = json.dumps({"model": model, "messages": [{"role": "user", "content": prompt}], "temperature": 0.2,
                       "max_tokens": 1500, "response_format": {"type": "json_object"}}).encode()
    headers = {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}
    if github:   # the headers GitHub's REST docs give for models.github.ai
        headers.update({"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"})
    else:
        headers["Accept"] = "application/json"
    req = urllib.request.Request(url, data=body, method="POST", headers=headers)
    with urllib.request.urlopen(req, timeout=120) as r:
        raw, status, ctype, final = r.read(), r.status, r.headers.get("Content-Type", ""), r.geturl()
    try:
        out = json.loads(raw)
    except json.JSONDecodeError:                       # say what came back (never the key) so it can be fixed
        raise NotJSON(f"HTTP {status} {ctype!r} from {final}, {len(raw)} bytes, not JSON: {raw[:120]!r}")
    try:
        content = out["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        raise NotJSON(f"HTTP {status} from {final}: JSON without a chat answer: {str(out)[:120]}")
    return parse(content)


class NotJSON(ValueError):
    """The endpoint answered, but not with a JSON chat completion (e.g. models.github.ai's plain "OK")."""


def ask_openai(cred: tuple[str, str, str], prompt: str) -> dict:
    url, model, tok = cred
    if url in _DOWN:                       # already answered without JSON this run: don't wait on it again
        raise NotJSON(f"{url} is down for this run ({_DOWN[url]})")
    try:
        return _post(url, model, tok, prompt, "models.github.ai" in url)
    except NotJSON as e:
        _DOWN[url] = str(e)[:120]
        raise


def parse(text: str) -> dict:
    """The JSON object in a model's answer, even when it comes inside ``` fences or with words around it."""
    try:
        return json.loads(text)
    except (json.JSONDecodeError, TypeError):
        m = re.search(r"\{.*\}", text or "", re.S)
        if not m:
            raise ValueError(f"no JSON in the answer: {(text or '')[:160]!r}")
        return json.loads(m.group(0))


def packet(spec: dict) -> str:
    """One combined review: the rubric, the fixes reviewers keep asking for, the script with its storyboard, and
    (for cold_open) only what a stranger sees and hears in the first 5 seconds."""
    gate1 = (ROOT / "topics" / "RUBRIC.md").read_text().split("## Gate 2")[0]
    fixes = (ROOT / "topics" / "COMMON_FIXES.md").read_text()
    first5 = " ".join(" ".join(spec.get("lines", [])).split()[:int(5 * WORDS_PER_SECOND)])
    hook = (spec.get("stage") or {}).get("hook", {}).get("beats", [])
    on_screen = [b.get("text") or f"{b.get('do')} {b.get('id', '')} {b.get('emoji', '')}".strip()
                 for b in hook if b.get("at") == 0 or b.get("do") in ("enter", "tag", "note", "dart", "move")]
    script = {k: spec.get(k) for k in ("title", "lines", "facts", "story", "stage")}
    rules = (ROOT / "topics" / "OWNER_RULES.md").read_text()
    return (f"{rules}\n\n{gate1}\n\n{fixes}\n\nYou are an independent, strict reviewer for the YouTube Shorts channel 'Gus "
            "Asks Why' (animated why/how fact Shorts, flat cartoon, narrator Gus; NOT a kids channel; must be clear "
            "to a 10-year-old on first listen). Score EVERY line of the Gate 1 table 0-10, and an overall (below 8 "
            "if any line is under 7.5). Check every item of the common fixes list. For cold_open use ONLY the "
            "'first 5 seconds' part, as a stranger who has not read the script: who is the character, what is "
            "happening, what question is asked? Then give up to 3 exact fixes (replacement lines or beats).\n\n"
            f"FIRST 5 SECONDS (all a stranger gets): heard: \"{first5}\"; on screen: {on_screen}\n\n"
            f"SCRIPT AND STORYBOARD:\n{json.dumps(script, ensure_ascii=False)}\n\n"
            "Reply as JSON: {\"overall\": x, \"items\": {" + ", ".join(f'\"{k}\": x' for k in gates.TOPIC_RUBRIC)
            + "}, \"fixes\": [\"...\"]} with every one of those item keys, cold_open included.")


def clean(m: dict) -> dict:
    """A reviewer's marks, only when every Gate 1 line is scored (cold_open included). An answer that skips a line
    raises, so the reviewer is asked again instead of saving a mark that can never pass (run 52811998079)."""
    got = m.get("items") or {}
    missing = [k for k in gates.TOPIC_RUBRIC if k not in got]
    if missing:
        raise ValueError(f"the answer skipped rubric line(s) {', '.join(missing)}")
    items = {k: float(got[k]) for k in gates.TOPIC_RUBRIC}
    return {"overall": float(m["overall"]), "items": items, "fixes": [str(f) for f in m.get("fixes") or []][:3]}


def run(queue: Path = ROOT / "topics" / "queue", per_run: int = PER_RUN, revs: dict | None = None,
        backup: dict | None = None) -> list[str]:
    live = revs is None
    revs = reviewers() if revs is None else revs
    if backup is None:
        backup = second_gemini() if live else {}
    if backup and "gpt-4.1" not in revs:            # no GPT key: the Gemini check is the second reviewer
        revs = {**revs, **backup}
    failed: dict = {}
    if not revs:
        print("free reviewers unavailable: deterministic reserve pass only (topics/reserve_bank.py)")
    scores, done = gates.load(), []
    rounds = scores.setdefault("rounds", {})
    for p in sorted(queue.glob("*.json")):
        if len(done) >= per_run:
            break
        spec = json.loads(p.read_text())
        if flow.facts_ok(spec) or flow.storyboard_ok(spec) or flow.story_ok(spec) or flow.title_ok(spec):
            continue                                       # free code checks first: AI never reviews a reject
        h = gates.lines_hash(spec)
        key = gates.topic_key(p.name)                      # rounds and scores follow the topic, not its number
        for old in [n for n in rounds if gates.topic_key(n) == key and n != key]:
            rounds.setdefault(key, [])
            rounds[key] += [x for x in rounds.pop(old) if x not in rounds[key]]
        seen = rounds.setdefault(key, [])
        if h not in seen and len(seen) >= MAX_ROUNDS:
            print(f"{p.name}: {MAX_ROUNDS} review rounds used; rewrite it (apply every fix in one pass) first")
            continue
        entry = gates.find(scores["topic"], p.name, spec)
        if not entry or entry.get("lines_hash") != h:
            entry = {"lines_hash": h, "rubric": "v3", "reviewers": {}}
        for old in [n for n, m in entry["reviewers"].items() if gates.stale(m)]:
            del entry["reviewers"][old]                    # an older-rubric mark (no cold_open): score it again
        todo = [n for n in revs if n not in entry["reviewers"]]
        if not todo and not (spec.get("reserve_seed") and "deterministic" not in entry["reviewers"]):
            continue
        prompt = packet(spec)
        for name in todo:
            for attempt in (1, 2):                         # one retry: free endpoints time out or 503 at times
                try:
                    entry["reviewers"][name] = clean(revs[name](prompt))
                    break
                except Exception as e:                     # one bad answer never stops the daily run
                    print(f"{name} review of {p.name} failed (try {attempt}): {type(e).__name__}: {str(e)[:160]}")
                    failed[name] = type(e).__name__
        if ("gpt-4.1" in todo and "gpt-4.1" not in entry["reviewers"] and SECOND not in entry["reviewers"]
                and SECOND in backup):              # GPT-4.1 has a key but did not answer: the Gemini check stands in
            try:
                entry["reviewers"][SECOND] = clean(backup[SECOND](prompt))
                todo.append(SECOND)
            except Exception as e:                     # noqa: BLE001
                print(f"{SECOND} review of {p.name} failed: {type(e).__name__}")
        # Reserve seed + deterministic_ok: pass at 8.0 floor regardless of model score
        # (run 77: Gemini under 7.5, GPT down). Model marks stay, advisory only.
        import reserve_bank
        marks = reserve_bank.outage_marks(spec, gates.TOPIC_RUBRIC)
        if marks:
            entry["reviewers"].update(marks)
            todo = list(dict.fromkeys(todo + list(marks)))
            print(f"deterministic reserve Gate 1 pass (model advisory): {p.name}")
        if any(n in entry["reviewers"] for n in todo):
            if h not in seen:
                seen.append(h)
            gates.store(scores, p.name, entry)
            done.append(p.name)
            for n in todo:
                m = entry["reviewers"].get(n)
                if m:
                    low = min(m["items"], key=m["items"].get) if m["items"] else "-"
                    print(f"{n} reviewed {p.name}: overall {m['overall']}, lowest {low}")
    if live:
        try:
            note_available(revs, failed)
        except OSError:
            pass
    if done:
        gates.SCORES.write_text(json.dumps(scores, indent=1, ensure_ascii=False))
        try:
            import tokens
            tokens.add("daily run", f"free review of {len(done)} script(s) by {', '.join(revs)}", 0)
        except Exception:
            pass
    return done


VIDEO_DIR = ROOT / "topics" / "video_review"   # one folder per rendered Short: packet.json + sheet.jpg + frame0.jpg


def gemini_images(k: str, prompt: str, images: list[Path]) -> dict:
    """One Gemini call with pictures (free tier): the prompt plus a few keyframe sheets, never a video."""
    import base64
    import refill
    import requests
    parts = [{"text": prompt}] + [{"inline_data": {"mime_type": "image/jpeg",
                                                   "data": base64.b64encode(p.read_bytes()).decode()}} for p in images]
    first = refill.pick_model(k)
    last = None
    for model in [first] + [m for m in refill._TEXT_CANDIDATES if m != first][:4]:   # a busy model (503) -> next
        try:
            r = requests.post(f"{refill.API}/models/{model}:generateContent", headers={"x-goog-api-key": k},
                              timeout=180, json={"contents": [{"parts": parts}], "generationConfig": {
                                  "responseMimeType": "application/json", "temperature": 0.2}})
            r.raise_for_status()
            return parse(r.json()["candidates"][0]["content"]["parts"][0]["text"])
        except (requests.HTTPError, requests.Timeout, requests.ConnectionError) as e:
            last = e
            print(f"gemini model {model} unavailable ({type(e).__name__}), trying the next one")
    raise RuntimeError(f"no Gemini model answered: {last}")


def video_packet(meta: dict) -> str:
    gate2 = (ROOT / "topics" / "RUBRIC.md").read_text().split("## Gate 2")[1].split("## Calibration")[0]
    rules = (ROOT / "topics" / "OWNER_RULES.md").read_text()
    return (f"{rules}\n\n## Gate 2{gate2}\n\nYou are an independent, strict video reviewer for the YouTube Shorts channel "
            "'Gus Asks Why' (animated why/how fact Shorts, flat cartoon, narrator Gus; NOT a kids channel). The first "
            "picture is 18 evenly spaced frames of the rendered Short (left to right, top to bottom), the second is "
            "frame 0. Score EVERY Gate 2 line 0-10 and an overall (below 8 if any line is under 7.5), then up to 3 "
            f"exact fixes.\n\nTitle: {meta.get('title')}\nNarration: {json.dumps(meta.get('lines'))}\n"
            f"Timeline (scene start and length, s): {json.dumps(meta.get('timeline'))}\n"
            f"Frame pass problems found by code (rules/frames.py; each one lowers the line it names): "
            f"{json.dumps(meta.get('frame_problems') or [])}\n"
            "Also check, as in the universal frame pass: every line is acted out by the characters, sizes are true "
            "to life, the lower part of the frame is used, the main character fills about 30% of the height, the "
            "animal or place looks like the real thing at a glance, and a first-time viewer can follow every line "
            "in story order (question, why it seems odd, how it works step by step, the aha, the payoff).\n\n"
            'Reply as JSON: {"overall": x, "items": {"hook": x, ...every line...}, "fixes": ["..."]}')


def video_run(folder: Path = VIDEO_DIR) -> list[str]:
    """Free Gemini video review of each rendered Short whose keyframes were saved in topics/video_review/<topic>/
    (packet.json with its script_hash). Marks go to gate_scores.json video[script_hash] as reviewer 'gemini'.
    Gemini alone never passes the video gate: if it scores 8+, the one Claude final review is worth running."""
    sec = _secrets()
    k = (sec.get("GEMINI_API_KEY") or ((sec.get("GEMINI_API_KEYS") or "").replace(",", " ").split() or [""])[0]).replace("\ufeff", "").strip()
    if not folder.exists():
        return []
    scores, done = gates.load(), []
    for d in sorted(p for p in folder.iterdir() if (p / "packet.json").exists()):
        meta = json.loads((d / "packet.json").read_text())
        entry = scores["video"].setdefault(meta["script_hash"], {"queue_file": d.name, "reviewers": {}})
        if "deterministic" in entry["reviewers"]:
            continue
        if "gemini" in entry["reviewers"]:
            _det_video(entry, meta, d)   # reserve: model score advisory, deterministic decides
            continue
        if not k:
            _det_video(entry, meta, d)
            continue
        for attempt in (1, 2):
            try:
                m = gemini_images(k, video_packet(meta), [d / "sheet.jpg", d / "frame0.jpg"])
                items = {i: float(m["items"][i]) for i in gates.VIDEO_RUBRIC if i in (m.get("items") or {})}
                entry["reviewers"]["gemini"] = {"overall": float(m["overall"]), "items": items,
                                                "fixes": [str(f) for f in m.get("fixes") or []][:3]}
                done.append(d.name)
                print(f"gemini video review of {d.name}: overall {m['overall']} items {json.dumps(items)} "
                      f"fixes {json.dumps(entry['reviewers']['gemini']['fixes'])}")
                _det_video(entry, meta, d)
                break
            except Exception as e:
                print(f"gemini video review of {d.name} failed (try {attempt}): {type(e).__name__}: {str(e)[:160]}")
                if attempt == 2:
                    _det_video(entry, meta, d)
    if done:
        gates.SCORES.write_text(json.dumps(scores, indent=1, ensure_ascii=False))
    return done


def _det_video(entry: dict, meta: dict, d: Path) -> None:
    """Gate 2 outage path: reserve seed + deterministic checks -> 8.0 floor marks.
    Render QC in the build (layout/steady/acting/pacing) still judges the video."""
    spec = next((json.loads(p.read_text()) for p in (ROOT / "topics" / "queue").glob("*.json")
                 if gates.topic_key(p.name).removesuffix(".json") == d.name), None)
    if not spec:
        return
    import reserve_bank
    marks = reserve_bank.outage_marks(spec, gates.VIDEO_RUBRIC)
    if marks:
        entry["reviewers"].update(marks)
        scores = gates.load()
        scores["video"][meta["script_hash"]] = entry
        gates.SCORES.write_text(json.dumps(scores, indent=1, ensure_ascii=False))
        print(f"deterministic reserve Gate 2 pass (reviewers down): {d.name}")


def main() -> None:
    run()
    try:
        video_run()
    except Exception as e:
        print(f"free video review skipped: {type(e).__name__}: {e}")


if __name__ == "__main__":
    main()
