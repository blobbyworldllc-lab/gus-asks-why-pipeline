"""Hold gate: privating an already-public Short must not send publishAt.

YouTube rejects publishAt (null or future) on a public video with 400
invalidPublishAt (daily.yml hold run #26, TCNaS3OJams, 2027-01-01).
Run: python -m pytest tests/test_hold.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "shorts"))
from hold import held, hold_attempts  # noqa: E402


def test_public_video_gets_no_publish_at():
    assert hold_attempts({"privacyStatus": "public"}) == [{}]


def test_unlisted_video_gets_no_publish_at():
    assert hold_attempts({"privacyStatus": "unlisted"}) == [{}]


def test_private_unscheduled_gets_no_publish_at():
    assert hold_attempts({"privacyStatus": "private"}) == [{}]


def test_private_scheduled_clears_then_defers():
    before = {"privacyStatus": "private", "publishAt": "2027-01-02T17:00:00Z"}
    assert hold_attempts(before) == [{"publishAt": None},
                                     {"publishAt": "2030-01-01T00:00:00Z"}]


def test_held_verdict():
    assert held({"privacyStatus": "private"})
    assert held({"privacyStatus": "private", "publishAt": "2030-01-01T00:00:00Z"})
    assert not held({"privacyStatus": "public"})
    assert not held({"privacyStatus": "private", "publishAt": "2027-01-02T17:00:00Z"})
