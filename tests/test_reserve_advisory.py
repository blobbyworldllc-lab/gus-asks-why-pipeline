"""Run 77: reserve seeds scored under 7.5 by Gemini (GPT down) must still pass."""
import sys, json, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "topics"))

def _seed():
    import reserve_bank
    specs = {s["reserve_seed"]: s for s in reserve_bank.seed_specs()}
    return next(s for k, s in specs.items() if any(a in k for a in ("bat", "bee", "camel", "cow", "firefly", "gecko", "mantis")))

def _low(rubric):
    return {"overall": 6.5, "items": {k: 6.0 for k in rubric}, "fixes": ["advisory"]}

def test_reserve_low_model_score_passes_both_gates():
    import gates, reserve_bank
    spec = _seed()
    assert not reserve_bank.deterministic_ok(spec), reserve_bank.deterministic_ok(spec)
    scores = {"topic": {spec["reserve_seed"] + ".json": {"lines_hash": gates.lines_hash(spec),
              "reviewers": {"gemini": _low(gates.TOPIC_RUBRIC), "gemini-check": _low(gates.TOPIC_RUBRIC)}}},
              "video": {gates.script_hash(spec): {"reviewers": {"gemini": _low(gates.VIDEO_RUBRIC)}}}}
    assert gates.topic(f"97-{spec['reserve_seed']}.json", scores, spec)[0]
    assert gates.video(spec, scores)[0]
    assert not gates.graded_and_failed(f"97-{spec['reserve_seed']}.json", scores, spec)

def test_non_reserve_low_score_still_fails():
    import gates
    spec = dict(_seed()); spec.pop("reserve_seed")
    scores = {"topic": {"x.json": {"lines_hash": gates.lines_hash(spec),
              "reviewers": {"gemini": _low(gates.TOPIC_RUBRIC), "gpt-4.1": _low(gates.TOPIC_RUBRIC)}}}, "video": {}}
    assert not gates.topic("x.json", scores, spec)[0]
    assert gates.graded_and_failed("x.json", scores, spec)

def test_ai_review_adds_deterministic_despite_low_gemini():
    import ai_review, gates
    spec = _seed()
    with tempfile.TemporaryDirectory() as d:
        q = Path(d); (q / f"97-{spec['reserve_seed']}.json").write_text(json.dumps(spec))
        gates.SCORES = q / "gate_scores.json"  # never touch real scores in tests
        low = lambda prompt: {"overall": 6.5, "items": {k: 6.0 for k in gates.TOPIC_RUBRIC}, "fixes": []}
        ai_review.run(queue=q, revs={"gemini": low}, backup={})
        entry = gates.find(gates.load()["topic"], f"97-{spec['reserve_seed']}.json", spec)
        assert entry["reviewers"]["deterministic"]["overall"] == 8.0
        assert entry["reviewers"]["gemini"]["overall"] == 6.5  # advisory kept

def test_fallback_rescues_layout_failure_first():
    import autopilot
    from test_never_fail_fallback import _spec
    spec = dict(_spec(), stage_error="LAYOUT PROBLEM: note overlaps Gus")
    with tempfile.TemporaryDirectory() as d:
        q = Path(d); (q / "00a-nail.json").write_text(json.dumps(spec))
        calls = []
        done = autopilot.add_stages(ask=lambda p: calls.append(p) or {}, queue=q, check=lambda s, n: "")
        assert done == ["00a-nail.json"] and not calls  # rescued without model
