"""Find a topic script by name wherever it lives now.

The daily run renumbers queue files (12-x.json can become 26-x.json), and after a Short posts,
topics/used.py moves its script from topics/queue/ to topics/used/<date>-<slot>-<old name>.json.
Tests that read a real script must look in the queue first, then in the posted folder.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def find_script(name, root=ROOT):
    """Path of the script for topic `name`: the queued copy if there is one, else the newest posted one."""
    queued = sorted((root / "topics" / "queue").glob(f"*-{name}.json"))
    if queued:
        return queued[0]
    posted = sorted((root / "topics" / "used").glob(f"*-{name}.json"))
    if posted:
        return posted[-1]
    raise FileNotFoundError(f"no script named {name!r} in topics/queue/ or topics/used/")
