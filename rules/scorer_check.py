"""Stage 8 of the flow (rules/flow.py), shared with Gus Asks Why (topics/scorer_check.py there): learn from
results. Free, no Claude: call main() from the channel's daily free stats job, after views are pulled.

For every posted Short whose script was scored (rules/gate_scores.json), compare the predicted score (the lowest
reviewer overall) with its real views once it is at least 7 days old. Writes rules/scorer_check.json and flags
the scorer as wrong when high-scored Shorts get fewer views than low-scored ones (rank agreement under 0.5), so
the next review session re-calibrates (rules/calibrate.py) before trusting new scores."""
from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent                 # <repo>/rules
REPO = HERE.parent
STATS = Path(os.environ.get("STATS_JSON", REPO / "uploads" / "_stats.json"))   # {"videos": {id: {script, published, views}}}
OUT = HERE / "scorer_check.json"


def pairs(stats: dict, scores: dict, today: dt.date) -> list[tuple[str, float, int]]:
    out = []
    for vid, v in (stats.get("videos") or {}).items():
        e = (scores.get("topic") or {}).get(v.get("script") or "")
        if not (e and e.get("reviewers")) or not v.get("published"):
            continue
        if (today - dt.date.fromisoformat(v["published"])).days < 7:
            continue
        marks = [m["overall"] if isinstance(m, dict) else m for m in e["reviewers"].values()]
        out.append((vid, float(min(marks)), int(v.get("views", 0))))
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

    def load(p: Path) -> dict:
        try:
            return json.loads(p.read_text()) if p.exists() else {}
        except ValueError:
            return {}
    rows = pairs(load(STATS), load(HERE / "gate_scores.json"), today)
    a = agreement(rows)
    res = {"checked": today.isoformat(), "shorts": len(rows), "rank_agreement": a,
           "scorer_wrong": a is not None and len(rows) >= 5 and a < 0.5,
           "rows": [{"video": v, "predicted": p, "views": n} for v, p, n in rows]}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, indent=1) + "\n")
    print(f"scorer check: {len(rows)} scored Shorts with a week of views, rank agreement {a}"
          + (" -> SCORER WRONG, re-calibrate (rules/calibrate.py)" if res["scorer_wrong"] else ""))
    return res


if __name__ == "__main__":
    main()
