import json
import struct
import tempfile
import unittest
from pathlib import Path

import numpy

from hunger_overlay import locres, mapimage, match, site, steam, store, sync, wiki

real_get = wiki.get


def offline(url, timeout=60):
    raise OSError("offline in tests")


def setUpModule():
    wiki.get = offline


def tearDownModule():
    wiki.get = real_get


def text(value):
    raw = (value + "\x00").encode("utf-16-le")
    return struct.pack("<i", -(len(raw) // 2)) + raw


def fake_locres(pairs):
    strings = [korean for _, korean in pairs]
    keys = b"".join(
        struct.pack("<I", 0) + text(f"K{index}") + struct.pack("<Ii", locres.source_hash(english), index)
        for index, (english, _) in enumerate(pairs)
    )
    body = struct.pack("<I", len(pairs)) + struct.pack("<I", 1) + struct.pack("<I", 0) + text("Game")
    body += struct.pack("<I", len(pairs)) + keys
    head_size = len(locres.MAGIC) + 1 + 8
    table = struct.pack("<i", len(strings)) + b"".join(text(s) + struct.pack("<i", 1) for s in strings)
    return locres.MAGIC + struct.pack("<Bq", 3, head_size + len(body)) + body + table


LOOT = {"families": [{"id": "flour-sack", "name": "Flour sack", "kind": "container"}, {"id": "oak-barrel", "name": "Oak barrel", "kind": "container"},
                     {"id": "chest", "name": "Chest", "kind": "container"}, {"id": "bloater", "name": "Bloater", "kind": "enemy"}],
        "items": {"flour": [["oak-barrel", 21.9, 52.3], ["flour-sack", 38.1, 51.3], ["chest", 1.4, 3.6], ["bloater", 90, 90]],
                  "rare-thing": [["chest", 5.0, 12.0], ["oak-barrel", 1.0, 2.0]], "junk": [["chest", 1.0, 3.0]], "cotton": []}}
MARKERS = {"sarlat": [["flour-sack", 100.0, 200.0], ["oak-barrel", 300.0, 400.0], ["chest", 500.0, 500.0], ["bloater", 1.0, 1.0], ["cotton-plant", 9.0, 9.0]],
           "jacques": [["flour-sack", 700.0, 800.0]]}
QUESTS = {"quests": [
    {"id": "Quest.Eloise.Q06", "n": "Mapping The Front", "g": "Eloise", "maps": ["sarlat"],
     "o": [{"t": "Locate the Gunline Fort."}, {"t": "Inspect the Tactical Map."}]},
    {"id": "Quest.Piro.Q05", "n": "Spring Water", "g": "Piro", "maps": [],
     "o": [{"t": "Draw water from the spring. "}]},
    {"id": "Quest.Eloise.Q04", "n": "Making Dough", "g": "Eloise", "maps": ["sarlat"],
     "o": [{"t": "Find 20x Flour.", "i": [["flour", 20, "Flour"], ["rare-thing", 1, "R"], ["junk", 1, "J"], ["cotton", 1, "C"]]}]},
]}
HTML = (
    '<script id="questData" type="application/json">%s</script>\n'
    '<script id="lootData" type="application/json">%s</script>\n<script id="markerData" type="application/json">%s</script>\n<script>\n'
    'const NODE_FOR={"copper-ore":["copper"],\n  cotton:["cotton-plant","cotton-basket"]};\n'
    'const ZONES = [\n  { id:"jacques", name:"Jacques Bridge", seed:1 },\n  { id:"sarlat",  name:"Sarlat Farm", seed:2 },\n];\n'
    'const PLACES = {"sarlat": [["Gunline Fort", "Medium", 282.4, 317.5]], "jacques": [["Gunline Fort", "Easy", 10.0, 10.0]]};\n'
    'const QLOCS = {"Quest.Eloise.Q06": [[0, "Gunline Fort"]], "Quest.Gone.Q01": [[9, "Nowhere"]]}; const NPCQ = {"x": 1};\n'
    'const QUEST_OBJS = {"jacques": [[500.0, 250.0, "Quest.Piro.Q05", "Spring water sample"]]};\n</script>'
) % (json.dumps(QUESTS), json.dumps(LOOT), json.dumps(MARKERS))
KOREAN = [("Mapping The Front", "전선 지도 작성"), ("Locate the Gunline Fort.", "포열 요새 찾기"), ("Draw water from the spring.", "샘물 뜨기")]


class WikiNamesTest(unittest.TestCase):
    def test_quest_objective_markers_get_the_korean_quest_title(self):
        import json
        import tempfile

        zone = {"kinds": [{"cat": "quest", "name": "Mapping The Front (quest objective)"}, {"cat": "boss", "name": "Miniboss"}], "markers": [[1, 0, 10, 10], [2, 1, 20, 20]]}
        tile = b"RIFF" + (4).to_bytes(4, "little") + b"WEBP"

        def fetch(url, timeout=60):
            return json.dumps(zone).encode() if url.endswith(".json") else tile

        old = store.DATA
        with tempfile.TemporaryDirectory() as folder:
            store.DATA = Path(folder)
            try:
                done = sync.maps({"wiki_pause": 0}, locres.table(fake_locres(KOREAN)), fetch)
                self.assertEqual(done["failed"], {})
                kinds = store.wiki_zone("sarlat")["kinds"]
                self.assertEqual([k["name"] for k in kinds], ["전선 지도 작성", "Miniboss"])
            finally:
                store.DATA = old


class LocresTest(unittest.TestCase):
    def test_reads_korean_by_english_source_hash_inside_a_pak(self):
        found = locres.table(b"\x00" * 53 + fake_locres(KOREAN) + b"\xff" * 20)
        self.assertEqual(locres.translate("Locate the Gunline Fort.", found), "포열 요새 찾기")
        self.assertEqual(locres.translate("Draw water from the spring. ", found), "샘물 뜨기")
        self.assertIsNone(locres.translate("Unknown line", found))

    def test_no_table_without_magic(self):
        self.assertEqual(locres.table(b"plain bytes"), {})


class SiteTest(unittest.TestCase):
    def setUp(self):
        self.parsed = site.parse(HTML)

    def test_parse_reads_quests_places_links_objects_and_zones(self):
        self.assertEqual(len(self.parsed["quests"]), 3)
        self.assertEqual(self.parsed["nodes"], {"copper-ore": ["copper"], "cotton": ["cotton-plant", "cotton-basket"]})
        self.assertEqual(self.parsed["zones"], {"jacques": "Jacques Bridge", "sarlat": "Sarlat Farm"})
        self.assertIn("Gunline Fort", json.dumps(self.parsed["places"]))

    def test_build_translates_and_places_spots_on_the_quest_maps_only(self):
        data = site.build(self.parsed, locres.table(fake_locres(KOREAN)))
        front, spring, dough = data["quests"]
        self.assertEqual(front["name"], "전선 지도 작성")
        self.assertEqual(front["name_en"], "Mapping The Front")
        self.assertEqual(front["objectives"][0]["text"], "포열 요새 찾기")
        self.assertEqual(front["objectives"][1]["text"], "Inspect the Tactical Map.")
        self.assertEqual(front["objectives"][0]["spots"], [{"map": "sarlat", "x": 0.2824, "y": 0.3175, "label": "Gunline Fort"}])
        self.assertEqual(spring["spots"], [{"map": "jacques", "x": 0.5, "y": 0.25, "label": "Spring water sample"}])
        self.assertEqual((data["translated"], data["texts"]), (3, 7))
        self.assertEqual(dough["objectives"][0]["items"], ["flour", "rare-thing", "cotton"])
        flour = data["sources"]["flour"]
        self.assertEqual(flour["from"], ["참나무 통", "밀가루 포대"])
        self.assertEqual(flour["en"], ["Oak barrel", "Flour sack"])
        self.assertEqual(flour["chance"], [52.3, 51.3])
        self.assertEqual(flour["item"], "Flour")
        self.assertEqual(data["sources"]["cotton"]["chance"], [None])
        self.assertEqual(flour["points"], {"sarlat": [[0.1, 0.2, 1], [0.3, 0.4, 0]], "jacques": [[0.7, 0.8, 1]]})
        self.assertEqual(data["sources"]["rare-thing"]["from"], ["궤짝"])
        self.assertEqual(data["sources"]["cotton"]["from"], ["목화"])
        self.assertEqual(site.name("mystery-node", {}, str.strip), "Mystery node")
        self.assertEqual(data["sources"]["cotton"]["points"], {"sarlat": [[0.009, 0.009, 0]]})
        patched = site.build(site.parse(HTML), locres.table(fake_locres([("Flour sack", "밀가루 자루")])))
        self.assertEqual(patched["sources"]["flour"]["from"], ["참나무 통", "밀가루 자루"])
        self.assertNotIn("junk", data["sources"])

    def test_page_without_quests_is_an_error(self):
        with self.assertRaises(ValueError):
            site.parse("<html></html>")


class MergeTest(unittest.TestCase):
    def test_own_notes_and_marks_join_site_quests_and_own_extra_quests_stay(self):
        built = site.build(site.parse(HTML), locres.table(fake_locres(KOREAN)))["quests"]
        own = [
            {"name": "전선 지도 작성", "objectives": [{"text": "Inspect the Tactical Map.", "note": "책상 위", "map": "sarlat", "x": 0.5, "y": 0.5}]},
            {"name": "my own quest", "objectives": [{"text": "step"}]},
        ]
        merged = store.merge(built, own)
        self.assertEqual([q["name"] for q in merged], ["전선 지도 작성", "Spring Water", "Making Dough", "my own quest"])
        self.assertEqual(merged[0]["objectives"][1]["note"], "책상 위")
        self.assertEqual(merged[0]["objectives"][1]["x"], 0.5)
        self.assertEqual(merged[0]["objectives"][0]["note"], "")

    def test_notes_and_marks_survive_a_resync_in_another_language(self):
        korean = site.build(site.parse(HTML), locres.table(fake_locres(KOREAN)))["quests"]
        own = [store.skeleton(korean[0])]
        own[0]["objectives"][0].update(note="성벽 옆", map="sarlat", x=0.3, y=0.4)
        english = store.merge(site.build(site.parse(HTML))["quests"], own)
        self.assertEqual([q["name"] for q in english], ["Mapping The Front", "Spring Water", "Making Dough"])
        self.assertEqual(english[0]["objectives"][0]["note"], "성벽 옆")
        self.assertEqual(english[0]["objectives"][0]["x"], 0.3)

    def test_spots_and_map_choice(self):
        built = site.build(site.parse(HTML))["quests"]
        found = match.find_all([["Mapping The Front", "Locate the Gunline Fort."], ["Spring Water", "Draw water from the spring."]], built)
        self.assertEqual([len(match.spots(r)) for r in found], [1, 1])
        self.assertEqual(match.choose_map(found), "sarlat")
        self.assertEqual(match.choose_map(found, "jacques"), "jacques")
        self.assertEqual(match.choose_map(found, "sombre"), "sarlat")
        self.assertEqual(match.choose_map([]), "")
        data = site.build(site.parse(HTML))
        dough = match.find_all([["Making Dough", "Find 20x Flour."]], data["quests"])
        self.assertEqual(match.choose_map(dough), "")
        self.assertEqual(match.choose_map(dough, "", data["sources"]), "sarlat")
        self.assertEqual(match.choose_map(dough, "jacques", data["sources"]), "jacques")
        self.assertEqual(match.finds(dough[0], data["sources"], "jacques"), [("밀가루 포대", 0.7, 0.8)])
        self.assertEqual(match.finds(dough[0], data["sources"], "sarlat")[:2], [("밀가루 포대", 0.1, 0.2), ("참나무 통", 0.3, 0.4)])
        older = {"flour": {"from": ["Oak barrel", "Flour sack"], "points": {"sarlat": [[0.5, 0.5], [0.6, 0.6, 7], [0.7, 0.7, 0.0], [0.8, 0.8, None], [0.9, 0.9, "1"], [0.1, 0.1, True]]}}}
        self.assertEqual({name for name, _, _ in match.finds(dough[0], older, "sarlat")}, {"Oak barrel, Flour sack"})


class StoreSiteTest(unittest.TestCase):
    def test_sync_with_a_patch_file_then_mark_and_note_a_site_quest(self):
        old = store.DATA
        with tempfile.TemporaryDirectory() as folder:
            store.DATA = Path(folder)
            try:
                pak = Path(folder) / "Korean_P.pak"
                pak.write_bytes(b"\x00" * 10 + fake_locres(KOREAN))
                data = sync.run({"patch_pak": str(pak)}, HTML)
                self.assertEqual(data["patch"], str(pak))
                self.assertIn("한글 3/7줄", sync.summary(data))
                names = [q["name"] for q in store.load_quests()]
                self.assertEqual(names, ["전선 지도 작성", "Spring Water", "Making Dough"])
                self.assertTrue(store.set_spot("전선 지도 작성", "Inspect the Tactical Map.", "sarlat", 0.1, 0.2))
                self.assertEqual(store.ensure_own({"Spring Water", "전선 지도 작성"}), 1)
                merged = store.load_quests()
                self.assertEqual(merged[0]["objectives"][1]["map"], "sarlat")
                self.assertEqual(len(merged), 3)
                english = sync.run({"patch_pak": str(pak), "language": "en"}, HTML)
                self.assertEqual(english["quests"][0]["name"], "Mapping The Front")
            finally:
                store.DATA = old


class LanguageSwitchTest(unittest.TestCase):
    def test_writers_reuse_the_saved_quest_after_a_language_change(self):
        old = store.DATA
        with tempfile.TemporaryDirectory() as folder:
            store.DATA = Path(folder)
            try:
                pak = Path(folder) / "Korean_P.pak"
                pak.write_bytes(fake_locres(KOREAN))
                sync.run({"patch_pak": str(pak)}, HTML)
                self.assertEqual(store.ensure_own({"전선 지도 작성", "Spring Water"}), 2)
                own = store.own_quests()
                own[0]["objectives"][0]["note"] = "성벽 옆"
                store.save_quests(own)
                sync.run({"language": "en"}, HTML)
                self.assertEqual(store.ensure_own({"Mapping The Front", "Spring Water"}), 0)
                self.assertTrue(store.set_spot("Spring Water", "Draw water from the spring.", "jacques", 0.1, 0.2))
                self.assertTrue(store.set_spot("Mapping The Front", "Locate the Gunline Fort.", "sarlat", 0.3, 0.4))
                self.assertEqual(len(store.own_quests()), 2)
                merged = {q["name"]: q for q in store.load_quests()}
                self.assertEqual(list(merged), ["Mapping The Front", "Spring Water", "Making Dough"])
                self.assertEqual(merged["Mapping The Front"]["objectives"][0]["note"], "성벽 옆")
                self.assertEqual(merged["Mapping The Front"]["objectives"][0]["x"], 0.3)
                self.assertEqual(merged["Spring Water"]["objectives"][0]["map"], "jacques")
            finally:
                store.DATA = old


class RegisteredInEnglishTest(unittest.TestCase):
    def test_mark_a_quest_registered_from_an_english_screen_after_a_korean_sync(self):
        old = store.DATA
        with tempfile.TemporaryDirectory() as folder:
            store.DATA = Path(folder)
            try:
                store.save_quests([{"name": "Spring Water", "objectives": [{"text": "Draw water from the spring."}]}])
                pak = Path(folder) / "Korean_P.pak"
                pak.write_bytes(fake_locres(KOREAN))
                sync.run({"patch_pak": str(pak)}, HTML)
                self.assertTrue(store.set_spot("Spring Water", "샘물 뜨기", "jacques", 0.1, 0.2))
                self.assertEqual(store.own_quests()[0]["objectives"][0]["map"], "jacques")
            finally:
                store.DATA = old


class GuardTest(unittest.TestCase):
    def test_the_games_own_pak_is_never_opened_even_when_named_in_the_config(self):
        with tempfile.TemporaryDirectory() as folder:
            pak = Path(folder) / "Hunger-Windows.pak"
            pak.write_bytes(fake_locres(KOREAN))
            self.assertEqual(sync.korean_table({"patch_pak": str(pak)}), ({}, None))
            patch = Path(folder) / "Korean_P.pak"
            patch.write_bytes(fake_locres(KOREAN))
            self.assertEqual(sync.korean_table({"patch_pak": str(patch)})[1], patch)


class SteamTest(unittest.TestCase):
    def test_finds_the_game_in_a_second_library_and_only_patch_paks(self):
        with tempfile.TemporaryDirectory() as folder:
            root, other = Path(folder) / "Steam", Path(folder) / "Games"
            (root / "steamapps").mkdir(parents=True)
            escaped = str(other).replace("\\", "\\\\")
            (root / "steamapps" / "libraryfolders.vdf").write_text('"libraryfolders"\n{\n "1"\n {\n  "path"  "%s"\n }\n}\n' % escaped)
            (other / "steamapps").mkdir(parents=True)
            (other / "steamapps" / "appmanifest_1752080.acf").write_text('"AppState"\n{\n "installdir"  "HUNGER"\n}\n')
            paks = other / "steamapps" / "common" / "HUNGER" / "Hunger" / "Content" / "Paks"
            paks.mkdir(parents=True)
            for name in ("Hunger-Windows.pak", "Hunger-Windows_0_P.pak", "Hunger-Korean-UI-001_P.pak"):
                (paks / name).write_bytes(b"x")
            games = steam.game_dirs([root])
            self.assertEqual(games, [other / "steamapps" / "common" / "HUNGER"])
            self.assertEqual([p.name for p in steam.patch_paks(games[0])], ["Hunger-Korean-UI-001_P.pak"])
            self.assertEqual(steam.patch_paks(Path(folder) / "none"), [])


class MapImageTest(unittest.TestCase):
    def test_finds_the_square_parchment_and_rejects_a_zoomed_map(self):
        screen = numpy.full((540, 960, 3), 20, numpy.uint8)
        screen[15:525, 224:736] = 220
        screen[17:525:5, 224:736] = 60
        screen[15:525, 226:736:6] = 60
        self.assertEqual(mapimage.parchment(screen), (224, 15, 736, 525))
        self.assertEqual(mapimage.title_area((224, 15, 736, 525)), (224, 15, 428, 76))
        zoomed = numpy.full((540, 960, 3), 220, numpy.uint8)
        self.assertIsNone(mapimage.parchment(zoomed))
        self.assertIsNone(mapimage.parchment(numpy.full((540, 960, 3), 20, numpy.uint8)))


if __name__ == "__main__":
    unittest.main()
