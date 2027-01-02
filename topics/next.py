"""Pick the next Short for one publish slot and write topics/NEXT.json.

The queue (topics/queue/) is in rank order: the file name starts with its rank (01-, 02-, ...).
Usage: python topics/next.py --slot 12:00 [--date YYYY-MM-DD]
Exits 3 (no work) when that date and slot already has a Short. The picked script is moved
to topics/used/ by topics/used.py after a successful upload, so a failed day retries it."""
import argparse, datetime as dt, json, os, sys
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
ap = argparse.ArgumentParser()
ap.add_argument("--slot", default="18:30")
ap.add_argument("--date", default=dt.datetime.now(ZoneInfo("America/New_York")).date().isoformat())
a = ap.parse_args()
if a.slot == "12:00":     # the weekly long video, Sundays, even when no Short is built today (topics/weekly_hook.py)
    try:
        sys.path.insert(0, str(ROOT / "topics"))
        import weekly_hook
        weekly_hook.main()
    except Exception as e:    # noqa: BLE001 never costs the day's Shorts
        print(f"weekly long video skipped: {type(e).__name__}: {str(e)[:200]}")


def record(date: str, slot: str) -> Path:
    return ROOT / "inbox" / (f"done-{date}.json" if slot == "18:30" else f"done-{date}-{slot.replace(':', '')}.json")


# GitHub runs the 6 AM ET schedule hours late or skips it (Dec 17: 12:09 PM ET; Dec 28: 4:26 PM ET; Dec 29:
# 1:41 PM ET; Dec 30: not by 9:30 AM ET). So each run fills the slot for today AND, once today's is done or past,
# the same slot tomorrow: a day's Shorts are scheduled a day ahead, and a late or missing run loses no post
# (owner 2026-12-30: "Will the daily shots keep posting ... No shots are being posted").
# A slot under 20 minutes away would get a publish time in the past, so it is never built.
ET = ZoneInfo("America/New_York")
hh, mm = map(int, a.slot.split(":"))
# the daily workflow always passes --date with today's date; only another date (a manual re-run) is held to it
explicit = a.date != dt.datetime.now(ET).date().isoformat()


def open_slot(day: str) -> bool:
    when = dt.datetime.fromisoformat(day).replace(hour=hh, minute=mm, tzinfo=ET)
    return not record(day, a.slot).exists() and when >= dt.datetime.now(ET) + dt.timedelta(minutes=20)


days = [a.date] + [(dt.date.fromisoformat(a.date) + dt.timedelta(days=k)).isoformat() for k in (1,)]
if explicit and record(a.date, a.slot).exists():
    print(f"{a.date} {a.slot} already has a Short"); sys.exit(3)
pick_day = next((d for d in days if open_slot(d)), None)
if pick_day is None:
    print(f"{a.slot} is scheduled for {' and '.join(days)} already (or too close to post)"); sys.exit(3)
if pick_day != a.date:
    print(f"{a.date} {a.slot} is done or past: building {pick_day} {a.slot} a day ahead")
a.date = pick_day
# Before building: is the YouTube upload key still working? A dead key fails the run loudly here, with the
# reason, instead of after the build (owner 2026-12-23: posting failures must be caught and shown, hands off).
if os.environ.get("GITHUB_ACTIONS") == "true" and os.environ.get("ALL_SECRETS"):
    sys.path.insert(0, str(ROOT / "shorts"))
    import token_health
    if token_health.gate("Gus Asks Why"):
        sys.exit(1)
def load_queue():
    return sorted((ROOT / "topics" / "queue").glob("*.json"))


queue = load_queue()
# An empty or used-up queue is not a failed run (run 52811998079 failed the 6:30 PM slot this way): the slot is
# skipped (exit 3, like "already has a Short") and the next run's refill (topics/refill.py) writes new scripts.
DRY = 3
if not queue:
    print("topic queue is empty: nothing to build for this slot; topics/refill.py writes new scripts")
    sys.exit(DRY)


def _staged(p: Path) -> bool:
    try:
        return bool(json.loads(p.read_text()).get("stage"))
    except ValueError:
        return False


# Drawn, acted-out Shorts first (owner 2026-12-27: icon-card Shorts "won't even pass for a basic video"). A queue
# with none left still posts its icon version, so a day's slot is never lost.
def _reserve(p: Path) -> bool:
    try:
        return bool(json.loads(p.read_text()).get("reserve_seed"))
    except ValueError:
        return False


