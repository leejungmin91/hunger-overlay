---
id: 2026-12-06-lighter-game-map-capture-faster-follow-and-korean-tooltips
title: "Lighter game map capture, faster follow and Korean tooltips"
task: "P1"
model: "Opus 5.5"
review: "Codex read-only, three rounds; three findings fixed (monitor origin, GetDIBits on a selected bitmap, stale paint after sync), last round none"
concerns: "frame cost and GDI capture speed not measured on the user's PC; the Windows smoke times both capture methods; Korean names in names.py are my translations, not the patch's; not run in game"
keywords: "frame drop capture StretchBlt GetDIBits CAPTUREBLT polling tooltip korean names"
---

The user reported frame drops, markers still lagging, and English tooltips. The watcher captured the whole screen through Qt (full-size BitBlt with CAPTUREBLT) every 700 ms and every 100 ms while the map was open, and repainted a full-screen layered window each time. Now a GDI StretchBlt copies the screen straight into a 960 px bitmap, polling is 1 s while hidden and 80 ms while shown (a match is skipped while the last is still running), sub-pixel moves do not repaint, and the screen side uses 2000 ORB features (about 15 ms instead of 23 on the Mac). Tooltips: names.py gives Korean names for the wiki kinds the patch does not translate (190 of 390 were English, 10 remain and those are quest objectives shown with the Korean quest title); sync also tries the patch without the "(quest objective)" suffix, which needs one more "퀘스트 자료 받기".
