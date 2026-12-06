---
id: 2026-12-06-add-a-hungermap-style-map-window-opened-by-a-hotkey
title: "Add a hungermap-style map window opened by a hotkey"
task: "M3"
model: "Opus 5.5"
review: "Codex read-only, three rounds; twelve findings fixed, last round none"
concerns: "hotkey and map window not yet run on the game PC; Ctrl+M may clash with a game key (configurable as map_hotkey); dungeon floor maps not drawn, dungeon markers shown in surface coordinates as on the wiki; no search box yet"
keywords: "map window hotkey RegisterHotKey layers clusters wiki tiles tracked quest"
---

The user wants hungermap as an overlay and approved the grouped-marker sample. A tray item and a Windows RegisterHotKey hotkey (Ctrl+M by default, config map_hotkey) open a frameless top-most map window on the panel's screen: wiki zoom-3 tiles, marker layers toggled in a left list and saved, an all/surface/dungeon filter, dense layers and tracked item containers grouped per 48 px cell with counts (14 px at full zoom), tracked quest spots with numbered rings, and a right list with each container's count and drop chance (per item when two items share a container). Wheel zooms at the cursor (1x-6x), dragging pans, clicking a group zooms in, Esc or X closes. OCR pauses while the map is open so the map is never read as the tracker. Zone names come from the Korean patch. Icons: Lucide 1.88.0 (ISC), licence in hunger_overlay/icons. The exe check renders the window with a new mapshot command and the release zip drops that picture. Review fixes: hotkey message kind, map vs calibrate/capture/marking states, panel toggle over the map, floor filter for tracked items, per-axis pan limits, tile cache refresh after sync, saved empty layer list, layer rows on 1280x720, per-item chances, drag across panels.
