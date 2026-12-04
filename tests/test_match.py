import unittest

from hunger_overlay import match

QUESTS = [
    {"name": "The Miller's Debt", "objectives": [{"text": "Collect grain sacks"}, {"text": "Return to the miller"}]},
    {"name": "Smoke Over the Bridge", "objectives": [{"text": "Find the burnt cart"}, {"text": "Search the toll house"}]},
]


class MatchTest(unittest.TestCase):
    def only(self, lines, quests=QUESTS):
        found = match.find_all([lines], quests)
        self.assertEqual(len(found), 1)
        return found[0]

    def test_reads_quest_objective_and_progress(self):
        result = self.only(["The Millers Debt", "Collect grain sacks 2/5"])
        self.assertEqual(result.quest["name"], "The Miller's Debt")
        self.assertEqual([(s.index, s.progress) for s in result.steps], [(0, (2, 5))])

    def test_tolerates_ocr_noise(self):
        result = self.only(["Sm0ke Over the Bridqe", "Search the tol1 house"])
        self.assertEqual(result.quest["name"], "Smoke Over the Bridge")
        self.assertEqual([(s.index, s.progress) for s in result.steps], [(1, None)])

    def test_unrelated_text_matches_nothing(self):
        self.assertEqual(match.find_all([["Inventory", "Health 80"], ["Press F to loot"]], QUESTS), [])

    def test_quest_without_readable_objective(self):
        self.assertEqual(self.only(["The Miller's Debt", "Extraction in 04:12"]).steps, [])

    def test_korean_quest_with_one_wrong_letter(self):
        quests = [
            {"name": "방앗간 주인의 빚", "objectives": [{"text": "곡물 자루 모으기"}, {"text": "방앗간 주인에게 돌아가기"}]},
            {"name": "다리 위의 연기", "objectives": [{"text": "불탄 수레 찾기"}]},
        ]
        result = self.only(["방앗간 주인의 빗", "곡물 자루 모으기 2/5"], quests)
        self.assertEqual(result.quest["name"], "방앗간 주인의 빚")
        self.assertEqual([(s.index, s.progress) for s in result.steps], [(0, (2, 5))])

    def test_several_quests_in_screen_order_and_skips_finished_steps(self):
        blocks = [
            ["Smoke Over the Bridge", "Find the burnt cart 1/1", "Search the toll house"],
            ["The Miller's Debt", "Return to the miller"],
        ]
        found = match.find_all(blocks, QUESTS)
        self.assertEqual([r.quest["name"] for r in found], ["Smoke Over the Bridge", "The Miller's Debt"])
        self.assertEqual([[s.index for s in r.steps] for r in found], [[1], [1]])

    def test_finished_steps_stay_when_nothing_else_is_open(self):
        self.assertEqual([s.index for s in self.only(["The Miller's Debt", "Collect grain sacks 5/5"]).steps], [0])

    def test_objective_that_resembles_a_quest_name_stays_an_objective(self):
        quests = [{"name": "Find the missing hunter", "objectives": [{"text": "Find the missing hunter camp"}, {"text": "Report back"}]}]
        self.assertEqual([s.index for s in self.only(["Find the missing hunter", "Find the missing hunter camp"], quests).steps], [0])

    def test_progress_read_as_a_separate_box_joins_its_row(self):
        from hunger_overlay import ocr

        rows = ocr.join_rows([(10, 30, 5, "The Miller's Debt"), (40, 60, 5, "Collect grain sacks"), (42, 58, 300, "5/5"), (70, 90, 5, "Return to the miller")])
        self.assertEqual(rows[1], match.Row("Collect grain sacks 5/5", 50))
        self.assertEqual([s.index for s in match.find_all(match.split(rows), QUESTS)[0].steps], [1])

    def test_empty_inputs(self):
        self.assertEqual(match.split([]), [])
        self.assertEqual(match.find_all([], QUESTS), [])
        self.assertEqual(match.find_all([["The Miller's Debt"]], []), [])


if __name__ == "__main__":
    unittest.main()
