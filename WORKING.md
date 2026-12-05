# Who is working

Read this before editing. Lane 1 (code, assets, shared docs, checks, commits) has at most one holder. The lane guard
lets only the session whose `session_id=` is on the Lane 1 line edit guarded files. Clear your line when you are done.

## Waiting for the user (parked decisions; work goes on with the default)

The list is `decisions` in `.harness/board.json` (the board page shows it). Do not repeat entries here.

## Sessions

- planner: session name `overlay-planner`, Claude Code CLI on the user's Mac in `~/Documents/hunger-overlay`, model Opus 5.5. Designs with the user, keeps the board and this file, measures OCR on the user's screenshots under `candidates/`, reviews each commit read-only. session_id=704acdfe-d956-41b9-8713-7d5c094a62e6, started 2026-12-04 16:33.
- build: session name `overlay-build`, same Mac and folder, model Sonnet 5.5. Adds its session_id here and on the Lane 1 line when it takes a task. Sends `overlay-planner` one line per commit (task, commit, checks). Every commit that changes running code also gets a Codex read-only cross-review of the diff and the done line.

## Lane 1: build (one holder)

overlay-planner (user asked to make it usable and publish, 2026-12-05), session_id=704acdfe-d956-41b9-8713-7d5c094a62e6, W1 W2 U1: hunger_overlay/ tests/ .github/ README.md packaging, 2026-12-05

## Lane 2: produce (one line per session: name, task, output folder)

(none)

## Notes (between sessions, newest first; delete a note once acted on)

- 2026-12-04, overlay-planner: S2 is done by this session. `record.py` in CLAUDE.md is the script in the engineering-workflow skill folder, not a file of this repository. Next is W1, which needs the user's Windows PC, and S1, which needs a Korean screenshot.
- 2026-12-04, from the thinking-app session that wrote the first version: the first two commits, 10 tests pass, Korean OCR checked only on a drawn image. Nothing has run on Windows or on a real game screen. Put the user's screenshots in `candidates/screens/` (not committed if they show account details). No remote.
