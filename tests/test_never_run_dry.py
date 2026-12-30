"""Run 52811998079 (Dec 30, 6:30 PM slot) must never repeat: the writer crashed on a subject name, older marks
without cold_open, GitHub Models' plain "OK", a retired Gemini model, and an empty queue failing the run."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "topics"))
import ai_review  # noqa: E402
import gates  # noqa: E402
import rank  # noqa: E402
import refill  # noqa: E402


def _mark(score, skip=()):
    return {"overall": score, "items": {k: score for k in gates.TOPIC_RUBRIC if k not in skip}}


def test_every_ranked_subject_has_a_writer_family():
    fams = {f.split(":")[0] for f in refill.FAMILIES}
    assert set(rank.SUBJECTS) <= fams


def test_refill_writes_for_a_subject_the_families_list_lacks(tmp_path, monkeypatch):
    t = tmp_path / "topics"; (t / "queue").mkdir(parents=True); (t / "reserve").mkdir()
    (t / "topic_bank.json").write_text(json.dumps({"approved": [], "blocked": []}))
    shutil.copy(ROOT / "topics" / "COMMON_FIXES.md", t / "COMMON_FIXES.md")
    monkeypatch.setattr(refill, "ROOT", tmp_path)
    monkeypatch.setattr(refill, "FAMILIES", [f for f in refill.FAMILIES if not f.startswith("weird")])
    monkeypatch.setattr(refill, "key", lambda: "k")
    monkeypatch.setattr(refill, "pick_model", lambda k: "gemini-flash-latest")
    monkeypatch.setattr(rank, "weights", lambda: {"weird animal defenses": 3, "space": 1})
    monkeypatch.setattr(rank, "scores", lambda: {})
    ok = lambda spec: None  # noqa: E731
    monkeypatch.setattr(refill, "gates", lambda: (ok, ok, ok))
    import winner
    monkeypatch.setattr(winner, "problems", lambda spec: [])
    script = {"id": "zzq-glass-frog-hides", "title": "How does a zzq glass frog hide its blood?", "subject": "weird animal defenses",
              "lines": ["a?", "b", "c"], "facts": [{"claim": "100 C", "source": "https://x"}], "captions": ["a", "b", "c"]}
    prompts = []

    def ask(k, model, prompt):
        prompts.append(prompt)
        if prompt.startswith("You are a strict science fact-checker"):
            return {"results": [{"id": script["id"], "ok": True}]}
        return {"scripts": [script]}
    monkeypatch.setattr(refill, "ask", ask)
    refill.run(8, 6)
    assert [p.name for p in (t / "queue").glob("*.json")] == ["01-zzq-glass-frog-hides.json"]
    assert "weird animal defenses" in prompts[0]


def test_retired_gemini_model_is_never_picked(monkeypatch):
    class R:
        def raise_for_status(self): pass
        def json(self):
            return {"models": [{"name": f"models/{m}", "supportedGenerationMethods": ["generateContent"]}
                               for m in ("gemini-2.5-flash", "gemini-flash-latest", "gemini-2.5-flash-lite")]}
    monkeypatch.setattr(refill.requests, "get", lambda *a, **k: R())
    assert refill.pick_model("k") == "gemini-flash-latest"
    assert "gemini-2.5-flash" not in refill._TEXT_CANDIDATES and "gemini-2.5-flash" not in refill.TEXT_MODELS


def test_old_rubric_mark_is_unfinished_not_failed_and_gets_rescored(tmp_path, monkeypatch):
    spec = {"lines": ["x"]}
    entry = {"lines_hash": gates.lines_hash(spec), "reviewers": {"panel-a": _mark(8.6, ("cold_open",)),
                                                                  "panel-b": _mark(8.4, ("cold_open",))}}
    scores = {"topic": {"t.json": entry}, "video": {}}
    assert not gates.topic("01-t.json", scores, spec)[0]
    assert not gates.graded_and_failed("01-t.json", scores, spec)        # not set aside: scored again instead
    # a really low mark is still a fail, and the reason given is the low score, not the missing line
    low = {"topic": {"t.json": dict(entry, reviewers={"panel-a": _mark(5.4, ("cold_open",)),
                                                      "panel-b": _mark(5.6, ("cold_open",))})}, "video": {}}
    assert gates.graded_and_failed("01-t.json", low, spec)
    assert "did not score" not in gates.topic("01-t.json", low, spec)[1]


def test_free_review_drops_old_marks_and_always_scores_cold_open(tmp_path, monkeypatch):
    q = tmp_path / "queue"; q.mkdir()
    sys.path.insert(0, str(ROOT / "tests"))
    from scripts_lookup import find_script
    shutil.copy(find_script("hagfish-slime"), q / "12-hagfish-slime.json")
    spec = json.loads((q / "12-hagfish-slime.json").read_text())
    monkeypatch.setattr(gates, "SCORES", tmp_path / "scores.json")
    import tokens
    monkeypatch.setattr(tokens, "LOG", tmp_path / "tokens.json")
    (tmp_path / "scores.json").write_text(json.dumps({"topic": {"hagfish-slime.json": {
        "lines_hash": gates.lines_hash(spec), "reviewers": {"panel-a": _mark(8.6, ("cold_open",))}}}, "video": {}}))
    answers = iter([{"overall": 9, "items": _mark(9, ("cold_open",))["items"]},   # skips cold_open: asked again
                    _mark(8.5)])
    ai_review.run(q, revs={"gpt-4.1": lambda p: next(answers), "gemini": lambda p: _mark(8.8)}, backup={})
    marks = json.loads((tmp_path / "scores.json").read_text())["topic"]["hagfish-slime.json"]["reviewers"]
    assert set(marks) == {"gpt-4.1", "gemini"}
    assert all("cold_open" in m["items"] for m in marks.values())
    assert '"cold_open": x' in ai_review.packet(spec)


def _next(tmp_path, queued=(), scored=None):
    shutil.copytree(ROOT / "topics", tmp_path / "topics", ignore=shutil.ignore_patterns("queue", "used", "__pycache__"))
    (tmp_path / "topics" / "queue").mkdir(); (tmp_path / "topics" / "used").mkdir(); (tmp_path / "inbox").mkdir()
    for name, spec in queued:
        (tmp_path / "topics" / "queue" / name).write_text(json.dumps(spec))
    if scored:
        scores = json.loads((tmp_path / "topics" / "gate_scores.json").read_text())
        scores["topic"].update(scored)
        (tmp_path / "topics" / "gate_scores.json").write_text(json.dumps(scores))
    env = {k: v for k, v in os.environ.items() if k not in ("GITHUB_ACTIONS", "ALL_SECRETS")}
    return subprocess.run([sys.executable, str(tmp_path / "topics" / "next.py"), "--slot", "18:30"],
                          capture_output=True, text=True, env=env, cwd=tmp_path)


def test_empty_queue_skips_the_slot_instead_of_failing_the_run(tmp_path):
    r = _next(tmp_path)
    assert r.returncode == 3, r.stdout + r.stderr


def test_queue_with_only_failed_scripts_skips_the_slot(tmp_path):
    spec = {"title": "Why is Mars red?", "lines": ["a", "b", "c"]}
    r = _next(tmp_path, [("00a-zzq-mars-red.json", spec)],
              {"zzq-mars-red.json": {"lines_hash": gates.lines_hash(spec),
                                     "reviewers": {"panel-a": _mark(5.4), "panel-b": _mark(5.6)}}})
    assert r.returncode == 3, r.stdout + r.stderr
    assert "gate 1 (topic) failed" in r.stdout
