# Universal video rules (owner: Vijay; every channel, every Short and long video)

These rules come from the owner's own words (Nov 29 - Dec 30, 2026). Every channel the factory makes gets
them by default. Gus Asks Why and Unseen Ledger already follow them. Change them here, then re-run
`universal_rules/install_rules.py` on each channel repo.

## 1. How work is done
- Hands-off: no creative or review work from the owner; he only approves now and then.
- Multi-agent: independent reviewers debate and score every stage; a director-minded reviewer checks the story.
- Research the top-viewed videos in the niche first, then write from what works there.
- Two gates, in order: the topic and script must pass first, then the finished video (section 4).
- Storyboard first, then one render: list what the last review said is missing, write a second-by-second
  storyboard, get the reviewers to pass it on paper, then render once at low resolution (two renders at most).
- Reach the pass mark from reviewer feedback, not by regenerating videos. Aim for 9.5.
- Least Claude credits; free tools only (no paid AI video like Kling); keep GitHub Actions minutes low.
- No duplicate videos: check every idea against the channel and the queue first.
- Every rule lives in the repo (AGENTS.md + rules/) so any AI follows it; code committed and pushed.
- Never delete a video people are watching (100+ views) when replacing or cleaning up.

## 2. The story (every script, `flow.story_ok`)
"How should it explain? ... And then here is the aha idea behind it. It should build up correctly, cohesively."
1. Question: the question a viewer already wonders, asked in the first line, with a "?".
2. Tension: why it seems impossible or wrong.
3. How it works: built step by step; every line follows from the one before.
4. The aha: the idea that flips how you see it.
5. One checked number, in digits, that is in a sourced fact.
6. Payoff: the last line answers the question and loops back to the opening. No dangling "remember:", no outro.
- A "why" video must actually answer its question.
- Dialogue must make sense to a first-time viewer: plain spoken sentences, no quote dumps, no name without
  saying who it is (tag people on screen: CEO, co-founder, professor), no list of numbers, no jargon a
  12-year-old wouldn't know, never trying to sound smart.
- Informal, human, fresh; light fun that earns a smirk, never forced; goosebumps, awesome, brain-engaging and
  share-worthy moments come naturally. A unique hook for the channel, not one in a wave.
- Every fact accurate, each with a source link (`facts: [{claim, source}]`). One wrong fact kills the video.
- Money is said the way people talk: "$1.50" is "a dollar fifty".

## 3. The picture
- Whatever the narration says is acted out on screen at that moment, never before it is said; the animation
  keeps evolving with the words. Character scenes must match what is said.
- The place and company look like the real thing at a glance (the Costco set once looked like an office
  building): use its colours, its typical fixtures and a plain-text name sign; never copy a logo. Name the
  place in the title and show it on screen.
- Animals and characters look like the real thing in cartoon form; no emoji or sticker stand-ins.
- Art style: the Gus "fish style": one clean outline, soft colour gradients, big bright eyes, rounded shapes.
- Real animation: bodies and limbs act; never still pictures nudging slightly; 3D-style depth where it helps.
- No idle hopping, bobbing or shaking in place (Dec 30, 2026): a move goes somewhere or changes size; a hop to the
  same spot never counts as acting a word, and more than one per Short fails the storyboard check.
- Never a duplicate concept (Jan 2, 2027): before scripting, building and posting, compare the subject plus its
  question and answer with every existing upload (public, private, scheduled) and the queue; a long video
  with every other posted long video and its chapters.
