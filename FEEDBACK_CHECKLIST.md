# Owner feedback checklist: every note, and what checks it

Owner 2026-12-28: "how can we make sure this is baked into every video? ... you keep missing something or the
other, and we just want to make sure that it's going to be perfect". Every note the owner has given is a row
here, with the check that stops a Short that breaks it.

- **Auto** = code blocks the build or the post (named function, file::function). `tests/test_feedback_checklist.py`
  fails if a named check stops existing.
- **Reviewer** = a required rubric line (`topics/RUBRIC.md`, `topics/gates.py`): every reviewer must score it,
  and under 7.5 fails the Short.

**Rule:** a new note from the owner gets a row here, with an Auto check where code can test it (or a Reviewer
line where it can't), in the same change, before the next video is built.

| # | Owner's note | Check | Type |
|---|---|---|---|
| 1 | "I asked for animation, not to shake the video" | Whole-frame shake, punch, bounce or flash fails the render: `codeart/steady.py::check` | Auto |
| 2 | "You showed it shooting 2 times" / long video "repeat the answer twice" | A key action (shoot, bite, ...) acted twice is refused: `codeart/topics/stage.py::link`, `topics/flow.py::story_ok` | Auto |
| 3 | "on the first second of the video ... Fish has some mouth, some gills ... pressure ... then it's shooting. Finally, the reveal" (order) | Key action never in the first line; it sits on the story's key_action line, after the set-up: `topics/flow.py::story_ok` | Auto |
| 4 | "the second video needs the plot intro" | Story template: line 0 names the character, tagged on screen, and asks the question: `topics/flow.py::story_ok` | Auto |
| 5 | "how it got rated at 7.6 when the intro itself is confusing" | Blind cold-viewer test of the first 5 s: `topics/cold_view.py::main`, rubric line cold_open | Reviewer (blind) |
| 6 | Say what, a checked number, and how ("at what speed", "how is it able to generate that speed") | Checked fact with a source and a number said: `topics/flow.py::facts_ok`; the number line must match a fact: `topics/flow.py::story_ok`; lines what / number / how | Auto + Reviewer |
| 7 | "All this needs to be presented interestingly" (a story, not a lecture) | Story template beats: `topics/flow.py::story_ok`; line interesting | Auto + Reviewer |
| 8 | "the reasoning explanation ... tries to be smart, but it's not clear" | Lines clarity and dialogue | Reviewer |
| 9 | "Don't make it too fast or too slow" | No scene under 1.2 s, something new every 4 s: `codeart/run.py::pacing`; video line pacing | Auto + Reviewer |
| 10 | "they cut out abruptly" | Sound still going in the last 0.3 s fails: `codeart/run.py::ending`; loop back to frame 0: `topics/flow.py::story_ok`; line payoff_loop | Auto + Reviewer |
| 11 | "option A was ok" (look A, flat cartoon) | Drawn stage required: `topics/flow.py::storyboard_ok`; line storyboard | Auto + Reviewer |
| 12 | "we need the characters to act out fully" / "moving as a movie" | Every line has acted beats: `topics/flow.py::storyboard_ok`; video line acting_motion | Auto + Reviewer |
| 13 | "Moving talking animations that match with his style" (Gus talks and moves) | Video lines acting_motion and voice_sound | Reviewer |
| 14 | "Follow best top shorts ... imitate similar style" | Each review compares with `docs/TOP_SHORTS_STUDY.md`; line topic_potential | Reviewer |
| 15 | "Get it rated by an AI reviewer ... a million views worthy one" | Two reviewers, every rubric line scored: `topics/gates.py::topic`, `topics/gates.py::video` | Auto |
| 16 | "The topic ... has to pass a specific grade, and then the video has to pass a specific number" | Gate 1 then gate 2 before any build: `topics/flow.py::before_build` | Auto |
| 17 | "above 7.5 or 8 is a better number" | Pass 8, every line at least 7.5: `topics/gates.py::_passes` | Auto |
| 18 | "quickly get 9.5 ... rather than wasting credits ... regenerating videos" | Storyboard reviewed before any render; at most 2 renders per Short (AGENTS.md "Reach the pass mark cheaply") | Process |
| 19 | No background music (from day one) | The mix has no music bed: `codeart/make_short.py` (built in) | Auto |
| 20 | No swooshes | `tests/test_no_swoosh.py::test_mix_drops_every_swoosh` | Auto |
| 21 | No duplicate videos | `topics/ideas.py::duplicate_of` | Auto |
| 22 | Gus Asks Why "is never a kids channel" | Reviewer prompts and `topics/refill.py` say general audience; line topic_potential | Reviewer |
| 23 | Plain Why/How title | `topics/flow.py::title_ok`; video line title_frame0 | Auto + Reviewer |
| 24 | "Getting better but it's shown twice right and left" | Overlapping or doubled items fail the layout check: `codeart/run.py::check`; line storyboard | Auto + Reviewer |
| 25 | Words and picture match (what Gus says is what you see) | Every on-screen word must be said in its scene: `codeart/topics/stage.py::link` | Auto |
| 26 | "Maybe you can post the dialogue to ChatGPT and get the review" | GPT-4.1 (and Gemini) score every Gate 1 line in the daily run: `topics/ai_review.py::run` | Auto + Reviewer |
| 27 | "reduce the number of reviews and tokens ... without losing the quality" | Free code checks before any AI review, free reviewers for rounds, at most 2 rounds per script: `topics/ai_review.py::run`; Claude tokens per Short logged: `topics/tokens.py::per_short`; writer gets `topics/COMMON_FIXES.md` | Auto |
| 28 | Reviewers marked down the owner's own rules (plain Why/How title, set-up before the action) | Every reviewer prompt starts with `topics/OWNER_RULES.md`: `topics/ai_review.py::packet`, `topics/ai_review.py::video_packet`; RUBRIC.md points every reviewer to it | Auto + Reviewer |
| 29 | Long video: "It's just a repeat of that shots ... Illogical" (Dec 27) | A weekly compilation is built only from drawn-stage chapters, no backdrop twice in a row, no repeated cast or line, each chapter linked to the one before, no loop back to a chapter's first frame: `topics/compilation.py::problems`; two reviewers at 8+ on its rubric for the exact plan: `topics/compilation.py::review_ok` | Auto + Reviewer |
| 30 | "Build the compilation" (Dec 29): weekly 6-8 minute long video for watch hours | Runs Sundays from the daily job even with no Short posted: `topics/weekly_hook.py::main`; 6-8 minutes or it is not uploaded: `topics/compilation.py::build` | Auto |
| 31 | "the animations are still pictures that are moving a little bit here and there. We just want to increase the animation level" (Dec 29) | Wind-ups, squash and stretch, landings, hit wobble, jointed limbs, idle acting: `codeart/topics/stage.py::_body_pose`; a video fails if its characters stand still over 2.5 s or move under 45% of the time: `codeart/acting.py::check` | Auto |
| 32 | "You have to show the shell crack ... what we are talking exactly is what the animation is doing" (Dec 29) | Every action word in the narration has a beat on it or within 3 words: `codeart/topics/stage.py::unacted`; damage that grows: `crack`, `break`, `bubbles` beats | Auto |
| 33 | 4K compositions and safe zones, "universal rule for shorts and videos" (Dec 29) | Renders fast at 1080p to save Actions minutes, approved videos upscaled to 4K (3840 x 2160 long, 2160 x 3840 Shorts): `shorts/longform.py::upscale`; `codeart/run.py::render` sets `draw.SCALE`; text kept out of the Shorts buttons and title bar: `codeart/layout.py` | Auto |
| 34 | "The first one ... the animations are like shaking and trying to show as if they are moving, but it results in repetition" (Dec 29) | The horned lizard and coyote are LIVING characters: no idle scoot or wobble, jointed legs, tail, head, push-ups, sniffing, head shake: `codeart/topics/stage.py::_liz_geom`, `codeart/topics/stage.py::_coy_geom`; their limb motion counts in the acting gate: `codeart/topics/stage.py::_actor` | Auto |
| 35 | "An intro music at the start and end, and in between some transitions ... I don't want music when you're talking" (Dec 29) | Music bumpers and number cards only, never under narration, light and original: `shorts/longform.py::bumper`, `shorts/music.py` (peak -8 dBFS, under the voice) | Auto |
| 36 | "It should look that human feel, that freshness" and "we can split those out into shorts" (Dec 29) | Narration written as an excited friend, chapters standalone with no bridge lines so each can be cut into a Short: AGENTS.md rules 14 and 15 | Reviewer |
| 37 | "The wolf doesn't look like a wolf at all", "They should look like the real animal in a cartoon animated form" (Dec 29) | Every animal drawn in the liked style, no emoji stickers: `codeart/topics/stage.py::_coyote`, `codeart/topics/stage.py::_mirrored`; a film with an emoji animal fails `tests/test_round3.py` | Auto + Reviewer |
| 38 | "that icon for that video itself doesn't look enticing" (Dec 29) | A drawn hero thumbnail: one big animal mid-action, 2-4 words that match the picture: `shorts/longform.py::hero_thumb` | Auto + Reviewer |
| 39 | "Look at how beautiful you designed the fishes. I want it to look like that", "First, give me the images, then you can go with the animation" (Dec 29) | Every animal drawn in the fish style (one outline, soft gradient, big bright eye with a shine) and shown to Vijay as a still character sheet before it is animated: `codeart/topics/stage.py::_long_body`, `codeart/topics/stage.py::_eye` | Reviewer |
| 40 | "Save this as my preferred style" (Dec 29) | The fish style is the default art style for every animal and character in all videos, with the 7 approved sheets as reference: AGENTS.md rule 18, `docs/style/` | Reviewer |
| 41 | "The icon that will be clicked on ... should be very, very, very, very enticing. Don't pick something dumb", "the wording of the description and also the title, everything needs to be perfect", "This should be true for shorts and videos" (Dec 30) | Thumbnail, title and description options scored by a reviewer on the picture and sent for Vijay's pick; words checked in code for Shorts and long videos: AGENTS.md rule 19, `topics/packaging.py::problems` | Auto + Reviewer |
| 42 | "Will the daily shots keep posting, or should I be coming in doing your personal assistant? ... No shots are being posted" (Dec 30) | The daily run moves dead scripts out so the writer refills, writes and layout-checks each new storyboard, reviews it free, renders it for the free video review, and alerts in topics/health.json when under 3 days are ready: `topics/autopilot.py::prune`, `topics/autopilot.py::add_stages`, `topics/autopilot.py::review_renders`, `topics/autopilot.py::status` | Auto |
| 43 | "This should also propagate to Gus as well. These kind of fixes are universal" (Dec 30, from Unseen Ledger) | The universal frame pass runs on every review render and goes to the reviewer: `topics/autopilot.py::frame_pass`; first-time-viewer story order and the real-thing look are in every reviewer brief: `topics/ai_review.py::video_packet` | Auto + Reviewer |
| 44 | "Yes, make both" (Dec 30: the free Gemini video review passes a Short alone at 8.5; a free Gemini check stands in for a missing or failing GPT-4.1 key) | `topics/gates.py::_free_video_ok`, `topics/ai_review.py::second_gemini` | Auto |
| 45 | "The voice in the videos is either too fast or sounding unnatural ... more natural with pauses, punctuations. Not too slow, not too fast" (Dec 30) | Speed 0.92, breaths at commas, longer stops at full stops and before reveals, and a pace check that fails outside 115-190 words a minute: `codeart/tts.py::natural_pauses`, `codeart/make_short.py::pause_after`, `codeart/make_short.py::pace` | Auto |
| 46 | "No shots are being posted" (Dec 30: the 6 AM schedule ran 7-10 hours late on Dec 28-29 and not at all by 9:30 AM Dec 30) | Each daily run also schedules the next day of each slot once today is done, so a late or missing run loses no post: `topics/next.py::open_slot` | Auto |
| 47 | "Why did you create a new video? ... You could have taken that from the 7-minute video we have posted and cut that specific portion" (Dec 30) | A posted film's chapter posts as the film's own 9:16 cut, never drawn again: `topics/flow.py::film_chapter_of`, `topics/flow.py::film_cut_ok`, `shorts/daily/claude_inbox.py::film_clip` | Auto |
| 48 | "the two characters jumping, like shaking without anything and no additional animation" (Dec 30) | In-place hops never count as acting a word; more than one per Short fails before render: `codeart/topics/stage.py::_mark_idle`; reviewers score it under acting_motion | Auto + Reviewer |
| 49 | "hopefully you're making sure you're not posting duplicate concepts again and again", "Any channel, you have to check all the existing videos. Make sure you're not posting duplicate ones" (Jan 2) | The concept (subject plus question and answer) is checked against every upload, public, private and scheduled, and the queue, before scripting, building and posting; long videos against every posted film: `topics/ideas.py::same_concept`, `topics/ideas.py::long_duplicates` | Auto |
| 50 | "Never ask me. Only one should be live. That's the hard rule. You don't need to wait for me" (Jan 2) | Each daily run keeps the most viewed copy of an idea live and sets every other live copy private, no question: `shorts/daily/set_private.py::dedupe` | Auto |

