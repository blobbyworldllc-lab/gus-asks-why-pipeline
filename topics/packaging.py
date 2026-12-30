"""Packaging gate for every Short and every long video (owner 2026-12-30: "the icon that will be clicked on ...
should be very, very, very, very enticing. Don't pick something dumb", "the wording of the description and also
the title, everything needs to be perfect", "This should be true for shorts and videos").

Code can only check what code can see: the words. Whether a thumbnail is enticing is judged by the reviewer on
the picture (AGENTS.md rule 19); these checks block the cheap mistakes before any upload."""
import re

OPENERS = ("why", "how", "what")
FILLER = ("in this video", "hey guys", "welcome back", "don't forget to")


def title_problems(title: str, long: bool = False) -> list[str]:
    t = (title or "").strip()
    out = []
    if not t.lower().startswith(OPENERS):
        out.append(f"title must open with Why, How or What (the keyword-first question that wins), got {t!r}")
    if "?" not in t:
        out.append("title must ask its question with a ?")
    if not 20 <= len(t) <= 70:
        out.append(f"title is {len(t)} characters (20-70 so it is not cut off on a phone)")
    shout = [w for w in re.findall(r"[A-Za-z]+", t) if len(w) > 3 and w.isupper()]
    if len(shout) > 1:
        out.append("title shouts in capitals (clickbait); keep the big words for the thumbnail")
    return out


def thumb_problems(words: str) -> list[str]:
    n = len(re.findall(r"[A-Za-z0-9']+", (words or "").replace("|", " ")))
    return [] if 1 <= n <= 4 else [f"thumbnail has {n} words (1-4 big words that say what the picture shows)"]


def description_problems(desc: str, long: bool = False) -> list[str]:
    d = (desc or "").strip()
    out = []
    first = d.splitlines()[0].strip() if d else ""
    if len(first) < 40:
        out.append("description's first line must hook in a full sentence of 40+ characters (search and the "
                   "preview read only the first two lines)")
    if first.lower().startswith(FILLER):
        out.append("description opens with filler; open with the most surprising fact")
    if "#" not in d:
        out.append("description has no hashtags")
    if long:
        stamps = re.findall(r"^(\d+:\d\d) ", d, re.M)
        if not stamps or stamps[0] != "0:00" or len(stamps) < 3:
            out.append("long video description needs chapter timestamps from 0:00 (YouTube makes them chapters)")
    return out


def problems(title: str, description: str | None = None, thumb_words: str | None = None, long: bool = False):
    out = title_problems(title, long)
    if thumb_words is not None:
        out += thumb_problems(thumb_words)
    if description is not None:
        out += description_problems(description, long)
    return out
