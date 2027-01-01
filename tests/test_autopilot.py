import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from scripts_lookup import find_script  # noqa: E402

sys.path.insert(0, str(ROOT / "topics"))
import autopilot  # noqa: E402
import gates  # noqa: E402


def _scores(tmp_path, monkeypatch, data=None):
    p = tmp_path / "scores.json"
    p.write_text(json.dumps(data or {"topic": {}, "video": {}, "rounds": {}}))
    monkeypatch.setattr(gates, "SCORES", p)
    return p


def _skunk():
    return json.loads(find_script("skunk-spray").read_text())


def test_prune_moves_only_scripts_that_can_never_post(tmp_path, monkeypatch):
    _scores(tmp_path, monkeypatch)
    q, r = tmp_path / "queue", tmp_path / "reserve"
    q.mkdir()
    s = _skunk()
    (q / "01-skunk-spray.json").write_text(json.dumps(s))
    nostage = dict(s); nostage.pop("stage")
    (q / "02-skunk-two.json").write_text(json.dumps(nostage))          # only needs a storyboard: stays
    (q / "03-old-format.json").write_text(json.dumps({"title": "Why is the sky blue?", "lines": ["a", "b", "c"]}))
    tried = dict(nostage, stage_tries=2)
    (q / "04-tried.json").write_text(json.dumps(tried))
    assert autopilot.prune(q, r) == ["03-old-format.json", "04-tried.json"]
    assert sorted(p.name for p in q.glob("*.json")) == ["01-skunk-spray.json", "02-skunk-two.json"]
    assert (r / "dead-old-format.json").exists()


def test_storyboard_writer_feeds_the_layout_error_back(tmp_path, monkeypatch):
    q = tmp_path / "queue"; q.mkdir()
    s = _skunk(); st = s.pop("stage")
    (q / "01-skunk-spray.json").write_text(json.dumps(s))
    answers = [{"stage": {"hook": {"beats": []}}}, {"stage": st}]
    prompts = []

    def ask(p):
        prompts.append(p)
        return answers.pop(0)
    got = autopilot.add_stages(ask=ask, queue=q, check=lambda spec, name: "")
    assert got == ["01-skunk-spray.json"]
    assert "Fix exactly that" in prompts[1] and "acted beats" in prompts[1]
    saved = json.loads((q / "01-skunk-spray.json").read_text())
    assert saved["stage"]["hook"]["beats"] and "stage_tries" not in saved
    for part in ("hook", "middle", "middle2", "middle3", "payoff"):
        assert f'"{part}"' in prompts[0]


def test_storyboard_writer_gives_up_after_two_runs(tmp_path):
    q = tmp_path / "queue"; q.mkdir()
    s = _skunk(); s.pop("stage")
    f = q / "01-skunk-spray.json"; f.write_text(json.dumps(s))
    for _ in range(3):
        autopilot.add_stages(ask=lambda p: {"stage": {"hook": {"beats": []}}}, queue=q, check=lambda *a: "")
    assert json.loads(f.read_text())["stage_tries"] == autopilot.STAGE_TRIES


def test_review_render_saves_keyframes_for_the_free_video_review(tmp_path, monkeypatch):
    s = _skunk()
    key = "skunk-spray.json"
    marks = {"overall": 8.2, "items": {k: 8.2 for k in gates.TOPIC_RUBRIC}}
    _scores(tmp_path, monkeypatch, {"topic": {key: {"lines_hash": gates.lines_hash(s), "reviewers": {
        "gpt-4.1": marks, "gemini": marks}}}, "video": {}, "rounds": {}})
    q = tmp_path / "queue"; q.mkdir()
    (q / "01-skunk-spray.json").write_text(json.dumps(s))
    import ai_review
    monkeypatch.setattr(ai_review, "VIDEO_DIR", tmp_path / "video_review")
    monkeypatch.setattr(autopilot, "_keyframes", lambda mp4, d: (d.mkdir(parents=True, exist_ok=True),
                                                                 (d / "sheet.jpg").write_text("x")))
    monkeypatch.setattr(autopilot, "_timeline", lambda mp4: {"seconds": 32})
    monkeypatch.setattr(autopilot, "frame_pass", lambda mp4, d: ["still: x"])
    assert autopilot.review_renders(q, make=lambda spec, name: tmp_path / "x.mp4") == ["01-skunk-spray.json"]
    pk = json.loads((tmp_path / "video_review" / "skunk-spray" / "packet.json").read_text())
    assert pk["script_hash"] == gates.script_hash(s) and pk["frame_problems"] == ["still: x"]
    assert autopilot.review_renders(q, make=lambda spec, name: 1 / 0) == []      # same script: not rendered twice


