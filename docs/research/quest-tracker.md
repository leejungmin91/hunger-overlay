# Quest tracker layout and first OCR measurement (2026-12-04)

## Evidence

- One English expedition screenshot with five pinned quests, 924x677, cropped and recompressed by the site:
  https://www.whisperofthehouse.com/hunger/quests (`hunger-expedition-quest-tracker.webp`). The page is a fan guide.
  The image is not copied into this repository.
- Guides say quests are pinned from the journal (J), at most five: the same page and
  https://hungerguide.de/en/einsteiger-guide/. The journal screenshot shows "Quest Pinned to Tracker (1/5)".
- The official Steam store lists English only and has no screenshot that shows the tracker.

## Layout seen

- The tracker is at the right edge, right-aligned, with no background box.
- Each quest is an italic lower-case name with a line under it, then one row per objective.
- Several objectives of one quest are shown together (four watchtowers). They are not a sequence.
- Amounts read "Find 3x Thin Mead." No "n/m" counter is visible in this picture.
- Row centre distance in picture pixels: objective to objective 16.8 to 17.4, name to first objective 19.8 to 20.2,
  last objective to next quest name 30.8 to 31.4. The wide gap separates quests.

## OCR result on that picture (tracker area only, 15 text rows)

| Model | Scale | Mean row similarity | Exact rows | Lowest row | Quests found |
| --- | --- | --- | --- | --- | --- |
| korean | 1x | 0.962 | 8/15 | 0.82 | 5/5 |
| korean | 2x | 0.948 | 6/15 | 0.82 | 5/5 |
| korean | 3x | 0.947 | 6/15 | 0.76 | 5/5 |
| en | 1x | 0.987 | 11/15 | 0.91 | 5/5 |
| en | 2x | 0.984 | 10/15 | 0.94 | 5/5 |
| en | 3x | 0.985 | 10/15 | 0.91 | 5/5 |

Similarity is `match.similarity` against a hand transcription. Enlarging the picture did not help. The quest list for
matching was that same transcription, so this does not measure confusion with other quests.

## Where the code did not fit before S2

1. `learn` (`__main__.py`) stores the first row as the name and all other rows as objectives. On this picture it would
   store one quest, "last embers", with 14 objectives.
2. `match.find_all` returns one objective per quest, so three of the four watchtowers are never shown.
3. `Panel.paintEvent` (`app.py`) shows the first quest and `results[1:4]`, so the fifth pinned quest is dropped.
4. Rows below an unregistered quest name are added to the quest above. No wrong objective appeared on this picture, but
   nothing prevents it when the texts are alike.
5. The default panel position is the lower right, where the weapon and ammunition display is. Overlap is likely, not
   measured, because the crop hides the full-screen coordinates.

## Done line for S2

- OCR rows keep their vertical position, and a pure function without Qt or OCR imports splits them into quest blocks by
  the gap relative to the typical row distance, not by fixed pixels.
- Matching works per block: an unregistered block never gives its rows to another quest.
- `learn` adds each unknown block as its own quest and skips known ones.
- A result holds every open objective that was read, and the panel can show all five quests.
- Tests use row positions with the distances above, at two scales, and include an unregistered quest between two
  registered ones. Each new test fails on the old code.

## Known limits after S2

- When OCR misses a row inside a quest that is not registered yet, `learn` stores the rest as a second quest. A
  registered quest is put back together by `match.rejoin`. Check the `learn` output and correct `data/quests.json`.
- `learn` stores what OCR read, so a misread name ("alongthe wascbtowers") stays until it is corrected by hand.

## Unknown

- The Korean patch font, row distances and wrapping of long rows. A wrapped row may look like a new objective.
- Whether a finished objective disappears, is struck through or changes colour.
- The tracker's position on a full 16:9 frame, so the default `region` stays until the user's screenshot arrives.
