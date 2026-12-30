import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "topics"))
import packaging


def test_good_long_packaging_passes():
    desc = ("A horned lizard squirts blood from its eyes, and a mantis shrimp smashes shells.\n\n"
            "0:00 Intro\n0:19 Lizard\n1:04 Sea cucumber\n\n#Animals")
    assert packaging.problems("Why Does a Lizard Squirt Blood at Coyotes? 10 Wild Animal Weapons", desc,
                              "BLOOD FROM|ITS EYES?!", long=True) == []


def test_bad_packaging_is_blocked():
    assert packaging.title_problems("Cool animal facts")              # no Why/How, no question
    assert packaging.title_problems("WHY Do ANIMALS Have WEIRD Weapons?")   # shouting
    assert packaging.thumb_problems("THE MOST AMAZING ANIMAL WEAPON EVER")   # too many words
    assert packaging.description_problems("In this video we look at animals #a")
    assert packaging.description_problems("A horned lizard squirts blood from its eyes at coyotes. #a", long=True)
