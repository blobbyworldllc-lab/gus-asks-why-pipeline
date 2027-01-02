"""Owner 2027-01-02: "Any channel, you have to check all the existing videos. Make sure you're not posting
duplicate ones." The check compares the concept (the subject plus its question and answer), not only the title,
against every upload (public, private, scheduled), the queue, and for long videos every other posted film."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "topics"))
import ideas  # noqa: E402
from ideas import core_words, duplicate_of  # noqa: E402


def _v(vid, title, desc="", lines=None, kind="short", status="posted"):
    return {"topic": "x", "title": title, "status": status, "date": "", "video_id": vid, "redo": "",
            "core": sorted(core_words(title, desc, lines)), "kind": kind}


SKUNK = _v("1p1DGZ2DiZU", "Why do hungry predators leave the skunk alone?",
           "A skunk warns first, then fires a stinking spray up to 10 feet, right in a predator's face.")
CUKE = _v("SRxQWBusEqw", "Why does the sea cucumber shoot out its own guts?",
          "", ["Why does a sea cucumber shoot its own guts out at a hungry crab?"])
OCTO = _v("T5_wVW3emI0", "Why Does an Octopus Squirt Ink?",
          "No shell, no bones, and a hungry seal diving at it.")
ULURU = _v("CIHr7Er-eUk", "Why does Australia's Uluru change colors?")
FILM = _v("_E6Uf1nRtbo", "Why Does a Lizard Squirt Blood at Coyotes? 10 Wild Animal Weapons", kind="long")
LIZARD = _v("ZNjbeBJUEtM", "Why does this lizard squirt blood from its eyes?")
CHANNEL = [SKUNK, CUKE, OCTO, ULURU, FILM, LIZARD]


def test_a_reworded_question_on_the_same_idea_is_blocked():
    """The title shares one word with the skunk Short; the concept (skunk + spray) is the same."""
    assert "1p1DGZ2DiZU" in duplicate_of("skunk-spray", "Why does a skunk spray?", CHANNEL)


def test_the_queued_sea_cucumber_script_is_blocked():
    """A real repeat the old title check let into the queue on Jan 1 (00b-short-sea-cucumber-shield)."""
    spec = {"title": "Why do sea cucumbers eject internal organs?",
            "lines": ["Why do sea cucumbers shoot out 25 internal organs when threatened by a hungry crab?"]}
    assert "SRxQWBusEqw" in duplicate_of("sea-cucumber-shield", spec["title"], CHANNEL, spec=spec)


def test_a_new_question_about_the_same_animal_is_new():
    assert duplicate_of("octopus-three-hearts", "Why does an octopus have three hearts and blue blood?",
                        CHANNEL) == ""


def test_the_same_question_form_about_another_subject_is_new():
    assert duplicate_of("chameleon-color", "How do chameleons actually change color?", CHANNEL) == ""


def test_a_film_cut_is_not_a_copy_of_its_film_but_is_of_a_short_of_that_chapter():
    cut = {"film_cut": "media/film_cuts/x.mp4"}
    assert duplicate_of("horned-lizard", "Why does this lizard squirt blood from its eyes?",
                        [FILM], spec=cut) == ""                       # only the film: allowed once
    assert "ZNjbeBJUEtM" in duplicate_of("horned-lizard", "Why does this lizard squirt blood from its eyes?",
                                         CHANNEL, spec=cut)           # its own Short exists: blocked


def test_a_long_video_may_not_repeat_a_posted_film():
    import compilation
    plan, specs = compilation.load(compilation.COMP / "2027-01-03-animal-weapons")
    assert ideas.long_duplicates(plan["_slug"], plan["title"], specs) == []      # itself: fine
    again = ideas.long_duplicates("2027-02-07-new-film", "Why do animals fight back? 10 Animal Tricks", specs[:3])
    assert len(again) == 3 and all("repeats" in x for x in again)


def test_made_knows_each_videos_concept_and_the_film():
    m = {x["video_id"]: x for x in ideas.made() if x.get("video_id")}
    assert m["_E6Uf1nRtbo"]["kind"] == "long" and m["1p1DGZ2DiZU"]["core"]


def test_the_channel_listing_finds_the_known_repeats():
    pairs = {frozenset((a["video_id"], b["video_id"])) for a, b in ideas.channel_duplicates()}
    assert frozenset(("Zx2-y9X8Bt8", "WbiczkweaKs")) in pairs          # carsick, posted twice in December
