---
id: 2026-12-06-follow-the-game-map-faster-and-show-marker-tooltips
title: "Follow the game map faster and show marker tooltips"
task: "M8"
model: "Opus 5.5"
review: "Codex read-only, five rounds; five findings fixed, last round none"
concerns: "still about 100-150 ms behind while dragging; strong zoom on the game map may lose the match because the reference is 1024 px; many kind names stay English where the patch has no text; not run in game"
keywords: "game map overlay lag polling tooltip hover cursor GetCursorPos"
---

The user saw the markers lag when zooming or dragging the game map and asked for tooltips on hover. While the overlay is shown the watcher now polls every 100 ms (700 ms otherwise), tries the zone already shown first (23 ms instead of 47 ms on the Mac) and hides after three misses. Markers collect hover targets while drawing; the overlay asks Windows for the cursor position every 50 ms while it is shown (no hooks; recorded in CLAUDE.md with the user's words), and the big map uses mouse moves. Tooltips give the kind in Korean where known, the quests a wiki quest marker belongs to, counts by kind for groups, the tracked quest's objectives for its spots, and items with drop chances for tracked containers. Review fixes: chances were multiplied by 100, ties picked the generic container, stale tips after a zone switch, tips for markers hidden behind panels or clipped at the edge, and a stale hover point while dragging.
