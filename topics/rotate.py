"""Order the queue so subjects take turns (owner 2026-12-17: "Mix in more variety").

Every subject gets its fair share of each stretch of the queue, and no two Shorts in a row
share a subject. Within a subject the old order is kept. Free: no API calls.
Queue order is the file name, so this renames topics/queue/NN-<topic>.json.
"""
import json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
Q = ROOT / "topics" / "queue"


def subject(spec):
    s = (spec.get("subject") or "other").strip().lower()
    try:   # weird animal defenses are ranked as their own subject (topics/rank.py refine)
        import rank
        return rank.refine(s, spec.get("title", ""))
    except Exception:
        return s


def order(items, weights=None):
    """items: [(topic, subject)] in current order -> same items, subjects spread evenly.

    Each subject gets its fair share of every stretch of the queue (16 of 48 animals = about
    1 in 3), never the same subject twice in a row. Within a subject the old order is kept.
    """
    left, first = {}, {}
    for i, (t, s) in enumerate(items):
        left.setdefault(s, []).append(t); first.setdefault(s, i)
    total = {s: len(v) for s, v in left.items()}; picked = {s: 0 for s in left}
    w = {s: max((weights or {}).get(s, 1), 0.5) for s in left}
    mass = sum(total[s] * w[s] for s in left)
    share = {s: total[s] * w[s] / mass for s in left}
    n, out, last = len(items), [], None
    for step in range(1, n + 1):
        ok = [s for s in left if left[s] and s != last] or [s for s in left if left[s]]
        s = max(ok, key=lambda s: (share[s] * step - picked[s], total[s], -first[s]))
        out.append((left[s].pop(0), s)); picked[s] += 1; last = s
    return out


def main():
    files = sorted(Q.glob("*.json"))
    items = [(re.sub(r"^\d+[a-z]?-", "", p.stem), subject(json.loads(p.read_text()))) for p in files]
    try:
        import rank
        weights = rank.weights()
    except Exception:
        weights = None
    new = order(items, weights)
    paths = {re.sub(r"^\d+[a-z]?-", "", p.stem): p for p in files}
    tmp = []
    for n, (t, _) in enumerate(new, 1):
        dst = Q / f"{n:02d}-{t}.json"
        if paths[t] != dst:
            mid = Q / f".rot-{n:02d}-{t}.json"; paths[t].rename(mid); tmp.append((mid, dst))
    for mid, dst in tmp:
        mid.rename(dst)
    print("queue order:", ", ".join(f"{t} ({s})" for t, s in new[:10]), "...")
    return new


if __name__ == "__main__":
    main()
