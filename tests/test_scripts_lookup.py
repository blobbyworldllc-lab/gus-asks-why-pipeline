"""Regression: tests must still find a script after its Short posts and it moves to topics/used/
(2026-12-29: 10 tests broke when hagfish-slime posted and left the queue)."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scripts_lookup import find_script  # noqa: E402


def _tree(tmp_path):
    (tmp_path / "topics" / "queue").mkdir(parents=True)
    (tmp_path / "topics" / "used").mkdir(parents=True)
    return tmp_path


def test_queued_script_is_found(tmp_path):
    r = _tree(tmp_path)
    f = r / "topics" / "queue" / "12-hagfish-slime.json"
    f.write_text(json.dumps({"title": "q"}))
    assert find_script("hagfish-slime", r) == f


def test_script_moved_to_posted_is_found(tmp_path):
    r = _tree(tmp_path)
    old = r / "topics" / "used" / "2026-12-20-1200-12-hagfish-slime.json"
    new = r / "topics" / "used" / "2026-12-28-1200-25-hagfish-slime.json"
    old.write_text("{}"); new.write_text("{}")
    assert find_script("hagfish-slime", r) == new


def test_queue_wins_over_posted(tmp_path):
    r = _tree(tmp_path)
    q = r / "topics" / "queue" / "03-hagfish-slime.json"
    q.write_text("{}")
    (r / "topics" / "used" / "2026-12-28-1200-25-hagfish-slime.json").write_text("{}")
    assert find_script("hagfish-slime", r) == q


def test_missing_script_says_where_it_looked(tmp_path):
    with pytest.raises(FileNotFoundError, match="topics/queue/ or topics/used/"):
        find_script("nope", _tree(tmp_path))


def test_real_posted_scripts_resolve():
    for name in ("hagfish-slime", "archerfish"):
        assert find_script(name).exists()
