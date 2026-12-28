# AGENTS.md: rules for any AI or person working on Gus Asks Why

Read this first. These are the owner's standing rules (latest 2026-12-28). Where code and this file differ,
fix the code. Tests in tests/ pin most of them.

## What a Short must be
1. **Look A, flat cartoon** (owner picked it 2026-12-28): bold flat colours, soft gradient sky, layered flat
   hills, drifting flat shapes, flat emoji art. Code: `codeart/styles.py` ("style": "vector").
2. **Acted out like a cartoon movie**: every verb in the narration happens on screen. Characters walk, carry,
   stir, yawn, sleep, cheer, react; Gus walks, talks (mouth follows the voice), gestures and reacts; the
   camera follows the action. Code: `codeart/topics/stage.py` g_stage beats (enter, move, act, pickup, drop,
   exit, sky, eyesoff, shoot, zap, goo...) and movie mode ("movie": true in the "stage" block).
   **Animate the characters, never shake the video** (owner 2026-12-28: "I asked for animation, not to shake
   the video"). The whole frame never shakes, zoom-punches, bounces or flashes white. The camera stays steady:
   only a slow, eased push or pan, or a soft follow of the action. All the energy comes from the characters
   and objects moving and acting. A character may shudder or jump; the picture may not. Enforced:
   `codeart/steady.py` records every whole-frame transform and frame brightness, and a render fails on a
   jump, shake, punch or flash (`steady.json`, checked by `run.check`; also in `--layout-check`).
3. **Clear, simple explanation**: ONE plain reason a 10-year-old gets on first listen, said plainly, the way
   the top Shorts say it. No clever wording, no second fact that steps on the answer. The picture shows
   exactly that reason.
4. **Hook in the first second**: frame 0 shows the subject big; the first spoken words state the question or
   claim (not "Do you know").
5. **Pacing, not too fast or too slow**: no scene under 1.2 s; on a drawn stage something new happens at least
   every 4 s (`codeart/run.py pacing`). 20-35 s total.
6. **No abrupt ending**: end on the answer or a one-line twist, no long channel card; the last 0.5 s dissolves
   back into the first frame so a replay loops; the render check fails if the sound is still going in the last
   0.3 s (`codeart/run.py ending`).
7. **Subjects fill the frame** (top Shorts do): the subject takes at least half the frame; no big empty band.
8. Gus Asks Why is NOT a kids channel. No duplicate topics (check posted and queued first).

## Two 9.5 gates (owner 2026-12-28), in this order
- **Gate 1, topic**: before any script or render work, the topic and its one reason must score at least
  9.5/10 from at least two independent reviewers: curiosity, clarity, can be shown on screen, proven by the
  study, not a repeat. A topic that fails is set aside in `topics/gate1_failed/` with its scores and fixes.
- **Gate 2, video**: the finished Short must score at least 9.5/10 from at least two independent reviewers:
  hook, sound-off clarity, acting and motion, composition, pacing, payoff, ending/loop, rewatch, title.
- Scores live in `topics/gate_scores.json`; `topics/gates.py` explains the format. The daily build
  (`topics/next.py`) only builds a script whose topic AND exact script (hash) passed; anything else waits.
  `shorts/daily/claude_inbox.py` refuses to post below the gates. Scores estimate quality; they do not
  guarantee views.
- Yardstick: `docs/TOP_SHORTS_STUDY.md` (most-viewed animated fact Shorts and what they do). Refresh it every
  3 months.

## Reach 9.5 cheaply (owner 2026-12-28)
1. Grade the topic (text only). 2. Grade the script plus a storyboard (a few still frames from
   `make_short.py --stills`), asking each reviewer for the exact changes needed to reach 9.5. 3. Apply all the
   changes at once and re-grade the storyboard. 4. Only when the storyboard scores 9.5, do a full render,
   then one final review. **At most 2 full renders per Short.**

## Cost and tools
- Free tools only: code-drawn scenes, Kokoro voice. No Kling or other paid generators, no Gemini pictures.
- Least Claude credits: repeating checks run on GitHub Actions or the owner's VM; Claude only for judgment
  (reviews, scripts).
- Never edit `.github/workflows/`. Changes go in scripts.
- Fixes go on `claude/` branches with tests and are merged when tests and render checks pass.

## Where things are
- Queue: `topics/queue/` (rank order). Experiments not yet live: `topics/experiments/` (e.g. the movie-mode
  Popsicle, reviewer scores 3 to 4.5 so far).
- Renderer: `codeart/` (`run.py` builds and checks a Short; `make_short.py` renders frames).
- Posting: `shorts/daily/claude_inbox.py`; cross-posting via Buffer: `shorts/crosspost.py`.
