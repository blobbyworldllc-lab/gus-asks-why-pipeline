"""What the channel's own numbers teach, fed back into the next Shorts (owner 2027-01-02: "learning from the past
videos ... how you can improve and continuously keep improving").

Free and daily, no Claude: called by topics/refill.py after the stats pull. Reads topics/stats.json,
topics/view_history.json (growth curves, topics/analytics.py), topics/retention.json (drop-off, when the analytics
key allows) and the posted scripts; writes topics/learned.json and topics/LEARNED.md.

Outcome of a Short: its views against Shorts posted within 4 days of it (topics/rank.py rel_views; by day 2 a
Short has 99% of its views, so a 2-day-old Short is final), and whether it passed the Shorts feed's first test
(700+ views, the "first-pool ceiling" tier). When retention is pulled, also % still watching at 3 s.

Every pattern a Short can have (title opener, Title Case, "this" in the title, a number in the title, subject,
family, format, length, hook, slot, voice) gets an effect: the mean log2 of rel_views of its Shorts, shrunk toward
0 by 2 imaginary average Shorts so one lucky video can't decide it.
  favor  3+ Shorts, effect >= +0.5 (about 1.4x the views of its neighbours)
  avoid  3+ Shorts, effect <= -1.0 (half the views or less)
  block  5+ Shorts, effect <= -1.5 and at most 1 of them passed the first feed test
The loop: writer_hint() goes into the script writer's prompt (topics/refill.py), refuse() drops a new script in a
blocked pattern before it reaches the queue, and bonus() is added to topics/experiments.py's queue match, so
favored scripts post first and avoided ones last. Drop-off lines (from retention curves) add the beat where viewers
leave most to the writer hint.
Usage: python topics/learn.py"""
from __future__ import annotations

import datetime as dt
import json
import math
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
T = ROOT / "topics"
sys.path.insert(0, str(T))
import analytics  # noqa: E402
import rank  # noqa: E402

OUT, MD = T / "learned.json", T / "LEARNED.md"
SHRINK, FAVOR, AVOID, BLOCK, MIN_N, BLOCK_N = 2, 0.5, -1.0, -1.5, 3, 5
PASS_VIEWS = 700
SMALL = {"a", "an", "the", "of", "to", "in", "on", "at", "for", "and", "or", "by", "from", "with", "as"}


def load(p: Path, default):
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return default


def norm(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(title).lower()).strip()


def title_case(title: str) -> bool:
    """'Why Do Sharks Give Up On The Hagfish?' (every word capitalised) vs sentence case."""
    ws = [w for w in re.findall(r"[A-Za-z][A-Za-z']*", title)[1:] if w.lower() not in SMALL]
    return len(ws) >= 3 and sum(w[0].isupper() for w in ws) >= 0.8 * len(ws)


def title_features(title: str) -> dict:
    t = str(title)
    low = t.lower()
    import experiments
    import prior
    return {"title": experiments.title_arm(t),
            "title_case": "Title Case" if title_case(t) else "sentence case",
            "this_in_title": "says 'this'" if re.search(r"\bthis\b", low) else "names it",
            "number_in_title": "number" if re.search(r"\d", t) else "no number",
            "title_length": "short title (<=45)" if len(t) <= 45 else "long title (>45)",
            "family": prior.family(t)}


def film_cut_ids() -> set[str]:
    return {load(p, {}).get("video_id") for p in (ROOT / "inbox").glob("done-clip-*.json")} - {None}


def slots_by_video() -> dict:
    out = {}
    for p in (ROOT / "inbox").glob("done-*.json"):
        d = load(p, {})
        at = str(d.get("publish_at_et") or "")
        if d.get("video_id") and len(at) >= 16:
            out[d["video_id"]] = at[11:16]
    return out


