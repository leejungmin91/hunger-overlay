---
id: 2026-12-04-split-the-tracker-into-quests-by-row-gap-and-show-every-open
title: "Split the tracker into quests by row gap and show every open step"
task: "S2"
model: "Opus 5.5"
review: "Codex read-only, two rounds; two P2 findings fixed, the last one-line fix was not re-reviewed"
concerns: "Korean screen and Windows not run"
keywords: "ocr quest tracker row gap learn panel"
---

The game pins up to five quests at the right edge and shows all open steps at once. The old code kept one step per quest,
showed four quests, and `learn` stored the whole tracker as one quest.
Rows now keep their vertical position. `match.split` cuts where a gap exceeds 1.35 times the lower-quartile gap, so it
does not depend on resolution. The first row of a block is the name; other rows never start a quest.
`match.rejoin` puts a block back when OCR missed a row and its first row is a step of the registered quest above.
The panel lists all quests and steps, numbers the steps on the map, and counts hidden steps when room runs out.
Dropped: finding names anywhere in a flat list, because an unregistered quest then gave its steps to the one above.
Limit: a missed row inside an unregistered quest still makes `learn` store two quests.
