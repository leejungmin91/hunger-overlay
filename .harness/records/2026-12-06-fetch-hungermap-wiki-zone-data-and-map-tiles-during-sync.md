---
id: 2026-12-06-fetch-hungermap-wiki-zone-data-and-map-tiles-during-sync
title: "Fetch hungermap.wiki zone data and map tiles during sync"
task: "M2"
model: "Opus 5.5"
review: "Codex read-only, two rounds; five findings fixed, last round none"
concerns: "first fetch takes about a minute (192 tiles); dungeon floor markers are not found yet; webp loading in the frozen exe not checked"
keywords: "hungermap.wiki tiles zone json sync markers"
---

The user approved the map window and chose wiki and app data together. Sync now also downloads each zone's JSON from hungermap.wiki and its 64 zoom-3 tiles (2048 px) into data/wiki on the user's PC, reusing tiles already on disk. Saved per zone: kinds with Korean names from the patch, markers as [kind, x, y, floor, quests], counts. Live: 3 zones, 10,809 markers, 192 tiles, 4.3 MB, 57 s the first time. A zone that fails is listed and the others still sync. Review fixes: HTTP and save errors caught per zone, hostile JSON and out-of-range or non-finite coordinates rejected, cut tiles detected by the RIFF length and fetched again. site.json and data/wiki are now in .gitignore. Dropped for now: dungeon floor maps (tiles exist, marker source unknown) and zoom 4 tiles (768 requests).
