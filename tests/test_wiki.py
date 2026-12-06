import http.client
import json
import tempfile
import unittest
from pathlib import Path

from hunger_overlay import locres, store, sync, wiki
from tests.test_site import HTML, KOREAN, fake_locres

ZONE = {
    "slug": "sarlat-farm",
    "name": "Sarlat Farm",
    "image_size": [4096, 4096],
    "kinds": [
        {"cat": "location", "sub": "discoverable", "name": "Gunline Fort", "ref": {"kind": "map_location", "id": "L1"}},
        {"cat": "container", "sub": "OakBarrel", "name": "Oak Barrel", "ref": {"kind": "loot_source", "id": "OakBarrel"}},
        {"cat": "quest", "sub": "Q", "name": "Tactical Map", "ref": None},
    ],
    "markers": [
        ["a", 0, 2048, 1024],
        ["b", 1, 409.6, 4096, 0, [1, 2, 3]],
        ["c", 1, 100, 100, 1],
        ["d", 2, 1024, 1024, 0, [1, 2, 3], ["Quest.Eloise.Q06"]],
        ["e", 9, 1, 1],
        ["f", "1", 1, 1],
        ["g", 1, "x", 1],
        ["h", 1],
        ["i", 1, -1, 8192],
        ["j", 1, "NaN", 1],
        ["k", 1, "Infinity", 1],
        None,
        ["l", True, 1, 1],
    ],
}


def webp(payload):
    body = b"WEBP" + payload
    return b"RIFF" + len(body).to_bytes(4, "little") + body


class Site:
    def __init__(self, broken=(), short=(), raw=None):
        self.urls = []
        self.broken = set(broken)
        self.short = set(short)
        self.raw = raw

    def __call__(self, url, timeout=60):
        self.urls.append(url)
        if not url.startswith("https://wiki.test/"):
            raise AssertionError(url)
        if any(slug in url for slug in self.broken):
            raise OSError("not found")
        if url.endswith(".json"):
            if self.raw is not None and "jacques" in url:
                return self.raw
            return json.dumps(dict(ZONE, slug=url.rsplit("/", 1)[1][:-5])).encode()
        if any(part in url for part in self.short):
            return webp(url.encode())[:-3]
        return webp(url.encode())


class WikiTest(unittest.TestCase):
    def test_parse_keeps_valid_markers_in_zero_to_one_with_floor_and_quests(self):
        data = wiki.parse(ZONE, lambda text: {"Gunline Fort": "포열 요새"}.get(text, text))
        self.assertEqual([k["name"] for k in data["kinds"]], ["포열 요새", "Oak Barrel", "Tactical Map"])
        self.assertEqual(data["kinds"][1]["ref"], "OakBarrel")
        self.assertEqual(data["kinds"][2]["ref"], "")
        self.assertEqual(
            data["markers"],
            [[0, 0.5, 0.25, 0], [1, 0.1, 1.0, 0], [1, 0.02441, 0.02441, 1], [2, 0.25, 0.25, 0, ["Quest.Eloise.Q06"]]],
        )
        self.assertEqual(data["counts"], {"location": 1, "container": 2, "quest": 1})

    def test_tiles_are_fetched_once_and_kept(self):
        fetch = Site()
        with tempfile.TemporaryDirectory() as folder:
            data = wiki.fetch_zone("sarlat-farm", Path(folder) / "sarlat", str, "https://wiki.test/", fetch, pause=0)
            self.assertEqual(data["fetched_tiles"], 64)
            self.assertEqual(len(list((Path(folder) / "sarlat").glob("3_*.webp"))), 64)
            self.assertEqual(list((Path(folder) / "sarlat").glob("*.part")), [])
            self.assertIn("https://wiki.test/media/maps/sarlat-farm/3/7/7.webp", fetch.urls)
            again = wiki.fetch_zone("sarlat-farm", Path(folder) / "sarlat", str, "https://wiki.test/", fetch, pause=0)
            self.assertEqual(again["fetched_tiles"], 0)
            self.assertEqual(len(fetch.urls), 66)


    def test_hostile_zone_data_is_rejected_or_skipped(self):
        for bad in (None, [], "x", {"image_size": [0, 4096]}, {"image_size": ["NaN", 1]}):
            with self.assertRaises(ValueError):
                wiki.parse(bad, str)
        self.assertEqual(wiki.parse({"kinds": None, "markers": [None, ["a", 0, 1, 1]]}, str)["markers"], [])
        self.assertEqual(wiki.parse({"kinds": [None, {"name": 5}], "markers": [["a", 1, 1, 1]]}, str)["kinds"][1]["name_en"], "")

    def test_a_cut_tile_is_not_kept_and_is_fetched_again(self):
        with tempfile.TemporaryDirectory() as folder:
            cut = Site(short={"/3/2/5.webp"})
            with self.assertRaises(ValueError):
                wiki.fetch_zone("sarlat-farm", Path(folder) / "s", str, "https://wiki.test/", cut, pause=0)
            self.assertFalse((Path(folder) / "s" / "3_2_5.webp").exists())
            (Path(folder) / "s" / "3_0_0.webp").write_bytes(b"RIFF")
            fetch = Site()
            data = wiki.fetch_zone("sarlat-farm", Path(folder) / "s", str, "https://wiki.test/", fetch, pause=0)
            self.assertIn("https://wiki.test/media/maps/sarlat-farm/3/0/0.webp", fetch.urls)
            self.assertIn("https://wiki.test/media/maps/sarlat-farm/3/2/5.webp", fetch.urls)
            self.assertGreaterEqual(data["fetched_tiles"], 2)


