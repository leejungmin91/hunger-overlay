---
id: 2026-12-06-draw-the-markers-over-the-games-own-map
title: "Draw the markers over the game's own map"
task: "M7"
model: "Opus 5.5"
review: "Codex read-only, three rounds; three findings fixed, last round none"
concerns: "never matched against a real in-game map capture; the in-game map may differ from the wiki texture (fog, frame, icons, colour); full-screen capture every 700 ms adds CPU load; exclusion from capture needs Windows 10 2004 or later"
keywords: "game map overlay ORB affine opencv click-through WDA_EXCLUDEFROMCAPTURE M key"
---

The user wants the markers on the game's own map opened with M, not in a separate window. M stays with the game; nothing registers or reads it. Every 700 ms the app captures the screen, scales it to 960 px wide and matches it with OpenCV ORB against the three wiki zone images built from the cached tiles (similarity transform with RANSAC; rejects rotation, small maps and weak matches). On a match a full-screen click-through window that never takes focus draws extraction, boss, dungeon entrance, locked door and quest markers plus the tracked quest spots at the matched positions; it hides after two misses, pauses for the big map, calibration and capture, is excluded from screen capture on Windows so it does not feed back into matching, and can be turned off from the tray. Synthetic checks: wiki Sarlat screen matched with 944 inliers in 47 ms; test textures place points within 3 px; blank and unrelated screens are rejected. Review fixes: a pending match no longer shows the overlay after the tray option is turned off, hit regions are reset per paint, and the overlay hides as soon as the big map opens.
