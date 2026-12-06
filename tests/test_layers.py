import unittest

from hunger_overlay import layers, match

ZONE = {
    "kinds": [
        {"cat": "location", "name": "포열 요새", "name_en": "Gunline Fort"},
        {"cat": "container", "name": "Oak Barrel", "name_en": "Oak Barrel"},
        {"cat": "container", "name": "Flour Sack", "name_en": "Flour Sack"},
        {"cat": "quest", "name": "Tactical Map", "name_en": "Tactical Map"},
    ],
    "markers": [
        [0, 0.28, 0.31, 0],
        [1, 0.1, 0.1, 0],
        [1, 0.11, 0.1, 0],
        [1, 0.9, 0.9, 1],
        [2, 0.5, 0.5, 0],
        [3, 0.285, 0.315, 0, ["Quest.Eloise.Q06"]],
        [3, 0.7, 0.2, 0, ["Quest.Eloise.Q06"]],
    ],
}
DOUGH = {
    "id": "Quest.Eloise.Q04",
    "name": "반죽 만들기",
    "objectives": [{"text": "밀가루 20개 찾기", "items": ["flour"]}],
}
FRONT = {
    "id": "Quest.Eloise.Q06",
    "name": "전선 지도 작성",
    "objectives": [{"text": "포열 요새 찾기", "spots": [{"map": "sarlat", "x": 0.28, "y": 0.31, "label": ""}]}],
}
SOURCES = {
    "flour": {
        "from": ["참나무 통", "밀가루 포대", "고급 찬장"],
        "en": ["Oak barrel", "Flour sack", "Fine cupboard"],
        "chance": [52.3, 51.3, None],
        "points": {"sarlat": [[0.3, 0.3, 0], [0.6, 0.6, 2], [0.61, 0.6, 2]]},
    }
}


def result(quest):
    return match.Result(quest, 1.0, [match.Step(0, 1.0, None)])


class LayersTest(unittest.TestCase):
    def test_visible_markers_follow_layers_and_floor(self):
        self.assertEqual(len(layers.visible(ZONE, {"container"}, "all")), 4)
        self.assertEqual(len(layers.visible(ZONE, {"container"}, "surface")), 3)
        self.assertEqual(layers.visible(ZONE, {"container"}, "dungeon"), [[1, 0.9, 0.9, 1]])
        self.assertEqual(layers.counts(ZONE, "surface"), {"location": 1, "container": 3, "quest": 2})
        self.assertEqual(set(layers.defaults()), {"extraction", "location", "boss", "dungeon_entrance", "door_locked", "quest"})

    def test_cluster_groups_points_per_cell_at_their_centre(self):
        groups = sorted(layers.cluster([(1, 1), (3, 3), (50, 50), (60, 60), (200, 10)], 48), key=lambda g: g[0])
        self.assertEqual([(round(x), round(y), len(items)) for x, y, items in groups], [(2, 2, 2), (55, 55, 2), (200, 10, 1)])
        self.assertEqual([layers.radius(n) for n in (2, 5, 10, 20)], [9, 11, 13, 15])

    def test_item_sources_use_wiki_positions_by_english_name_and_fall_back_to_the_site(self):
        kinds = layers.item_kinds(result(DOUGH), SOURCES, "sarlat", ZONE, "all")
        self.assertEqual([k["name"] for k in kinds], ["참나무 통", "밀가루 포대", "고급 찬장"])
        self.assertEqual(kinds[0]["points"], [(0.1, 0.1), (0.11, 0.1), (0.9, 0.9)])
        self.assertEqual(kinds[1]["points"], [(0.5, 0.5)])
        self.assertEqual(kinds[2]["points"], [(0.6, 0.6), (0.61, 0.6)])
        self.assertEqual([k["chance"] for k in kinds], [52.3, 51.3, None])
        self.assertEqual(layers.item_kinds(result(DOUGH), SOURCES, "sarlat", ZONE, "surface")[0]["points"], [(0.1, 0.1), (0.11, 0.1)])
        older = {"flour": {"from": ["참나무 통"], "points": {"sarlat": [[0.3, 0.3]]}}}
        self.assertEqual(layers.item_kinds(result(DOUGH), older, "sarlat", ZONE)[0]["points"], [(0.3, 0.3)])
        self.assertEqual(layers.item_kinds(result(DOUGH), {}, "sarlat", ZONE), [])

    def test_a_container_shared_by_two_items_keeps_each_items_chance(self):
        sources = dict(SOURCES, flour=dict(SOURCES["flour"], item="밀가루"), china={"from": ["참나무 통"], "en": ["Oak barrel"], "chance": [11.4], "item": "도자기 그릇", "points": {}})
        quest = {"id": "Q", "name": "q", "objectives": [{"text": "a", "items": ["flour", "china"]}]}
        kinds = layers.item_kinds(result(quest), sources, "sarlat", ZONE)
        self.assertEqual([k["name"] for k in kinds], ["참나무 통", "밀가루 포대", "고급 찬장"])
        self.assertEqual(kinds[0]["items"], [("flour", "밀가루", 52.3), ("china", "도자기 그릇", 11.4)])
        self.assertEqual(len(kinds[0]["points"]), 3)

    def test_floor_filter_also_applies_to_tracked_items_and_spots(self):
        dungeon = layers.item_kinds(result(DOUGH), SOURCES, "sarlat", ZONE, "dungeon")
        self.assertEqual([(k["name"], k["points"]) for k in dungeon], [("참나무 통", [(0.9, 0.9)])])
        self.assertEqual(layers.quest_spots(result(FRONT), "sarlat", ZONE, "dungeon"), [])
        self.assertEqual(layers.quest_spots(result(FRONT), "sarlat", ZONE, "surface"), [(0.28, 0.31), (0.7, 0.2)])

    def test_quest_spots_join_site_and_wiki_and_merge_near_ones(self):
        self.assertEqual(layers.quest_spots(result(FRONT), "sarlat", ZONE), [(0.28, 0.31), (0.7, 0.2)])
        self.assertEqual(layers.quest_spots(result(FRONT), "jacques", {}), [])
        found = layers.tracked([result(DOUGH), result(FRONT)], SOURCES, "sarlat", ZONE)
        self.assertEqual([(q["number"], len(q["spots"]), len(q["kinds"])) for q in found], [(1, 0, 3), (2, 2, 0)])


