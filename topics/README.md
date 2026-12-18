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

## Analytics-driven queue (2026-12-18)
Every daily run (topics/refill.py, free, no Claude): `stats.py` pulls views plus retention (average % watched,
YouTube Analytics API) into `stats.json` and a daily row into `stats_daily.json`; `rank.py` scores each subject by
views (vs Shorts posted within 4 days) x retention (vs channel median) into `ranking.json` (winner: 2+ Shorts,
score >= 1.2; loser: 3+ Shorts, score < 0.6); queued scripts of losing subjects move to `reserve/setaside-*.json`
while 10+ others stay queued; when fewer than 10 are queued the refill writes about 3x as many winners, none of the
losers and one each of untested subjects; `rotate.py` puts winners nearer the front.
Retention needs the channel key re-made once with `python shorts/connect_channel.py --channel "Gus Asks Why"`.
A late GitHub schedule no longer loses a slot: `next.py` moves a slot whose time has passed to the next day.
