import unittest

from hunger_overlay import match

TRACKER = [
    ("last embers", ["Find 15x Charcoal."]),
    ("sweet lubrication", ["Find 3x Tavern Wine.", "Find 3x Thin Mead."]),
    ("remains of the day", ["Locate Piro's missing convoy on Jacques Bridge."]),
    ("along the watchtowers", [
        "Locate the Constantius Watchtower.",
        "Locate the Galerius Watchtower.",
        "Locate the Maximian Watchtower.",
        "Locate the Diocletian Watchtower.",
    ]),
    ("a gift for the giver", ["Locate Garnier's Farmhouse", "Find a Red Ribbon for Eloise."]),
]


def quest(name, steps):
    return {"name": name, "objectives": [{"text": step} for step in steps]}


def rows(tracker, scale=1.0):
    found, y = [], 0.0
    for name, steps in tracker:
        y += 31.0
        found.append(match.Row(name, y * scale))
        for index, step in enumerate(steps):
            y += 17.0 if index else 20.0
            found.append(match.Row(step, y * scale))
    return found


class TrackerTest(unittest.TestCase):
    def test_gaps_split_quests_at_two_scales(self):
        for scale in (1.0, 2.3):
            blocks = match.split(rows(TRACKER, scale))
            self.assertEqual(blocks, [[name, *steps] for name, steps in TRACKER])

    def test_quests_with_one_step_each_are_split(self):
        tracker = [("last embers", ["Find 15x Charcoal."]), ("still alive", ["Find Louis."])]
        self.assertEqual(len(match.split(rows(tracker))), 2)

    def test_every_open_step_of_every_quest_is_found(self):
        found = match.find_all(match.split(rows(TRACKER)), [quest(*entry) for entry in TRACKER])
        self.assertEqual([r.quest["name"] for r in found], [name for name, _ in TRACKER])
        self.assertEqual([[s.index for s in r.steps] for r in found], [[0], [0, 1], [0], [0, 1, 2, 3], [0, 1]])

    def test_unregistered_quest_does_not_give_its_steps_to_the_one_above(self):
        for scale in (1.0, 2.3):
            tracker = [
                ("sweet lubrication", ["Find 3x Tavern Wine."]),
                ("a stranger's thirst", ["Find 3x Thin Mead."]),
                ("a gift for the giver", ["Locate Garnier's Farmhouse"]),
            ]
            found = match.find_all(match.split(rows(tracker, scale)), [quest(*TRACKER[1]), quest(*TRACKER[4])])
            self.assertEqual([(r.quest["name"], [s.index for s in r.steps]) for r in found],
                             [("sweet lubrication", [0]), ("a gift for the giver", [0])])

    def test_step_that_resembles_another_quest_name_starts_no_quest(self):
        tracker = [("a stranger's thirst", ["Sweet lubrication"]), ("last embers", ["Find 15x Charcoal."])]
        found = match.find_all(match.split(rows(tracker)), [quest(*entry) for entry in TRACKER])
        self.assertEqual([r.quest["name"] for r in found], ["last embers"])

    def test_missed_row_does_not_cut_a_known_quest_in_two(self):
        for scale in (1.0, 2.3):
            seen = [row for row in rows(TRACKER, scale) if "Galerius" not in row.text]
            blocks = match.split(seen)
            quests = [quest(*entry) for entry in TRACKER]
            found = {r.quest["name"]: [s.index for s in r.steps] for r in match.find_all(blocks, quests)}
            self.assertEqual(found["along the watchtowers"], [0, 2, 3])
            self.assertEqual(found["a gift for the giver"], [0, 1])
            self.assertEqual(match.new_quests(blocks, quests), [])

    def test_registered_name_equal_to_a_step_above_still_starts_its_quest(self):
        tracker = [("A missing hunter", ["Search the old mill"]), ("Search the old mill", ["Collect the ledger"])]
        found = match.find_all(match.split(rows(tracker)), [quest(*entry) for entry in tracker])
        self.assertEqual([(r.quest["name"], [s.index for s in r.steps]) for r in found],
                         [("A missing hunter", [0]), ("Search the old mill", [0])])

    def test_learn_adds_each_unknown_quest_and_skips_known_ones(self):
        known = [quest(*TRACKER[1])]
        added = match.new_quests(match.split(rows(TRACKER)), known)
        self.assertEqual([q["name"] for q in added], [name for name, _ in TRACKER if name != "sweet lubrication"])
        self.assertEqual([len(q["objectives"]) for q in added], [1, 1, 4, 2])

    def test_learn_skips_a_known_quest_read_with_errors(self):
        noisy = [["alongthewascbtowers", "Locate the Consantius Warenower", "Locare the Galerius Watchtower."]]
        self.assertEqual(match.new_quests(noisy, [quest(*TRACKER[3])]), [])

    def test_learn_skips_a_lone_row(self):
        self.assertEqual(match.new_quests([["BROWN BETTY"]], []), [])


