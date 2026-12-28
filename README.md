# Gus Asks Why — daily Shorts pipeline
**Rules for anyone (person or AI) working here: [AGENTS.md](AGENTS.md).** Top-Shorts study: [docs/TOP_SHORTS_STUDY.md](docs/TOP_SHORTS_STUDY.md).

One Short a day, published 6:30 p.m. ET. Scenes + script land in inbox/; GitHub Actions does narration, captions, stitching, upload and scheduling. Secrets live in GitHub Secrets only.

## Scenes are drawn with code, free (2026-12-22)
Every Short is drawn by `codeart/` (Captain Gus, bold colors, Twemoji, Kokoro voice). No Gemini picture
API is called anywhere. A script with no `draw` plan, or one whose on-screen words are not said in their
scene, gets a plan built in code from its own narration (`codeart/autoplan.py`). Gemini is used only for
cheap text (new scripts, fact checks, nicer draw plans), and the day's Shorts still render if that fails.
