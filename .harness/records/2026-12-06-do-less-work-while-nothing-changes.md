---
id: 2026-12-06-do-less-work-while-nothing-changes
title: "Do less work while nothing changes"
task: "P2"
model: "Opus 5.5"
review: "Codex read-only, three rounds; seven findings fixed (first design dropped), last round none"
concerns: "quest progress changes show up to 8 s late while the quest is steady; frame cost still not measured on the user's PC; not run in game"
keywords: "ocr interval steady idle pause overlay still frame skip performance"
---

The user asked that nothing be reloaded or redrawn while the quest and the map do not change. Measured on the Mac: quest OCR costs about 280 ms per read, the overlay paint about 1 ms, a map match about 15 ms. Quest reading now runs every 2 s only while things change: after the same result three times it reads every 8 s, after three empty reads every 5 s, and it pauses while the game-map overlay is shown. The quest region is captured through GDI like the map. While the overlay shows a fresh match and the screen is still, matching is skipped and only the quest results are refreshed. A first version also skipped OCR when the quest region looked unchanged; review showed that misses small progress changes such as 1/3 to 2/3 and leaves cleared quests stuck, so it was dropped.
