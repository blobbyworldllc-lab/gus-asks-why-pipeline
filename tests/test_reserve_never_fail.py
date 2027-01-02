"""Never-fail reserve bank (run 76: Gate1 6-7, GPT down, Gemini 429, tag in buttons,
unacted verb -> nothing built). Seeds must pass every deterministic gate locally."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "topics"))
import autopilot  # noqa: E402
import gates  # noqa: E402
import quality  # noqa: E402
import reserve_bank  # noqa: E402
import winner  # noqa: E402


def test_all_seeds_pass_deterministic_gates():
    specs = reserve_bank.seed_specs()
    assert len(specs) >= reserve_bank.RESERVE_FLOOR
    from ideas import duplicate_of, made
    posted = made()
    for spec in specs:
        assert reserve_bank.deterministic_ok(spec) == [], spec["reserve_seed"]
        if duplicate_of(spec["reserve_seed"], spec["title"], posted, spec=spec):
            continue                      # already posted: its novelty fails by design and it is never promoted
        assert reserve_bank.deterministic_ok(spec) == [], spec["reserve_seed"]
        assert quality.grade(spec)["pass"], spec["reserve_seed"]
        assert winner.problems(spec) == [], spec["reserve_seed"]


def test_fallback_layout_safe_and_acted():
    spec = reserve_bank.seed_specs()[0]
    stage = autopilot.fallback_stage(spec)
    for blk in stage.values():
        if isinstance(blk, dict):
            for b in blk.get("beats") or []:
                assert b.get("x", 0) <= 800
                if b["do"] == "note":
                    assert (b["x"], b["y"]) == (autopilot.NOTE_X, autopilot.NOTE_Y) and len(b["text"]) <= 18


def test_outage_marks_only_for_reserve_at_floor():
    spec = reserve_bank.seed_specs()[0]
    marks = reserve_bank.outage_marks(spec, gates.TOPIC_RUBRIC)
    assert marks and all(m["overall"] == gates.PASS for m in marks.values())
    assert gates._passes({"reviewers": marks})[0]
    plain = dict(spec)
    plain.pop("reserve_seed")
    assert reserve_bank.outage_marks(plain, gates.TOPIC_RUBRIC) is None


def test_ensure_promotes_to_floor(tmp_path, monkeypatch):
    q, r = tmp_path / "queue", tmp_path / "reserve"
    q.mkdir(); r.mkdir()
    monkeypatch.setattr(reserve_bank, "ROOT", tmp_path)
    import ideas
    monkeypatch.setattr(ideas, "made", lambda: [])
    promoted = reserve_bank.ensure(queue=q, reserve=r)
    assert len(list(q.glob("*.json"))) >= reserve_bank.RESERVE_FLOOR
    assert promoted
    for p in q.glob("*.json"):
        assert reserve_bank.deterministic_ok(json.loads(p.read_text())) == []


def _iso(tmp_path, monkeypatch):
    q, r = tmp_path / "queue", tmp_path / "reserve"
    q.mkdir(); r.mkdir()
    monkeypatch.setattr(reserve_bank, "ROOT", tmp_path)
    import ideas
    monkeypatch.setattr(ideas, "made", lambda: [])
    return q, r


def _stale(spec):
    """The Jan 2 banked layout: the payoff note drawn over Gus."""
    spec = json.loads(json.dumps(spec))
    for b in spec["stage"]["payoff"]["beats"]:
        if b["do"] == "note":
            b["x"], b["y"] = 460, 1320
    return spec


def test_stale_banked_seed_is_restaged_and_promoted(tmp_path, monkeypatch):
    q, r = _iso(tmp_path, monkeypatch)
    spec = reserve_bank.seed_specs()[3]
    stale = _stale(spec)
    assert reserve_bank.deterministic_ok(stale), "the Jan 2 layout must fail, or this test proves nothing"
    (r / f"seed-{spec['reserve_seed']}.json").write_text(json.dumps(stale))
    promoted = reserve_bank.ensure(queue=q, reserve=r)
    name = f"97-{spec['reserve_seed']}.json"
    assert name in promoted
    assert reserve_bank.deterministic_ok(json.loads((q / name).read_text())) == []


def test_a_full_queue_of_stuck_scripts_still_gets_two_days_ready(tmp_path, monkeypatch):
    q, r = _iso(tmp_path, monkeypatch)
    for i in range(reserve_bank.RESERVE_FLOOR):          # ten scripts whose storyboard can never pass
        (q / f"0{i}-stuck-{i}.json").write_text(json.dumps({"title": f"Stuck {i}?", "lines": ["x"]}))
    reserve_bank.ensure(queue=q, reserve=r)
    assert reserve_bank.postable(q) >= reserve_bank.READY_TARGET


def test_a_seed_posted_since_banking_is_never_promoted(tmp_path, monkeypatch):
    q, r = _iso(tmp_path, monkeypatch)
    spec = reserve_bank.seed_specs()[3]
    (r / f"seed-{spec['reserve_seed']}.json").write_text(json.dumps(spec))
    import ideas
    done = {"topic": spec["reserve_seed"].replace("short-", ""), "title": spec["title"], "status": "posted",
            "date": "2027-01-01", "video_id": "v1", "redo": ""}
    monkeypatch.setattr(ideas, "made", lambda: [done])
    reserve_bank.ensure(queue=q, reserve=r)
    assert not (q / f"97-{spec['reserve_seed']}.json").exists()
