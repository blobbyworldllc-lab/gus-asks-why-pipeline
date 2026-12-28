"""A third, independent reviewer from another AI company: GPT (owner 2026-12-28: "Maybe you can post the dialogue
to ChatGPT and get the review"). It scores every Gate 1 line of topics/RUBRIC.md, including cold_open, for each
queued script that passes the code checks, and adds its marks to topics/gate_scores.json as reviewer "gpt-4.1".
Like every reviewer, a GPT line under 7.5 fails the Short.

Key, from the Actions secrets (ALL_SECRETS), first found wins:
  GH_MODELS_TOKEN  free GitHub Models (openai/gpt-4.1), the same secret Unseen Ledger's writer uses
  OPENAI_API_KEY   OpenAI's own API (gpt-4.1)
With neither, it prints which secret to add and does nothing. The key is never printed or saved.
Runs in the daily run (topics/refill.py), at most PER_RUN scripts a day, only when a script changed since GPT
last scored it.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "topics"))
import flow    # noqa: E402
import gates   # noqa: E402

NAME = "gpt-4.1"
PER_RUN = 3
ENDPOINTS = {"GH_MODELS_TOKEN": ("https://models.github.ai/inference/chat/completions", "openai/gpt-4.1"),
             "OPENAI_API_KEY": ("https://api.openai.com/v1/chat/completions", "gpt-4.1")}
WORDS_PER_SECOND = 2.6   # Gus's narration speed, for the words a viewer hears in the first 5 seconds


def credentials() -> tuple[str, str, str] | None:
    sec = json.loads(os.environ.get("ALL_SECRETS", "{}") or "{}")
    for name, (url, model) in ENDPOINTS.items():
        tok = sec.get(name) or os.environ.get(name)
        if tok:
            return url, model, tok
    return None


def packet(spec: dict) -> str:
    """What GPT reads: the rubric, the script and its storyboard, and (for cold_open) only what a stranger
    sees and hears in the first 5 seconds."""
    rubric = (ROOT / "topics" / "RUBRIC.md").read_text()
    gate1 = rubric.split("## Gate 2")[0]
    first5 = " ".join(" ".join(spec.get("lines", [])).split()[:int(5 * WORDS_PER_SECOND)])
    hook = (spec.get("stage") or {}).get("hook", {}).get("beats", [])
    on_screen = [b.get("text") or f"{b.get('do')} {b.get('id', '')} {b.get('emoji', '')}".strip()
                 for b in hook if b.get("at") == 0 or b.get("do") in ("enter", "tag", "note", "dart", "move")]
    script = {k: spec.get(k) for k in ("title", "lines", "facts", "story", "stage")}
    return (f"{gate1}\n\nYou are an independent, strict reviewer for the YouTube Shorts channel 'Gus Asks Why' "
            "(animated why/how fact Shorts, flat cartoon, narrator Gus; NOT a kids channel; must be clear to a "
            "10-year-old on first listen). Score EVERY line of the Gate 1 table 0-10, and an overall (below 8 if any "
            "line is under 7.5). For cold_open, use ONLY the 'first 5 seconds' part below, as a stranger who has "
            "not read the script: can you tell who the character is, what is happening and what question is "
            "asked? Then give up to 3 exact fixes.\n\n"
            f"FIRST 5 SECONDS (all a stranger gets): heard: \"{first5}\"; on screen: {on_screen}\n\n"
            f"SCRIPT AND STORYBOARD:\n{json.dumps(script, ensure_ascii=False)}\n\n"
            'Reply as JSON: {"overall": x, "items": {"topic_potential": x, ...every line...}, "fixes": ["..."]}')


def ask(cred: tuple[str, str, str], prompt: str) -> dict:
    url, model, tok = cred
    body = json.dumps({"model": model, "messages": [{"role": "user", "content": prompt}], "temperature": 0.2,
                       "max_tokens": 1500, "response_format": {"type": "json_object"}}).encode()
    req = urllib.request.Request(url, data=body, method="POST", headers={
        "Authorization": f"Bearer {tok}", "Content-Type": "application/json", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        out = json.loads(r.read())
    return json.loads(out["choices"][0]["message"]["content"])


def clean(m: dict) -> dict:
    items = {k: float(m["items"][k]) for k in gates.TOPIC_RUBRIC if k in (m.get("items") or {})}
    return {"overall": float(m["overall"]), "items": items, "fixes": [str(f) for f in m.get("fixes") or []][:3]}


def run(queue: Path = ROOT / "topics" / "queue", per_run: int = PER_RUN, asker=ask) -> list[str]:
    cred = credentials()
    if not cred:
        print("GPT reviewer skipped: add the secret GH_MODELS_TOKEN (free GitHub Models) or OPENAI_API_KEY to "
              "blobbyworldllc-lab/gus-asks-why-pipeline (Settings > Secrets and variables > Actions)")
        return []
    scores, done = gates.load(), []
    for p in sorted(queue.glob("*.json")):
        if len(done) >= per_run:
            break
        spec = json.loads(p.read_text())
        if flow.facts_ok(spec) or flow.storyboard_ok(spec) or flow.story_ok(spec) or flow.title_ok(spec):
            continue                                       # fails a code check: no point paying for a review
        h = gates.lines_hash(spec)
        entry = scores["topic"].get(p.name)
        if not entry or entry.get("lines_hash") != h:
            entry = {"lines_hash": h, "rubric": "v3", "reviewers": {}}
        if NAME in entry["reviewers"]:
            continue
        try:
            entry["reviewers"][NAME] = clean(asker(cred, packet(spec)))
        except Exception as e:                             # one bad answer never stops the daily run
            print(f"GPT review of {p.name} failed: {type(e).__name__}")
            continue
        scores["topic"][p.name] = entry
        done.append(p.name)
        m = entry["reviewers"][NAME]
        print(f"GPT reviewed {p.name}: overall {m['overall']}, lowest "
              f"{min(m['items'], key=m['items'].get) if m['items'] else '-'}")
    if done:
        gates.SCORES.write_text(json.dumps(scores, indent=1, ensure_ascii=False))
    return done


def main() -> None:
    run()


if __name__ == "__main__":
    main()