class SyncWikiTest(unittest.TestCase):
    def test_sync_saves_each_zone_and_reports_the_one_that_failed(self):
        old = store.DATA
        with tempfile.TemporaryDirectory() as folder:
            store.DATA = Path(folder)
            try:
                pak = Path(folder) / "Korean_P.pak"
                pak.write_bytes(fake_locres(KOREAN + [("Gunline Fort", "포열 요새")]))
                fetch = Site(broken={"sombre-forest"})
                data = sync.run({"patch_pak": str(pak), "wiki_url": "https://wiki.test/", "wiki_pause": 0}, HTML, fetch)
                self.assertEqual(data["wiki"]["zones"], {"sarlat": 4, "jacques": 4})
                self.assertEqual(list(data["wiki"]["failed"]), ["sombre"])
                text = sync.summary(data)
                self.assertIn("위키 지도 2곳, 지도 표시 8개", text)
                self.assertIn("위키 지도를 못 받은 곳: Sombre Forest", text)
                self.assertEqual(store.wiki_zone("sarlat")["kinds"][0]["name"], "포열 요새")
                self.assertTrue(store.wiki_tile("jacques", 7, 7).exists())
                self.assertEqual(store.wiki_zone("sombre"), {})
                (store.wiki_dir() / "jacques.json").write_text("{broken", encoding="utf-8")
                self.assertEqual(store.wiki_zone("jacques"), {})
                self.assertNotIn("wiki", sync.run({"language": "en", "wiki": False}, HTML, fetch))

                def torn(url, timeout=60):
                    if "sarlat" in url:
                        raise http.client.IncompleteRead(b"RIFF", 100)
                    return Site(raw=b"null")(url)

                again = sync.run({"language": "en", "wiki_url": "https://wiki.test/", "wiki_pause": 0}, HTML, torn)
                self.assertEqual(sorted(again["wiki"]["failed"]), ["jacques", "sarlat"])
                self.assertEqual(again["wiki"]["zones"], {"sombre": 4})
                real = store.save_wiki
                store.save_wiki = lambda zone, data: (_ for _ in ()).throw(PermissionError("locked"))
                try:
                    locked = sync.run({"language": "en", "wiki_url": "https://wiki.test/", "wiki_pause": 0}, HTML, Site())
                finally:
                    store.save_wiki = real
                self.assertEqual(sorted(locked["wiki"]["failed"]), ["jacques", "sarlat", "sombre"])
            finally:
                store.DATA = old


if __name__ == "__main__":
    unittest.main()