def test_free_video_final_passes_gemini_alone_at_the_higher_bar(monkeypatch):
    gem = {"gemini": {"overall": 9.0, "items": {k: 9.0 for k in gates.VIDEO_RUBRIC}}}
    assert gates.FREE_VIDEO_FINAL                                                 # owner's yes, Dec 30
    assert gates._passes({"reviewers": gem}, gates.VIDEO_RUBRIC)[0]
    item_low = {"gemini": {"overall": 9.0, "items": dict({k: 9.0 for k in gates.VIDEO_RUBRIC}, pacing=7.9)}}
    assert not gates._passes({"reviewers": item_low}, gates.VIDEO_RUBRIC)[0]
    monkeypatch.setattr(gates, "FREE_VIDEO_FINAL", False)
    assert not gates._passes({"reviewers": gem}, gates.VIDEO_RUBRIC)[0]
    monkeypatch.setattr(gates, "FREE_VIDEO_FINAL", True)
    low = {"gemini": {"overall": 8.4, "items": {k: 9.0 for k in gates.VIDEO_RUBRIC}}}
    assert not gates._passes({"reviewers": low}, gates.VIDEO_RUBRIC)[0]
    assert not gates._passes({"reviewers": gem}, gates.TOPIC_RUBRIC)[0]          # Gate 1 still needs two reviewers


def test_status_alerts_under_three_days(tmp_path, monkeypatch):
    _scores(tmp_path, monkeypatch)
    q = tmp_path / "queue"; q.mkdir()
    st = autopilot.status(q)
    assert st["ready_days"] == 0 and "alert" in st


def test_frame_pass_runs_on_review_renders(tmp_path, monkeypatch):
    calls = []
    import types
    fake = types.SimpleNamespace(check=lambda p: calls.append(p) or ["title_frame0: x"],
                                 sheets=lambda p, d: [])
    monkeypatch.setattr(autopilot, "_frames", lambda: fake)
    assert autopilot.frame_pass(tmp_path / "v.mp4", tmp_path) == ["title_frame0: x"] and calls
    import ai_review
    assert "title_frame0: x" in ai_review.video_packet({"title": "t", "lines": [], "frame_problems": ["title_frame0: x"]})
    assert "first-time viewer" in ai_review.video_packet({"title": "t", "lines": []})


def _ai(tmp_path, monkeypatch):
    import ai_review
    q = tmp_path / "queue"; q.mkdir()
    (q / "01-skunk-spray.json").write_text(json.dumps(_skunk()))
    _scores(tmp_path, monkeypatch)
    import tokens
    monkeypatch.setattr(tokens, "LOG", tmp_path / "tokens.json")
    return ai_review, q


def _rev(score=8.2):
    return lambda prompt: {"overall": score, "items": {k: score for k in gates.TOPIC_RUBRIC}, "fixes": []}


