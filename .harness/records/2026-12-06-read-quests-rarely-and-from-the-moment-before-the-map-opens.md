---
id: 2026-12-06-read-quests-rarely-and-from-the-moment-before-the-map-opens
title: "Read quests rarely and from the moment before the map opens"
task: "P4"
model: "Opus 5.5"
review: "Codex read-only, two rounds; one finding fixed, last round none"
concerns: "assumes the quest tracker is on screen during play right before M is pressed; a quest change shows on the map only once the map is opened again or after the next 15-30 s read; not run in game"
keywords: "quest ocr schedule before map history tracker hidden map open"
---

The user chose to read quests only when they matter: the tracker is hidden while the game map is open, and quests only need to be current when the map opens. With the panel hidden (default) quest OCR now runs every 15 s, every 30 s once the result repeats or nothing is found, and never while the game-map overlay is shown; with the panel shown it keeps 2 s, 8 s and 5 s. While the map is closed the watcher keeps the last four captures of the quest region from its 1 s ticks (a small GDI copy); when it recognises the map it reads the earlier ones oldest to newest, ignoring frames with no quests, so the markers use the tracker as it was just before M was pressed. Review fix: a missed match on the first map frame no longer overwrites the last gameplay frame.
