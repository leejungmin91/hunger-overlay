import unittest

from hunger_overlay import match

QUESTS = [
    {"name": "The Miller's Debt", "objectives": [{"text": "Collect grain sacks"}, {"text": "Return to the miller"}]},
    {"name": "Smoke Over the Bridge", "objectives": [{"text": "Find the burnt cart"}, {"text": "Search the toll house"}]},
]


class MatchTest(unittest.TestCase):
    def test_reads_quest_objective_and_progress(self):
        result = match.find(["QUESTS", "The Millers Debt", "Collect grain sacks 2/5"], QUESTS)
        self.assertEqual(result.quest["name"], "The Miller's Debt")
        self.assertEqual(result.objective_index, 0)
        self.assertEqual(result.progress, (2, 5))

    def test_tolerates_ocr_noise(self):
        result = match.find(["Sm0ke Over the Bridqe", "Search the tol1 house"], QUESTS)
        self.assertEqual(result.quest["name"], "Smoke Over the Bridge")
        self.assertEqual(result.objective_index, 1)
        self.assertIsNone(result.progress)

    def test_unrelated_text_matches_nothing(self):
        self.assertIsNone(match.find(["Inventory", "Health 80", "Press F to loot"], QUESTS))

    def test_quest_without_readable_objective(self):
        result = match.find(["The Miller's Debt", "Extraction in 04:12"], QUESTS)
        self.assertEqual(result.objective_index, -1)

    def test_korean_quest_with_one_wrong_letter(self):
        quests = [
            {"name": "방앗간 주인의 빚", "objectives": [{"text": "곡물 자루 모으기"}, {"text": "방앗간 주인에게 돌아가기"}]},
            {"name": "다리 위의 연기", "objectives": [{"text": "불탄 수레 찾기"}]},
        ]
        result = match.find(["퀘스트", "방앗간 주인의 빗", "곡물 자루 모으기 2/5"], quests)
        self.assertEqual(result.quest["name"], "방앗간 주인의 빚")
        self.assertEqual(result.objective_index, 0)
        self.assertEqual(result.progress, (2, 5))

    def test_several_quests_in_screen_order_and_skips_finished_steps(self):
        lines = ["Smoke Over the Bridge", "Find the burnt cart 1/1", "Search the toll house", "The Miller's Debt", "Return to the miller"]
        found = match.find_all(lines, QUESTS)
        self.assertEqual([r.quest["name"] for r in found], ["Smoke Over the Bridge", "The Miller's Debt"])
        self.assertEqual([r.objective_index for r in found], [1, 1])

    def test_objective_of_another_quest_is_not_borrowed(self):
        found = match.find_all(["The Miller's Debt", "Smoke Over the Bridge", "Find the burnt cart"], QUESTS)
        self.assertEqual([r.objective_index for r in found], [-1, 0])

    def test_objective_that_resembles_a_quest_name_stays_an_objective(self):
        quests = [{"name": "Find the missing hunter", "objectives": [{"text": "Find the missing hunter camp"}, {"text": "Report back"}]}]
        found = match.find_all(["Find the missing hunter", "Find the missing hunter camp"], quests)
        self.assertEqual([r.objective_index for r in found], [0])

    def test_progress_read_as_a_separate_box_joins_its_row(self):
        from hunger_overlay import ocr

        lines = ocr.join_rows([(10, 30, 5, "The Miller's Debt"), (40, 60, 5, "Collect grain sacks"), (42, 58, 300, "5/5"), (70, 90, 5, "Return to the miller")])
        self.assertEqual(lines[1], "Collect grain sacks 5/5")
        self.assertEqual(match.find(lines, QUESTS).objective_index, 1)

    def test_empty_inputs(self):
        self.assertIsNone(match.find([], QUESTS))
        self.assertIsNone(match.find(["The Miller's Debt"], []))


if __name__ == "__main__":
    unittest.main()
