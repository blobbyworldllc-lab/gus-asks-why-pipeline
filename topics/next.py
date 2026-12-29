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


if record(a.date, a.slot).exists():
    print(f"{a.date} {a.slot} already has a Short"); sys.exit(3)
# GitHub runs the 6 AM ET schedule late (Dec 17: at 12:09 PM ET) or skips it. A slot whose time
# has passed (or is under 20 minutes away) would get a publish time in the past, so it moves to
# the same slot the next day instead; that day's run then builds only its other slot. No post is lost.
ET = ZoneInfo("America/New_York")
hh, mm = map(int, a.slot.split(":"))
when = dt.datetime.fromisoformat(a.date).replace(hour=hh, minute=mm, tzinfo=ET)
if when < dt.datetime.now(ET) + dt.timedelta(minutes=20):
    nxt = (dt.date.fromisoformat(a.date) + dt.timedelta(days=1)).isoformat()
    if record(nxt, a.slot).exists():
        print(f"{a.date} {a.slot} is past and {nxt} {a.slot} already has a Short"); sys.exit(3)
    print(f"{a.date} {a.slot} is already past (late run): building {nxt} {a.slot} instead")
    a.date = nxt
# Before building: is the YouTube upload key still working? A dead key fails the run loudly here, with the
# reason, instead of after the build (owner 2026-12-23: posting failures must be caught and shown, hands off).
if os.environ.get("GITHUB_ACTIONS") == "true" and os.environ.get("ALL_SECRETS"):
    sys.path.insert(0, str(ROOT / "shorts"))
    import token_health
    if token_health.gate("Gus Asks Why"):
        sys.exit(1)
queue = sorted((ROOT / "topics" / "queue").glob("*.json"))
if not queue:
    raise SystemExit("topic queue is empty: add scripts to topics/queue/")


def _staged(p: Path) -> bool:
    try:
        return bool(json.loads(p.read_text()).get("stage"))
    except ValueError:
        return False


# Drawn, acted-out Shorts first (owner 2026-12-27: icon-card Shorts "won't even pass for a basic video"). A queue
# with none left still posts its icon version, so a day's slot is never lost.
queue = [p for p in queue if _staged(p)] + [p for p in queue if not _staged(p)]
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
for p in queue:
    spec_g = json.loads(p.read_text())
    if spec_g.get("slot") and spec_g["slot"] != a.slot:     # a Short promised to another slot waits for it
        waiting.append(f"{p.name} (kept for the {spec_g['slot']} slot)")
        continue
    if gates.graded_and_failed(p.name, scores, spec_g):          # gate 1 failed: set aside with its scores, for rework
        (ROOT / "topics" / "gate1_failed").mkdir(exist_ok=True)
        d = json.loads(p.read_text())
        d["gate1"] = scores["topic"].get(p.name) or scores["topic"].get(gates.topic_key(p.name))
        (ROOT / "topics" / "gate1_failed" / p.name).write_text(json.dumps(d, indent=1, ensure_ascii=False))
        p.unlink()
        print(f"gate 1 (topic) failed, set aside: {p.name}: {gates.topic(p.name, scores, spec_g)[1]}")
        continue
    import flow                                           # the fixed flow (topics/flow.py, AGENTS.md "The flow")
    ok, why_g = flow.before_build(p.name, spec_g, scores)
    if not ok:                                            # a stage not passed yet: it waits, it is not built
        waiting.append(f"{p.name} ({why_g})")
        continue
    why = duplicate_of(topic_of(p.name), json.loads(p.read_text()).get("title", ""))
    if not why:   # winner gate (owner 2026-12-17): only winning, cool, non-textbook topics get made
        from winner import problems
        why = "; ".join(problems(json.loads(p.read_text())))
    if not why:   # the same gates the build runs, before building, so one bad script can't cost a slot
        why = prescreen(json.loads(p.read_text()), p, a)
    if not why:
        pick = p; break
    (ROOT / "topics" / "rejected").mkdir(exist_ok=True)
    p.rename(ROOT / "topics" / "rejected" / p.name)
    print(f"skipped {p.name}: {why}")
if pick is None and waiting:
    print(f"no queued Short has passed every stage of the flow at {gates.PASS}/10 yet, so nothing is built for this slot:")
    print("\n".join("  waiting: " + w for w in waiting[:30]))
    sys.exit(3)
if pick is None:
    raise SystemExit("every queued script copies an idea already made: add new scripts to topics/queue/")
spec = json.loads(pick.read_text())
topic = pick.stem.split("-", 1)[1]
spec.update({"id": f"{topic}-{a.date}-{a.slot.replace(':', '')}", "date": a.date,
             "publish_time_et": a.slot, "queue_file": pick.name})
for sc, line in zip(spec["scenes"], spec["lines"]):
    sc["scene_prompt"] = (f"Gus Asks Why cartoon style, same Gus face every scene, 9:16 vertical, "
                          f"bright pastel, clear motion. Show exactly this: {line} No text in the picture.")
(ROOT / "topics" / "NEXT.json").write_text(json.dumps(spec, indent=1))
print(f"NEXT = {pick.name} for {a.date} {a.slot}")
