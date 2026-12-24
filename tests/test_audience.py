"""Gus Asks Why is a general-audience channel, not a kids channel (owner 2026-12-24: "It's never a kids channel.
Only Blobby World is a kids."). Writer prompts, tags and descriptions must not aim at children."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KID = re.compile(r"kids aged|for kids|forkids|kids' channel|why kids will|kids see|ages? 6", re.I)


def test_writer_prompts_aim_at_a_general_audience():
    for f in ("topics/refill.py", "topics/add_draw.py", "shorts/crosspost.py"):
        assert not KID.search((ROOT / f).read_text()), f


def test_queued_scripts_have_no_kids_tags():
    for p in list((ROOT / "topics" / "queue").glob("*.json")) + list((ROOT / "topics" / "reserve").glob("*.json")):
        assert not KID.search(p.read_text()), p.name