def scripts() -> tuple[dict, dict]:
    by_id, by_title = {}, {}
    for s in load(T / "database.json", {}).get("scripts", []):
        if s.get("video_id"):
            by_id[s["video_id"]] = s
        if s.get("title"):
            by_title.setdefault(norm(s["title"]), s)
    return by_id, by_title


def rows(today: dt.date | None = None) -> list[dict]:
    """Every public Short at least 2 days old, with its patterns and outcome."""
    import experiments
    stats = load(T / "stats.json", {})
    hist = load(analytics.HIST, {})
    ret = load(analytics.RET, {}).get("videos", {})
    cuts, slots = film_cut_ids(), slots_by_video()
    by_id, by_title = scripts()
    longs = {load(p, {}).get("video_id") for p in (ROOT / "inbox").glob("done-long-*.json")}
    out = []
    for v in rank.score_videos(stats.get("videos", {}), today):
        if v["id"] in longs:
            continue                                   # a long film is not a Short: its own tracker (MONETIZATION.md)
        f = title_features(v["title"])
        f["topic"] = v.get("subject") or rank.classify(v["title"])
        f["format"] = "film cut" if v["id"] in cuts else "drawn Short"
        s = by_id.get(v["id"]) or by_title.get(norm(v["title"]))
        if s:
            ef = experiments.features(s, s.get("slot"))
            f.update({k: ef[k] for k in ("length", "hook") if k in ef})
            if (s.get("narrator") or {}).get("voice"):
                f["voice"] = s["narrator"]["voice"]
        if slots.get(v["id"]) or (s or {}).get("slot"):
            f["slot"] = slots.get(v["id"]) or s["slot"]
        g = analytics.growth(hist.get("videos", {}).get(v["id"], {}), today)
        r = ret.get(v["id"], {})
        dur = v.get("duration_s") or r.get("duration_s")
        if dur:
            f["video_length"] = "up to 30 s" if dur <= 30 else "31-45 s" if dur <= 45 else "over 45 s"
        out.append({"id": v["id"], "title": v["title"], "published": v["published"], "views": v["views"],
                    "avg_view_pct": v.get("avg_view_pct"), "avg_view_s": v.get("avg_view_s"), "duration_s": dur,
                    "drop_s": r.get("drop_s"),
                    "rel_views": v["rel_views"], "passed": v["views"] >= PASS_VIEWS, "tier": analytics.tier(v["views"]),
                    "stall_day": g.get("stall_day"), "kept_3s": r.get("kept_3s"), "drop_line": r.get("drop_line"),
                    "features": f})
    return out


def effects(rs: list[dict]) -> dict:
    tab: dict = {}
    for r in rs:
        lr = math.log2(max(r["rel_views"], 0.02))
        for f, a in r["features"].items():
            x = tab.setdefault(f, {}).setdefault(a, {"n": 0, "sum": 0.0, "passed": 0, "kept": [], "pct": []})
            if r.get("avg_view_pct") is not None and r["avg_view_pct"] <= 150:   # over 150% is replays, not watching
                x["pct"].append(r["avg_view_pct"])
            x["n"] += 1
            x["sum"] += lr
            x["passed"] += r["passed"]
            if r.get("kept_3s") is not None:
                x["kept"].append(r["kept_3s"])
    out = {}
    for f, arms in tab.items():
        out[f] = {}
        for a, x in arms.items():
            eff = round(x["sum"] / (x["n"] + SHRINK), 3)
            verdict = ("block" if x["n"] >= BLOCK_N and eff <= BLOCK and x["passed"] <= 1 else
                       "avoid" if x["n"] >= MIN_N and eff <= AVOID else
                       "favor" if x["n"] >= MIN_N and eff >= FAVOR else "neutral")
            out[f][a] = {"n": x["n"], "effect": eff, "x_views": round(2 ** eff, 2), "passed_first_test": x["passed"],
                         "median_kept_3s": round(statistics.median(x["kept"]), 3) if x["kept"] else None,
                         "median_pct_watched": round(statistics.median(x["pct"]), 1) if x["pct"] else None,
                         "verdict": verdict}
    return out


