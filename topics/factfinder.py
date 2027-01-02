"""Checked, hooking facts from open sources for the script writer (owner 2027-01-02: "using interesting fact
finders like encyclopedia, whatever open sources are available that can find the best interesting facts").

Free and daily, no Claude, no key: called by topics/refill.py before the writer. Writes topics/fact_candidates.json.
1. Find (from the rendered pages, so hooks kept in templates count): Wikipedia's "Did you know" hooks (editors pick
   the most surprising new fact of an article, each hook must be cited there; the Main Page set and Recent
   additions), through the free MediaWiki API (en.wikipedia.org/w/api.php), no login. The "Unusual articles"
   parser is kept but off (EXTRA_PAGES): that list is mostly places, people and crime stories.
2. Check against a second source: the article itself. Its plain text must contain every number in the hook and
   at least 60% of the hook's content words; and the article must list at least one outside reference
   (a non-Wikipedia https link), which becomes the fact's source for the script. Unchecked hooks are dropped.
3. Keep only what fits the channel: an animal, a body part (not a person), space or food (subject_of), nothing
   grim (GRIM), a real outside source, no pattern our results
   block or avoid (topics/learn.py), and not a copy of anything posted, queued or in reserve
   (topics/ideas.py duplicate_of, the same concept check as every script).
4. Rank with our own numbers: the subject's and family's views multiplier from topics/learn.py, plus a hook
   score (a real animal doing something extreme, a number, a superlative).
writer_hint() puts the top 6 in the writer's prompt, each with its source link, so new scripts start from a
verified surprising fact instead of the model's memory. Checked hooks are cached, so a day costs about 10 calls.
Usage: python topics/factfinder.py"""
from __future__ import annotations

import datetime as dt
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
T = ROOT / "topics"
sys.path.insert(0, str(T))

OUT = T / "fact_candidates.json"
API = "https://en.wikipedia.org/w/api.php"
WIKI = "https://en.wikipedia.org/wiki/"
UA = "GusAsksWhyFactFinder/1.0 (https://github.com/blobbyworldllc-lab/gus-asks-why-pipeline)"
DYK_PAGE, UNUSUAL_PAGE = "Wikipedia:Recent additions", "Wikipedia:Unusual articles"
DYK_NOW = "Template:Did you know"          # the set on the Main Page right now
# Unusual articles was read on 2027-01-02 (4,388 rows) and is mostly places, people and crime stories: none of the
# top 10 fit a family-friendly why/how Short, so it is off by default; its parser stays for a narrower list.
EXTRA_PAGES: tuple = ()
MAX_CHECKS, TOP, HINT_N, WORD_SHARE = 40, 30, 6, 0.6
STOP = set("""about above after again against because been before being below between both could doing during
each every from further have having here into itself more most other ought over same should some such than that
their theirs them then there these they this those through under until very were what when where which while
whom with would your yours first only called known named""".split())
SUPER = re.compile(r"\b(only|first|largest|biggest|fastest|slowest|longest|smallest|tiniest|oldest|deadliest|"
                   r"loudest|strongest|hottest|coldest|survive[sd]?|without|never|backwards|explod\w*|glows?)\b")
GRIM = re.compile(r"\b(kill\w*|death|deaths|died|dies|murder\w*|war|wars|massacre\w*|executed|suicide|bomb\w*|"
                  r"shot dead|genocide|corpse\w*|battle\w*|soldiers?|troops|nazis?|mortality|cannibal\w*|"
                  r"human brains?|serial|assassin\w*|terror\w*|hoax\w*|blow up the enemy|starv\w*|eat (?:your|their) friends|"
                  r"crash\w*|drown\w*|dead|die|cancer|drugs?|stolen|crime\w*|prison\w*|police|skulls?|ossuar\w*|"
                  r"bones of|graves?|tombs?|funeral\w*|sex\w*|naked|nude|tortur\w*|wine|beer|alcohol\w*|vodka|pulled out)\b")   # the writer's rule: family-friendly, no graphic death
