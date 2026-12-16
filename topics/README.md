# Topics

- `topic_bank.json`: rare-fact topics that may be posted (`approved`) and already-posted or weak topics (`blocked`). The run refuses any Short whose topic is not approved or is blocked.
- `queue/`: ready scripts in rank order (`01-`, `02-`, ...), in the `inbox/latest.json` format without id/date. `next.py --slot HH:MM` takes the top one; `used.py` moves it to `used/` only after the upload succeeds, so a failed slot retries the same script.
- `used/`: scripts already scheduled, named `<date>-<HHMM>-<file>`.
- `reserve/`: scripts kept for later.

Schedule: `.github/workflows/auto_short.yml` runs at 6 AM ET and makes two Shorts, published 12:00 PM and 6:30 PM ET.

Ranked by expected views from this channel's own 1K+ Shorts: weird animal bodies and defenses (wombat, toad, rattlesnake, starfish) and surprising everyday-body or everyday-object reasons (wrinkly fingers, port and starboard, airplane wings).
