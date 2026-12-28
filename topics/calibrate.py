"""Calibrate the script scorer (owner 2026-12-28: "How can we build a better scorer ... before we generate the
actual video?"). The scorer is only trusted if, scoring BLIND (reviewers never see views), it ranks Shorts that
really got views above Shorts that flopped, and the top Shorts of the study above ours.

  topics/calibration.json      the set: our posted Shorts with real views + top Shorts from the study (anchors)
  topics/calibration_scores.json   {"<reviewer>": {"<id>": overall, ...}, ...} from the review sessions
  python topics/calibrate.py   prints and saves topics/calibration_result.json

Measures (averaged over reviewers):
  auc     chance a winner (>= WIN views) scores above a flop (< FLOP views); 0.5 = coin flip, 1.0 = perfect
  same_week  the same, but within each posting period (our early Shorts all got ~1,000 views from YouTube's first
          test whatever the topic, so date hides topic quality): above vs below that period's median
  anchors share of study anchors scored above every one of ours
TRUSTED when auc and same_week are both >= AUC_MIN and anchors >= 0.8.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SET = ROOT / "topics" / "calibration.json"
SCORES = ROOT / "topics" / "calibration_scores.json"
RESULT = ROOT / "topics" / "calibration_result.json"
sys.path.insert(0, str(ROOT / "topics"))
WIN, FLOP, AUC_MIN = 900, 100, 0.75
PERIODS = (("2026-01-01", "2026-12-08"), ("2026-12-09", "2099-12-31"))


def auc(win: list[float], flop: list[float]) -> float:
    pairs = [(w > f) + 0.5 * (w == f) for w in win for f in flop]
    return sum(pairs) / len(pairs) if pairs else 0.5


def measure(cal: dict, scores: dict) -> dict:
    ours, anchors = cal["ours"], cal["anchors"]
    out = {"reviewers": {}}
    for name, s in scores.items():
        win = [s[c["id"]] for c in ours if c["views"] >= WIN and c["id"] in s]
        flop = [s[c["id"]] for c in ours if c["views"] < FLOP and c["id"] in s]
        best_ours = max([s[c["id"]] for c in ours if c["id"] in s] or [0])
        a = [s[x["id"]] for x in anchors if x["id"] in s]
        same = []
        for lo, hi in PERIODS:
            o = [c for c in ours if lo <= c.get("published", "") <= hi and c["id"] in s]
            if len(o) >= 6:
                med = sorted(c["views"] for c in o)[len(o) // 2]
                same.append(auc([s[c["id"]] for c in o if c["views"] > med], [s[c["id"]] for c in o if c["views"] < med]))
        out["reviewers"][name] = {"auc": round(auc(win, flop), 3), "winners": len(win), "flops": len(flop),
                                  "same_week": round(sum(same) / max(len(same), 1), 3),
                                  "anchors_above_all_ours": round(sum(v > best_ours for v in a) / max(len(a), 1), 2),
                                  "anchors_above_avg_winner": round(
                                      sum(v > sum(win) / max(len(win), 1) for v in a) / max(len(a), 1), 2)}
    r = out["reviewers"].values()
    out["auc"] = round(sum(x["auc"] for x in r) / max(len(r), 1), 3)
    out["same_week"] = round(sum(x["same_week"] for x in r) / max(len(r), 1), 3)
    out["anchors"] = round(sum(x["anchors_above_avg_winner"] for x in r) / max(len(r), 1), 2)
    out["trusted"] = out["auc"] >= AUC_MIN and out["same_week"] >= AUC_MIN and out["anchors"] >= 0.8
    return out


def blended(cal: dict, scores: dict, w: float = 0.5) -> dict:
    """Reviewers' average blended with what our own views say about the topic's family (topics/prior.py), the
    prior learned leave-one-out so a Short never predicts itself."""
    import prior
    ours = cal["ours"]
    out = {}
    for i, c in enumerate(ours):
        marks = [s[c["id"]] for s in scores.values() if c["id"] in s]
        if not marks:
            continue
        learned = prior.learn([o for j, o in enumerate(ours) if j != i])
        out[c["id"]] = w * prior.score(c["title"], learned) + (1 - w) * sum(marks) / len(marks)
    for a in cal["anchors"]:
        marks = [s[a["id"]] for s in scores.values() if a["id"] in s]
        if marks:
            out[a["id"]] = sum(marks) / len(marks)          # the study's top Shorts: reviewers only
    return out


def main() -> int:
    cal, scores = json.loads(SET.read_text()), json.loads(SCORES.read_text())
    scores = dict(scores, **{"blend: reviewers + our views": blended(cal, scores)})
    res = measure(cal, scores)
    best = max(res["reviewers"].items(), key=lambda kv: kv[1]["auc"] + kv[1]["same_week"])
    res["best"] = {"name": best[0], **best[1]}
    RESULT.write_text(json.dumps(res, indent=1) + "\n")   # "trusted" averages every reviewer; "best" is the blend
    print(json.dumps(res, indent=1))
    return 0 if res["trusted"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
