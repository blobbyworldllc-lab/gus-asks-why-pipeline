"""A render that fails a check is re-rendered once in safe layout (codeart/run.py), so a day's Short still
posts (Dec 18-23 2026: the hook check failed every day and nothing posted). Run: python -m pytest tests -q"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_failed_render_retries_once_in_safe_layout(monkeypatch, tmp_path):
    sys.path.insert(0, str(ROOT / "codeart"))
    import run
    calls = []

    def fake_run(cmd, check=False, env=None, **k):
        calls.append((env or {}).get("CODEART_SAFE"))
        if len(calls) == 1:
            raise subprocess.CalledProcessError(1, cmd)
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(run, "ensure_deps", lambda: None)
    monkeypatch.setattr(run, "no_swoosh_precheck", lambda: None)
    monkeypatch.setattr(run, "build_script", lambda spec: {"id": "x", "description": "d"})
    monkeypatch.setattr(run, "check", lambda out, out_dir: None)
    monkeypatch.setattr(run.subprocess, "run", fake_run)
    run.render({"id": "x"}, tmp_path)
    assert calls == [None, "1"]


def test_second_failure_still_fails(monkeypatch, tmp_path):
    sys.path.insert(0, str(ROOT / "codeart"))
    import run
    import pytest

    def fake_run(cmd, check=False, env=None, **k):
        raise subprocess.CalledProcessError(1, cmd)

    monkeypatch.setattr(run, "ensure_deps", lambda: None)
    monkeypatch.setattr(run, "no_swoosh_precheck", lambda: None)
    monkeypatch.setattr(run, "build_script", lambda spec: {"id": "x", "description": "d"})
    monkeypatch.setattr(run.subprocess, "run", fake_run)
    with pytest.raises(subprocess.CalledProcessError):
        run.render({"id": "x"}, tmp_path)
