#!/usr/bin/env python3
"""Local project wrapper for the singular Antigravity Chat Bridge.

Drop this file into any project so agents can chat with Antigravity without
searching for C:\\Users\\movov\\Projects\\antigravity-inbox.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

HUB_SCRIPT = Path(r"C:\Users\movov\Projects\antigravity-inbox\chat_bridge.py")
PROJECT_NAME = Path(__file__).resolve().parent.name


def main() -> int:
    if not HUB_SCRIPT.exists():
        print(f"ERROR: Antigravity hub not found at {HUB_SCRIPT}", file=sys.stderr)
        return 1
    args = sys.argv[1:]
    if args and args[0] == "send" and "--project" not in args:
        args = [args[0], "--project", PROJECT_NAME, *args[1:]]
    return subprocess.call([sys.executable, str(HUB_SCRIPT), *args])


if __name__ == "__main__":
    raise SystemExit(main())
