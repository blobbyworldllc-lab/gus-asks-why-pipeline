"""Free draw plans built in code: no AI call, no picture API, no cost (owner 2026-12-22:
"Switch gus-asks-why-pipeline to a $0 free code-drawn scene renderer ... zero Gemini image API calls").

plan(spec) turns a queue script's three narration lines into the "draw" block codeart/run.py renders:
  hook    question = a phrase lifted from line 1 (so every word on screen is said in that scene)
  middle  g_chain steps = the "..." beats of line 2 (g_labels when line 2 has only one beat)
  payoff  answer = what line 3's "Now you know ..." says, else its first real sentence
Icons come from a fixed keyword table of Twemoji that exist; the backdrop theme from the topic words.
Every text is lifted from its own scene's narration, so the sync check (rule 23) always passes.
Deterministic: the same script always gets the same plan.

ensure(spec) adds a plan only when the script has none, so hand-written or Gemini-text plans still win.
"""
from __future__ import annotations

import json
import re

STOP = {"a", "an", "the", "and", "or", "of", "to", "in", "on", "at", "by", "for", "is", "it", "its", "it's",
        "your", "you", "do", "does", "did", "be", "are", "was", "not", "no", "so", "as", "with", "from", "up",
        "why", "what", "how", "who", "this", "that", "than", "then", "can", "has", "have", "they", "their",
        "our", "we", "my", "me", "out", "all", "too", "just", "know", "which", "when", "where", "if", "there",
        "here", "now", "will", "would", "could", "should", "really", "even", "still", "also", "every", "ever",
        "right", "only", "one", "some", "very", "super", "secret", "weird", "wait", "boom", "pop", "once",
        "but", "he", "she", "him", "her", "his", "them", "these", "those", "into", "over", "just", "first"}
LEAD_TRIM = {"a", "an", "the", "and", "so", "but", "then", "now", "even", "only", "just", "when", "while",
             "because", "it", "it's", "its", "is", "of", "to", "in", "on", "at", "by", "for", "with", "or"}
END_TRIM = LEAD_TRIM | {"that", "this", "which", "who", "has", "have", "are", "was", "were", "be", "can",
                        "its", "their", "your", "our", "his", "her", "my", "from", "into", "out", "up", "all",
                        "very", "so", "not", "no", "almost", "way", "much", "more", "most", "big", "giant",
                        "tiny", "little", "whole", "own", "same", "about", "really", "super", "each", "many",
                        "named", "an", "the", "a", "than", "like", "as", "were", "will", "would", "could"}
# a cut phrase ends best right before one of these (the next part of the sentence starts there)
BREAK = {"at", "has", "have", "had", "is", "are", "was", "were", "gives", "give", "can", "can't", "that", "with",
         "in", "on", "of", "for", "to", "into", "than", "and", "but", "because", "so", "when", "while", "like",
         "as", "by", "from", "under", "inside", "until", "just", "only", "every", "there", "would", "will"}

