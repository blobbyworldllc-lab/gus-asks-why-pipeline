"""Shorts cut from a posted film (owner 2026-12-29: "we can split those out into shorts"; AGENTS.md rule 15; owner
2026-12-30: "Will the daily shorts keep posting, or should I be coming in doing your personal assistant?").

Every chapter of a film Vijay approved and posted (inbox/done-long-<slug>.json) is a standalone story with its own
hook and payoff, already in his fish style. This turns each 16:9 chapter into a 9:16 Short spec with the same words
and the same acting, moved onto the tall canvas, and queues it. Vijay's approval of the film is the review for
these words (topics/gates.py::film_approved): the Short keeps a hash of the chapter's lines, so any change to the
words needs a normal review again. Every code check of the flow still runs on it.

  python topics/film_shorts.py            queue every unposted chapter of every posted film
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOPICS = ROOT / "topics"
COMP = TOPICS / "compilations"
QUEUE = TOPICS / "queue"
DONE = ROOT / "inbox"

# the tall canvas's slots (the same ones the hand-cut skunk Short used): a question at the top, notes in the lower
# middle clear of the Shorts buttons (right 15%) and the caption bar (bottom 20%), close-up panels top left
Q = dict(x=540, y=480, size=80, max_w=880)
POP = dict(x=560, y=1320, size=72, max_w=620)
TOP = dict(x=330, y=470, size=70, max_w=480)
PANEL = dict(x=258, y=525, r=140)


def lines_hash(spec: dict) -> str:
    return hashlib.sha256("\n".join(spec.get("lines", [])).encode()).hexdigest()[:16]


def tall(x: float, y: float) -> tuple[int, int]:
    """Undo the wide chapter's move (1920x1080) back to the tall canvas (1080x1920)."""
    return round(300 + (x - 560) / 1.75), round(380 + (y - 260) / 0.62)


def _title(t: str) -> str:
    small = {"a", "an", "the", "of", "to", "in", "on", "at", "and", "or", "its", "out"}
    words = t.strip().split()
    return " ".join(w if (i and w.lower() in small) else w[:1].upper() + w[1:] for i, w in enumerate(words))


def _sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def to_short(ch: dict, film: str, chapter_file: str) -> dict:
    st = copy.deepcopy(ch["stage"])
    if "water_y" in st:
        st["water_y"] = tall(0, st["water_y"])[1]
    if "branch" in st:
        x0, y, x1 = st["branch"]
        st["branch"] = [tall(x0, y)[0], tall(x0, y)[1], min(1080, tall(x1, y)[0])]
    for part in st.values():
        if not isinstance(part, dict):
            continue
        for b in part.get("beats", []):
            if b["do"] == "note":
                slot = Q if b.get("style") == "question" else (TOP if b.get("y", 0) < 500 else POP)
                b.update(slot)
            elif b["do"] == "panel":
                b.update(PANEL)
                if b.get("point"):
                    b["point"] = list(tall(*b["point"]))
            else:
                if "x" in b and "y" in b:
                    b["x"], b["y"] = tall(b["x"], b["y"])
                if "size" in b:
                    b["size"] = min(480, round(b["size"] / 0.75 * 0.85))
                if "dy" in b:
                    b["dy"] = round(b["dy"] / 0.8)
    st["acting"] = True
    lines = list(ch["lines"])
    story = dict(ch.get("story") or {})
    animal = re.sub(r"^\d+-", "", Path(chapter_file).stem)
    num = lines[story.get("number", 2)] if story.get("number") is not None else lines[2]
    hook = next((s for s in _sentences(num) if re.search(r"\d", s)), _sentences(lines[0])[0])
    title = _title(ch["title"])
    tag = re.sub(r"[^a-z]", "", animal.lower())
    srcs = [f["source"] for f in ch.get("facts", []) if str(f.get("source", "")).startswith("http")]
    return {
        "title": title,
        "description": f"{hook}\n{title}\n#Shorts #Why #{tag} #animalfacts",
        "tags": list(dict.fromkeys(ch.get("tags", []) + ["animals", "animal facts", "why"])),
        "lines": lines,
        "subject": "animals",
        "why_views": f"Animal weapon, the channel's winning type; a chapter of the posted film {film}, cut to 9:16 "
                     f"(AGENTS rule 15)",
        "draw": ch.get("draw"),
        "stage": st,
        "facts": ch.get("facts", []),
        "sources": srcs,
        "story": dict(story, loop=True),
        "narrator": {"tts": "kokoro", "voice": "af_heart"},
        "film": film,
        "film_chapter": chapter_file,
        "film_lines_hash": lines_hash(ch),
    }


def posted_films() -> list[str]:
    return sorted(f.name[len("done-long-"):-5] for f in DONE.glob("done-long-*.json"))


def queued_or_posted(name: str) -> bool:
    k = re.sub(r"^\d+[a-z]?-", "", name)
    for d in (QUEUE, TOPICS / "used", TOPICS / "gate1_failed", TOPICS / "rejected"):
        if d.exists() and any(re.sub(r"^\d+[a-z]?-", "", p.name) == k for p in d.glob("*.json")):
            return True
    return False


def queue_all() -> list[str]:
    sys.path.insert(0, str(TOPICS))
    import compilation
    out = []
    for film in posted_films():
        d = COMP / film
        if not (d / "plan.json").exists():
            continue
        plan = json.loads((d / "plan.json").read_text())
        for i, cf in enumerate(plan["chapters"]):
            ch = json.loads((d / "chapters" / cf).read_text()) if (d / "chapters" / cf).exists() else None
            if not ch:
                continue
            name = f"00f{i:02d}-film-{Path(cf).stem.split('-', 1)[1]}.json"
            if queued_or_posted(name):
                continue
            (QUEUE / name).write_text(json.dumps(to_short(ch, film, cf), indent=1, ensure_ascii=False))
            out.append(name)
    return out


if __name__ == "__main__":
    print("\n".join(queue_all()) or "nothing new to queue")
