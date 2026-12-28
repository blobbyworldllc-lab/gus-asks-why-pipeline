import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "topics"))
import gates  # noqa: E402
import gpt_review  # noqa: E402


def test_no_key_does_nothing(monkeypatch, capsys):
    monkeypatch.delenv("ALL_SECRETS", raising=False)
    monkeypatch.delenv("GH_MODELS_TOKEN", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert gpt_review.run() == []
    assert "GH_MODELS_TOKEN" in capsys.readouterr().out


def test_adds_a_third_reviewer(tmp_path, monkeypatch):
    q = tmp_path / "queue"; q.mkdir()
    shutil.copy(ROOT / "topics" / "queue" / "12-hagfish-slime.json", q / "12-hagfish-slime.json")
    monkeypatch.setattr(gates, "SCORES", tmp_path / "scores.json")
    monkeypatch.setenv("ALL_SECRETS", json.dumps({"GH_MODELS_TOKEN": "x"}))
    seen = {}

    def fake(cred, prompt):
        seen["prompt"], seen["url"] = prompt, cred[0]
        return {"overall": 7.6, "items": {k: 7.6 for k in gates.TOPIC_RUBRIC}, "fixes": ["a", "b", "c", "d"]}
    assert gpt_review.run(q, asker=fake) == ["12-hagfish-slime.json"]
    e = json.loads((tmp_path / "scores.json").read_text())["topic"]["12-hagfish-slime.json"]
    assert e["rubric"] == "v3" and e["reviewers"]["gpt-4.1"]["overall"] == 7.6
    assert len(e["reviewers"]["gpt-4.1"]["fixes"]) == 3
    assert "models.github.ai" in seen["url"] and "FIRST 5 SECONDS" in seen["prompt"] and "cold_open" in seen["prompt"]
    assert gpt_review.run(q, asker=fake) == []          # already scored these exact lines: no second charge


def test_key_never_in_the_prompt(monkeypatch):
    monkeypatch.setenv("ALL_SECRETS", json.dumps({"OPENAI_API_KEY": "sk-secret-123"}))
    spec = json.loads((ROOT / "topics" / "queue" / "12-hagfish-slime.json").read_text())
    assert "sk-secret" not in gpt_review.packet(spec)
    assert gpt_review.credentials()[0].startswith("https://api.openai.com")
