"""What our own channel's views say about a topic (owner 2026-12-28: "learn from results"; flow stage 1 and 8).

Free, no Claude. Each title is put in one family (below); a family's prior is the average log-views of our posted
Shorts in it, learned from topics/stats.json (refreshed daily by topics/stats.py). The script reviewers' topic
score is blended with this prior (topics/calibrate.py), so the scorer learns which kinds of Shorts our viewers
actually watch, not only what reviewers think should work.

Families are matched by words in the title, most specific first. They were written on 2026-12-28 from our first
48 Shorts; check them against new results (topics/scorer_check.py) and add a family when a new kind of Short
does not fit any.
"""
from __future__ import annotations

import math
import re

FAMILIES = (
    ("animal_extreme", r"\b(shoot|shoots|squirt|spit|spits|throw up|throws up|guts|blood|poop|boiling|explod\w*|"
                       r"punch\w*|slime|miss|stab|zap\w*|venom|vomit)\b"),
    ("sea_ship", r"\b(sailor|sailors|ship|ships|lighthouse|starboard|port|boat|anchor|knot|knots|submarine)\b"),
    ("animal_other", r"\b(fish|frog|frogs|ant|ants|mole|chameleons?|flamingos?|bears?|wombats?|toads?|snakes?|"
                     r"rattlesnakes?|starfish|star-nosed mole|wood frogs?|water bears?|mole|beetle|shrimp|sloths?|lizard|sea cucumber|hagfish|archerfish|eel|"
                     r"shark|bird|cat|dog|octopus)\b"),
    ("body", r"\b(your|you|we|people|stomach|feet|ears|yawn|shiver|twitch|paper cuts?|carsick|brain freeze|goosebumps|"
             r"tickle|hiccup)\b"),
    ("weather_space", r"\b(lightning|hail|fog|storm|clouds?|sun|stars?|space|solar|oxygen|moon|earth|planet\w*|"
                      r"rain|snow|astronauts?)\b"),
    ("place", r"\b(paris|eiffel|golden gate|yellowstone|uluru|death valley|petrified|north carolina|new york|"
              r"hawaii|crater lake|pentagon)\b"),
)
NEUTRAL = "other"


def family(title: str) -> str:
    t = title.lower()
    animal = re.search(dict(FAMILIES)["animal_other"], t)
    for name, pat in FAMILIES:
        if name == "animal_extreme" and not animal:
            continue                                   # an extreme verb counts only for an animal Short
        if re.search(pat, t):
            return name
    return NEUTRAL


def learn(rows: list[dict]) -> dict:
    """rows: [{"title", "views"}] -> {family: mean log10(views + 1)}, plus "_all"."""
    by: dict = {}
    for r in rows:
        by.setdefault(family(r["title"]), []).append(math.log10(r["views"] + 1))
    out = {f: sum(v) / len(v) for f, v in by.items()}
    allv = [x for v in by.values() for x in v]
    out["_all"] = sum(allv) / max(len(allv), 1)
    return out


def score(title: str, learned: dict) -> float:
    """0-10: the family's average views on our channel (log scale, 10 = 10,000 views)."""
    lv = learned.get(family(title), learned.get("_all", 2.0))
    return max(0.0, min(10.0, lv * 2.5))
