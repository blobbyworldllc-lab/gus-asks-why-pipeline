# Topics

- `topic_bank.json`: rare-fact topics that may be posted (`approved`) and already-posted or weak topics (`blocked`). The run refuses any Short whose topic is not approved or is blocked.
- `queue/`: ready scripts in rank order (`01-`, `02-`, ...), in the `inbox/latest.json` format without id/date. `next.py --slot HH:MM` takes the top one; `used.py` moves it to `used/` only after the upload succeeds, so a failed slot retries the same script.
- `used/`: scripts already scheduled, named `<date>-<HHMM>-<file>`.
- `reserve/`: scripts kept for later.

Schedule: `.github/workflows/auto_short.yml` runs at 6 AM ET and makes two Shorts, published 12:00 PM and 6:30 PM ET.

Ranked by expected views from this channel's own 1K+ Shorts: weird animal bodies and defenses (wombat, toad, rattlesnake, starfish) and surprising everyday-body or everyday-object reasons (wrinkly fingers, port and starboard, airplane wings).

## No human preview: the gates decide (owner 2026-12-17)
"Don't wait on me going forward. Make sure the topic is a winning topic and it will get maximum views...
don't create a repetition of any existing topics... make sure it's a really cool fact, and then start
building the animation and posting it." Every Short must pass, with no Claude and no human step:
- winner gate (`topics/winner.py`): direct Why/How/What if title naming one odd thing (the 1K+ pattern),
  no textbook topic, a wow fact, a written `why_views`. `next.py` sets failing scripts aside; the upload refuses them.
- topic gate (`topics/ideas.py`, `topics/DATABASE.md`): no idea that was already posted, held, deleted or queued.
- excitement gate (9/10+), answer gate (the why is answered), clean-picture gate.
- free code-drawn style (`codeart/`): sync, layout, loudness, steady 30 fps and no duplicate frames are checked before upload.
