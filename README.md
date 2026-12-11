# Hunger overlay (personal, unofficial)

[한국어](README.ko.md)

A small Windows overlay for the Steam game HUNGER. It reads your tracked quests from the screen. When you open the
game's own map with **M**, it draws hungermap-style markers on top of it: extraction points, bosses, dungeon
entrances, locked doors, quest objectives and the containers that drop your quest items. Hover a marker to see what
it is. A separate large map window (**Ctrl+M**) works like hungermap.wiki, with zoom, pan and layers.

This is a personal convenience tool and is not affiliated with Good Fun Corporation. Section 4.2.5 of the game's
EULA broadly forbids using third-party programs with the game, so you use it at your own risk.

## What it does and does not touch

- It only captures the screen. It never reads or writes game memory, injects code, touches game files or automates
  play, and it does not track your position or other players.
- It registers one global hotkey with Windows (`RegisterHotKey`, default Ctrl+M) to open the large map window. It
  never reads, blocks or sends any other key. The **M** key stays with the game.
- While the markers are on the game map, it asks Windows for the cursor position so that it can show tooltips. It
  installs no input hooks.
- It runs at below-normal priority, so the game gets the CPU first.

## Install (Windows)

1. Download `HungerOverlay-windows.zip` from [Releases](../../releases) and unzip it anywhere.
2. Run `HungerOverlay\HungerOverlay.exe`. The program is not signed. If "Windows protected your PC" appears, choose
   "More info → Run anyway".
3. A yellow square appears in the tray (bottom right, possibly among the hidden icons). Right-click it for the menu.

Run the game in windowed or borderless mode. Nothing can be drawn over exclusive full screen.

## First run

