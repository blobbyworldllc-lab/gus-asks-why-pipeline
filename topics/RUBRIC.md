# Script and video rubric (owner 2026-12-28)

"The scorer for the script itself is wrong. It did not look for all this." Every reviewer scores EVERY line
below, 0-10. Pass: overall at least 8/10 from at least two independent reviewers, and every line at least 7.5.
A line a reviewer leaves out, or any line under 7.5, fails the gate whatever the overall (`topics/gates.py`).

Each review session plays five specialists in turn, each with its own checklist, and for each one compares the
script with the closest top Short in `docs/TOP_SHORTS_STUDY.md` and says where ours is weaker. The output is
the exact rewrite (replacement lines, title, frame 0), not just a number: apply it, then re-score only the
changed script (cheap) until it passes, then the storyboard, then one render.

**Read `topics/OWNER_RULES.md` first.** The owner's standing rules (plain Why/How question title, set-up before
the key action with a short establishing move as the hook) are never marked down by any reviewer.

## Gate 1: the script (before any render), `TOPIC_RUBRIC`

| Line | Specialist | 10/10 means |
|---|---|---|
| topic_potential | Hook | A thing people already know or touch, with a surprise; the type that got views here and in the study |
| hook | Hook | Frame 0 and the first spoken words make the claim or question with the subject big; no "Do you know" |
| what | Fact checker | The surprising fact is stated plainly and is true |
| number | Fact checker | One concrete, checked number (how far, how fast, how many) that makes the fact land, with its source in `facts` |
| how | Fact checker | How it works, the actual mechanism, in plain words a 10-year-old follows on first listen |
| interesting | Story | Curiosity gap, build-up, reveal, a twist; it feels like a mini story, not a lecture |
| clarity | Story | ONE reason, no second fact stepping on it, nothing to rewind for |
| dialogue | Dialogue | Plain spoken sentences, Gus sounds like a person, no clever-sounding filler or puns that hide the answer |
| payoff_loop | Story | Ends on the answer or a one-line twist, no outro; the last line leads back into the first |
| storyboard | Storyboard | Every line has a clear acted visual on the drawn stage (look A); the number and the how are shown, not just said |
| cold_open | Blind viewer (separate reviewer) | Seeing ONLY the first 5 seconds (`topics/cold_view.py`: six frames and the words said), a stranger can say who the character is, what is happening and what question is asked. Scored by its own reviewer with no script; the same score goes into both reviewer entries |

The script reviewers read the whole script, so they already know the story and can miss a confusing start (owner
2026-12-28: "I don't know how it got rated at 7.6 when the intro itself is confusing"). That is why `cold_open`
comes only from the blind reviewer. Under 7.5 fails the Short whatever the other lines say. Score entries with
this line are tagged `"rubric": "v3"` in `topics/gate_scores.json`; older v2 entries have no cold_open and fail.

## Gate 2: the video (after one render of that exact script), `VIDEO_RUBRIC`

| Line | 10/10 means |
|---|---|
| hook | Frame 0 shows the payoff moment or the subject big; the first second is a promise |
| acting_motion | Every verb is acted out by the characters; the key moment is big and held long enough to see. Characters that only hop, bob or shake in place with no narrated action score 5 or less (owner 2026-12-30) |
| steady_camera | No shaking, zoom punches, bounces or flashes of the whole frame (also enforced by `codeart/steady.py`) |
| clarity | Understood with the sound off; the number and the how are on screen |
| pacing | Not too fast, not too slow; something new every few seconds |
| voice_sound | Natural voice, sound effects that fit, no music, no swooshes, nothing cut off mid-word |
| payoff_loop | Ends on the answer, no channel card, the last frame flows into the first |
| title_frame0 | Plain Why/How question title under 60 characters (owner's rule; the keyword need not come first); the first frame works as the thumbnail |

## Calibration (`topics/calibrate.py`)

The scorer is only trusted if, scoring blind, it ranks our Shorts that got views above our flops, and the study's
top Shorts above ours. Set: `topics/calibration.json`. Result: `topics/calibration_result.json`.
After posting, `topics/scorer_check.py` compares predicted scores with real views every day (free, GitHub
Actions) and flags when the scorer is wrong.