# word stem -> Twemoji (every icon here is a plain object or animal that Twemoji has; checked in tests)
ICONS = [
    ("sea cucumber", "🥒"), ("cucumber", "🥒"), ("shrimp", "🦐"), ("octopus", "🐙"), ("jellyfish", "🪼"),
    ("dolphin", "🐬"), ("whale", "🐳"), ("shark", "🦈"), ("fish", "🐟"), ("crab", "🦀"), ("eel", "⚡"),
    ("hagfish", "🐟"), ("axolotl", "🦎"), ("lizard", "🦎"), ("coyote", "🐺"), ("sloth", "🦥"), ("moth", "🦋"),
    ("koala", "🐨"), ("hippo", "🦛"), ("cat", "🐱"), ("bee", "🐝"), ("beetle", "🪲"), ("frog", "🐸"),
    ("bird", "🐦"), ("snake", "🐍"), ("toad", "🐸"), ("wombat", "🐻"), ("ant", "🐜"), ("algae", "🌿"),
    ("ship", "🚢"), ("boat", "⛵"), ("submarine", "🌊"), ("sailor", "⚓"), ("anchor", "⚓"), ("knot", "🪢"),
    ("life jacket", "🦺"), ("jacket", "🦺"), ("airplane", "✈️"), ("plane", "✈️"), ("window", "🪟"),
    ("bus", "🚌"), ("car", "🚗"), ("train", "🚂"), ("rocket", "🚀"),
    ("moon", "🌙"), ("sun", "☀️"), ("mars", "🔴"), ("planet", "🪐"), ("ring", "🪐"), ("earth", "🌍"),
    ("star", "⭐"), ("space", "🚀"), ("tunnel", "🕳️"), ("hole", "🕳️"), ("spin", "🌀"),
    ("oxygen", "💨"), ("air", "💨"), ("water", "💧"), ("ocean", "🌊"), ("sea", "🌊"), ("wave", "🌊"),
    ("rock", "🪨"), ("ice", "🧊"), ("cold", "🥶"), ("freez", "🥶"), ("snow", "❄️"), ("fire", "🔥"),
    ("hot", "🔥"), ("light", "💡"), ("red", "🔴"), ("green", "🟢"), ("yellow", "🟡"), ("orange", "🟠"),
    ("pink", "🩷"), ("night", "🌙"), ("dark", "🌑"), ("crystal", "💎"), ("cave", "⛰️"), ("lake", "🏞️"),
    ("salt", "🧂"), ("desert", "🌵"), ("jungle", "🌴"), ("tree", "🌳"), ("fur", "🦥"), ("egg", "🥚"),
    ("honey", "🍯"), ("germ", "🦠"), ("sugar", "🍬"), ("sweet", "🍬"), ("popsicle", "🍧"), ("ice pop", "🍧"),
    ("soda", "🥤"), ("cup", "🥤"), ("stick", "🥢"), ("ice cream", "🍦"), ("banana", "🍌"), ("bread", "🍞"),
    ("yeast", "🍞"), ("bubble", "🫧"), ("burr", "🌰"), ("velcro", "🧷"), ("slinky", "🌀"), ("spring", "🌀"),
    ("brain", "🧠"), ("nerve", "⚡"), ("blood", "🩸"), ("heart", "❤️"), ("eye", "👀"), ("finger", "☝️"),
    ("hand", "✋"), ("mouth", "👄"), ("tongue", "👅"), ("tickl", "🤭"), ("giggl", "😂"), ("hair", "💈"),
    ("skin", "✋"), ("goosebump", "🥶"), ("phone", "☎️"), ("hello", "👋"), ("ahoy", "📣"), ("bell", "🔔"),
    ("school", "🏫"), ("clock", "🕐"), ("minute", "⏱️"), ("hour", "⏰"), ("time", "⏰"), ("year", "📅"),
    ("electric", "⚡"), ("shock", "⚡"), ("jump", "🦘"), ("float", "🛟"), ("sink", "⚓"), ("nail", "🔩"),
    ("steel", "🔩"), ("magnet", "🧲"), ("friction", "🧊"), ("slime", "🫧"), ("poop", "💩"), ("smell", "👃"),
    ("weapon", "🛡️"), ("shield", "🛡️"), ("defen", "🛡️"), ("escape", "💨"), ("fast", "⚡"), ("speed", "⚡"),
    ("push", "👉"), ("pressure", "👉"), ("grow", "🌱"), ("regrow", "🌱"), ("forever", "♾️"), ("young", "🐣"),
    ("scientist", "🔬"), ("invent", "💡"), ("accident", "💥"), ("kid", "🧒"),
]
FILL_STEPS = ["👀", "⚡", "✨"]
SUBJECT_ICON = {"animals": "🐾", "ships": "🚢", "space": "🪐", "body": "🧠", "food": "🍽️", "history": "📜",
                "inventions": "💡", "places": "🗺️", "what if": "🤔", "everyday things": "🔍"}

THEMES = [  # first topic word that matches picks the backdrop
    ("reef", ("shrimp", "jellyfish", "octopus", "coral", "fish", "eel", "axolotl", "cucumber", "archerfish")),
    ("ocean", ("ship", "sailor", "boat", "sea", "ocean", "submarine", "dolphin", "whale", "knot", "life jacket",
               "float", "hippo")),
    ("night", ("moon", "space", "star", "planet", "mars", "rings", "sun ", "spinning", "tunnel", "earth")),
    ("desert", ("desert", "lizard", "coyote", "camel", "sand", "dead sea")),
    ("snow", ("ice", "cold", "freeze", "frozen", "popsicle", "snow", "goosebump")),
    ("forest", ("tree", "jungle", "sloth", "bee", "honey", "koala", "forest", "burr", "velcro", "cat")),
    ("lab", ("brain", "tickle", "germ", "blood", "electric", "friction", "slinky", "bread", "banana", "phone")),
    ("city", ("bus", "school", "airplane", "minute", "clock")),
]


def _words(text: str) -> list[str]:
    return text.replace("\u2019", "'").split()


def _bare(w: str) -> str:
    return re.sub(r"[^a-z0-9']", "", w.lower())


def _clean(w: str) -> str:
    """Keep letters, digits, apostrophes and hyphens; uppercase."""
    return re.sub(r"[^A-Za-z0-9'\-]", "", w).upper()


