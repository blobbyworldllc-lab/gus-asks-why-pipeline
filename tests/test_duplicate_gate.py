"""Duplicate gate (owner 2027-01-01): a Short must never repeat an idea already on the
channel, including uploads with no script record. Run: python -m pytest tests/test_duplicate_gate.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "topics"))
from ideas import duplicate_of, words  # noqa: E402

EEL = "How Does an Electric Eel Knock Out Fish Without Touching?"
CHANNEL = [  # the Dec 31 state that produced two public eel Shorts
    {"topic": "electric-eel", "title": EEL, "status": "posted", "date": "2026-12-31",
     "video_id": "QP5IQKfpfqM", "redo": ""},
    {"topic": "electric-eel", "title": EEL, "status": "private", "date": "2026-12-30",
     "video_id": "uNzN7Yy_muU", "redo": ""},
    {"topic": "octopus-ink", "title": "Why Does an Octopus Squirt Ink?", "status": "posted",
     "date": "2026-12-31", "video_id": "T5_wVW3emI0", "redo": ""},
    {"topic": "carsick", "title": "Why do people get carsick when reading?", "status": "posted",
     "date": "2026-12-11", "video_id": "WbiczkweaKs", "redo": ""},
    {"topic": "sloth-poop", "title": "Do you know why sloths climb all the way down just to poop?",
     "status": "deleted", "date": "2026-12-16", "video_id": "kCSLsvXADSw",
     "redo": "sloth-poop-answer"},
]


def test_orphan_upload_blocks_the_same_title():
    assert "QP5IQKfpfqM" in duplicate_of("electric-eel-shock", EEL, CHANNEL)


def test_swap_excluding_only_the_replaced_video_still_blocks():
    why = duplicate_of("electric-eel-shock", EEL, CHANNEL, exclude_video_ids={"uNzN7Yy_muU"})
    assert "QP5IQKfpfqM" in why


def test_reworded_reprise_matches():
    assert duplicate_of("reading-car-sick", "Why reading in a car makes you sick", CHANNEL)


def test_same_animal_new_question_is_new():
    assert duplicate_of("octopus-three-hearts",
                        "Why does an octopus have three hearts and blue blood?", CHANNEL) == ""


def test_owner_approved_redo_of_deleted_is_allowed():
    assert duplicate_of("sloth-poop-answer", "Why do sloths climb all the way down to poop?",
                        [CHANNEL[-1]]) == ""


def test_synonyms_and_stems_fold():
    assert words("carsick") == {"car", "sick"}
    assert "spray" in words("squirts")
    assert words("sloths") == {"sloth"}


def test_made_reads_the_channel():
    from ideas import made
    ids = {m["video_id"] for m in made()}
    assert "QP5IQKfpfqM" in ids and "TCNaS3OJams" in ids  # orphan + film cut, both public
