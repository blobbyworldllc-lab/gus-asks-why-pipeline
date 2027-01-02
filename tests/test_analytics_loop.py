"""The analytics loop (owner 2027-01-02: "identifying which video stopped where with views ... continuously keep
improving ... getting monetizing value"): growth curves, drop-off lines, learned patterns fed back into the
writer and the queue, and the monetization tracker. All offline."""
import datetime as dt
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "topics"))
import analytics  # noqa: E402
import learn  # noqa: E402
import monetization  # noqa: E402


def hist_entry(pub, points, title="Why does this lizard squirt blood?"):
    return {"published": pub, "title": title, "privacy": "public",
            "points": {d: [v, 0, 0] for d, v in points.items()}}


def test_growth_finds_the_stall_day_and_tier():
    h = hist_entry("2026-12-25", {"2026-12-25": 402, "2026-12-26": 1155, "2026-12-27": 1286, "2026-12-28": 1286,
                                  "2027-01-01": 1289})
    g = analytics.growth(h)
    assert g["stall_day"] == 2 and g["stall_views"] == 1286
    assert g["tier"] == "first-pool ceiling" and not g["still_growing"]
    assert g["day1"] == 1155 and g["share_48h"] > 0.99


def test_old_video_seen_flat_is_stalled_by_not_on_that_day():
    h = hist_entry("2026-12-02", {"2026-12-17": 1396, "2026-12-18": 1397, "2026-12-20": 1397})
    g = analytics.growth(h)
    assert g["stall_day"] is None and g["stalled_by"] == 15 and not g["still_growing"]


def test_still_growing_video_has_no_stall():
    g = analytics.growth(hist_entry("2026-12-28", {"2026-12-28": 100, "2026-12-29": 400, "2026-12-30": 900}))
    assert g["still_growing"] and g["stall_day"] is None


def test_record_keeps_one_point_a_day_and_the_later_run_wins():
    h = analytics.record({"checked": "2027-01-02 00:34Z", "videos": {"a": {"title": "T", "published": "2027-01-01",
                                                                           "privacy": "public", "views": 10}}})
    h = analytics.record({"checked": "2027-01-02 09:00Z", "videos": {"a": {"title": "T", "published": "2027-01-01",
                                                                           "privacy": "public", "views": 30}}}, h)
    assert h["videos"]["a"]["points"] == {"2027-01-02": [30, 0, 0]}


def test_duration_parse():
    assert analytics.parse_duration("PT1M5S") == 65 and analytics.parse_duration("PT28S") == 28
    assert analytics.parse_duration("") is None


def test_drop_point_and_line():
    pts = [(i / 100, 1.0 - (0.5 if i >= 40 else 0.004 * i)) for i in range(100)]   # a cliff at 40%
    d = analytics.drop_point(pts, 30)
    assert 11 <= d["drop_s"] <= 13 and d["drop_fall"] > 0.3 and 0.9 < d["kept_3s"] <= 1
    spec = {"lines": ["Why does it?", "How? It squeezes hard.", "But then it pops."],
            "scenes": [{"seconds": 10}, {"seconds": 10}, {"seconds": 10}],
            "story": {"setup": 0, "build_up": [1], "payoff": 2}}
    assert analytics.drop_line(spec, d["drop_s"], 30) == {"line": 1, "text": "How? It squeezes hard.", "beat": "build_up"}


def test_deep_records_the_blocker_when_the_key_lacks_analytics(tmp_path, monkeypatch):
    monkeypatch.setattr(analytics, "RET", tmp_path / "retention.json")

    class Creds:
        scopes = ["https://www.googleapis.com/auth/youtube"]
    st = analytics.deep(Creds(), {})
    assert st.startswith("blocked") and "yt-analytics.readonly" in json.loads((tmp_path / "retention.json").read_text())["status"]


