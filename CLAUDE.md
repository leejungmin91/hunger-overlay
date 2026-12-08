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

## Reuse what another app already shipped

Before deploying, releasing to a store, or setting up push, ads, sign-in, cloud save, or a privacy policy, load the
skill that covers it (for deploys and store releases, `store-release-kr` when it is installed) before
the first step, even when the request is only "배포해". When the skill names an app that already went through it,
read that app's scripts, workflows, and records and follow its steps instead of designing new ones. Do not wait for
the user to name the other app. After the work ships, add what was new, what differed, and what failed to that
skill, with this app's name, the date, and the record that shows it, so the next app starts from it.

## Commit and push

Commit only the task's files, by name, and confirm the push reached the remote before reporting it.

## Tool: what it is (user, 2026-12-04)

A personal convenience overlay for the Steam game HUNGER, not a product ("돈을 벌려고하는건아님 그냥 게임 편의성을
위해 내가 편하고자하는거임"). It reads the quest text on screen by OCR, matches it to a local quest file, and shows
the current step, the user's note, and a marked map picture in a click-through window. The goal is a hungermap-style
map as an overlay (user, 2026-12-06: "난 오버레이로 헝거맵을 구현하는게 목적이긴해"): a large map window opened in game by a
hotkey, with zoom, pan and marker layers like hungermap.wiki, and the tracked quest's spots and item sources
highlighted; when it is closed only the small click-through panel stays. The user also wants the markers on the game's own map (2026-12-06: "게임 매칭되어서 지도에서도 나오길원해. 그냥 m만 눌러도 나오길 원하는거지. 지도위에 오버레이되어서"): the game opens its map with M, so the overlay never registers or reads M; it recognises the game map from screen capture, aligns it to the wiki map image, and draws markers in a click-through window over it. The user plays with Korean text on screen (2026-12-05: "나는 한글을 쓰지 영어를 쓰는사람도잇겟지"), so the Korean
OCR model is the default; other people may play in English and switch `language` to `en`. The game itself supports
English only, so the Korean text comes from a patch or translator the user has not named. It runs on the user's Windows gaming PC; this Mac only develops and tests it.

## Limits that do not move

- Screen capture only. Never read or write the game's memory, inject code, hook input, touch game files, or
  automate play. The game ships kernel-level Easy Anti-Cheat, and its EULA bans programs that give an advantage.
  One global hotkey registered with Windows `RegisterHotKey` to open and close the map window is allowed (user,
  2026-12-06, chose "단축키"); it only receives that key and never reads, blocks or sends other input.
- Show static information only (quest steps, notes, fixed map spots). Do not track the player's live position or
  other players.
- Quest data comes from two places on the user's own PC (user, 2026-12-05: "사이트 자료 + 한글 패치 파일 + 내피씨이렇게"):
  the program downloads hungermap.app's page at run time (and, user 2026-12-06 "위키 + 앱 함께", hungermap.wiki's map
  JSON and map tiles for the map window, with hungermap.app kept for item drop chances), and reads Korean text from the Korean patch's own `_P.pak`
  in the game's Paks folder, read only. Never open the game's own paks (`Hunger-Windows*`), never write in the game
  folder. The user can also add quests with `learn` and `mark`. No site data, patch text, map picture, quest file or
  config goes into git; tests use made-up data in the same format.
- The source and the Windows build are public on GitHub at the user's word (2026-12-05: "깃헙 저장소만들고(이건
  퍼블릭으로만들어도됨)"). Before every push, check that no personal data is in files or commit metadata: commits use the
  GitHub noreply address, never a personal email, and no account names of other services. Quest data, map pictures,
  config and screenshots stay out of the repository. Do not contact the game's developer without the user's word.
- Map-site data is datamined from the game files (hungermap.app says so; hungermap.wiki says its maps are made from
  game textures) and has no licence; the game's EULA 4.2.1
  bans reverse engineering. That is why it is only fetched on the user's PC and never stored in the repository.

## Code

No comments in code. Matching logic stays free of Qt and OCR imports and has tests (`python -m unittest discover -s
tests` in `.venv`). Anything not run on Windows is reported as not run.