class TipTest(unittest.TestCase):
    def test_tips_name_the_marker_and_its_quests(self):
        from hunger_overlay import layers

        boss = {"cat": "boss", "name": "Miniboss", "name_en": "Miniboss"}
        self.assertEqual(layers.tip(boss, [0, 0.1, 0.1, 0], {}), "보스")
        quest = {"cat": "quest", "name": "Signal horn", "name_en": "Signal horn"}
        text = layers.tip(quest, [0, 0.1, 0.1, 0, ["Q.1", "Q.9"]], {"Q.1": "따뜻한 환영"})
        self.assertEqual(text, "퀘스트 목표: 신호 나팔\n퀘스트: 따뜻한 환영")
        objective = {"cat": "quest", "name": "Sweet Nothings (quest objective)", "name_en": "Sweet Nothings (quest objective)"}
        self.assertEqual(layers.tip(objective, [0, 0, 0, 0, ["Q.1"]], {"Q.1": "달콤한 속삭임"}), "퀘스트 목표\n퀘스트: 달콤한 속삭임")
        self.assertEqual(layers.tip(objective, [0, 0, 0, 0], {}), "퀘스트 목표: Sweet Nothings")
        for english, korean in (
            ("Locked door (Bronze Key)", "잠긴 문 (청동 열쇠)"),
            ("Locked door (Undercroft Key)", "잠긴 문 (지하 묘소 열쇠)"),
            ("Loose loot: Ammo", "바닥 물건: 탄약"),
            ("Loose loot: Keys Map 02 Dungeon", "바닥 물건: 열쇠"),
            ("Oak Barrel", "참나무 통"),
            ("Ammo Box", "탄약 상자"),
            ("Dreg Horde", "드레그 무리"),
        ):
            self.assertEqual(layers.kind_name({"cat": "container", "name": english, "name_en": english}), korean)
        door = {"cat": "door_locked", "name": "Locked door (Gold Key)", "name_en": "Locked door (Gold Key)"}
        self.assertEqual(layers.tip(door, [0, 0, 0, 0], {}), "잠긴 문 (금 열쇠)")
        objective = {"cat": "quest", "name": "Sweet Nothings (quest objective)", "name_en": "Sweet Nothings (quest objective)"}
        self.assertEqual(layers.kind_name(objective), "Sweet Nothings")
        translated = {"cat": "boss", "name": "광부", "name_en": "Miniboss"}
        self.assertEqual(layers.kind_name(translated), "광부")

    def test_group_tip_counts_kinds(self):
        from hunger_overlay import layers

        text = layers.group_tip("container", ["통"] * 3 + ["포대"] * 2 + ["a", "b", "c", "d"])
        lines = text.split("\n")
        self.assertEqual(lines[0], "상자 9개")
        self.assertEqual(lines[1:3], ["통 3", "포대 2"])
        self.assertEqual(lines[-1], "+2종")


if __name__ == "__main__":
    unittest.main()
