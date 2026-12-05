---
id: 2026-12-05-draw-each-loot-container-as-its-own-shape-with-a-legend-unde
title: "Draw each loot container as its own shape with a legend under the map"
task: "D3"
model: "Opus 5.5"
review: "Codex read-only, three rounds; five findings fixed, last round none"
concerns: "small map is still dense; Korean container names are this tool's own wording, not the patch's"
keywords: "loot markers legend shapes container names hungermap"
---

The user said hungermap.app shows flour well. With a tracked flour quest the site draws oak barrels and flour sacks as separate icons; ours drew 571 same-coloured dots. Both containers give flour at about the same rate (52.3% vs 51.3% per container), so the gap was telling them apart, not ranking them. Each source point now carries the container kind; the map draws one shape per kind (circle, square, triangle, diamond, down-triangle, plus, star, hexagon) in the quest colour, and a legend row under the map names them. Names come from the Korean patch, else a built-in Korean table for containers and gathering spots, else English. Review fixes: non-integer kind index, legend wrap, eight shapes, legend capped at two rows and 16 kinds with +N, points of kinds left out of the legend are not drawn. Data saved by v0.3.0 shows all names joined until the user syncs again. Dropped: per-kind pictograms like the site's, unreadable at 4px on a 316px map; zoom.
