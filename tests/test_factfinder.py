"""Free open-source fact finder (owner 2027-01-02: "interesting fact finders like encyclopedia, whatever open
sources are available"). Offline: the MediaWiki API is faked."""
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "topics"))
import factfinder  # noqa: E402

DYK = """== 1 January 2027 ==
* ... that the '''[[Texas horned lizard]]''' (pictured) can squirt blood from its eyes up to 5 feet to scare coyotes?
* ... that '''[[John Smith (footballer)|John Smith]]''' scored in 1923?
* ... that the '''[[Pistol shrimp]]''' snaps its claw so fast it makes a bubble hotter than 4,000 degrees?
"""
UNUSUAL = """{| class="wikitable"
|-
| [[Boiling River]]
| A river in Peru hot enough to cook small animals that fall in.
|}"""
ARTICLES = {
    "Texas horned lizard": {"extract": "The Texas horned lizard can squirt a stream of blood from its eyes, reaching "
                            "up to 5 feet, to scare predators such as coyotes and dogs.",
                            "extlinks": [{"url": "https://en.wikipedia.org/wiki/X"}, {"url": "https://www.nps.gov/lizard"}]},
    "Pistol shrimp": {"extract": "The pistol shrimp snaps its claw, making a bubble; it collapses with a flash.",
                      "extlinks": [{"url": "https://www.nature.com/shrimp"}]},        # 4,000 is not in the article
    "Boiling River": {"extract": "The Boiling River in Peru is hot enough to cook small animals that fall in it.",
                      "extlinks": []},                                             # no outside reference
}


def fake(params):
    if params["action"] == "parse":
        page = params["page"]
        if page == factfinder.DYK_PAGE:
            return {"parse": {"text": "<div>{{Did you know}}</div>", "wikitext": DYK}}
        if page == factfinder.DYK_NOW:
            return {"parse": {"text": "<ul><li>\u2026 that the <b><a href='x' title=\"Pistol shrimp\">pistol shrimp</a></b> "
                                      "snaps its claw so fast it makes a bubble hotter than 4,000 degrees?</li></ul>",
                              "wikitext": ""}}
        if page == factfinder.UNUSUAL_PAGE:
            return {"parse": {"text": "", "wikitext": UNUSUAL}}
        return {"error": {"code": "missingtitle"}}
    a = ARTICLES.get(params["titles"])
    return {"query": {"pages": [dict(a, title=params["titles"]) if a else {"missing": True}]}}


def test_parse_dyk_and_unusual():
    hooks = factfinder.parse_dyk(DYK)
    assert hooks[0]["article"] == "Texas horned lizard" and hooks[0]["hook"].startswith("the Texas horned lizard can")
    assert "(pictured)" not in hooks[0]["hook"] and hooks[1]["article"] == "John Smith (footballer)"
    u = factfinder.parse_unusual(UNUSUAL)
    assert u == [{"hook": "A river in Peru hot enough to cook small animals that fall in.", "article": "Boiling River",
                  "found_in": "Wikipedia Unusual articles"}]


def test_verify_needs_the_article_to_agree_and_an_outside_reference():
    lizard, _, shrimp = factfinder.parse_dyk(DYK)
    v = factfinder.verify(lizard, fake)
    assert v["source"] == "https://www.nps.gov/lizard" and v["url"].endswith("Texas_horned_lizard")
    assert factfinder.verify(shrimp, fake) is None                # its number is not in the article
    river = factfinder.parse_unusual(UNUSUAL)[0]
    assert factfinder.verify(river, fake) is None                 # no outside reference


def test_rank_keeps_channel_topics_drops_avoided_and_copies():
    c = [{"hook": "the Texas horned lizard can squirt blood from its eyes up to 5 feet?", "article": "Texas horned lizard"},
         {"hook": "John Smith scored in 1923?", "article": "John Smith"},
         {"hook": "storm clouds turn dark because they are thick?", "article": "Cumulonimbus"}]
    learned = {"effects": {"family": {"weather_space": {"verdict": "avoid", "x_views": 0.4}},
                           "topic": {"weird animal defenses": {"verdict": "favor", "x_views": 1.5}}}}
    r = factfinder.rank_candidates(c, learned, known=[])
    assert [x["article"] for x in r] == ["Texas horned lizard"] and r[0]["subject"] == "weird animal defenses"
    posted = [{"topic": "horned-lizard-blood", "title": "Why does this horned lizard squirt blood from its eyes?",
               "status": "posted", "date": "2026-12-25", "video_id": "ZNjbeBJUEtM", "redo": ""}]
    assert factfinder.rank_candidates(c, learned, known=posted) == []