def _phrase(text: str, limit: int, lead_stop: set[str] = LEAD_TRIM) -> str:
    """Longest run of the text's own words, from its first useful word, that fits in limit characters."""
    ws = [w for w in _words(text) if _clean(w)]
    i = 0
    while i < len(ws) - 1 and (_bare(ws[i]) in lead_stop or _bare(ws[i]) in STOP):
        i += 1
    out: list[str] = []
    cut = False
    rest = ws[i:]
    for j, w in enumerate(rest):
        cw = _clean(w)
        if len(" ".join(out + [cw])) > limit:
            cut = True
            # back off to the last spot where a new part of the sentence starts (keep 2+ words)
            stops = [k for k in range(3, len(out) + 1) if _bare(rest[k]) in BREAK]
            if stops:
                out = out[:stops[-1]]
            break
        out.append(cw)
        if w.rstrip("\"'")[-1:] in ".!?,:;":             # stop at the end of the sentence or clause
            if w.rstrip("\"'")[-1:] in ",:;" and sum(_bare(x) not in STOP for x in out) < 2 and j + 1 < len(rest):
                return _phrase(" ".join(rest[j + 1:]), limit, lead_stop)   # "In 1905, a boy..." -> "A BOY..."
            break
    while len(out) > 1 and _bare(out[-1]) in END_TRIM:
        out.pop()
    return " ".join(out)


def _has_content(text: str) -> bool:
    return any(_bare(w) not in STOP and len(_bare(w)) >= 2 for w in _words(text))


def icon(text: str, fallback: str) -> str:
    low = " " + re.sub(r"[^a-z ]", " ", text.lower()) + " "
    best = None
    for stem, e in ICONS:                                  # earliest mention in the text wins
        m = re.search(r"\b" + re.escape(stem), low)
        if m and (best is None or m.start() < best[0]):
            best = (m.start(), e)
    return best[1] if best else fallback


def theme(spec: dict) -> str:
    text = " " + " ".join([spec.get("title", "")] + list(spec.get("tags", []))).lower() + " "
    for name, words in THEMES:
        if any(w in text for w in words):
            return name
    return "sky"


