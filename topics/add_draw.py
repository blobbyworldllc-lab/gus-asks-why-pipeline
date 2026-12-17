"""Give every queued script a "draw" block so it can be made in the free code-drawn style
(owner 2026-12-17). One cheap Gemini TEXT call for all scripts that lack one; no picture API.
Every block is checked here (shape, text lengths, real Twemoji icon) and dropped if it fails,
so a bad block never reaches the render. Runs inside refill.py on GitHub Actions.
"""
from __future__ import annotations
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QUEUE = ROOT / "topics" / "queue"
THEMES = {"sky", "ocean", "desert", "forest", "night", "lab", "city", "snow", "reef"}
PROMPT = """You plan the pictures for kids science Shorts drawn with simple code: Captain Gus (a cartoon
sea captain) points at big emoji icons with short UPPERCASE labels on a bold colored backdrop.
For EACH script below return one draw plan. The pictures must show exactly what each narration line says.
Return JSON: {{"plans": [{{"file": <file>, "theme": one of {themes},
  "hook": {{"emoji": one emoji for line 1's subject, "question": line 1's question in at most 28 characters}},
  "middle": {{"painter": "g_chain", "steps": [2 or 3 of {{"emoji": one emoji, "label": at most 22 characters}}]}}
            (the steps line 2 describes, in order; use "g_labels" with "emoji" and "labels" (1-3, each at most
            22 characters) instead when line 2 names parts of one thing),
  "payoff": {{"emoji": one emoji, "answer": the answer line 3 states, at most 40 characters}}}}]}}
All text UPPERCASE. Each emoji is one standard emoji (no flags, no skin tones, no people with jobs).
Nothing gross is shown up close: pick a polite icon instead.
Scripts:
{scripts}"""


def _emoji_ok(e: str) -> bool:
    try:
        sys.path.insert(0, str(ROOT / "codeart"))
        import emoji
        emoji.fetch(e)
        return True
    except Exception:
        return False


def valid(d: dict) -> str | None:
    """Return why a draw block is not usable, or None when it is fine."""
    try:
        up = lambda s, n: isinstance(s, str) and 0 < len(s) <= n and s == s.upper()
        if d.get("theme") not in THEMES:
            return "theme"
        h, m, p = d["hook"], d["middle"], d["payoff"]
        if not up(h["question"], 28) or not up(p["answer"], 40):
            return "hook/answer text"
        icons = [h["emoji"], p["emoji"]]
        if m.get("painter") == "g_chain":
            st = m["steps"]
            if not 2 <= len(st) <= 3 or not all(up(s["label"], 22) for s in st):
                return "chain steps"
            icons += [s["emoji"] for s in st]
            m = {"painter": "g_chain", "steps": [{"emoji": s["emoji"], "label": s["label"]} for s in st]}
        elif m.get("painter") == "g_labels":
            if not 1 <= len(m["labels"]) <= 3 or not all(up(x, 22) for x in m["labels"]):
                return "labels"
            icons.append(m["emoji"])
        else:
            return "painter"
        for e in icons:
            if not _emoji_ok(e):
                return f"icon {e!r}"
    except (KeyError, TypeError):
        return "shape"
    return None


def main() -> int:
    todo = [p for p in sorted(QUEUE.glob("*.json")) if "draw" not in json.loads(p.read_text())]
    if not todo:
        print("draw plans: every queued script has one"); return 0
    sys.path.insert(0, str(ROOT / "topics"))
    import refill
    k = refill.key(); model = refill.pick_model(k)
    scripts = "\n".join(json.dumps({"file": p.name, "lines": json.loads(p.read_text())["lines"]}) for p in todo)
    plans = refill.ask(k, model, PROMPT.format(themes=sorted(THEMES), scripts=scripts)).get("plans", [])
    added = 0
    for plan in plans:
        p = QUEUE / str(plan.pop("file", ""))
        if p not in todo:
            continue
        why = valid(plan)
        if why:
            print(f"draw plan for {p.name} dropped: {why}"); continue
        s = json.loads(p.read_text()); s["draw"] = plan
        p.write_text(json.dumps(s, indent=1, ensure_ascii=False) + "\n"); added += 1
    print(f"draw plans: added {added} of {len(todo)} with {model}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
