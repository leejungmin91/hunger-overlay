---
id: 2026-12-06-hide-the-quest-panel-by-default-and-keep-the-game-focused-under-the-map
title: "Hide the quest panel by default and keep the game focused under the map"
task: "D5"
model: "Opus 5.5"
review: "Codex read-only, one finding (smoke focus check too loose), fixed"
concerns: "not run in game; mouse wheel on a no-activate window depends on Windows delivering wheel to the window under the cursor; an exclusive-fullscreen game may still minimise when any top-most window shows"
keywords: "panel_show noactivate focus sound minimise WindowDoesNotAcceptFocus tray tooltip"
---

The user said the dark box and quest text keep showing even though the quest was read, and that opening the map with Ctrl+M silences the game as if it were minimised. The panel now paints nothing unless panel_show is set (tray "퀘스트 글자 창 보이기/숨기기"); reading continues and the tray tooltip names the tracked quests. The map window is created with WindowDoesNotAcceptFocus and WA_ShowWithoutActivating and is no longer activated, so the game stays the foreground window; Esc no longer applies and the hint bar drops it. Windows smoke now requires WS_EX_NOACTIVATE and the game to remain foreground after the map shows and after a click on it.