def drop_lessons(rs: list[dict]) -> dict:
    """Where viewers leave, by story beat, from the retention curves (empty until the analytics key allows)."""
    beats: dict = {}
    for r in rs:
        d = r.get("drop_line") or {}
        if d.get("beat"):
            beats[d["beat"]] = beats.get(d["beat"], 0) + 1
    worst = max(beats, key=beats.get) if beats else None
    kept = [r["kept_3s"] for r in rs if r.get("kept_3s") is not None]
    drops = [r["drop_s"] for r in rs if r.get("drop_s") is not None and r.get("duration_s")
             and r["drop_s"] < 0.9 * r["duration_s"]]                       # the end of the video is not a drop-off
    watched = [r["avg_view_s"] for r in rs if r.get("avg_view_s") and (r.get("avg_view_pct") or 0) <= 150]
    return {"by_beat": beats, "worst_beat": worst, "median_kept_3s": statistics.median(kept) if kept else None,
            "median_drop_s": statistics.median(drops) if drops else None, "drops": len(drops),
            "median_watched_s": statistics.median(watched) if watched else None}


def spec_features(spec: dict) -> dict:
    import experiments
    f = title_features(spec.get("title", ""))
    ef = experiments.features(spec)
    f.update({k: ef[k] for k in ("length", "hook", "topic") if k in ef})
    f["format"] = "film cut" if spec.get("film_cut") else "drawn Short"
    return f


def _verdicts(spec: dict, learned: dict | None = None) -> list[tuple[str, str, dict]]:
    learned = learned if learned is not None else load(OUT, {})
    tab = learned.get("effects", {})
    return [(f, a, tab[f][a]) for f, a in spec_features(spec).items() if a in tab.get(f, {})]


def bonus(spec: dict, learned: dict | None = None) -> float:
    """Added to topics/experiments.py's queue match: favored patterns rise, avoided ones sink. Kept to [-3, 3]."""
    s = sum(x["effect"] for _, _, x in _verdicts(spec, learned) if x["verdict"] != "neutral")
    return round(max(-3.0, min(3.0, s)), 3)


def refuse(spec: dict, learned: dict | None = None) -> str:
    """Why a new script must not be queued (a pattern the channel's results block), or ''."""
    bad = [f"{f}={a} ({x['n']} Shorts, {x['x_views']}x views)" for f, a, x in _verdicts(spec, learned)
           if x["verdict"] == "block"]
    return "LEARNED: blocked pattern " + "; ".join(bad) if bad else ""


def writer_hint(learned: dict | None = None) -> str:
    """Lines for the script writer's prompt: what our viewers reward and what they skip."""
    learned = learned if learned is not None else load(OUT, {})
    tab = learned.get("effects", {})
    say = {"title": "titles starting '{a}'", "title_case": "{a} titles", "this_in_title": "a title that {a}",
           "number_in_title": "a title with {a}", "title_length": "a {a}", "family": "'{a}' topics",
           "topic": "'{a}' topics", "format": "{a}s", "length": "{a} scripts", "hook": "a '{a}' first line",
           "slot": "the {a} slot", "voice": "the {a} voice"}
    fav, avo = [], []
    for f, arms in tab.items():
        for a, x in arms.items():
            if f in ("slot", "voice", "format", "video_length"):
                continue                               # not the writer's choice
            phrase = say.get(f, "{a}").format(a=a) + f" ({x['x_views']}x views, {x['n']} Shorts)"
            (fav if x["verdict"] == "favor" else avo if x["verdict"] in ("avoid", "block") else []).append(phrase)
    out = []
    if fav:
        out.append("Our own viewers reward: " + "; ".join(fav) + ". Lean into these.")
    if avo:
        out.append("Our own viewers skip: " + "; ".join(avo) + ". Do not write these.")
    d = learned.get("drop_off", {})
    vl = tab.get("video_length", {})
    short, long_ = vl.get("up to 30 s", {}), vl.get("over 45 s", {})
    if d.get("median_watched_s") and short.get("median_pct_watched") and long_.get("median_pct_watched"):
        out.append(f"Our viewers watch a median {d['median_watched_s']:.0f} s: Shorts up to 30 s keep "
                   f"{short['median_pct_watched']:.0f}% watched, over 45 s only {long_['median_pct_watched']:.0f}%. "
                   "Keep the whole script to 30 s or less.")
    if d.get("median_drop_s") and d.get("drops", 0) >= 5:
        out.append(f"The most viewers leave at about second {d['median_drop_s']:.0f}: by then the picture must already "
                   "show the strange thing and the question must be asked.")
    if d.get("worst_beat"):
        out.append(f"Most viewers leave during the '{d['worst_beat']}' line: keep it under 15 words and show the "
                   "action on screen as it is said.")
    return "\n".join(out)