1. If you play with a Korean patch, install it first. On the first start the program fetches the **quest data**
   (about a minute, about 4 MB):
   - quests, item sources and drop chances from the public pages of [hungermap.app](https://hungermap.app/);
   - map tiles and markers from [hungermap.wiki](https://hungermap.wiki/);
   - Korean names from the Korean patch file (`*_P.pak`) in the game's `Hunger\Content\Paks` folder, read only. The
     game's own files are never opened, and nothing is written in the game folder.

   Everything is saved next to the exe in `data\`. To fetch again, use **퀘스트 자료 받기** (fetch quest data).
2. In the quest journal (J), pin your quests to the tracker.
3. Use **읽을 영역과 창 자리 정하기** (set reading area) once. The screen freezes; drag around the tracker text with
   the left button, right-click where the optional quest panel should go, and press Enter.
4. **지금 읽은 글자 보기** (show what was read) shows the text it read and the quests it found.

The menu is in Korean; the table under "Tray menu" gives each item in English.

## Using it in game

- **On the game map (M):** open the map as usual. Within a second or two the overlay recognises the zone by matching
  the screen against the wiki map, and draws the markers on top. They follow when you zoom or drag, a little late,
  because they follow the captured screen. Hover a marker for a tooltip. Turn this off with **게임 지도(M) 위에
  표시**. The game shows its map only for zones whose map item you have studied.
- **Large map window (Ctrl+M):** a full-screen window like hungermap.wiki. On the left: zone tabs, a surface/dungeon
  filter and layer toggles. On the right: the tracked quests with their item sources and drop chances. Use the wheel
  to zoom, drag to pan, and click a numbered group to zoom into it. Press Ctrl+M again to close it. It never takes
  keyboard focus, so the game keeps its sound and input.
- **Quest panel:** hidden by default. **퀘스트 글자 창 보이기/숨기기** shows a small click-through panel with the
  remaining steps and your notes. While it is hidden, the program has no window over the game at all.

Nearby markers are grouped into one circle with a count. Tracked quest spots get a coloured ring with the quest's
number. Containers that drop the items you need get a coloured shape for each container type.

## How often it reads

Reading quest text (OCR) is the heaviest part, so it runs rarely:

- With the panel hidden, quests are read every 15 s, and every 30 s once the result stops changing or no quest is
  found. With the panel shown, the intervals are 2 s, 8 s and 5 s.
- Nothing is read while the markers are on the game map. When the map opens, the quest area captured in the seconds
  before is read once, so the markers match the tracker as it was just before you pressed M.
- If the quest area has not changed, the last reading is reused, with a fresh read at least every 30 s.
- OCR and map matching each run on one CPU core. Once a second the program copies a small picture of the screen.
  While that picture keeps changing (you are moving), it is compared with the map only every third time; once it
  stands still, it is compared at once.
- Every minute the program adds one line to `data\load.log` with how long its screen copies (`capture`), map
  comparisons (`match`) and quest reads (`read`) took, and how many comparisons it skipped (`moving`). If the game
  feels slower with the overlay running, that file shows what the overlay was doing.

## Tray menu

| Menu | What it does |
| --- | --- |
| 퀘스트 글자 창 보이기/숨기기 | Show or hide the quest panel |
| 큰 지도 열기/닫기 | Open or close the large map window (also Ctrl+M) |
| 게임 지도(M) 위에 표시 | Draw markers over the game's own map (on by default) |
| 패널에 작은 지도 보이기 | Show a small map in the quest panel |
| 지금 보이는 퀘스트 등록 | Read the tracker and add a quest that is missing from the data |
| 지금 읽은 글자 보기 | Show the text read and the quests found (for checking) |
| 읽을 영역과 창 자리 정하기 | Set the reading area and the panel position |
| 퀘스트 자료 받기 | Fetch the site data, wiki maps and Korean names again |
| 지도 화면 저장 | With the game map open, save a picture of it to `data\maps` |
| 지도 위치 찍기 | Pick a step and a map, then click its spot on the picture |
| 퀘스트 메모 고치기 | Open `data\quests.json` in Notepad to add notes (`note`) |
| 지도 그림 폴더 열기 | Open `data\maps` |
| 보여 줄 지도 | Let the panel map pick a zone itself, or choose one |
| 끝내기 | Quit |

## Settings

Settings are in `config.json` next to the exe. The main keys:

| Key | Default | Meaning |
| --- | --- | --- |
| `language` | `korean` | OCR language. Set `en` if you play in English, then fetch the data again |
| `map_hotkey` | `Ctrl+M` | Hotkey for the large map window: a letter or digit with Ctrl, Alt, Shift or Win, or F1 to F12 |
| `game_map` | `true` | Draw markers over the game's map |
| `game_map_ms`, `game_map_fast_ms` | `1000`, `80` | Milliseconds between checks for the game map while it is closed, and while following it |
| `panel_show` | `false` | Show the quest panel |
| `quest_ms` | `15000` | Quest reading interval while the panel is hidden |
| `interval_ms` | `2000` | Quest reading interval while the panel is shown |
| `ocr_threads` | `1` | CPU threads used for OCR |
| `patch_pak` | (found automatically) | Path to the Korean patch file, if it is not found automatically |

## Data and licences

Quest and map data is fetched on your own PC while the program runs and is never stored in this repository.
hungermap.app and hungermap.wiki say their data comes from the game files, and it has no licence, so neither the
repository nor the release zip contains any of it. The icons are [Lucide](https://lucide.dev/) (ISC licence, see
`hunger_overlay/icons/LICENSE-lucide.txt`). Korean names for markers that the patch does not translate are this
project's own translations (`hunger_overlay/names.py`).

## Running from source

With Python 3.12, run `pip install -r requirements.txt`, then `python -m hunger_overlay` for the tray app. Other
commands: `read` and `learn` `[--image FILE --whole --out FILE]`, `calibrate`, `sync`, `mapshot --out FILE`, and
`mark "<quest>" <step number> <map name>`.

Checks: `python -m unittest discover -s tests`. The Windows build and the Windows checks (screen capture, OCR,
click-through windows, focus, hotkey) run in GitHub Actions (`windows`).
