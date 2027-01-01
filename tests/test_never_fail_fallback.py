"""Never-fail fallback: exhausted Gemini tries must not empty the queue (2027-01-01 both slots lost)."""
import sys, types, json, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "topics"))

def _spec():
    return {"title": "Why do human fingernails grow at 3 millimeters?",
            "lines": ["Why do human fingernails grow at 3 millimeters every month?",
                      "How? New keratin cells push older cells outward.",
                      "It works because nails protect sensitive fingertips."],
            "facts": [{"claim": "Fingernails grow about 3 millimeters per month.", "source": "https://example.com/nails"}],
            "story": {"setup": 0, "problem": 0, "build_up": [1], "key_action": 1,
                      "reveal": 1, "number": 0, "payoff": 2, "loop": True},
            "draw": {"theme": "lab", "hook": {"emoji": "💅"}}, "stage_tries": 3}

def test_fallback_stage_shape():
    import autopilot
    st = autopilot.fallback_stage(_spec())
    parts = [k for k in ("hook", "middle", "payoff") if st.get(k, {}).get("beats")]
    assert parts == ["hook", "middle", "payoff"]
    assert not any(b["do"] == "panel" for k in parts for b in st[k]["beats"])
    assert sum(b["do"] in autopilot.flow.KEY_ACTIONS for k in parts for b in st[k]["beats"]) == 1

def test_exhausted_tries_rescued_by_fallback():
    import autopilot
    with tempfile.TemporaryDirectory() as d:
        q = Path(d); (q / "00a-nail.json").write_text(json.dumps(_spec()))
        done = autopilot.add_stages(ask=lambda p: {}, queue=q, check=lambda s, n: "")
        assert done == ["00a-nail.json"]
        assert json.loads((q / "00a-nail.json").read_text())["stage"]
