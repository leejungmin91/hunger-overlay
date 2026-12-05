---
id: 2026-12-05-fill-quests-and-map-spots-from-the-map-site-and-the-korean-p
title: "Fill quests and map spots from the map site and the Korean patch on the user's PC"
task: "D1"
model: "Opus 5.5"
review: "Codex read-only, four rounds; nine findings fixed"
concerns: "not run on the real game; patch tested is the October playtest version"
keywords: "hungermap locres korean patch sync map capture"
---

User chose: site data + Korean patch file + only on their PC. hungermap.app embeds questData, PLACES (1000x1000 map
coordinates), QLOCS (step to place) and QUEST_OBJS. The Korean patch is a _P.pak holding an uncompressed Game.locres;
its entries keep the CRC32 (UTF-32LE) of the English source, so site English text finds Korean without opening the game's
own paks. With the October playtest patch: 325 of 346 quest texts, 94 of 99 names. Site coordinates land on the in-game
map picture after cropping the parchment (checked on the user's Jacques Bridge and Sarlat Farm screenshots).
Notes and marks stay in quests.json and join site quests by quest id and English step text, so a re-sync in another
language keeps them. The map picture is saved from the screen, and its title OCR picks the zone.
Dropped: reading game files directly (needs a mappings dump from the running game, banned here), and storing any site or
patch data in the repository.
