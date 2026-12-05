---
id: 2026-12-05-show-where-quest-items-drop-as-small-dots-on-the-map
title: "Show where quest items drop as small dots on the map"
task: "D2"
model: "Opus 5.5"
review: "Codex read-only, one round; one finding fixed"
concerns: "dense dots on busy items; container names stay English"
keywords: "loot markers flour sources map dots"
---

The user pointed out the site shows where flour comes from, and I had said it was not possible. The site's lootData gives
item -> container family with the chance per container, and markerData gives every container's position.
For each step item: families with at least 20% per container (else the best one at 10% or more), no enemies, plus
gathering nodes from NODE_FOR. Live: 49 items, flour from oak barrels and flour sacks (571 points on Sarlat Farm).
Points are drawn as small dots in the quest's colour; the numbered badge uses the same colour and number.
Automatic map choice counts a quest's own zones first; a map chosen in the menu always wins (review finding).
Dropped: listing every container with a 1% chance, which would cover the whole map.