def test_deep_pulls_curve_traffic_and_drop_line(tmp_path, monkeypatch):
    monkeypatch.setattr(analytics, "RET", tmp_path / "retention.json")
    monkeypatch.setattr(analytics, "scripts_by_video", lambda: {"v1": {"lines": ["a b", "c d", "e f"]}})

    class Q:
        def __init__(self, kw):
            self.kw = kw

        def execute(self):
            if self.kw["dimensions"] == "elapsedVideoTimeRatio":
                return {"rows": [[i / 10, 1.0 if i < 5 else 0.4, 0.5] for i in range(10)]}
            return {"rows": [["SHORTS", 900, 120.0], ["YT_SEARCH", 50, 10.0]]}

    class YA:
        def reports(self):
            return self

        def query(self, **kw):
            assert kw["filters"] == "video==v1"
            return Q(kw)

    class Creds:
        scopes = [analytics.ANALYTICS_SCOPE]
    vids = {"v1": {"published": "2026-12-20", "privacy": "public", "views": 1000, "duration_s": 30},
            "new": {"published": "2027-01-01", "privacy": "public", "views": 5, "duration_s": 20}}
    st = analytics.deep(Creds(), vids, dt.date(2027, 1, 2), build=lambda *a, **k: YA())
    r = json.loads((tmp_path / "retention.json").read_text())["videos"]
    assert st.startswith("ok: 1") and "new" not in r          # a 1-day-old Short waits for the data lag
    assert r["v1"]["traffic"] == {"SHORTS": 900, "YT_SEARCH": 50} and r["v1"]["minutes_watched"] == 130
    assert r["v1"]["drop_line"]["line"] == 1 and 13 <= r["v1"]["drop_s"] <= 16


def rows(pattern_rel):
    out = []
    for i, (title, rel) in enumerate(pattern_rel):
        out.append({"rel_views": rel, "passed": rel > 1, "features": learn.title_features(title) | {"topic": "x"}})
    return out


def test_effects_favor_avoid_and_block():
    rs = rows([("Why does this lizard spit?", 2.0)] * 4 + [("Why do clouds float?", 0.2)] * 6
              + [("Why is the sky blue?", 1.0)] * 6)
    tab = learn.effects(rs)
    assert tab["this_in_title"]["says 'this'"]["verdict"] == "favor"
    assert tab["family"]["weather_space"]["verdict"] == "block"       # 6 Shorts, under a third of the views, none passed


def learned_with(verdicts):
    return {"effects": {f: {a: {"n": 6, "effect": e, "x_views": round(2 ** e, 2), "verdict": v}}
                        for f, a, e, v in verdicts}}


def test_refuse_bonus_and_hint_follow_the_verdicts():
    L = learned_with([("family", "weather_space", -2.0, "block"), ("this_in_title", "says 'this'", 0.9, "favor")])
    bad = {"title": "Why do storm clouds turn dark?", "lines": ["x"]}
    good = {"title": "Why does this beetle shoot spray?", "lines": ["x"]}
    assert learn.refuse(bad, L).startswith("LEARNED: blocked pattern family=weather_space")
    assert learn.refuse(good, L) == ""
    assert learn.bonus(good, L) > 0 > learn.bonus(bad, L)
    hint = learn.writer_hint(L)
    assert "reward: a title that says 'this'" in hint and "skip: 'weather_space' topics" in hint


def test_hint_names_the_beat_where_viewers_leave():
    assert "'build_up' line" in learn.writer_hint({"effects": {}, "drop_off": {"worst_beat": "build_up"}})


def test_title_case_detection():
    assert learn.title_case("Why Do Sharks Give Up On The Hagfish?")
    assert not learn.title_case("Why do sharks give up on the hagfish?")


def test_monetization_thresholds_change_for_new_applicants_on_feb_1():
    before, after = monetization.goals(dt.date(2027, 1, 31)), monetization.goals(dt.date(2027, 2, 1))
    assert before[1]["shorts_views_90d"] == 10_000_000 and before[1]["watch_hours"] == 4000
    assert after[1]["shorts_views_90d"] == 20_000_000 and after[1]["watch_hours"] == 8000
    assert before[0] == after[0] and after[0]["subscribers"] == 500


