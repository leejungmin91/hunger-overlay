---
id: 2026-12-05-run-from-a-tray-menu-and-build-a-windows-exe-with-a-windows
title: "Run from a tray menu and build a Windows exe with a Windows check"
task: "U1"
model: "Opus 5.5"
review: "Codex read-only, two rounds; eight findings fixed"
concerns: "not run on a real game screen"
keywords: "tray pyinstaller windows actions exe click-through"
---

The user asked to make the overlay usable in the game and to publish it. Without a terminal, everything is now in the tray
menu: region, learn, read check, map spot, notes in Notepad, map folder. Left click on the icon toggles the panel.
Data and config sit next to the exe when frozen. A GitHub Actions Windows job runs the unit tests, draws a tracker on the
real Windows desktop, captures it, reads it, checks the panel is topmost and click-through by hit test, builds the exe with
PyInstaller, runs its learn and read with both OCR models, and packs the zip; a v* tag makes a release.
Review fixes: map spots are written into the current file by step text, bad JSON no longer kills the app, closing the
region window resumes reading, models are fetched before packing, exit codes and the hit test are checked.
Dropped: a global hotkey, because the project rules forbid hooking input.
