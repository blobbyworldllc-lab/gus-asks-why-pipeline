"""Pick the next Short for one publish slot and write topics/NEXT.json.

The queue (topics/queue/) is in rank order: the file name starts with its rank (01-, 02-, ...).
Usage: python topics/next.py --slot 12:00 [--date YYYY-MM-DD]
Exits 3 (no work) when that date and slot already has a Short. The picked script is moved
to topics/used/ by topics/used.py after a successful upload, so a failed day retries it."""
import argparse, datetime as dt, json, sys
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
ap = argparse.ArgumentParser()
ap.add_argument("--slot", default="18:30")
ap.add_argument("--date", default=dt.datetime.now(ZoneInfo("America/New_York")).date().isoformat())
a = ap.parse_args()
rec = ROOT / "inbox" / (f"done-{a.date}.json" if a.slot == "18:30" else f"done-{a.date}-{a.slot.replace(':', '')}.json")
if rec.exists():
    print(f"{a.date} {a.slot} already has a Short"); sys.exit(3)
queue = sorted((ROOT / "topics" / "queue").glob("*.json"))
if not queue:
    raise SystemExit("topic queue is empty: add scripts to topics/queue/")
# skip (and set aside) any script whose idea was already posted, held or deleted, or a near copy
sys.path.insert(0, str(ROOT / "topics"))
from ideas import duplicate_of, topic_of
pick = None
for p in queue:
    why = duplicate_of(topic_of(p.name), json.loads(p.read_text()).get("title", ""))
    if not why:   # winner gate (owner 2026-12-17): only winning, cool, non-textbook topics get made
        from winner import problems
        why = "; ".join(problems(json.loads(p.read_text())))
    if not why:
        pick = p; break
    (ROOT / "topics" / "rejected").mkdir(exist_ok=True)
    p.rename(ROOT / "topics" / "rejected" / p.name)
    print(f"skipped {p.name}: {why}")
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