def test_monetization_projection_respects_the_rolling_window(tmp_path, monkeypatch):
    t = tmp_path
    (t / "inbox").mkdir()
    monkeypatch.setattr(monetization, "ROOT", t)
    monkeypatch.setattr(monetization, "T", t)
    monkeypatch.setattr(analytics, "HIST", t / "h.json")
    monkeypatch.setattr(analytics, "RET", t / "r.json")
    today = dt.date(2027, 1, 2)
    days = [(today - dt.timedelta(days=k)).isoformat() for k in range(20, -1, -1)]
    def write(pace):
        pts = {d: [pace * i, 0, 0] for i, d in enumerate(days)}
        (t / "h.json").write_text(json.dumps({"videos": {"a": {"points": pts}}}))
        (t / "stats.json").write_text(json.dumps({"subscribers": 100, "videos": {
            "a": {"privacy": "public", "views": pace * 20, "published": days[0]}}}))
        (t / "stats_daily.json").write_text(json.dumps({d: {"subscribers": 100 + 10 * i} for i, d in enumerate(days)}))
    write(600)
    m = monetization.build(today)
    assert m["goals"][0]["days_for_shorts_views"] is None and m["goals"][0]["projected"] is None
    write(40_000)                                          # 3.6M a window: Fan Funding is reachable
    m = monetization.build(today)
    g = m["goals"][0]
    assert g["days_for_shorts_views"] == 75 and g["days_for_subscribers"] == 40 and g["projected"] == "2027-03-18"


def test_daily_job_runs_the_loop():
    src = (ROOT / "topics" / "refill.py").read_text()
    for call in ("learn.main()", "factfinder.run()", "monetization.main()", "learn.refuse(", "__import__(mod).writer_hint()"):
        assert call in src, call
    assert src.index("learn.main()") < src.index("run(a.min, a.make)")       # lessons before the writer writes
    assert "learn.bonus(spec)" in (ROOT / "topics" / "experiments.py").read_text()
    stats = (ROOT / "topics" / "stats.py").read_text()
    assert "contentDetails" in stats and "analytics.deep(acreds, vids)" in stats and "analytics.record(" in stats


def test_history_is_backfilled_and_covers_the_winners():
    h = json.loads((ROOT / "topics" / "view_history.json").read_text())
    assert len(h["videos"]) >= 59
    assert min(h["videos"]["ZNjbeBJUEtM"]["points"]) <= "2026-12-25"


def test_analytics_only_key_is_read_only_and_kept_apart(tmp_path):
    sys.path.insert(0, str(ROOT / "shorts"))
    import connect_channel
    assert connect_channel.ANALYTICS_ONLY == ["https://www.googleapis.com/auth/yt-analytics.readonly"]
    assert connect_channel.analytics_secret("Gus Asks Why") == "YT_ANALYTICS_GUS_ASKS_WHY"
    stats = tmp_path / "stats.json"
    stats.write_text(json.dumps({"videos": {"ZNjbeBJUEtM": {}, "SRxQWBusEqw": {}}}))
    assert connect_channel.owns_channel(["SRxQWBusEqw", "other"], stats)
    assert not connect_channel.owns_channel(["someone-elses"], stats)   # signed in to the wrong channel: not saved


def test_stats_prefers_the_analytics_key(monkeypatch):
    import stats
    monkeypatch.setenv("ALL_SECRETS", "{}")
    assert stats.analytics_creds("Gus Asks Why") is None
    src = (ROOT / "topics" / "stats.py").read_text()
    assert "retention(acreds, start)" in src and "analytics.deep(acreds, vids)" in src


def test_retention_lessons_reach_the_writer():
    rs = []
    for i in range(6):
        rs.append({"rel_views": 1.2, "passed": True, "avg_view_pct": 65.0, "avg_view_s": 16, "duration_s": 25,
                   "drop_s": 5.0, "features": {"video_length": "up to 30 s"}})
        rs.append({"rel_views": 0.8, "passed": False, "avg_view_pct": 32.0, "avg_view_s": 17, "duration_s": 55,
                   "drop_s": 7.0, "features": {"video_length": "over 45 s"}})
    rs.append({"rel_views": 1, "passed": False, "avg_view_pct": 295.0, "avg_view_s": 121, "duration_s": 41,
               "drop_s": 40.0, "features": {"video_length": "31-45 s"}})        # replays and an end-of-video drop
    tab, d = learn.effects(rs), learn.drop_lessons(rs)
    assert tab["video_length"]["up to 30 s"]["median_pct_watched"] == 65.0
    assert tab["video_length"]["31-45 s"]["median_pct_watched"] is None
    assert d["median_drop_s"] == 6.0 and d["drops"] == 12 and d["median_watched_s"] == 16.5
    hint = learn.writer_hint({"effects": tab, "drop_off": d})
    assert "keep 65% watched, over 45 s only 32%" in hint and "about second 6" in hint
    assert "video_length" not in hint and "'up to 30 s'" not in hint


def test_every_public_short_gets_a_curve_each_week():
    assert analytics.DEEP_MAX >= 60
