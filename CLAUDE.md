# Project rules: Hunger overlay

App-specific rules go in their own sections below the shared ones. The shared sections come from the app template
of the engineering-workflow skill; change them there and run `app_template.py drift` to find the apps that still
have the old text.

## Workflow

Use the engineering-workflow skill for code, configuration, and technical documentation changes. Run the checks
the change needs, and state in the commit message which ran and which were left out.

## Progress board

Keep `.harness/board.json` current: every known task with its prerequisites, and the decisions waiting for the
user with the default in use meanwhile.

## Work records

When a board task is finished, write one record in `.harness/records/` in the same change with
`python3 scripts/record.py new "<title>" --task <id>`. The title is the commit subject.

## Commit and push

Commit only the task's files, by name, and confirm the push reached the remote before reporting it.

## Tool: what it is (user, 2026-12-04)

A personal convenience overlay for the Steam game HUNGER, not a product ("돈을 벌려고하는건아님 그냥 게임 편의성을
위해 내가 편하고자하는거임"). It reads the quest text on screen by OCR, matches it to a local quest file, and shows
the current step, the user's note, and a marked map picture in a click-through window. The user plays with a Korean
patch, so Korean OCR is the default. It runs on the user's Windows gaming PC; this Mac only develops and tests it.

## Limits that do not move

- Screen capture only. Never read or write the game's memory, inject code, hook input, touch game files, or
  automate play. The game ships kernel-level Easy Anti-Cheat, and its EULA bans programs that give an advantage.
- Show static information only (quest steps, notes, fixed map spots). Do not track the player's live position or
  other players.
- Quest and map data are filled by the user (`learn`, `mark`). Do not copy datasets from fan map sites without the
  user's go-ahead; none states a licence. `data/quests.json`, `data/maps/` and `config.json` stay out of git.
- Do not publish or distribute the tool, and do not contact the game's developer, without the user's word.

## Code

No comments in code. Matching logic stays free of Qt and OCR imports and has tests (`python -m unittest discover -s
tests` in `.venv`). Anything not run on Windows is reported as not run.