def main(today: dt.date | None = None) -> dict:
    rs = rows(today)
    tab = effects(rs)
    stall = analytics.stall_report(load(analytics.HIST, {}), today)
    learned = {"updated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%MZ"), "shorts": len(rs),
               "passed_first_test": sum(r["passed"] for r in rs), "effects": tab, "drop_off": drop_lessons(rs),
               "stall": {k: stall.get(k) for k in ("tiers", "median_share_48h", "median_stall_day", "ceiling_range",
                                                   "still_growing")},
               "best": sorted(({k: r[k] for k in ("id", "title", "views", "rel_views")} for r in rs),
                              key=lambda r: -r["views"])[:5],
               "worst": sorted(({k: r[k] for k in ("id", "title", "views", "rel_views")} for r in rs),
                               key=lambda r: r["views"])[:5],
               "retention": load(analytics.RET, {}).get("status", "not pulled")}
    learned["writer_hint"] = writer_hint(learned)
    OUT.write_text(json.dumps(learned, indent=1, ensure_ascii=False) + "\n")
    st = learned["stall"]
    md = [f"# What our numbers teach (updated {learned['updated']}, written by topics/learn.py)", "",
          f"{len(rs)} Shorts scored; {learned['passed_first_test']} passed the Shorts feed's first test (700+ views).",
          f"Tiers: {st.get('tiers')}. Median share of lifetime views in the first 48 hours: {st.get('median_share_48h')}."
          f" Winners stall between {st.get('ceiling_range')} views; none has broken out yet."
          if st.get("ceiling_range") else "", f"Retention: {learned['retention']}", "",
          "## Patterns (effect = log2 of views vs neighbours, shrunk; x views = times a neighbour's views)",
          "| pattern | value | Shorts | x views | passed test | % watched | verdict |", "|---|---|---|---|---|---|---|"]
    for f, arms in tab.items():
        for a, x in sorted(arms.items(), key=lambda kv: -kv[1]["effect"]):
            md.append(f"| {f} | {a} | {x['n']} | {x['x_views']} | {x['passed_first_test']} | "
                      f"{x['median_pct_watched'] if x['median_pct_watched'] is not None else '-'} | {x['verdict']} |")
    md += ["", "## Fed into the next scripts", learned["writer_hint"] or "- nothing decisive yet", "",
           "## Best and worst", *[f"- {r['views']:,} views: {r['title']}" for r in learned["best"]], "- ...",
           *[f"- {r['views']:,} views: {r['title']}" for r in learned["worst"]]]
    MD.write_text("\n".join(md) + "\n")
    print(f"learned: {len(rs)} Shorts, favor {[f'{f}={a}' for f, v in tab.items() for a, x in v.items() if x['verdict'] == 'favor']}"
          f", avoid/block {[f'{f}={a}' for f, v in tab.items() for a, x in v.items() if x['verdict'] in ('avoid', 'block')]}")
    return learned


if __name__ == "__main__":
    main()
