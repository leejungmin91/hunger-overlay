---
id: 2026-12-11-keep-no-window-over-the-game-and-skip-matching-while-the-screen-moves
title: "Keep no window over the game and skip matching while the screen moves"
task: "P5"
model: "Fable 5.2"
review: "Codex read-only (leejungmin03), one round; one note on idle minutes writing no log line, kept by design"
concerns: "the cause of the user's frame drop is not measured; the hidden panel window forcing desktop composition is a known mechanism, not confirmed on the user's PC; the game map can now take up to two seconds to be recognised, three if the map itself keeps changing; not run in game"
keywords: "fps frame drop hidden panel window topmost layered independent flip opencv threads moving frame skip load.log timing"
---

The user still saw frame drops on v0.6.5. Three costs remained while playing. The quest panel was only left unpainted when hidden, so a transparent topmost window stayed over the game; it is now really hidden unless `panel_show` is on. OpenCV used every core for each one-second map comparison; it now uses one thread. Every tick compared the screen with the map even while the picture kept changing; with the overlay hidden, a tick whose thumbnail differs from the previous one is now compared only every third time, and a still screen is compared at once. Because none of this can be measured from the Mac, the program now writes one line a minute to `data/load.log` with the count, average and maximum time of screen copies, map comparisons and quest reads, and the number of skipped comparisons.
