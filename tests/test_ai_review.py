import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from scripts_lookup import find_script  # noqa: E402


def _queued(name):
    """A real script by topic name: queued first, then posted (see scripts_lookup)."""
    return find_script(name)
sys.path.insert(0, str(ROOT / "topics"))
import ai_review  # noqa: E402
import gates  # noqa: E402


def _q(tmp_path, monkeypatch):
    q = tmp_path / "queue"; q.mkdir()
    shutil.copy(_queued("hagfish-slime"), q / "12-hagfish-slime.json")
    monkeypatch.setattr(gates, "SCORES", tmp_path / "scores.json")
    import tokens
    monkeypatch.setattr(tokens, "LOG", tmp_path / "tokens.json")
    return q


def _rev(score=7.6):
    return lambda prompt: {"overall": score, "items": {k: score for k in gates.TOPIC_RUBRIC}, "fixes": list("abcd")}


def test_no_key_does_nothing(monkeypatch, capsys):
    for k in ("ALL_SECRETS", "GH_MODELS_TOKEN", "OPENAI_API_KEY", "GEMINI_API_KEY", "GEMINI_API_KEYS"):
        monkeypatch.delenv(k, raising=False)
    assert ai_review.reviewers() == {} and ai_review.run() == []
    assert "GH_MODELS_TOKEN" in capsys.readouterr().out


def test_free_reviewers_score_and_log_zero_claude_tokens(tmp_path, monkeypatch):
    q = _q(tmp_path, monkeypatch)
    assert ai_review.run(q, revs={"gpt-4.1": _rev(), "gemini": _rev(8.1)}) == ["12-hagfish-slime.json"]
    e = json.loads((tmp_path / "scores.json").read_text())["topic"]["hagfish-slime.json"]   # saved under the topic name
    assert set(e["reviewers"]) == {"gpt-4.1", "gemini"} and e["rubric"] == "v3"
    assert len(e["reviewers"]["gpt-4.1"]["fixes"]) == 3
    assert json.loads((tmp_path / "tokens.json").read_text())[-1]["claude_tokens"] == 0
    assert ai_review.run(q, revs={"gpt-4.1": _rev()}) == []      # same lines already scored: no second charge


def test_at_most_two_rounds(tmp_path, monkeypatch):
    q = _q(tmp_path, monkeypatch)
    f = q / "12-hagfish-slime.json"
    for i in range(3):
        d = json.loads(f.read_text()); d["lines"][2] = d["lines"][2] + " " * i + ""
        d["lines"][2] = d["lines"][2].rstrip(".") + "." * (i + 1)
        f.write_text(json.dumps(d))
        got = ai_review.run(q, revs={"gpt-4.1": _rev()})
        assert got == (["12-hagfish-slime.json"] if i < 2 else [])


def test_prompt_has_fixes_and_cold_open_but_no_key(monkeypatch):
    monkeypatch.setenv("ALL_SECRETS", json.dumps({"OPENAI_API_KEY": "sk-secret-123"}))
    spec = json.loads((_queued("hagfish-slime")).read_text())
    p = ai_review.packet(spec)
    assert "sk-secret" not in p and "FIRST 5 SECONDS" in p and "Common reviewer fixes" in p
    assert ai_review.credentials()[0].startswith("https://api.openai.com")
    monkeypatch.setenv("ALL_SECRETS", json.dumps({"GH_MODELS_TOKEN": "x", "GEMINI_API_KEY": "y"}))
    assert set(ai_review.reviewers()) == {"gpt-4.1", "gemini"}


def test_token_log_totals():
    import tokens
    rows = [{"date": "2026-12-28", "short": "a", "what": "x", "claude_tokens": 5},
            {"date": "2026-12-29", "short": "a", "what": "y", "claude_tokens": 0}]
    assert tokens.per_short(rows) == {"a": 5} and list(tokens.per_week(rows).values()) == [5]


def test_parse_fenced_answer():
    assert ai_review.parse('```json\n{"overall": 8}\n```') == {"overall": 8}
    assert ai_review.parse('Here: {"overall": 7.5, "items": {}} thanks') == {"overall": 7.5, "items": {}}


def test_github_models_plain_ok_is_down_for_the_run_with_no_dead_fallback_host(monkeypatch):
    """Run 52811998079: models.github.ai answered a plain "OK"; the old azure host no longer resolves."""
    calls = []

    def fake_post(url, model, tok, prompt, github):
        calls.append(url)
        raise ai_review.NotJSON("HTTP 200 'text/plain', 4 bytes, not JSON: b'OK'")
    monkeypatch.setattr(ai_review, "_post", fake_post)
    monkeypatch.setattr(ai_review, "_DOWN", {})
    cred = ("https://models.github.ai/inference/chat/completions", "openai/gpt-4.1", "t")
    for _ in range(3):
        try:
            ai_review.ask_openai(cred, "p")
            assert False, "a non-JSON answer must raise"
        except ai_review.NotJSON:
            pass
    assert calls == [cred[0]]                     # asked once; then down for the rest of the run
    assert "https://models.inference.ai.azure.com" not in (ROOT / "topics" / "ai_review.py").read_text()


def test_free_video_review_scores_saved_keyframes(tmp_path, monkeypatch):
    d = tmp_path / "hagfish-slime"; d.mkdir()
    (d / "packet.json").write_text(json.dumps({"script_hash": "abc", "title": "t", "lines": ["a"], "timeline": []}))
    (d / "sheet.jpg").write_bytes(b"x"); (d / "frame0.jpg").write_bytes(b"x")
    monkeypatch.setattr(gates, "SCORES", tmp_path / "scores.json")
    monkeypatch.setenv("ALL_SECRETS", json.dumps({"GEMINI_API_KEY": "k"}))
    monkeypatch.setattr(ai_review, "gemini_images",
                        lambda k, p, imgs: {"overall": 8.2, "items": {i: 8.2 for i in gates.VIDEO_RUBRIC}})
    assert ai_review.video_run(tmp_path) == ["hagfish-slime"]
    s = json.loads((tmp_path / "scores.json").read_text())
    assert s["video"]["abc"]["reviewers"]["gemini"]["overall"] == 8.2
    assert not gates.video({"x": 1}, s)[0]                     # Gemini alone never passes the video gate
    assert ai_review.video_run(tmp_path) == []                  # scored once per rendered version


def test_every_reviewer_prompt_carries_the_owner_rules():
    spec = json.loads(_queued("hagfish-slime").read_text())
    assert "owner's standing rules" in ai_review.packet(spec)
    assert "owner's standing rules" in ai_review.video_packet({"title": "t", "lines": [], "timeline": []})
    assert "OWNER_RULES.md" in (ROOT / "topics" / "RUBRIC.md").read_text()
