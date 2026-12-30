# Universal rules in this repo

From the channel factory pack (universal-rules v2, kept in step with Unseen Ledger).

- `UNIVERSAL_RULES.md`: the rules text every reviewer and builder follows.
- `frames.py`: the frame pass, loaded by path from `topics/autopilot.py::frame_pass`.

The gate code is NOT copied here. Gus's live, single source is `topics/gates.py`, `topics/flow.py`,
`codeart/steady.py`, `topics/calibrate.py` and `topics/scorer_check.py`, with scores in `topics/gate_scores.json`
(the file the posting run reads). If the pack's `install_rules.py` copies gates.py, flow.py, steady.py,
calibrate.py, scorer_check.py or gate_scores.json into `rules/` again, delete them: `tests/test_rules_single_source.py`
fails until they are gone, so two copies of a gate can never drift apart.
