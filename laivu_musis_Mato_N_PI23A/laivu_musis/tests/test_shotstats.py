"""AI šūvių statistikos testai: įrašymas, vidurkiai, išsaugojimas ir sugadinti failai."""

import json
import os
import tempfile
import unittest

import settings as S
from shotstats import EARLY, ShotStats


class ShotStatsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = os.path.join(tmp.name, "ai_shots.json")
        self.stats = ShotStats(self.path)

    def test_empty_statistics(self):
        self.assertEqual(self.stats.games("hard"), 0)
        self.assertEqual(self.stats.early_share("hard", (0, 0)), 0.0)
        self.assertIsNone(self.stats.avg_order("hard", (0, 0)))
        self.assertIsNone(self.stats.top_first("hard"))

    def test_one_game(self):
        self.stats.record_game("hard", [(4, 4), (4, 5), (9, 9)])
        self.assertEqual(self.stats.games("hard"), 1)
        self.assertEqual(self.stats.early_share("hard", (4, 5)), 1.0)
        self.assertEqual(self.stats.early_share("hard", (0, 0)), 0.0)
        self.assertEqual(self.stats.avg_order("hard", (4, 4)), 1)
        self.assertEqual(self.stats.avg_order("hard", (9, 9)), 3)
        self.assertEqual(self.stats.top_first("hard"), ((4, 4), 1.0))

    def test_averages_over_several_games(self):
        self.stats.record_game("hard", [(1, 1), (2, 2)])
        self.stats.record_game("hard", [(3, 3), (1, 1)])
        self.assertEqual(self.stats.games("hard"), 2)
        self.assertEqual(self.stats.avg_order("hard", (1, 1)), 1.5)          # (1 + 2) / 2
        self.assertEqual(self.stats.early_share("hard", (1, 1)), 1.0)
        self.assertEqual(self.stats.early_share("hard", (2, 2)), 0.5)
        cell, share = self.stats.top_first("hard")
        self.assertEqual(share, 0.5)
        self.assertIn(cell, [(1, 1), (3, 3)])

    def test_only_the_first_shots_count_as_early(self):
        cells = [(r, c) for r in range(S.GRID_SIZE) for c in range(S.GRID_SIZE)]
        self.stats.record_game("easy", cells)
        self.assertEqual(self.stats.early_share("easy", cells[EARLY - 1]), 1.0)
        self.assertEqual(self.stats.early_share("easy", cells[EARLY]), 0.0)
        self.assertEqual(self.stats.avg_order("easy", cells[EARLY]), EARLY + 1)   # eilė vis tiek įrašoma

    def test_difficulties_are_separate(self):
        self.stats.record_game("easy", [(0, 0)])
        self.assertEqual(self.stats.games("easy"), 1)
        self.assertEqual(self.stats.games("hard"), 0)
        self.assertIsNone(self.stats.avg_order("hard", (0, 0)))

    def test_statistics_survive_restart(self):
        self.stats.record_game("learning", [(7, 2), (7, 3)])
        again = ShotStats(self.path)
        self.assertEqual(again.games("learning"), 1)
        self.assertEqual(again.avg_order("learning", (7, 3)), 2)
        self.assertEqual(again.top_first("learning"), ((7, 2), 1.0))

    def test_reset(self):
        self.stats.record_game("hard", [(0, 0)])
        self.stats.reset()
        self.assertEqual(self.stats.games("hard"), 0)
        self.assertEqual(ShotStats(self.path).games("hard"), 0)

    def test_broken_files_are_ignored(self):
        for content in ("{ nesąmonė", "[]", "5", json.dumps({"hard": 5}),
                        json.dumps({"hard": {"games": 1}}),
                        json.dumps({"hard": {"games": 1, "early": [[0]], "first": [[0]],
                                             "order_sum": [[0]], "order_n": [[0]]}})):
            with open(self.path, "w", encoding="utf-8") as f:
                f.write(content)
            self.assertEqual(ShotStats(self.path).games("hard"), 0, content)

    def test_good_entry_survives_next_to_a_bad_one(self):
        self.stats.record_game("hard", [(1, 2)])
        with open(self.path, encoding="utf-8") as f:
            data = json.load(f)
        data["easy"] = {"games": "ne skaičius"}
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        again = ShotStats(self.path)
        self.assertEqual(again.games("hard"), 1)
        self.assertEqual(again.games("easy"), 0)


if __name__ == "__main__":
    unittest.main()