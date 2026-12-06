---
id: 2026-12-06-keep-the-small-panel-to-the-size-of-its-text
title: "Keep the small panel to the size of its text"
task: "D4"
model: "Opus 5.5"
review: "Codex read-only, one round, no findings"
concerns: "not run on Windows or in game; panel no longer shows the last quest once the quest window is closed (only the big map keeps it)"
keywords: "panel background compact chip mini map panel_map last quest"
---

The user said the bottom-right panel covers too much of the screen. The panel window was 340x480 and painted a dark box over all of it even when it only said that it was looking for the quest window. Now the dark background covers only the lines it shows, the waiting state is a small chip at the top right, and the mini map in the panel is off by default (new config key panel_map, tray item "패널에 작은 지도 보이기"; a new key so configs that already saved map_size still turn it off). The big map window now gets the last recognised quests, so opening it with the quest log closed still shows the quest spots. Tests: background height with and without a quest, and the big map receiving the last quests; both fail when the defect is put back.
