"""Every Auto row of FEEDBACK_CHECKLIST.md must name a check that exists, so an owner note never silently loses
its check."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEXT = (ROOT / "FEEDBACK_CHECKLIST.md").read_text()
ROWS = [r for r in TEXT.splitlines() if re.match(r"\| \d+ \|", r)]


def test_every_row_has_a_check_type():
    assert len(ROWS) >= 25
    for r in ROWS:
        kind = r.rstrip(" |").rsplit("|", 1)[1].strip()
        assert kind.split(" (")[0] in ("Auto", "Reviewer", "Auto + Reviewer", "Process"), r


def test_named_checks_exist():
    refs = re.findall(r"`([\w/.]+\.py)::(\w+)`", TEXT)
    assert len(refs) >= 15
    for path, func in refs:
        src = (ROOT / path).read_text()
        assert re.search(rf"^\s*def {func}\(", src, re.M), f"{path}::{func} is gone"


def test_auto_rows_name_a_check():
    for r in ROWS:
        if r.rstrip(" |").endswith("Auto") or "Auto +" in r:
            assert "::" in r or "built in" in r, r


def test_reviewer_lines_exist():
    import sys
    sys.path.insert(0, str(ROOT / "topics"))
    import gates
    for line in ("cold_open", "clarity", "dialogue", "storyboard", "topic_potential", "interesting"):
        assert line in gates.TOPIC_RUBRIC
    for line in ("pacing", "acting_motion", "payoff_loop", "voice_sound", "title_frame0"):
        assert line in gates.VIDEO_RUBRIC