def _sentences(line: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+", line.strip()) if s]


def _hook(line: str) -> str:
    first = next((s for s in _sentences(line) if "?" in s), _sentences(line)[0])
    q = _phrase(first.rstrip("?!. "), 27)
    return (q or _phrase(line, 27)) + "?"


def _beats(line: str) -> list[str]:
    out = []
    for part in re.split(r"\.\.\.|\u2026|(?<=[.!?])\s+", line):
        part = re.sub(r"^\s*(and |so |but )?wait( for it)?[,.!]*\s*", "", part.strip(), flags=re.I)
        part = re.sub(r"^\s*(and |so |but )", "", part, flags=re.I).strip(" ,.!?")
        if part and _has_content(part):
            out.append(part)
    return out


def _answer(line: str) -> str:
    sents = [s for s in _sentences(line) if _has_content(s)]
    for s in reversed(sents):
        m = re.match(r"\s*now you know\s+(.*)", s, flags=re.I)
        if m and len([w for w in _words(m.group(1)) if _bare(w) not in STOP]) >= 2:
            return _phrase(m.group(1).rstrip("!.?"), 40, LEAD_TRIM - {"why", "how"})
    body = [s for s in sents if not re.match(r"\s*now you know", s, flags=re.I)] or sents
    return _phrase(body[0].split(",")[0].rstrip("!.?"), 40)


def plan(spec: dict) -> dict:
    lines = spec["lines"]
    if len(lines) != 3:
        raise ValueError(f"need 3 narration lines, got {len(lines)}")
    topic = " ".join([spec.get("title", "")] + list(spec.get("tags", [])))
    hook_emoji = icon(topic, SUBJECT_ICON.get(spec.get("subject", ""), "❓"))
    beats = _beats(lines[1])
    if len(beats) >= 2:
        steps, used = [], set()
        for k, b in enumerate(beats[:3]):
            e = icon(b, FILL_STEPS[k])
            if e in used:
                e = next(f for f in FILL_STEPS if f not in used)
            used.add(e)
            steps.append({"emoji": e, "label": _phrase(b, 22)})
        middle = {"painter": "g_chain", "steps": steps}
    else:
        middle = {"painter": "g_labels", "emoji": icon(lines[1], hook_emoji),
                  "labels": [_phrase(beats[0] if beats else lines[1], 22)]}
    ans = _answer(lines[2])
    return {"theme": theme(spec),
            "hook": {"emoji": hook_emoji, "question": _hook(lines[0])},
            "middle": middle,
            "payoff": {"emoji": icon(ans + " " + lines[2], "💡"), "answer": ans}}


SAFE = {"hook": "❓", "payoff": "💡", "middle": "👀"}


def safe_icons(d: dict, ok=lambda e: False) -> dict:
    """Swap every icon that ok() rejects for a plain one Twemoji always has (default: swap them all).
    Tolerates missing hook/middle/payoff/emoji (run 78: reserve bat draw had only hook emoji,
    KeyError 'payoff' killed both slots) by filling plain defaults."""
    d = json.loads(json.dumps(d or {}))
    for part in ("hook", "middle", "payoff"):
        if not isinstance(d.get(part), dict):
            d[part] = {}
        d[part].setdefault("emoji", SAFE[part])
        if not ok(d[part]["emoji"]):
            d[part]["emoji"] = SAFE[part]
    d["hook"].setdefault("question", "")
    d["payoff"].setdefault("answer", "")
    m = d["middle"]
    if "steps" in m:
        for k, st in enumerate(m["steps"]):
            st.setdefault("emoji", FILL_STEPS[k % len(FILL_STEPS)])
            if not ok(st["emoji"]):
                st["emoji"] = FILL_STEPS[k % len(FILL_STEPS)]
    return d


TWEMOJI = ("https://raw.githubusercontent.com/jdecked/twemoji/main/assets/svg/{}.svg",
           "https://cdn.jsdelivr.net/gh/jdecked/twemoji@latest/assets/svg/{}.svg")
_OK: dict = {}


def _names(ch: str) -> list[str]:
    """Twemoji file names for an emoji (same rule as codeart/emoji.candidates, without needing cairo)."""
    cps = [ord(x) for x in ch.strip()]
    stripped = [cp for cp in cps if cp != 0xFE0F]
    out = []
    for c in ((cps if 0x200D in cps else stripped), stripped, cps):
        n = "-".join(f"{cp:x}" for cp in c)
        if n and n not in out:
            out.append(n)
    return out


def icon_ok(e: str) -> bool:
    """True when Twemoji has this icon. Needs no cairo, so it works before the engine's deps are installed
    (on 2026-12-22 the cairo-based check failed for every icon on GitHub and swapped them all for plain ones)."""
    if not isinstance(e, str) or not e.strip():
        return False
    if e in _OK:
        return _OK[e]
    import urllib.request
    ok = False
    for name in _names(e):
        for url in TWEMOJI:
            try:
                with urllib.request.urlopen(urllib.request.Request(url.format(name), method="HEAD"), timeout=15) as r:
                    ok = r.status == 200
            except Exception:
                ok = False
            if ok:
                break
        if ok:
            break
    _OK[e] = ok
    return ok


_fetchable = icon_ok


def _sync_problems(spec: dict) -> list[str]:
    try:
        import run, sync   # codeart/run.py and codeart/sync.py
        return sync.script_problems(run.build_script(spec))
    except SystemExit as e:
        return [str(e)]
    except Exception as e:   # a malformed plan
        return [f"bad plan: {e}"]


def ensure(spec: dict) -> dict:
    """Give spec a draw plan if it lacks one and send it to the free code-drawn engine. Returns spec.
    A plan whose icon Twemoji can't serve gets plain icons instead, so the render never stops on an icon."""
    if spec.get("draw") and not spec.get("stage") and _sync_problems(spec):   # a drawn stage never shows "draw"
        # e.g. "OXYGEN GONE FOR 5 SECONDS?" while the narration says "five": the render would fail its
        # sync check, so use the code plan, whose words are all lifted from the narration
        print("draw plan replaced (text not said in its scene): " + "; ".join(_sync_problems(spec))[:200])
        spec.pop("draw")
    if not spec.get("draw"):
        spec["draw"] = plan(spec)
        spec["draw_source"] = "autoplan"
    d = spec["draw"]
    lines = spec.get("lines") or []
    if isinstance(d, dict):
        hook = d.setdefault("hook", {}); pay = d.setdefault("payoff", {})
        if not hook.get("question"):
            hook["question"] = _hook(lines[0]) if lines else spec.get("title", "")
        if not pay.get("answer"):
            pay["answer"] = _answer(lines[-1]) if lines else spec.get("title", "")
        if not pay.get("emoji"):
            pay["emoji"] = hook.get("emoji") or SAFE["payoff"]
    spec["draw"] = safe_icons(spec["draw"], _fetchable)
    spec["engine"] = "code"
    return spec


if __name__ == "__main__":   # python codeart/autoplan.py topics/queue/*.json  -> prints each plan
    import sys
    from pathlib import Path
    for f in sys.argv[1:]:
        print(Path(f).name, json.dumps(plan(json.loads(Path(f).read_text())), ensure_ascii=False))