def order_queue(q):
    # reserve seeds first when slot empty: ready proven template beats layout-failing queue
    q = [p for p in q if _reserve(p)] + [p for p in q if not _reserve(p)]
    q = [p for p in q if _staged(p)] + [p for p in q if not _staged(p)]
    q = [p for p in q if _reserve(p)] + [p for p in q if not _reserve(p)]
    return [p for p in q if _film(p)] + [p for p in q if not _film(p)]


def _film(p: Path) -> bool:
    try:
        return bool(json.loads(p.read_text()).get("film_cut"))
    except ValueError:
        return False


# A chapter of a posted film goes first and posts as the film's own footage (owner 2026-12-30: "cut that specific
# portion and included it as part of shorts"); it is never drawn again.
# Self-heal (owner 2027-01-01: "if a video has failed in GitHub Actions you fix it and then make sure it
# gets posted"): make mode must not just report every script waiting at stage 4. When nothing queued can
# build yet, run the storyboard writer + free reviews here, in this same run, then re-scan. Gates are
# unchanged: a script still needs storyboard + story + title + Gate 1 + Gate 2 at PASS before it builds.
sys.path.insert(0, str(ROOT / "topics"))
def _ready_count(q) -> int:
    """Distinct topics that pass every stage. Run 80: 12:00 built nothing (ready 0, Gate 1
    set-asides) yet 18:30 scheduled the bee — self-heal ran only when NOTHING was ready,
    so the first slot could drain/set aside scripts and still miss, and only the second
    slot's heal made a reserve seed ready. Both slots fill only if >=2 are ready BEFORE
    the slot loop picks (one per slot, different topics)."""
    try:
        import flow as _flow
        import gates as _gates
        _scores = _gates.load()
        seen, n = set(), 0
        for p in q:
            spec = json.loads(p.read_text())
            key = str(spec.get("title") or p.name).lower()
            if key in seen:
                continue
            if _flow.before_build(p.name, spec, _scores)[0]:
                seen.add(key); n += 1
        return n
    except Exception as e:                  # noqa: BLE001 the scan below still decides
        print(f"self-heal readiness check skipped: {type(e).__name__}: {str(e)[:200]}")
        return 99
for _round in range(2):
    _n = _ready_count(queue)
    print(f"ready to post: {_n} Short(s) before {a.slot} slot (need 2 for both slots)")
    if _n >= 2:
        break
    print("fewer than 2 ready: reserve + storyboarding + reviewing in this run before the slot")
    import time as _time
    for _label, _fn in (("reserve bank", lambda: __import__("reserve_bank").ensure()),
                        ("storyboards", lambda: __import__("autopilot").add_stages()),
                        ("script review", lambda: __import__("ai_review").run()),
                        ("video review", lambda: __import__("autopilot").after_review(_time.time()))):
        try:
            _fn()
        except (Exception, SystemExit) as e:   # noqa: BLE001 one broken step never costs the slot scan
            print(f"self-heal {_label} skipped: {type(e).__name__}: {str(e)[:300]}")
    queue = load_queue()
    if not queue:
        print("topic queue is empty after self-heal: nothing to build for this slot")
        sys.exit(DRY)
queue = order_queue(queue)
# skip (and set aside) any script whose idea was already posted, held or deleted, or a near copy
sys.path.insert(0, str(ROOT / "topics"))
from ideas import duplicate_of, topic_of
def prescreen(spec: dict, p: Path, a) -> str:
    """Quality grade (topics/quality.py) and shorts/daily/claude_inbox.py's own gates, run on the queued script
    (owner 2026-12-23: failures get fixed without him). Empty string = it would pass."""
    import quality
    g = quality.grade(spec)
    if not g["pass"]:
        return f"quality grade {g['score']}/100 (needs {quality.PASS}): " + "; ".join(g["problems"])
    try:
        sys.path.insert(0, str(ROOT / "shorts" / "daily"))
        sys.path.insert(0, str(ROOT / "shorts"))
        import claude_inbox as ci
    except Exception as e:          # gates unavailable here: the build still runs them
        print(f"prescreen: build gates not loaded ({e})")
        return ""
    s = dict(spec, id=f"{p.stem.split('-', 1)[1]}-{a.date}-{a.slot.replace(':', '')}", queue_file=p.name)
    for gate in (ci.excitement_gate, ci.answer_gate, ci.clean_gate, ci.topic_gate):
        try:
            gate(s)
        except SystemExit as e:
            return str(e)
        except Exception as e:      # a gate that can't read this script: let the build decide
            print(f"prescreen: {gate.__name__} skipped ({e})")
    return ""


