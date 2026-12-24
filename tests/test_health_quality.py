"""Pre-publish grade (topics/quality.py), set-aside-and-retry (claude_inbox.run_with_retry), heartbeat (topics/health.py)."""
import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "topics"))
import health  # noqa: E402
import quality  # noqa: E402

GOOD = {"title": "Why do wombats poop in cubes?",
        "lines": ["Do you know why wombats poop perfect cubes? It's a secret!",
                  "Their guts squeeze... wait for it... with stiff and soft parts.",
                  "Boom! The stiff parts press corners, so the poop comes out as cubes. Now you know!"],
        "draw": {"hook": {"question": "CUBE POOP?"}, "payoff": {"answer": "STIFF GUTS MAKE CUBES"}}}


def test_good_script_passes():
    g = quality.grade(GOOD, posted=["How do bees make honey?"])
    assert g["pass"] and g["score"] >= 90, g


def test_dodge_and_copy_fail():
    bad = json.loads(json.dumps(GOOD))
    bad["lines"][2] = "Scientists still argue about it."
    g = quality.grade(bad, posted=["Why do wombats poop in cubes?"])
    assert g["parts"]["answer"] == 0 and g["parts"]["novelty"] == 0 and not g["pass"]


def test_retry_sets_script_aside_and_builds_the_next(tmp_path, monkeypatch):
    pytest.importorskip("soundfile")
    sys.path.insert(0, str(ROOT / "shorts" / "daily"))
    sys.path.insert(0, str(ROOT / "shorts"))
    import claude_inbox as ci
    (tmp_path / "inbox").mkdir()
    (tmp_path / "topics" / "queue").mkdir(parents=True)
    (tmp_path / "topics" / "queue" / "01-bad.json").write_text(json.dumps({"title": "x"}))
    (tmp_path / "inbox" / "latest.json").write_text(json.dumps(
        {"queue_file": "01-bad.json", "date": "2026-12-30", "publish_time_et": "12:00"}))
    monkeypatch.setattr(ci, "ROOT", tmp_path)
    monkeypatch.setattr(ci, "INBOX", tmp_path / "inbox")
    calls = {"n": 0}

    def fake_main():
        calls["n"] += 1
        if calls["n"] == 1:
            ci.PHASE = "check"
            raise SystemExit("ANSWER GATE FAILED: dodge")
        return 0
    ran = []
    monkeypatch.setattr(ci, "main", fake_main)
    monkeypatch.setattr(ci.subprocess, "run", lambda cmd, **k: ran.append(cmd[1]) or subprocess.CompletedProcess(cmd, 0))
    assert ci.run_with_retry() == 0 and calls["n"] == 2
    assert (tmp_path / "topics" / "rejected" / "01-bad.json").exists()
    assert ran[0].endswith("next.py") and ran[1].endswith("gemini_scenes.py")


def test_upload_failure_is_not_blamed_on_the_script(tmp_path, monkeypatch):
    pytest.importorskip("soundfile")
    sys.path.insert(0, str(ROOT / "shorts" / "daily"))
    sys.path.insert(0, str(ROOT / "shorts"))
    import claude_inbox as ci
    (tmp_path / "inbox").mkdir()
    (tmp_path / "topics" / "queue").mkdir(parents=True)
    (tmp_path / "topics" / "queue" / "01-ok.json").write_text("{}")
    (tmp_path / "inbox" / "latest.json").write_text(json.dumps({"queue_file": "01-ok.json", "date": "2026-12-30"}))
    monkeypatch.setattr(ci, "ROOT", tmp_path)
    monkeypatch.setattr(ci, "INBOX", tmp_path / "inbox")

    def fake_main():
        ci.PHASE = "upload"
        raise RuntimeError("quota")
    monkeypatch.setattr(ci, "main", fake_main)
    with pytest.raises(RuntimeError):
        ci.run_with_retry()
    assert (tmp_path / "topics" / "queue" / "01-ok.json").exists()


def test_heartbeat(tmp_path, monkeypatch):
    (tmp_path / "inbox").mkdir()
    monkeypatch.setattr(health, "ROOT", tmp_path)
    now = dt.datetime(2026, 12, 24, 12, 0, tzinfo=dt.timezone.utc)
    assert health.heartbeat(now)["state"] == "stale"
    (tmp_path / "inbox" / "done-2026-12-24.json").write_text(json.dumps({"publish_at_et": "2026-12-24T18:30:00-05:00"}))
    assert health.heartbeat(now)["state"] == "ok"
    later = dt.datetime(2026, 12, 27, 12, 0, tzinfo=dt.timezone.utc)
    assert health.heartbeat(later)["state"] == "stale"
