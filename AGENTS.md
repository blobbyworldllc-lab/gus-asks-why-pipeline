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
9. **Animated a lot, not pictures moving a little** (owner 2026-12-29: "the animations are still pictures that
   are moving a little bit here and there. We just want to increase the animation level"). Bodies act: wind-up
   before an action, squash and stretch, follow-through on landing, hit wobble, limbs and jointed parts moving
   (e.g. the mantis shrimp's club cocks, locks and swings). Scripts with "acting" in the stage block also get
   idle acting between beats. Enforced: `codeart/acting.py` fails a video whose characters stand still over
   2.5 s or move under 45% of the time (`acting.json`, checked by `run.check` and `--layout-check`).
10. **What we say is what the animation does, at that moment** (owner 2026-12-29: "You have to show the shell
   crack ... what we are talking exactly is what the animation is doing"). Every action word the narration says
   (hits, cracks, sprays, swallows, pops ...) is acted out by a beat on it or within 3 words of it, and the action
   keeps going and evolving (cracks spread, then the shell breaks). Enforced for "acting" scripts:
   `codeart/topics/stage.py::unacted`, called by `link`; beats `crack`, `break`, `bubbles` show damage.
11. **4K, sizes proportional, safe zones** (owner 2026-12-29, universal for Shorts and long videos): long videos
   are 3840 x 2160 (16:9, "MainVideo"), Shorts 2160 x 3840 (9:16, "YouTubeShort"), 30 fps. Never hardcode pixel
   sizes: fonts, padding and shapes come from the frame's width and height (in Remotion, from useVideoConfig(),
   e.g. fontSize: Math.round(height * 0.05)) so the same design scales cleanly between 16:9 and 9:16. Text stays
   in safe zones: at least 10% in from every edge on 16:9; on 9:16 nothing important in the bottom 20% or the
   right 15% (the Shorts buttons and title). The code engine draws in 1920 x 1080 / 1080 x 1920 units and renders
   them `draw.SCALE` times finer. **Render fast, upscale after approval** (owner 2026-12-29: "We only get
   2,000 to GitHub Actions ... First, worry about getting it approved through the reviewers ... then you worry
   about upscaling to 4K"): videos render at the drawn size (1080p, `UHD_SCALE` 1) and only an approved video is
   upscaled to 4K with free ffmpeg lanczos (`shorts/longform.py::upscale`); `codeart/layout.py` keeps text out of
   the Shorts UI zones and, on 16:9, 10% in from every edge.
12. **Music only between the talking, and light** (owner 2026-12-29: "an intro music at the start and end, and in
   between some transitions ... I don't want music when you're talking"; "enticing, but not too overbearing or
   overjarring"). Long films get a music bumper before the intro, a music-only number card before each chapter and
   a bumper after the outro (`shorts/longform.py::bumper`, plan `"stings": true`). Never music under narration.
   The music is written as code (`shorts/music.py`): an original tune, ours to use in monetized videos with no
   licence or Content ID claim, soft plucks and a gentle kick, peak -8 dBFS and about 8 LU quieter than the voice.
13. **Characters act like characters, not shaking pictures** (owner 2026-12-29 on the horned lizard: "the
   animations are like shaking and trying to show if as if they are moving, but it results in repetition").
   Main characters are LIVING (`codeart/topics/stage.py::LIVING`): jointed legs that step, a tail that sways, a
   head that looks round, blinks, displays (push-ups, sniffing, panting), on a schedule that never repeats the
   same way. They never scoot back and forth or wobble on the spot; their limb motion is what the acting gate
   counts. New drawn animals are built this way.
14. **Narration sounds like a person who's excited to tell you** (owner 2026-12-29: "It should look that human
   feel, that freshness, how cool it is"). Short spoken sentences, a few asides and reactions ("Nope, not scary
   enough", "Splat!"), one light fun fact where it fits, never a formal or listy tone, never slower.
15. **One film feeds the long video and the Shorts** (owner 2026-12-29: "if we make one videos like this, then we
   can split those out into shorts"). The default flow is: build the weekly long film first, with every chapter a
   standalone story (its own "Why" hook in the first line, its own payoff, no bridge line to the chapter before;
   the transitions are the music cards). Each chapter can later be cut into a 9:16 Short by re-rendering the
   same chapter script in the vertical layout (the beats are layout-independent; text stays in both formats'
   safe zones). Don't plan separate Shorts and long videos for the same story.
16. **Every animal looks like the real animal, in cartoon form** (owner 2026-12-29: "The wolf doesn't look like a
   wolf at all", "They should look like the real animal in a cartoon animated form"). True anatomy, proportions,
   markings and colours, drawn like the shark, archerfish and mantis shrimp: one clean bold silhouette, thick ink
   outline, flat colour with a soft gradient, a bright eye. No emoji stickers next to drawn animals
   (`codeart/topics/stage.py::ANIMALS`; a kind ending in "_l" faces left). Check every new animal on a still
   against a real photo before rendering.
17. **Thumbnails are drawn for the purpose** (owner 2026-12-29: "that icon ... doesn't look enticing"): one big,
   clear hero animal mid-action, high contrast, 2-4 big words, and the picture shows exactly what the words say
   (`shorts/longform.py::hero_thumb`, plan "thumb_hero").
18. **The fish style is Vijay's preferred style for every animal and character, in every video** (owner
   2026-12-29: "Look at how beautiful you designed the fishes. I want it to look like that", then "Save this as my
   preferred style"). One clean ink outline round one smooth silhouette (draw outlines first, fills second, so the
   body, limbs and tail read as one shape), soft top-to-belly colour gradients, a wet or glossy shine where it fits,
   big bright eyes with a white shine (`codeart/topics/stage.py::_eye`), rounded appealing cartoon shapes, and true
   anatomy and markings of the real animal. The approved reference sheets are in `docs/style/` (coyote, horned
   lizard, skunk, hagfish, electric eel, seal, mantis shrimp). Every new animal is drawn to match them and shown to
   Vijay as a still character sheet before it is animated.
19. **Thumbnail, title and description must be very enticing, on every Short and every long video** (owner
   2026-12-30: "the icon that will be clicked on ... should be very, very, very, very enticing. Don't pick something
   dumb", "the wording of the description and also the title, everything needs to be perfect", "This should be
   true for shorts and videos"). Thumbnail (a long video's drawn thumbnail, a Short's first frame): one big animal
   in the fish style caught mid-action, a strong reaction on the other face (shocked, disgusted, stunned), high
   contrast with a bright burst behind, 1-4 huge words that add to the title instead of repeating it, nothing
   important bottom right (the timestamp covers it), readable at phone size. Title: opens Why/How/What, one
   accurate question the video pays off, 20-70 characters, the animal's searchable name where it fits, no
   capitals shouting. Description: the first two lines hook with the most surprising facts and name the animals
   (search reads them), then chapters from 0:00 on long videos, then hashtags. Build 2-3 thumbnail and title
   options, have a reviewer score them on the picture (8+ to send), and send Vijay the best for his pick before
   anything posts. Code blocks the cheap mistakes: `topics/packaging.py::problems`, run by
   `topics/compilation.py::problems` (long) and `topics/winner.py::problems` (Shorts).

## Owner feedback is baked in (owner 2026-12-28: "how can we make sure this is baked into every video?")
- `FEEDBACK_CHECKLIST.md` lists every note the owner has given and the check that enforces it (Auto = code
  blocks the build or post; Reviewer = a required rubric line). **Any new note from the owner is added there,
  with a check, in the same change, before the next video is built.** `tests/test_feedback_checklist.py` fails
  if a named check disappears.
- **Story template** (`topics/flow.py story_ok`, enforced before any build): every script carries
  `"story": {setup, problem, build_up, key_action, reveal, number, payoff, loop}` pointing at its lines. Line 0
  names the character (tagged on screen) and asks the question; the key action is never in the first line and
  never acted twice; the number is in digits and in a checked fact; the payoff scene ends by bringing a
  character back so the Short loops.
- **Cold-viewer test** (`topics/cold_view.py`, rubric line `cold_open`): a separate blind reviewer sees only the
  first 5 seconds and must say who, what is happening and what question; under 7.5 fails the Short. The script
  reviewers know the story, so they miss a confusing start.

## Fewer reviews, fewer tokens, same quality (owner 2026-12-28: "How are you going to reduce the number of reviews and tokens")
1. **Write it right the first time**: the script writer (`topics/refill.py`) gets the story template,
   `topics/COMMON_FIXES.md` (every fix reviewers have asked for) and `FEEDBACK_CHECKLIST.md` before writing.
2. **Free code checks first**: facts, story template, storyboard and title checks (`topics/flow.py`) and the
   layout/sync/steady checks run before any AI review; AI never reviews something code can reject.
3. **Free reviewers do the rounds**: GPT-4.1 (free GitHub Models, secret GH_MODELS_TOKEN) and Gemini (free tier,
   GEMINI_API_KEY) score every round in the daily GitHub Actions run (`topics/ai_review.py`). **Claude reviews
   once**, at the final gate, after the free reviewers pass.
4. **Small inputs, one call**: a reviewer gets the script text and storyboard beats (and only a few keyframes for
   a video), never a full video; one combined call per reviewer, not one per specialist.
5. **Reuse what passed**: `topics/LIBRARY.md` lists the checked characters, beats and close-ups to build from.
6. **One pass, two rounds**: apply every fix from a round in one pass; at most 2 reviewed versions per script
   (`ai_review.MAX_ROUNDS`), then rewrite it instead of paying for a third round.
7. **Run in the daily Actions job**, not in chat sessions.
   The daily job does every step itself (owner 2026-12-30, `topics/autopilot.py` run from `topics/refill.py`): dead
   scripts out of the queue (so the writer refills), Gemini storyboards that must pass the render's layout check,
   the free script review, a review render with keyframes for the free Gemini video review, and a health alert when
   fewer than 3 days of Shorts are ready. Owner 2026-12-30 ("Yes, make both"): the free Gemini video review alone
   passes Gate 2 at 8.5 overall and 8.0 on every line (`gates.FREE_VIDEO_FINAL`), so no Short needs a Claude review;
   and when the GPT-4.1 key is missing or failing, a second free Gemini check (`ai_review.SECOND`) is Gate 1's
   second reviewer. `topics/reviewers.json` shows which reviewers had a key and which failed on the last run.
   Never run dry (owner 2026-12-30, after run 52811998079): every free review must score every Gate 1 line,
   cold_open included, or it is asked again; a mark from an older rubric that skipped a line but passed the rest is
   scored again, not set aside; models.github.ai is the only GPT-4.1 host (a plain "OK" marks it down for the run
   and the Gemini check stands in); retired Gemini models (`refill.RETIRED`) are never tried; every `rank.SUBJECTS`
   subject has a writer family; a slot with nothing buildable exits 3 (skipped, not a failed run) and the refill writes more.
8. **Log Claude tokens per Short**: `topics/token_log.json`; `python topics/tokens.py` shows per Short and per
   week.

## The flow: every Short, every time (owner 2026-12-28: "How are you going to carry all these learnings into every video")
Code: `topics/flow.py`. Each stage is a gate; a Short that fails one never reaches the next. Pass mark for every
scored stage: **8/10 from at least two independent reviewers, and every rubric line at least 7.5** (owner
2026-12-28: "above 7.5 or 8 is a better number"; was 9.5). A rubric line a reviewer leaves out fails the gate.

```
1 Topic ──> 2 Facts ──> 3 Script ──> 4 Storyboard ──> 5 Voice/sound ──> 6 Render + video review ──> 7 Title/frame 0 ──> Post ──> 8 Learn
  views       what,       hook, build-   every line       natural voice,    full acting, steady        Why/How question,          predicted
  potential,  NUMBER,     up, reveal,    acted on the     pacing, sfx, no   camera, no repeats,        first frame works          score vs real
  no repeats  HOW, each   twist, plain   drawn stage      music, nothing    clean loop                 as the thumbnail           views, daily
              with its    how, Gus       (look A)         cut off                                                                  (free)
              source      lines, loop
```

| Stage | Checked by | Blocks at |
|---|---|---|
| 1 Topic | reviewer line `topic_potential`; `topics/ideas.py` duplicates; `topics/winner.py` | `topics/next.py` |
| 2 Facts | `flow.facts_ok` (a `facts` entry with a source link, a number in the script); reviewer lines `what`, `number`, `how` | `next.py` |
| 3 Script | reviewer lines `hook`, `interesting`, `clarity`, `dialogue`, `payoff_loop` (`topics/RUBRIC.md`) | `next.py` |
| 4 Storyboard | `flow.storyboard_ok` (a drawn stage with beats); reviewer line `storyboard` | `next.py` |
| 5 Voice/sound | `codeart/run.py check` (loudness, no swooshes, ending, sync, pacing) | the build |
| 6 Video | `codeart/steady.py`; two reviewers on `VIDEO_RUBRIC` for this exact script hash | `next.py`, the build, `claude_inbox.py` |
| 7 Title/frame 0 | `flow.title_ok` + `winner.py` (a Why/How/What if question under 60 characters); reviewer line `title_frame0` | `next.py` |
| 8 Learn | `topics/scorer_check.py`, every day in `topics/refill.py` (free) | flags the scorer as wrong |

- **Every script answers three things**: WHAT happens (the surprising fact), HOW MUCH (one concrete, checked
  number: how far, how fast, how many) and HOW it does it (the mechanism in plain words), presented as a mini
  story: hook, build-up, reveal, twist, payoff. Owner 2026-12-28 on the archerfish: "you're not telling at what
  speed it will shoot", "how is it able to generate that speed? That also is important". Every number goes in
  the script's `facts` with its source link, and is shown on screen, not only said.
- **The rubric** (what each line means, which specialist scores it): `topics/RUBRIC.md`. Each review plays five
  specialists (hook, fact checker, story, dialogue, storyboard), compares the script with the closest top Short
  in the study, and returns the exact rewrite, not just a number.
- Scores: `topics/gate_scores.json` (format in `topics/gates.py`). A topic score counts only for the exact lines
  it was given; a video score only for the exact script hash. `shorts/daily/claude_inbox.py` refuses to post
  below the gates. A topic that was graded and failed is set aside in `topics/gate1_failed/` for rework.
- The old keyword "excitement meter" (Do you know / wait / Boom / Now you know) is what the reviewers mark down;
  since 2026-12-28 it checks hook, number, how, twist and payoff instead, and a reviewed script that passed the
  rubric passes it. New scripts from `topics/refill.py` are written to the new shape with their `facts`.
- **Calibration** (`topics/calibrate.py`): the scorer is trusted only if, scoring blind, it ranks our Shorts that
  got views above our flops (AUC at least 0.75, overall and within the same posting week) and the study's top
  Shorts above ours. First run 2026-12-28: anchors 1.0 (top Shorts above all of ours), but AUC 0.61 overall and
  0.66 within the same week: **not trusted yet** to predict our own views. Our early Shorts all got about 1,000
  views whatever the topic, so posting date hides topic quality. Keep scoring, and let `scorer_check.py`
  compare predictions with real views as scored Shorts post; re-calibrate when it flags the scorer.
  Second run: blending the reviewers with `topics/prior.py` (how well each kind of title did for us, learned
  leaving the Short out) gives 0.67 overall and 0.74 within the same week: closer, still under 0.75.
- **One key action, once, in story order** (owner 2026-12-28 on the archerfish: "You showed it shooting 2 times
  ... on the first second ... Fish has some mouth, some gills ... pressure is exerting, and then it's shooting.
  Finally, the reveal, and it lands in the mouth smoothly"). `stage.py` refuses a storyboard where a key action
  (shoot, kick, swallow, spit, blast, zap, lunge, bite, spray) happens twice, and nothing happens before its
  set-up: show the parts (close-up `panel` beats), the build-up (`squeeze`), the single action, then its result.
  Each middle line is its own scene (`middle`, `middle2`, `middle3`), so the picture follows the words.
- Yardstick: `docs/TOP_SHORTS_STUDY.md` (most-viewed animated fact Shorts and what they do). Refresh it every
  3 months.

## Reach the pass mark cheaply (owner 2026-12-28)
1. Score the script (text only) on the rubric, with the reviewers' exact rewrite. 2. Apply the rewrite and
   re-score only that script. 3. Score the storyboard (a few still frames from `make_short.py --stills`).
4. Only when the storyboard passes, do a full render, then one final video review. **At most 2 full renders
   per Short.**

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
- Cross-posting (owner 2027-01-02: "Why Instagram did not post"): only through a Buffer key that reaches Gus's
  own channels (`BUFFER_GUS_TOKEN`; set it with `shorts/set_buffer_gus_secret.py` on the PC). A run that reaches
  no Gus channel prints `crosspost ACTION NEEDED` and writes `inbox/crosspost_health.json`. Instagram posts carry
  Buffer's reel metadata; Buffer posts at the YouTube publish time; old Shorts backfill most-viewed first, at most
  `BACKFILL_PER_DAY` a day inside the `MAX_REELS_PER_DAY` Instagram cap, one copy per idea. Tests:
  `tests/test_instagram_crosspost.py`.

<!-- universal-rules v2 -->
## Universal rules (every channel; from the channel factory, kept in step with Unseen Ledger)
Owner 2026-12-30: "This should also propagate to Gus as well. These kind of fixes are universal." Read
`rules/UNIVERSAL_RULES.md` before planning, scripting, storyboarding, rendering or reviewing any video. Gus keeps
its own gate code (`topics/gates.py`, `topics/flow.py`, scores in `topics/gate_scores.json`), with the same pass
marks as Unseen Ledger's `ledger/gates.py`; change a shared rule in both repos together.
1. **Storyboard first, then one render**: list what the last review said is missing, fix the storyboard and the
   stills first (frame 0 and about 30%, 60%, 92% of each part), get them reviewed, then render once (two at most).
2. **The frame pass before the video gate**: `rules/frames.py` (title on frame 0, no still stretch over 3 s, and
   the every_second / first_5s sheets). The daily job runs it on every review render (`topics/autopilot.py`) and
   gives its problems to the video reviewer; a Claude review uses the same sheets.
3. **A first-time-viewer reviewer**: any line out of story order (question, tension, how step by step, aha,
   payoff) or that a newcomer can't follow fails (`topics/OWNER_RULES.md` 7, read by every reviewer).
4. **Looks like the real thing**: the animal or place reads at a glance (rule 16 above, OWNER_RULES 8).

## Natural voice (owner 2026-12-30, every Short and long video)
"The voice in the videos is either too fast or sounding unnatural a little bit. So we have to make it even more natural
with pauses, punctuations. Not too slow, not too fast, the right balance. Natural."
- Kokoro at speed 0.92 (`codeart/tts.py` SPEED); each sentence is spoken whole, so its rise and fall stays natural.
- Real pauses: a breath of at least 0.2 s at every comma, dash, semicolon and colon inside a sentence
  (`tts.natural_pauses`), 0.38 s after a full stop or "!", 0.5 s after a question, and 0.12 s more before a reveal
  ("So ...", "But ...", "That's why ...") (`make_short.pause_after`).
- Pace check (`make_short.pace`): 135-170 words a minute over the whole narration is natural; outside 115-190 the
  render fails QC. qc.json records the pace of every Short.

## Film chapters are cut, never redrawn; no idle hopping (owner 2026-12-30)
"Why did you create a new video? ... You could have taken that from the 7-minute video we have posted and cut that
specific portion", and "the two characters jumping, like shaking without anything and no additional animation".
- A Short whose question is a chapter of a posted film (`inbox/done-long-<film>.json`) posts as that film's own
  footage: cut the chapter from the film with `shorts/film_cut.py::reframe` (9:16, the question on top, "Full film"
  below), commit it to `media/film_cuts/`, and queue a spec with `film_cut`, `film` and `film_chapter`. `next.py`
  picks film cuts first; `claude_inbox.make_video` posts the committed clip (`film_clip` checks 1080x1920, 15-60 s).
- `topics/flow.py::before_build` refuses a drawn Short of a posted chapter (`film_chapter_of`: same animal and the
  same question). Another question about the same animal is a new topic.
- Swapping a posted or scheduled Short: `inbox/post_clip.json` (`shorts/daily/post_clip.py`) uploads the new clip
  and sets the old video private, never deleted.
- Storyboards: a "move" to about the same spot (under 80 px, no size change) is an idle hop. It never counts as
  acting a word, and more than one per Short fails `codeart/topics/stage.py::link` before any render. The Dec 30
  skunk (8 hops) and pufferfish (3) storyboards fail it (`tests/test_film_cut_and_idle.py`).

## Never a duplicate concept (owner 2027-01-02, every channel)
"and hopefully you're making sure you're not posting duplicate concepts again and again", "Any channel, you have to
check all the existing videos. Make sure you're not posting duplicate ones."
- `topics/ideas.py::duplicate_of(topic, title, spec=spec)` compares the concept, not only the title: the subject
  (its rarest title words: skunk, eel, Uluru) plus the question and the first sentence that answers it
  (`core_words`). Two videos are the same concept when they share a subject word and more than half of the smaller
  concept (`same_concept`). An octopus's three hearts and its ink are different; Uluru and a chameleon both
  "change color" but share no subject.
- It checks against every upload on the channel (`topics/stats.json`, pulled by the YouTube API: public, private,
  scheduled, with descriptions), every inbox done record, the used scripts, and the queue and reserve.
- It runs before scripting (`refill.py`, `reserve_bank.py`), before building (`next.py` prescreen,
  `claude_inbox.topic_gate`, and `film_dup_gate` for film cuts) and before posting (`post_clip.duplicate_reason`).
- A Short cut from a posted film is not a copy of that film (long videos are skipped for film cuts), so a chapter
  posts once as a cut, never when that chapter already has its own Short on the channel.
- Long videos: `ideas.long_duplicates` in `compilation.problems` blocks a film whose question or any chapter
  repeats another posted film. Chapters that repeat the channel's own Shorts are the compilation format.
- `python topics/ideas.py` lists every queued or reserve script that would be refused and every pair of uploads
  on the channel with the same concept.
- Only one copy of an idea is ever live (owner 2027-01-02, hard rule: "Only one should be live ... Never ask me").
  Every daily run (`claude_inbox.main`) calls `shorts/daily/set_private.py::dedupe`: uploads that share an idea
  are grouped, the most viewed copy stays live, every other live copy is set private (never deleted) with no
  question, checked on YouTube and recorded in `inbox/done-private-<id>.json`. A film is never grouped with the
  Shorts of its chapters.


## The analytics loop (owner 2027-01-02: "learning from the past videos, identifying which video stopped where with views ... getting monetizing value out of these channels is the goal")
Runs in the daily job (`topics/refill.py`), free, no Claude:
- `topics/stats.py` pulls every upload (now with its length) and `topics/analytics.py` adds a daily point to
  `topics/view_history.json` (backfilled from every committed stats.json since 2026-12-17). `growth()` gives the day
  each video stopped gaining views and its tier; as of 2027-01-02 every Short got 99.7% (median) of its views in 48
  hours and no Short grew after day 2: 23 of 59 failed the feed's first test (under 150), 19 stopped at the first
  pool's ceiling (943-1,397). Breaking that ceiling is the goal.
- With the analytics permission on the channel key (owner's one sign-in, `shorts/connect_channel.py`),
  `analytics.deep()` pulls each video's retention curve, % still watching at 3 s, the second most viewers leave and
  the script line and story beat spoken then, traffic sources and watch minutes (`topics/retention.json`).
- `topics/learn.py` scores every pattern (title opener, "this" in the title, Title Case, numbers, subject, family,
  format, length, hook, slot, voice) against neighbours' views and writes `topics/LEARNED.md`. Its verdicts are
  used, not just reported: `writer_hint()` in the writer's prompt, `refuse()` drops new scripts in a blocked pattern,
  `bonus()` moves favored scripts up in `topics/experiments.py::match`, and the worst drop-off beat is named to the
  writer.
- `topics/factfinder.py` feeds the writer checked facts from Wikipedia's Did you know (the article must agree and
  cite an outside source, which becomes the script's fact source): only animals, body parts, space and food, nothing
  grim, no copies, ranked by the learned results. Unusual articles was tried live on 2027-01-02 and switched off: it
  is mostly places, people and crime stories.
- `topics/monetization.py` writes `topics/MONETIZATION.md`: subscribers, 90-day Shorts views and long-video watch
  hours against the Partner Program thresholds (new applicants from 2027-02-01: 1,000 subscribers and 8,000 hours or
  20M Shorts views; Fan Funding: 500 and 3,000 hours or 3M), the views a day each needs and the projected date.