import gates  # the quality gates (owner 2026-12-28): topic first, then the finished video; see topics/gates.py
scores = gates.load()
waiting = []
pick = None
# Different topic per slot (run 78: both slots picked bat): exclude topics already done today
# (either slot record) and the topic in the previous NEXT.json for today.
_today_topics = set()
for _rec in (ROOT / "inbox").glob(f"done-{a.date}*.json"):
    try:
        _d = json.loads(_rec.read_text())
        for _k in ("topic", "queue_file", "id", "title"):
            if _d.get(_k): _today_topics.add(str(_d[_k]).lower())
    except Exception: pass
try:
    _prev = json.loads((ROOT / "topics" / "NEXT.json").read_text())
    if _prev.get("date") == a.date and _prev.get("publish_time_et") != a.slot:
        for _k in ("queue_file", "title"):
            if _prev.get(_k): _today_topics.add(str(_prev[_k]).lower())
except Exception: pass
for p in queue:
    _spec0 = json.loads(p.read_text())
    if p.name.lower() in _today_topics or str(_spec0.get("title","")).lower() in _today_topics:
        waiting.append(f"{p.name} (already used in another slot today)")
        continue
    spec_g = json.loads(p.read_text())
    if spec_g.get("slot") and spec_g["slot"] != a.slot:     # a Short promised to another slot waits for it
        waiting.append(f"{p.name} (kept for the {spec_g['slot']} slot)")
        continue
    if spec_g.get("film_cut"):
        import flow
        ok, why_g = flow.film_cut_ok(spec_g)
        if ok:
            why_g = duplicate_of(topic_of(p.name), spec_g.get("title", ""), spec=spec_g)   # a cut posts once, like any Short
            ok = not why_g
        if ok:
            pick = p; break
        waiting.append(f"{p.name} ({why_g})")
        continue
    if gates.graded_and_failed(p.name, scores, spec_g):          # gate 1 failed: set aside with its scores, for rework
        (ROOT / "topics" / "gate1_failed").mkdir(exist_ok=True)
        d = json.loads(p.read_text())
        d["gate1"] = gates.find(scores["topic"], p.name, spec_g)
        (ROOT / "topics" / "gate1_failed" / p.name).write_text(json.dumps(d, indent=1, ensure_ascii=False))
        p.unlink()
        print(f"gate 1 (topic) failed, set aside: {p.name}: {gates.topic(p.name, scores, spec_g)[1]}")
        continue
    import flow                                           # the fixed flow (topics/flow.py, AGENTS.md "The flow")
    ok, why_g = flow.before_build(p.name, spec_g, scores)
    if not ok:                                            # a stage not passed yet: it waits, it is not built
        waiting.append(f"{p.name} ({why_g})")
        continue
    why = duplicate_of(topic_of(p.name), spec_g.get("title", ""), spec=spec_g)
    if not why:   # winner gate (owner 2026-12-17): only winning, cool, non-textbook topics get made
        from winner import problems
        why = "; ".join(problems(json.loads(p.read_text())))
    if not why:   # the same gates the build runs, before building, so one bad script can't cost a slot
        why = prescreen(json.loads(p.read_text()), p, a)
    if not why:
        pick = p; break
    if spec_g.get("reserve_seed"):   # never set aside a reserve seed: it waits for the next heal/slot
        waiting.append(f"{p.name} (reserve kept: {why})")
        print(f"reserve kept, not set aside: {p.name}: {why}")
        continue
    (ROOT / "topics" / "rejected").mkdir(exist_ok=True)
    p.rename(ROOT / "topics" / "rejected" / p.name)
    print(f"skipped {p.name}: {why}")
if pick is None and waiting:
    print(f"no queued Short has passed every stage of the flow at {gates.PASS}/10 yet, so nothing is built for this slot:")
    print("\n".join("  waiting: " + w for w in waiting[:30]))
    sys.exit(3)
if pick is None:
    print("no queued script can be built for this slot (each was set aside: gate 1 failed, a copy of an idea "
          "already made, or a failed check); nothing is built, topics/refill.py writes new scripts")
    sys.exit(DRY)
spec = json.loads(pick.read_text())
topic = pick.stem.split("-", 1)[1]
spec.update({"id": f"{topic}-{a.date}-{a.slot.replace(':', '')}", "date": a.date,
             "publish_time_et": a.slot, "queue_file": pick.name})
for sc, line in zip(spec.get("scenes", []), spec["lines"]):
    sc["scene_prompt"] = (f"Gus Asks Why cartoon style, same Gus face every scene, 9:16 vertical, "
                          f"bright pastel, clear motion. Show exactly this: {line} No text in the picture.")
(ROOT / "topics" / "NEXT.json").write_text(json.dumps(spec, indent=1))
print(f"NEXT = {pick.name} for {a.date} {a.slot}")
