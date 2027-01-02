"""Get today's Short ready for the free code-drawn renderer. No Gemini picture calls, no cost.

Owner 2026-12-22: "Switch gus-asks-why-pipeline to a $0 free code-drawn scene renderer ... zero Gemini
image API calls". Every run since 2026-12-18 failed here with "NO PICTURE QUOTA on this Gemini key"
because most queued scripts had no "draw" plan and fell through to Gemini pictures. That path is gone.

Reads topics/NEXT.json, makes sure it has a "draw" plan (its own, or one built in code from its narration by
codeart/autoplan.py), and writes inbox/latest.json. claude_inbox then draws every scene with code
(Captain Gus, bold colors, Twemoji), narrates, checks and uploads.

The file keeps its name because .github/workflows/auto_short.yml calls it (workflow files are not edited).
Usage: python shorts/gemini_scenes.py [--probe]   (--probe only says which renderer is in use)
"""
from __future__ import annotations
import json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "codeart"))
import autoplan  # noqa: E402


def main(argv: list[str]) -> int:
    if "--probe" in argv:
        print("renderer: free code-drawn (codeart/), no picture API, no Gemini picture calls")
        try:   # probe also runs the free Gemini video review of saved keyframes (topics/video_review/): no posting
            sys.path.insert(0, str(ROOT / "topics"))
            import ai_review
            ai_review.video_run()
        except Exception as e:
            print(f"free video review skipped: {type(e).__name__}: {e}")
        return 0
    spec = json.loads((ROOT / "topics" / "NEXT.json").read_text())
    had = bool(spec.get("draw"))
    if spec.get("film_cut"):
        # A posted film's chapter posts as the film's own cut, never redrawn (owner 2026-12-30):
        # no draw plan is built, so its narration lines are not forced into the 3-line drawn shape
        # (run #59, 2026-12-31: octopus film cut failed here with "need 3 narration lines, got 5").
        (ROOT / "inbox").mkdir(exist_ok=True)
        (ROOT / "inbox" / "latest.json").write_text(json.dumps(spec, indent=1, ensure_ascii=False))
        print(f"film cut Short: {spec['film_cut']} posts as-is, no draw plan")
        return 0
    try:
        autoplan.ensure(spec)
    except Exception as e:
        # Build failure must not fail the run (run 78): set this script aside, pick next
        # reserve/queued script for same slot/date, retry up to 3 times.
        print(f"draw plan failed for {spec.get('queue_file')}: {type(e).__name__}: {e} - trying next script")
        q = ROOT / "topics" / "queue" / str(spec.get("queue_file", ""))
        if q.exists():
            rej = ROOT / "topics" / "rejected"; rej.mkdir(parents=True, exist_ok=True)
            d = json.loads(q.read_text()); d["rejected_why"] = f"draw plan: {e}"[:300]
            (rej / q.name).write_text(json.dumps(d, indent=1, ensure_ascii=False)); q.unlink()
        tries = int(spec.get("_draw_retries", 0))
        if tries >= 3:
            raise
        r = subprocess.run([sys.executable, str(ROOT / "topics" / "next.py"), "--slot",
                            spec.get("publish_time_et", "18:30"), "--date", spec.get("date", "")])
        if r.returncode == 3:
            return 0
        if r.returncode != 0:
            raise
        nxt = json.loads((ROOT / "topics" / "NEXT.json").read_text())
        nxt["_draw_retries"] = tries + 1
        (ROOT / "topics" / "NEXT.json").write_text(json.dumps(nxt, indent=1, ensure_ascii=False))
        return main(argv)
    for sc in spec.get("scenes", []):
        sc.pop("scene_prompt", None)
        sc.pop("image", None)
    (ROOT / "inbox").mkdir(exist_ok=True)
    (ROOT / "inbox" / "latest.json").write_text(json.dumps(spec, indent=1, ensure_ascii=False))
    print(f"code-drawn Short: draw plan {'from the script' if had else 'built in code'}, no Gemini pictures")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