def test_gemini_check_stands_in_when_gpt_key_is_missing(tmp_path, monkeypatch):
    ai_review, q = _ai(tmp_path, monkeypatch)
    assert ai_review.run(q, revs={"gemini": _rev()}, backup={ai_review.SECOND: _rev(8.1)}) == ["01-skunk-spray.json"]
    e = json.loads(gates.SCORES.read_text())["topic"]["skunk-spray.json"]
    assert set(e["reviewers"]) == {"gemini", ai_review.SECOND}
    s = _skunk()
    assert gates.topic("01-skunk-spray.json", json.loads(gates.SCORES.read_text()), s)[0]


def test_gemini_check_stands_in_when_gpt_fails(tmp_path, monkeypatch):
    ai_review, q = _ai(tmp_path, monkeypatch)

    def broken(prompt):
        raise TimeoutError
    assert ai_review.run(q, revs={"gpt-4.1": broken, "gemini": _rev()},
                         backup={ai_review.SECOND: _rev(8.1)}) == ["01-skunk-spray.json"]
    e = json.loads(gates.SCORES.read_text())["topic"]["skunk-spray.json"]
    assert set(e["reviewers"]) == {"gemini", ai_review.SECOND}


def test_frames_module_loads_from_rules():
    assert hasattr(autopilot._frames(), "check")


def test_repair_stage_fixes_unstated_story_checks():
    # 2027-01-01: all 9 queued scripts stuck at stage 4; Gemini was never told the tag/key-action/loop rules
    s = {"title": "Why do cruise ship anchors weigh 15 tons?",
         "lines": ["Why do massive cruise ship anchors weigh 15 tons to hold position?",
                   "How? Heavy steel claws dig deep into ocean sediment when dropped.",
                   "Here's the trick. The attached chain weighs even more to pull sideways.",
                   "So vessels stay anchored because combined weight resists fierce ocean currents."],
         "facts": [{"claim": "cruise ship anchors weigh 15 tons", "source": "https://example.com/a"}],
         "story": {"setup": 0, "problem": 0, "build_up": [1], "key_action": 2, "reveal": 2,
                   "number": 0, "payoff": 3, "loop": True}}
    fake = {"theme": "ocean", "acting": True,
            "hook": {"beats": [{"do": "enter", "id": "anchor", "emoji": "⚓", "x": 540, "y": 820, "at": 0},
                               {"do": "zap", "id": "anchor", "at": 1}]},          # key action in hook: wrong
            "middle": {"beats": [{"do": "move", "id": "anchor", "x": 700, "y": 820, "at": 1}]},
            "middle2": {"beats": [{"do": "act", "id": "anchor", "pose": "cheer", "at": 1}]},
            "payoff": {"beats": [{"do": "act", "id": "anchor", "pose": "cheer", "at": 1}]}}
    import flow
    st = autopilot.repair_stage(s, fake)
    assert flow.storyboard_ok(dict(s, stage=st)) == []
    assert flow.story_ok(dict(s, stage=st)) == []
    keys = [b["do"] for part in st.values() if isinstance(part, dict)
            for b in part.get("beats", []) if b["do"] in flow.KEY_ACTIONS]
    assert len(keys) == 1
    autopilot._vocab = lambda: "beats"   # stage.py needs cairo, absent outside Actions
    assert "EXACTLY ONE key-action" in autopilot.stage_prompt(s)


def test_unbacked_number_is_dead_not_poison(tmp_path, monkeypatch):
    _scores(tmp_path, monkeypatch)
    q, r = tmp_path / "queue", tmp_path / "reserve"
    q.mkdir()
    s = _skunk(); s.pop("stage")
    s["lines"] = ["Why do traffic lights use 3 colors?", "How? Red grabs attention.",
                  "Here's the trick: yellow warns.", "Green means go, so drivers move."]
    s["facts"] = [{"claim": "red was chosen for stop", "source": "https://example.com/t"}]
    s["story"] = {"setup": 0, "problem": 0, "build_up": [1], "key_action": 2, "reveal": 2,
                  "number": 0, "payoff": 3, "loop": True}
    (q / "01-traffic.json").write_text(json.dumps(s))
    assert autopilot.prune(q, r) == ["01-traffic.json"]
