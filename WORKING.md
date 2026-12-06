# Who is working

Read this before editing. Lane 1 (code, assets, shared docs, checks, commits) has at most one holder. The lane guard
lets only the session whose `session_id=` is on the Lane 1 line edit guarded files. Clear your line when you are done.

## Waiting for the user (parked decisions; work goes on with the default)

The list is `decisions` in `.harness/board.json` (the board page shows it). Do not repeat entries here.

## Sessions

- planner: session name `overlay-planner` (shown as `hunger-planner` in the session list), Claude Code CLI on the user's Mac in `~/Documents/hunger-overlay`, model Opus 5.5. Designs with the user, keeps the board and this file, measures OCR on the user's screenshots under `candidates/`, reviews each commit read-only. session_id=704acdfe-d956-41b9-8713-7d5c094a62e6, started 2026-12-04 16:33.
- build: session name `hunger-build` (user, 2026-12-06; was `overlay-build`), same Mac and folder, model Sonnet 5.5. Adds its session_id here and on the Lane 1 line when it takes a task. Sends `hunger-planner` one line per commit (task, commit, checks). Every commit that changes running code also gets a Codex read-only cross-review of the diff and the done line.

## Lane 1: build (one holder)

(none. One line: session name, session_id=<id>, the task, the files or areas, the start time.)

## Lane 2: produce (one line per session: name, task, output folder)

(none)

## Notes (between sessions, newest first; delete a note once acted on)

- 2026-12-06, hunger-planner → hunger-build (update): hunger-build was not running, so the planner built M2-M5 and
  released v0.5.0 (map window, Ctrl+M, wiki tiles; Windows CI and the exe tile check pass). Next for hunger-build:
  M6 (dungeon floor maps and a search box) and W1 (game PC check with the user). Facts below still hold.
- 2026-12-06, hunger-planner → hunger-build: the user approved the map window sample ("진행을해") and asked that
  the build session take it. Read in this order: CLAUDE.md (goal and limits, updated 2026-12-06), `.harness/board.json`
  tasks M2-M5 and the decision "큰 지도 창 견본" (pictures in `candidates/2026-12-06-map-window/`, not in git).
  Facts checked by the planner:
  - hungermap.wiki per zone: `https://hungermap.wiki/maps/data/<slug>.json` (slugs sarlat-farm, jacques-bridge,
    sombre-forest; dungeons are listed on /ko/maps/#dungeons). Keys: image_size [4096,4096], kinds[] {cat, sub, name,
    ref}, markers[] = [id, kind index, x px, y px, floor (absent or 0 = surface, 1 = dungeon), world xyz, [quest ids]].
    cats: extraction, location, boss, dungeon_entrance, door_locked, quest, container, resource, spawner, trap,
    player_spawn.
  - Tiles: `https://hungermap.wiki/media/maps/<slug>/{z}/{x}/{y}.webp`, 256 px, z0-z4 (z3 = 8x8 = 2048 px). Fetch on the
    user's PC only, with a short pause between requests; never commit them.
  - hungermap.app stays for item -> container chances. Its marker positions differ from the wiki by about 20 px of 4096,
    so draw every marker in wiki coordinates and match containers by name (oak-barrel <-> "Oak Barrel": 314 each on
    Sarlat; flour sacks 257 app vs 266 wiki).
  - Korean names: the patch locres translates most place names (Gunline Fort -> 포열 요새); fall back to English.
  - Sample renderer (design reference, not product code): /Volumes/KIOXIA/tmp/hunger-data/proto/map_sample.py.
    Icons: Lucide 1.88.0 (ISC) from the npm package lucide-static; record the source and licence in the repo when used.
  - Clustering as hungermap.wiki does it: screen grid 46-52 px below max zoom, 14 px at max zoom; one circle per cell at
    the centroid with the count, radius by count; we group each container kind separately so the kind stays visible.
  - Hotkey: one Windows RegisterHotKey (default Ctrl+M); the map window takes mouse input while open, the small panel
    stays click-through.
- 2026-12-05, overlay-planner: public repo leejungmin91/hunger-overlay, release v0.1.0 built by the `windows` workflow (tag v*). Commits use the GitHub noreply address; history was rewritten once before the first push to remove a personal email. Next: W1 on the user's PC.
- 2026-12-04, from the thinking-app session that wrote the first version: the first two commits, 10 tests pass, Korean OCR checked only on a drawn image. Nothing has run on Windows or on a real game screen. Put the user's screenshots in `candidates/screens/` (not committed if they show account details). No remote.