def test_run_end_to_end_offline_and_hint(tmp_path, monkeypatch):
    monkeypatch.setattr(factfinder, "OUT", tmp_path / "fact_candidates.json")
    monkeypatch.setattr(factfinder, "EXTRA_PAGES", (factfinder.UNUSUAL_PAGE,))
    out = factfinder.run(dt.date(2027, 1, 2), fetch=fake, known=[])
    assert out["found"] == 4 and out["verified"] == 1
    assert out["pages"] == [f"{factfinder.DYK_NOW} (1)", f"{factfinder.DYK_PAGE} (3)", f"{factfinder.UNUSUAL_PAGE} (1)"]
    again = factfinder.run(dt.date(2027, 1, 2), fetch=fake, known=[])
    assert again["newly_checked"] == 1   # lizard cached; the footballer and the river (a place) are never checked
    hint = factfinder.writer_hint(json.loads((tmp_path / "fact_candidates.json").read_text()))
    assert "horned lizard" in hint and "https://www.nps.gov/lizard" in hint


DYK_HTML = """<div class="mw-parser-output"><ul>
<li>... that the <b><a href="/wiki/Hagfish" title="Hagfish">hagfish</a></b> can fill a bucket with slime in 2&#160;minutes?<sup class="reference">[1]</sup></li>
<li>... that <a href="/wiki/Rome" title="Rome">Rome</a> had a <b><i><a href="/wiki/Some_ship" title="Some ship">ship</a></i></b> made of bronze in 1500?</li>
<li>Archive of older hooks</li>
</ul></div>"""
UNUSUAL_HTML = """<table class="wikitable"><tbody><tr><th>Article</th><th>Summary</th></tr>
<tr><td><a href="/wiki/Boiling_River" title="Boiling River">Boiling River</a></td>
<td>A river in Peru hot enough to cook small animals that fall in.</td></tr>
<tr><td><a href="/wiki/Wikipedia:About" title="Wikipedia:About">About</a></td><td>not an article but a help page here</td></tr>
</tbody></table>"""


def test_rendered_pages_are_parsed_templates_included():
    h = factfinder.parse_dyk_html(DYK_HTML)
    assert [x["article"] for x in h] == ["Hagfish", "Some ship"]
    assert h[0]["hook"] == "the hagfish can fill a bucket with slime in 2 minutes?"
    assert factfinder.parse_unusual_html(UNUSUAL_HTML) == [
        {"hook": "A river in Peru hot enough to cook small animals that fall in.", "article": "Boiling River",
         "found_in": "Wikipedia Unusual articles"}]


def test_find_prefers_the_rendered_page_and_names_api_errors(capsys, monkeypatch):
    monkeypatch.setattr(factfinder, "EXTRA_PAGES", (factfinder.UNUSUAL_PAGE,))
    def f(params):
        if params["page"] == factfinder.DYK_PAGE:
            return {"parse": {"text": DYK_HTML, "wikitext": "{{Did you know/Queue}}"}}
        if params["page"] == factfinder.UNUSUAL_PAGE:
            return {"parse": {"text": UNUSUAL_HTML, "wikitext": "{{:Wikipedia:Unusual articles/Animals}}"}}
        return {"error": {"code": "missingtitle"}}
    found, pages = factfinder.find(dt.date(2027, 1, 2), f)
    assert len(found) == 3 and pages == [f"{factfinder.DYK_PAGE} (2)", f"{factfinder.UNUSUAL_PAGE} (1)"]
    assert "skipped (missingtitle)" in capsys.readouterr().out   # the API's own error code is logged


def test_hint_keeps_only_facts_our_numbers_back():
    data = {"candidates": [{"hook": "a pink lake?", "subject": "places", "url": "u", "source": "s", "score": -0.8},
                           {"hook": "a toad that throws up?", "subject": "weird animal defenses", "url": "u",
                            "source": "s", "score": 1.2, "hook_score": 1.5},
                           {"hook": "Paraguay fought all its neighbours?", "subject": "history", "url": "u", "source": "s",
                            "score": 1.0, "hook_score": 0}]}
    h = factfinder.writer_hint(data)
    assert "toad" in h and "pink lake" not in h and "Paraguay" not in h
    assert factfinder.writer_hint({"candidates": data["candidates"][:1]}) == ""


def test_a_page_with_no_hooks_logs_a_sample(capsys):
    f = lambda params: {"parse": {"text": "<p>Some new layout that we do not know yet</p>", "wikitext": ""}}
    found, _ = factfinder.find(dt.date(2027, 1, 2), f)
    assert found == [] and "gave 0 hooks; sample:" in capsys.readouterr().out


def test_pages_are_read_through_redirects():
    seen = []
    factfinder.find(dt.date(2027, 1, 2), lambda p: seen.append(p) or {"parse": {"text": "", "wikitext": ""}})
    assert all(p.get("redirects") == 1 for p in seen)