- A Short whose topic is a chapter of a posted long video is cut from that video (9:16, question on top, the
  film's link below), never drawn again (Dec 30, 2026).
- Steady camera (`steady.py`): motion comes from characters and objects; never shake, zoom-punch, bounce or
  flash the whole frame. A scene may cut; inside a scene the camera only pushes or pans slowly.
- Never show the same action or shot twice. No labels overlapping on-screen text.
- Smooth playback: no stutter. Pacing: not too fast, not too slow, a little slowness in places.
- Gross things only as a quick pop-up.
- Thumbnail very enticing; title and description wording perfect. Title: one plain Why/How/What question
  ending in "?", under 60 characters, no emoji, no hashtags.

## 4. The gates (`gates.py`, scores in `rules/gate_scores.json`)
Gate 1, the script, before any render: at least two independent reviewers score every line 0-10:
topic_potential, hook, what, number, how, interesting, clarity, dialogue, payoff_loop, storyboard, place,
cold_open. `cold_open` comes only from a blind reviewer who sees just the first 5 seconds (frames and the words
said). Pass: every reviewer overall at least 8 and every line at least 7.5; a missing line fails. A score counts
only for the exact narration it was given.
Gate 2, the video, after one render: two reviewers score hook, acting_motion, steady_camera, clarity, pacing,
voice_sound, payoff_loop, title_frame0, place. Same pass mark. Nothing posts until both pass or the owner says so.
After posting, a free daily job compares the scores with real views.

## 5. Sound
- Natural AI narrator. No swoosh sound effects.
- Shorts: no background music. Long videos: music only on the intro, outro and short section transitions,
  never under the narrator; enticing but never jarring.

## 6. Render (every channel)
- Long videos: Remotion composition `MainVideo`, 4K 3840x2160 (16:9), 30 or 60 fps; text in the TV-safe zone,
  at least 10% padding on all sides.
- Shorts: Remotion composition `YouTubeShort`, 4K 2160x3840 (9:16), 30 or 60 fps; keep key elements out of the
  bottom 20% and the right 15% (Shorts buttons).
- Never hardcode pixel sizes: read width/height from `useVideoConfig()` and scale (fontSize:
  Math.round(height * 0.05)).
- Render at low resolution (even 720p) for review; upscale to 4K with a free upscaler only after the video passes
  review and the owner signs off.
- Build long videos so they can be split into Shorts later; no separate Shorts for the same stories.
- Every video has a channel intro/promo where the channel's format allows it (Shorts use a corner logo instead
  of a spoken brand line).

## 7. The frame pass, before the video gate (v2, Dec 30, 2026)
Lesson from Unseen Ledger's Planet Fitness Short: its script passed at 8.1, but the first render scored 6.4 and 6.8
because nobody had looked at the frames. The fix took it to 8.0 and 8.1 in three renders. Do this for every video:
1. Render stills first (frame 0, then about 30%, 60% and 92% of each scene) and fix these before any full render:
   - Title on frame 0: the question is fully on screen at 0.0 s, not popping in.
   - Tension in the first second: something already happening (a crowd at the door), not a calm room.
   - Characters act out every line: the bodies move (run, walk, leave, react); nobody stands idle while the
     line is about them. If the words say "won't show up", the crowd walks away during those words.
   - Numbers to true scale: a big number is a big crowd or pile and a small one is small, drawn so the two
     look clearly different (7,000 as a sea, 300 as a small group; "a tenth" shown as 1 in 10 lit).
   - Use the frame: the floor or set fills the lower frame, with no empty background band. Keep key things
     out of the bottom 20% and the right 15%, and keep heads off the frame edges.
   - Hero big enough: the main character fills about 30% of the height in close and medium shots.
   - Recognizable place at a glance: its colours, its typical fixtures and a plain name sign (never a logo).
2. `python rules/frames.py video.mp4 sheets/` checks the title on frame 0 and long still stretches
   automatically, and writes every_second.jpg and first_5s.jpg. The reviewers score those sheets. Pixels can't
   judge acting, scale or place, so the reviewers always do.
3. Reviewers: two video reviewers plus one first-time viewer who knows nothing about the topic and watches only
   the sheets and the words. Any line the first-time viewer can't follow fails.
4. Storyboard-first loop: fix from all reviewers' notes on stills, re-score the stills, then render once and
   score the video (gate 2). Repeat only for what the reviewers still name.

## 8. Learn from views, and share every fix (v2)
- `rules/calibrate.py`: blind reviewers score the channel's posted titles plus the niche's top Shorts. The scorer is
  trusted only if winners beat flops (auc >= 0.75) and the niche's hits beat our winners (anchors >= 0.8). Until
  then a score is a guide, not a promise.
- `rules/scorer_check.py`: run from the channel's free daily stats job. It compares predicted scores with real
  views after 7 days and flags the scorer as wrong when they disagree.
- A fix found on any channel goes to every channel: put it in the channel factory's universal_rules/ and run
  install_rules.py on every channel repo. Never fix only one channel.
