"""Claude tokens per Short (owner 2026-12-28: "reduce the number of reviews and tokens"). Every Claude review
adds a row; the free reviewers and the daily GitHub Actions run add rows with 0. `python topics/tokens.py`
prints the total per Short and per week, so the trend is visible.

  tokens.add("12-hagfish-slime", "final Claude video review", 180000)
"""
from __future__ import annotations

import datetime as dt
import json
import sys
from collections import defaultdict
from pathlib import Path

LOG = Path(__file__).resolve().parent / "token_log.json"


def load() -> list[dict]:
    return json.loads(LOG.read_text()) if LOG.exists() else []


def add(short: str, what: str, claude_tokens: int, day: str | None = None) -> None:
    rows = load()
    rows.append({"date": day or dt.date.today().isoformat(), "short": short, "what": what,
                 "claude_tokens": int(claude_tokens)})
    LOG.write_text(json.dumps(rows, indent=1))


def per_short(rows: list[dict] | None = None) -> dict:
    out = defaultdict(int)
    for r in rows if rows is not None else load():
        out[r["short"]] += r["claude_tokens"]
    return dict(out)


def per_week(rows: list[dict] | None = None) -> dict:
    out = defaultdict(int)
    for r in rows if rows is not None else load():
        y, w, _ = dt.date.fromisoformat(r["date"]).isocalendar()
        out[f"{y}-W{w:02d}"] += r["claude_tokens"]
    return dict(sorted(out.items()))


if __name__ == "__main__":
    rows = load()
    print("Claude tokens per Short:")
    for s, n in sorted(per_short(rows).items(), key=lambda kv: -kv[1]):
        print(f"  {s:28} {n:>10,}")
    print("Claude tokens per week:")
    for w, n in per_week(rows).items():
        print(f"  {w}  {n:>10,}")
    sys.exit(0)