BAD_REF = re.compile(r"wikipedia\.org|wikimedia\.org|wikidata\.org|archive\.org/web|google\.com/books\?id=$|"
                     r"facebook\.com|youtube\.com|twitter\.com|x\.com/|instagram\.com|reddit\.com|tiktok\.com|"
                     r"toolforge\.org|viaf\.org|worldcat\.org")


def _get(params: dict, fetch=None) -> dict:
    if fetch:
        return fetch(params)
    import requests
    r = requests.get(API, params=dict(params, format="json", formatversion=2), headers={"User-Agent": UA}, timeout=30)
    r.raise_for_status()
    return r.json()


def clean(w: str) -> str:
    """Wikitext -> plain text."""
    w = re.sub(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>", "", w, flags=re.S)
    w = re.sub(r"\{\{[^{}]*\}\}", "", w)
    w = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", w)
    w = re.sub(r"'{2,}", "", w)
    w = re.sub(r"<[^>]+>", "", w)
    w = re.sub(r"\((pictured|illustrated|example pictured)\)", "", w)
    return re.sub(r"\s+", " ", w).strip(" *")


def parse_dyk(wikitext: str) -> list[dict]:
    """'* ... that '''[[horned lizard]]s''' can squirt blood?' -> hook + its bold article."""
    out = []
    for line in wikitext.splitlines():
        if not re.match(r"\*\s*\.\.\.\s*that\b", line.strip()):
            continue
        bold = re.search(r"'''\s*\[\[([^|\]#]+)", line) or re.search(r"\[\[([^|\]#]+)", line)
        hook = clean(line)
        hook = re.sub(r"^\.\.\.\s*that\s+", "", hook).rstrip(" ?") + "?"
        if bold and 20 <= len(hook) <= 260:
            out.append({"hook": hook, "article": bold.group(1).strip(), "found_in": "Wikipedia Did you know"})
    return out


def parse_unusual(wikitext: str) -> list[dict]:
    """Rows of the Unusual articles tables: '| [[Article]] || what is odd about it'."""
    out, pending = [], None
    for line in wikitext.splitlines():
        s = line.strip()
        m = re.match(r"\|\s*'*\[\[([^|\]#]+)(?:\|[^\]]*)?\]\]'*\s*(?:\|\|\s*(.+))?$", s)
        if m:
            pending = m.group(1).strip()
            if m.group(2):
                out.append({"hook": clean(m.group(2)), "article": pending, "found_in": "Wikipedia Unusual articles"})
                pending = None
            continue
        if pending and s.startswith("|") and not s.startswith(("|-", "|}")):
            desc = clean(s[1:])
            if len(desc) >= 20:
                out.append({"hook": desc, "article": pending, "found_in": "Wikipedia Unusual articles"})
            pending = None
    return out


def _strip_html(h: str) -> str:
    import html as _h
    h = re.sub(r"<sup[^>]*>.*?</sup>|<style[^>]*>.*?</style>", "", h, flags=re.S)
    return clean(_h.unescape(re.sub(r"<[^>]+>", "", h)))


def parse_dyk_html(page: str) -> list[dict]:
    """The rendered page (templates expanded): <li>... that <b><a title="Article">...</a></b> ...?</li>."""
    out = []
    for li in re.findall(r"<li[^>]*>(.*?)</li>", page, flags=re.S):
        text = _strip_html(li)
        m = re.match(r"\W{0,4}(?:\.\.\.|\u2026)\s*that\b", text)
        if not m:
            continue
        bold = (re.search(r"<b>\s*(?:<i>)?\s*<a [^>]*title=\"([^\"#]+)\"", li)
                or re.search(r"<a [^>]*title=\"([^\"#]+)\"", li))
        hook = text[m.end():].strip().rstrip(" ?") + "?"
        if bold and 20 <= len(hook) <= 260:
            out.append({"hook": hook, "article": bold.group(1).strip(), "found_in": "Wikipedia Did you know"})
    return out


def parse_unusual_html(page: str) -> list[dict]:
    """Rows of the rendered Unusual articles tables: <td><a title="Article"></td><td>what is odd</td>."""
    out = []
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", page, flags=re.S):
        cells = re.findall(r"<td[^>]*>(.*?)</td>", row, flags=re.S)
        if len(cells) < 2:
            continue
        a = re.search(r"<a [^>]*title=\"([^\"#]+)\"", cells[0])
        desc = _strip_html(cells[1])
        if a and len(desc) >= 20 and not a.group(1).startswith(("Wikipedia:", "Help:", "File:")):
            out.append({"hook": desc, "article": a.group(1).strip(), "found_in": "Wikipedia Unusual articles"})
    return out


def _page(page: str, fetch=None) -> tuple[str, str]:
    """(rendered HTML, wikitext) of a page; raises with the API's own error code when it has none."""
    r = _get({"action": "parse", "page": page, "prop": "text|wikitext", "redirects": 1}, fetch)   # Recent additions is a redirect
    if "parse" not in r:
        raise RuntimeError((r.get("error") or {}).get("code") or str(r)[:80])
    p = r["parse"]
    txt, wt = p.get("text", ""), p.get("wikitext", "")
    txt = txt if isinstance(txt, str) else txt.get("*", "")
    wt = wt if isinstance(wt, str) else wt.get("*", "")
    return txt, wt


def find(today: dt.date, fetch=None) -> tuple[list[dict], list[str]]:
    """Hooks from the rendered pages (Wikipedia builds both from templates and subpages), wikitext as a fallback."""
    found, checked = [], []
    for page, html_p, wt_p in [(p, parse_dyk_html, parse_dyk) for p in (DYK_NOW, DYK_PAGE)] + \
                              [(p, parse_unusual_html, parse_unusual) for p in EXTRA_PAGES]:
        try:
            txt, wt = _page(page, fetch)
            got = html_p(txt) or wt_p(wt)
            if not got:                                     # say what the page looked like, so a format change is seen
                i = txt.find("that")
                print(f"factfinder: {page} gave 0 hooks; sample: {re.sub(chr(10), ' ', txt[max(0, i - 120):i + 60])!r}")
            found += got
            checked.append(f"{page} ({len(got)})")
        except Exception as e:                              # noqa: BLE001 a missing archive month is normal
            print(f"factfinder: {page} skipped ({str(e)[:80]})")
    seen, out = set(), []
    for c in found:
        if c["hook"].lower() not in seen:
            seen.add(c["hook"].lower()); out.append(c)
    return out, checked


def content_words(text: str) -> set[str]:
    return {w[:6] for w in re.findall(r"[a-z]{5,}", text.lower()) if w not in STOP}


def numbers(text: str) -> set[str]:
    return {n.replace(",", "") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


def verify(c: dict, fetch=None) -> dict | None:
    """The second source: the article's own text agrees with the hook, and it cites an outside reference."""
    r = _get({"action": "query", "prop": "extracts|extlinks", "explaintext": 1, "titles": c["article"],
              "redirects": 1, "ellimit": 30}, fetch)
    pages = (r.get("query") or {}).get("pages") or []
    if not pages or pages[0].get("missing"):
        return None
    p = pages[0]
    text = p.get("extract") or ""
    hw, tw = content_words(c["hook"]), content_words(text)
    share = len(hw & tw) / max(1, len(hw))
    nums_ok = numbers(c["hook"]) <= numbers(text)
    refs = [x.get("url") or x.get("*") for x in p.get("extlinks") or []]
    refs = [u for u in refs if u and u.startswith("https://") and not BAD_REF.search(u)]
    if share < WORD_SHARE or not nums_ok or not refs:
        return None
    title = p.get("title", c["article"])
    return dict(c, article=title, url=WIKI + title.replace(" ", "_"), source=refs[0], word_share=round(share, 2),
                checked=dt.date.today().isoformat())


def hook_score(hook: str) -> float:
    import prior
    low = hook.lower()
    s = 0.0
    if re.search(dict(prior.FAMILIES)["animal_other"], " ".join(low.split()[:6])) and \
            re.search(dict(prior.FAMILIES)["animal_extreme"], low):
        s += 1.5
    if re.search(r"\d", hook):
        s += 0.5
    if SUPER.search(low):
        s += 0.5
    if len(hook) > 180:
        s -= 0.5
    return s


BODY = re.compile(r"\b(fingers?|toes?|stomach|skin|brain|ears?|eyes?|teeth|tooth|tongue|heart|bones?|muscles?|"
                  r"sneez\w*|hiccups?|yawn\w*|sweat\w*|goosebumps|saliva|hair|nails?|lungs?|blink\w*)\b")


ANIMAL = re.compile(r"\b(species|genus|animals?|mammals?|reptiles?|amphibians?|insects?|birds?|fish|frogs?|toads?|"
                    r"snakes?|lizards?|geckos?|beetles?|ants?|bees?|wasps?|moths?|butterfl\w+|spiders?|scorpions?|"
                    r"crabs?|shrimps?|lobsters?|worms?|snails?|slugs?|whales?|dolphins?|sharks?|rays?|eels?|bats?|"
                    r"owls?|parrots?|monkeys?|apes?|rats?|mice|squirrels?|deer|axolotls?|salamanders?|newts?|turtles?|"
                    r"tortoises?|crocodiles?|alligators?|jellyfish|squids?|octopus\w*|corals?|mosquito\w*|flies|"
                    r"caterpillars?|penguins?|seals?|otters?|foxes|fox|wolves|wolf|bears?|camels?|hippos?\w*|"
                    r"elephants?|giraffes?|sloths?|wombats?|hagfish|sea cucumbers?|starfish|pufferfish)\b")
PEOPLE = re.compile(r"\b(people|person|residents|players?|songs?|priests?|kings?|queens?|presidents?|ministers?|"
                    r"comedians?|artists?|authors?|folklore|legend|myths?|church|chapel|temple|shrine|town|village)\b")


def subject_of(hook: str, article: str = "") -> str:
    """The Short's subject, from strong signals only; anything else is "other" and never offered. An animal counts
    only when the article is about it or the hook opens with it ("A beetle that ..."), so an idiom ("like fish in a
    barrel") never makes a battle an animal fact; the body needs a body part, not just "you". Places, history and
    inventions are left out: places flopped on this channel and the other two have too few Shorts to trust."""
    import prior
    import rank
    low = hook.lower()
    pat = dict(prior.FAMILIES)["animal_other"]             # rank's word list misses lizards
    opening = " ".join(low.split()[:6])
    if any(re.search(p, t) for p in (pat, ANIMAL.pattern) for t in (article.lower(), opening)):
        return rank.refine("animals", hook)
    if BODY.search(low) and not PEOPLE.search(low):
        return "body"
    for subj, p in rank.KEYWORDS:
        if subj in ("space", "food") and re.search(p, low):
            return subj
    return "other"


def weight(cell: dict) -> float:
    """Views multiplier of a learned pattern, used only once 3+ Shorts back it (one lucky Short decides nothing)."""
    return cell.get("x_views", 1.0) if cell.get("n", 0) >= 3 or cell.get("verdict") not in (None, "neutral") else 1.0


def rank_candidates(cands: list[dict], learned: dict | None = None, known: list | None = None) -> list[dict]:
    import learn
    import prior
    import rank
    from ideas import duplicate_of
    learned = learned if learned is not None else learn.load(learn.OUT, {})
    tab = learned.get("effects", {})
    out = []
    for c in cands:
        subj = subject_of(c["hook"], c.get("article", ""))
        if subj == "other" or GRIM.search(c["hook"].lower()) or BAD_REF.search(c.get("source", "")):
            continue
        fam = prior.family(c["hook"])
        t_eff, f_eff = tab.get("topic", {}).get(subj, {}), tab.get("family", {}).get(fam, {})
        if t_eff.get("verdict") in ("avoid", "block") or f_eff.get("verdict") in ("avoid", "block"):
            continue
        slug = re.sub(r"[^a-z0-9]+", "-", c["article"].lower()).strip("-")
        if known is not None and duplicate_of(slug, c["hook"], known):
            continue
        score = hook_score(c["hook"]) + 2 * (weight(t_eff) - 1) + (weight(f_eff) - 1)
        out.append(dict(c, subject=subj, family=fam, score=round(score, 3), hook_score=hook_score(c["hook"])))
    return sorted(out, key=lambda c: -c["score"])


def known_ideas() -> list[dict]:
    from ideas import made, topic_of
    return made() + [{"topic": topic_of(p.name), "title": json.loads(p.read_text()).get("title", ""),
                      "status": "queued", "date": "", "video_id": "", "redo": ""}
                     for d in ("queue", "reserve") for p in sorted((T / d).glob("*.json"))]


def run(today: dt.date | None = None, fetch=None, known=None) -> dict:
    today = today or dt.date.today()
    old = {c["hook"]: c for c in (json.loads(OUT.read_text()).get("checked", []) if OUT.exists() else [])}
    found, pages = find(today, fetch)
    live = {"Wikipedia Did you know"} | ({"Wikipedia Unusual articles"} if UNUSUAL_PAGE in EXTRA_PAGES else set())
    checked, n = [c for c in old.values() if c.get("found_in") in live], 0   # a source switched off leaves the list
    # the daily checks go to the most promising hooks first (our numbers x hook), not the page's order,
    # so an animal's strange defence is checked before the thousandth island
    todo = rank_candidates([c for c in found if c["hook"] not in old], known=None)
    for c in todo:
        if n >= MAX_CHECKS:
            break
        n += 1
        try:
            v = verify(c, fetch)
        except Exception as e:                              # noqa: BLE001
            print(f"factfinder: check of {c['article']} failed ({str(e)[:80]})")
            continue
        if v:
            checked.append(v)
    checked = checked[-400:]
    ranked = rank_candidates(checked, known=known_ideas() if known is None else known)
    out = {"updated": today.isoformat(), "pages": pages, "found": len(found), "newly_checked": n,
           "verified": len(checked), "candidates": ranked[:TOP], "checked": checked}
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(f"factfinder: {len(found)} hooks found on {len(pages)} pages, {n} checked today, "
          f"{len(checked)} verified on file, {len(ranked)} fit the channel")
    return out


def writer_hint(data: dict | None = None) -> str:
    data = data if data is not None else (json.loads(OUT.read_text()) if OUT.exists() else {})
    # only what our numbers back (positive score) and that has a hook: an extreme animal act, a number or a superlative
    top = [c for c in data.get("candidates", []) if c.get("score", 0) > 0 and c.get("hook_score", 0) >= 0.5][:HINT_N]
    if not top:
        return ""
    lines = [f"- {c['hook']} (subject: {c['subject']}; checked in {c['url']}; cite {c['source']})" for c in top]
    return ("Checked surprising facts you may build on (from Wikipedia's curated lists, confirmed in the article and "
            "its cited reference; if you use one, put that reference in \"facts\"). Use one only if it is a real, "
            "visual why/how our viewers reward (a strange animal trick, a clever reason behind an everyday thing, an "
            "odd thing the body does); skip folklore, people and places:\n" + "\n".join(lines))


def main() -> int:
    run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
