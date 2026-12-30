"""Stage 8 of the flow (topics/flow.py): learn from results. Free, no Claude: runs every day inside
topics/refill.py (GitHub Actions) after topics/stats.py has pulled views.

For every posted Short whose script was scored (topics/gate_scores.json), compare the predicted score with the
real views once the Short is at least 7 days old. Writes topics/scorer_check.json; flags the scorer as wrong
when high-scored Shorts get fewer views than low-scored ones (rank agreement under 0.5), so the next review
session re-calibrates the rubric (topics/calibrate.py) before trusting new scores.
"""
from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gates  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "topics" / "scorer_check.json"


def pairs(db: dict, stats: dict, scores: dict, today: dt.date) -> list[tuple[str, float, int]]:
    out = []
    for s in db.get("scripts", []):
        vid = s.get("video_id")
        q = re.sub(r"^\d{4}-\d\d-\d\d-\d{4}-", "", Path(s.get("file", "")).name)   # history/<date>-<slot>-<queue file>
        v = stats.get("videos", {}).get(vid or "")
        e = gates.find(scores.get("topic", {}), q) if q else None
        if not (v and e and e.get("reviewers")):
            continue
        if (today - dt.date.fromisoformat(v["published"])).days < 7:
            continue
        marks = [m["overall"] if isinstance(m, dict) else m for m in e["reviewers"].values()]
        out.append((vid, min(marks), int(v["views"])))
    return out


def agreement(rows: list[tuple[str, float, int]]) -> float | None:
    good = tot = 0
    for i, a in enumerate(rows):
        for b in rows[i + 1:]:
            if a[1] == b[1] or a[2] == b[2]:
                continue
            tot += 1
            good += (a[1] > b[1]) == (a[2] > b[2])
    return round(good / tot, 3) if tot else None


def main(today: dt.date | None = None) -> dict:
    today = today or dt.date.today()
    load = lambda p: json.loads((ROOT / "topics" / p).read_text()) if (ROOT / "topics" / p).exists() else {}
    rows = pairs(load("database.json"), load("stats.json"), load("gate_scores.json"), today)
    a = agreement(rows)
    res = {"checked": today.isoformat(), "shorts": len(rows), "rank_agreement": a,
           "scorer_wrong": a is not None and len(rows) >= 5 and a < 0.5,
           "rows": [{"video": v, "predicted": p, "views": n} for v, p, n in rows]}
    OUT.write_text(json.dumps(res, indent=1) + "\n")
    print(f"scorer check: {len(rows)} scored Shorts with a week of views, rank agreement {a}"
          + (" -> SCORER WRONG, re-calibrate (topics/calibrate.py)" if res["scorer_wrong"] else ""))
    return res


if __name__ == "__main__":
    main()
