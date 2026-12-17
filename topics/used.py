"""After a Short is scheduled, move its script from topics/queue/ to topics/used/."""
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
spec = json.loads((ROOT / "topics" / "NEXT.json").read_text())
q = ROOT / "topics" / "queue" / spec.get("queue_file", "")
if spec.get("queue_file") and q.exists():
    (ROOT / "topics" / "used").mkdir(exist_ok=True)
    q.rename(ROOT / "topics" / "used" / f"{spec['date']}-{spec['publish_time_et'].replace(':', '')}-{q.name}")
    print(f"used {q.name}")

# mark it posted in the database (topics/DATABASE.md); never fail the run over it
try:
    import sys
    sys.path.insert(0, str(ROOT / "topics"))
    import build_db
    build_db.main()
except Exception as e:
    print(f"database not updated: {e}")