def test_grim_facts_are_never_offered():
    c = [{"hook": "a lake in Cameroon released gas in 1986, killing 1,746 people?", "article": "Lake Nyos"}]
    assert factfinder.rank_candidates(c, {"effects": {}}, known=[]) == []


def test_daily_checks_go_to_the_most_promising_hooks_first(tmp_path, monkeypatch):
    monkeypatch.setattr(factfinder, "OUT", tmp_path / "fact_candidates.json")
    monkeypatch.setattr(factfinder, "EXTRA_PAGES", (factfinder.UNUSUAL_PAGE,))
    monkeypatch.setattr(factfinder, "MAX_CHECKS", 1)
    islands = "".join(f"| [[Island {i}]] || A small island in a lake with {i} houses on it.\n" for i in range(30))
    wt = islands + "| [[Bombardier beetle]] || A beetle that sprays boiling chemicals at ants from its rear.\n"
    asked = []
    def f(p):
        if p["action"] == "parse":
            return {"parse": {"text": "", "wikitext": wt if p["page"] == factfinder.UNUSUAL_PAGE else ""}}
        asked.append(p["titles"])
        return {"query": {"pages": [{"missing": True}]}}
    factfinder.run(dt.date(2027, 1, 2), fetch=f, known=[])
    assert asked == ["Bombardier beetle"]


def test_idioms_and_grim_stories_never_pass_as_animal_facts():
    c = [{"hook": "If you're going to blow up the enemy, don't run into the crater right after and let them shoot you "
                  "like fish in a barrel.", "article": "Battle of the Crater"},
         {"hook": "The only way to stop the UFOs from poisoning your food is to inject yourself with animal blood and "
                  "eat human brains.", "article": "Richard Chase"},
         {"hook": "A beetle that sprays boiling chemicals at ants from its rear.", "article": "Bombardier beetle"}]
    r = factfinder.rank_candidates(c, {"effects": {}}, known=[])
    assert [x["article"] for x in r] == ["Bombardier beetle"]
    assert factfinder.subject_of("the troops ran into the crater like fish in a barrel", "Battle of the Crater") == "other"


def test_one_lucky_short_does_not_steer_the_ranking():
    learned = {"effects": {"topic": {"history": {"n": 1, "x_views": 1.58, "verdict": "neutral"},
                                     "weird animal defenses": {"n": 9, "x_views": 1.52, "verdict": "favor"}}}}
    c = [{"hook": "the only shrine where three presidents are gods?", "article": "Daijingu Temple"},
         {"hook": "A beetle that sprays boiling chemicals at ants from its rear.", "article": "Bombardier beetle"}]
    r = factfinder.rank_candidates(c, learned, known=[])
    assert r[0]["article"] == "Bombardier beetle"
    assert factfinder.weight(learned["effects"]["topic"]["history"]) == 1.0


def test_the_leaks_from_the_live_run_are_all_refused():
    leaks = ["A Christian chapel decorated by the bones of approximately 40,000 people.",
             "According to Japanese folklore, if you keep a household item for 100 years, it may grow a face and teeth.",
             "In the 1980s, violent conflicts between ice-cream vendors left six people dead.",
             "A mining town where most of the residents live underground, with glow-in-the-dark golf.",
             "Yes, you can die from a broken heart.",
             "Sure, it might have given your kids cancer, but the shoes had enough toe room."]
    assert factfinder.rank_candidates([{"hook": h, "article": "X"} for h in leaks], {"effects": {}}, known=[]) == []
    ok = factfinder.rank_candidates([{"hook": "the axolotl can regrow its heart and parts of its brain?",
                                      "article": "Axolotl"}], {"effects": {}}, known=[])
    assert [c["subject"] for c in ok] == ["animals"]


def test_unusual_articles_is_off_by_default():
    assert factfinder.UNUSUAL_PAGE not in factfinder.EXTRA_PAGES


def test_facts_from_a_switched_off_source_leave_the_list(tmp_path, monkeypatch):
    monkeypatch.setattr(factfinder, "OUT", tmp_path / "fact_candidates.json")
    old = {"hook": "A beetle that sprays boiling chemicals at ants from its rear.", "article": "Bombardier beetle",
           "found_in": "Wikipedia Unusual articles", "url": "u", "source": "https://www.nature.com/b"}
    (tmp_path / "fact_candidates.json").write_text(json.dumps({"checked": [old]}))
    out = factfinder.run(dt.date(2027, 1, 2), fetch=lambda p: {"parse": {"text": "", "wikitext": ""}}, known=[])
    assert out["verified"] == 0 and out["candidates"] == []