class LookupTest(unittest.TestCase):
    def test_closest_quest_by_name(self):
        quests = [quest(*entry) for entry in TRACKER]
        self.assertEqual(match.closest("alongthe wascbtowers", quests), 3)
        self.assertEqual(match.closest("Inventory", quests), -1)
        self.assertEqual(match.closest("anything", []), -1)

    def test_describe_lists_rows_and_matches(self):
        blocks = match.split(rows(TRACKER[:2]))
        text = match.describe(blocks, match.find_all(blocks, [quest(*TRACKER[1])]))
        self.assertEqual(text[:3], ["| last embers", "|   Find 15x Charcoal.", "| sweet lubrication"])
        self.assertIn("quest: sweet lubrication (1.00)", text)
        self.assertEqual(match.describe([], [])[-1], "no quest matched")


class StoreTest(unittest.TestCase):
    def test_spot_is_written_into_the_current_file(self):
        import tempfile
        from pathlib import Path

        from hunger_overlay import store

        old = store.DATA
        with tempfile.TemporaryDirectory() as folder:
            store.DATA = Path(folder)
            try:
                store.save_quests([quest(*TRACKER[1])])
                current = store.own_quests()
                current[0]["objectives"][1]["note"] = "edited"
                current.append(quest(*TRACKER[0]))
                store.save_quests(current)
                current[0]["objectives"].reverse()
                store.save_quests(current)
                self.assertTrue(store.set_spot("sweet lubrication", "Find 3x Tavern Wine.", "farm", 0.5, 0.25))
                self.assertFalse(store.set_spot("gone", "Find 3x Tavern Wine.", "farm", 0.5, 0.25))
                saved = store.own_quests()
                self.assertEqual(saved[0]["objectives"][1]["map"], "farm")
                self.assertNotIn("map", saved[0]["objectives"][0])
                self.assertEqual(saved[0]["objectives"][0]["note"], "edited")
                self.assertEqual(len(saved), 2)
            finally:
                store.DATA = old


class FitTest(unittest.TestCase):
    def results(self, notes=False):
        quests = [quest(*entry) for entry in TRACKER]
        for entry in quests:
            for step in entry["objectives"]:
                step["note"] = "note" if notes else ""
        return match.find_all(match.split(rows(TRACKER)), quests)

    def test_all_five_quests_and_steps_fit(self):
        groups = match.fit(self.results(), 15)
        self.assertEqual([(len(g.lines), g.hidden) for g in groups], [(1, 0), (2, 0), (1, 0), (4, 0), (2, 0)])

    def test_short_room_keeps_every_quest_and_counts_hidden_steps(self):
        groups = match.fit(self.results(notes=True), 12)
        self.assertEqual(len(groups), 5)
        self.assertLessEqual(sum(1 + len(g.lines) for g in groups), 12)
        shown = sum(1 for g in groups for kind, _ in g.lines if kind == "step")
        self.assertEqual(shown + sum(g.hidden for g in groups), 10)


if __name__ == "__main__":
    unittest.main()
