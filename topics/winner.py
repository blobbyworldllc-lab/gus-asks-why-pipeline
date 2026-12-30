"""WINNER GATE (owner 2026-12-17: "Make sure the topic is a winning topic and it will get maximum views...
don't create a repetition of any existing topics... make sure it's a really cool fact, and then start
building the animation and posting it." He no longer previews; these checks decide instead.)

Measured on this channel (topics/stats.json, 41 Shorts): every 1K+ Short has a direct title that names
one specific odd thing ("Why do wombats poop in cubes?", "How do Death Valley's rocks move by themselves?").
"Why is/don't/doesn't" titles have the best median; the only "Do you know..." title got 10 views, and
textbook topics everyone already knows (popcorn, ears popping, golf ball dimples) got under 40.
problems(spec) lists every reason a script is not a winner; [] means it may be built and posted.
next.py skips a failing script (sets it aside in topics/rejected/), claude_inbox refuses to upload one.
"""
from __future__ import annotations
import re

TEXTBOOK = ("sky blue", "rainbow", "popcorn", "ears pop", "leaves change", "ocean salty", "sea salty",
            "golf ball", "dimples", "thunder", "hiccup", "reading in a car", "onion",
            "seasons", "stars twinkle", "ice float", "water bear", "tardigrade", "astronauts grow")
COOL = ("secret", "explod", "boil", "shoot", "squirt", "bullet", "blood", "slime", "glow", "zap", "flash",
        "accident", "invent", "giant", "tiny", "three hearts", "never", "always", "disappear", "vanish",
        "regrow", "grow back", "baby", "immortal", "faster", "hotter", "bigger", "pink", "crystal", "float",
        "upside", "same side", "one eye", "fingerprint", "magic", "trick", "weird", "strange", "boom")


def problems(spec: dict) -> list[str]:
    out = []
    t = spec.get("title", "").strip()
    tl = t.lower()
    if not re.match(r"^(why|how|what if)\b", tl):
        out.append(f"title must be a direct Why/How/What if question like the 1K+ Shorts, got {t!r}")
    if not t.endswith("?") or len(t) > 70:
        out.append("title must be one question, at most 70 characters")
    if tl.startswith("do you know"):
        out.append("'Do you know...' titles flopped (10 views)")
    text = (t + " " + " ".join(spec.get("lines", []))).lower()
    hit = [w for w in TEXTBOOK if w in tl]
    if hit:
        out.append(f"textbook topic everyone already knows ({', '.join(hit)}): these got under 40 views")
    if not any(w in text for w in COOL):
        out.append("no wow in it: the fact must be strange, extreme or surprising")
    if len(spec.get("why_views", "").strip()) < 15 and spec.get("subject") != "what if":
        out.append("no reason written for why it will get views (why_views)")
    if not 3 <= len(spec.get("lines", [])) <= 5:     # 3-5 since 2026-12-28: room for the number and the how
        out.append("needs 3 to 5 narration lines")
    import packaging                         # owner 2026-12-30: the description must be perfect on Shorts too
    out += packaging.description_problems(spec.get("description", ""))
    return out
