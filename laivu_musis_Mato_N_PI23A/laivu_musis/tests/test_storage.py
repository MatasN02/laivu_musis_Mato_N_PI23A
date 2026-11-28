"""Duomenų saugojimo testai: istorija, rekordai, nustatymai, AI atmintis."""

import json
import os
import tempfile
import unittest

import settings as S
from board import Board
from memory import PlacementMemory
from storage import History, load_json, load_settings, save_json, save_settings


class TempDirCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name

    def path(self, name):
        return os.path.join(self.dir, name)

    def write(self, name, text):
        with open(self.path(name), "w", encoding="utf-8") as f:
            f.write(text)


class JsonTests(TempDirCase):
    def test_round_trip_with_lithuanian_letters(self):
        data = {"žodis": "ąčęėįšųūž"}
        self.assertTrue(save_json(self.path("a.json"), data))
        self.assertEqual(load_json(self.path("a.json"), None), data)

    def test_missing_and_broken_files_give_default(self):
        self.assertEqual(load_json(self.path("nera.json"), "numatyta"), "numatyta")
        self.write("bad.json", "{{ sugadinta")
        self.assertEqual(load_json(self.path("bad.json"), []), [])

    def test_save_creates_missing_folder(self):
        target = os.path.join(self.dir, "naujas", "aplankas", "f.json")
        self.assertTrue(save_json(target, [1]))
        self.assertEqual(load_json(target, None), [1])


class HistoryTests(TempDirCase):
    def test_add_persists_and_recent_is_newest_first(self):
        history = History(self.path("h.json"))
        for i in range(3):
            history.add({"difficulty": "easy", "result": "won", "shots": 50 + i})
        self.assertEqual([g["shots"] for g in history.recent(2)], [52, 51])
        self.assertEqual(len(History(self.path("h.json")).games), 3)

    def test_history_is_limited(self):
        history = History(self.path("h.json"))
        for i in range(S.HISTORY_LIMIT + 25):
            history.add({"n": i})
        self.assertEqual(len(history.games), S.HISTORY_LIMIT)
        self.assertEqual(history.games[-1]["n"], S.HISTORY_LIMIT + 24)

    def test_records(self):
        history = History(self.path("h.json"))
        history.add({"difficulty": "hard", "result": "won", "shots": 45, "duration": 200})
        history.add({"difficulty": "hard", "result": "won", "shots": 38, "duration": 250})
        history.add({"difficulty": "hard", "result": "lost", "shots": 20, "duration": 40})
        records = history.records(["easy", "hard"])
        self.assertEqual(records["hard"], {"games": 3, "wins": 2, "best_shots": 38, "best_time": 200})
        self.assertEqual(records["easy"], {"games": 0, "wins": 0, "best_shots": None, "best_time": None})

    def test_lost_games_never_count_as_records(self):
        history = History(self.path("h.json"))
        history.add({"difficulty": "easy", "result": "lost", "shots": 10, "duration": 5})
        self.assertIsNone(history.records(["easy"])["easy"]["best_shots"])

    def test_clear(self):
        history = History(self.path("h.json"))
        history.add({"difficulty": "easy"})
        history.clear()
        self.assertEqual(History(self.path("h.json")).games, [])

    def test_broken_files_are_ignored(self):
        self.write("a.json", "nesamone")
        self.write("b.json", json.dumps({"ne": "sąrašas"}))
        self.write("c.json", json.dumps([{"ok": 1}, "tekstas", 5]))
        self.assertEqual(History(self.path("a.json")).games, [])
        self.assertEqual(History(self.path("b.json")).games, [])
        self.assertEqual(History(self.path("c.json")).games, [{"ok": 1}])


class SettingsTests(TempDirCase):
    def test_defaults_when_file_is_missing(self):
        cfg = load_settings(self.path("s.json"))
        self.assertEqual(cfg, {"extra_turn": S.EXTRA_TURN_ON_HIT, "delay_index": 1,
                               "sound": True, "animations": True, "language": "lt",
                               "fullscreen": False})

    def test_round_trip(self):
        wanted = {"extra_turn": False, "delay_index": 2, "sound": False, "animations": False,
                  "language": "en", "fullscreen": True}
        save_settings(wanted, self.path("s.json"))
        self.assertEqual(load_settings(self.path("s.json")), wanted)

    def test_wrong_types_fall_back_to_defaults(self):
        self.write("s.json", json.dumps({"extra_turn": "taip", "delay_index": True,
                                         "sound": 1, "animations": None}))
        self.assertEqual(load_settings(self.path("s.json")), load_settings(self.path("nera.json")))

    def test_delay_index_out_of_range_is_reset(self):
        self.write("s.json", json.dumps({"delay_index": 99}))
        self.assertEqual(load_settings(self.path("s.json"))["delay_index"], 1)


class MemoryTests(TempDirCase):
    def fleet(self):
        board = Board()
        board.place_fleet_randomly()
        return board

    def test_new_memory_is_neutral(self):
        memory = PlacementMemory(self.path("m.json"))
        self.assertEqual(memory.games, 0)
        self.assertEqual(memory.confidence(), 0)
        self.assertTrue(all(v == 1 for v in memory.factor_table().values()))

    def test_record_fleet_counts_every_ship_cell_and_persists(self):
        memory = PlacementMemory(self.path("m.json"))
        memory.record_fleet(self.fleet())
        again = PlacementMemory(self.path("m.json"))
        self.assertEqual(again.games, 1)
        self.assertEqual(sum(map(sum, again.counts)), sum(S.SHIP_LENGTHS))

    def test_factors_follow_the_players_habits(self):
        memory = PlacementMemory(self.path("m.json"))
        board = self.fleet()
        for _ in range(10):
            memory.record_fleet(board)
        table = memory.factor_table()
        occupied = {c for s in board.ships for c in s.cells}
        self.assertTrue(all(table[c] > 1 for c in occupied))
        self.assertTrue(all(table[c] < 1 for c in table if c not in occupied))
        self.assertGreaterEqual(min(table.values()), S.MEMORY_MIN_FACTOR)

    def test_confidence_grows_with_games(self):
        memory = PlacementMemory(self.path("m.json"))
        values = []
        for _ in range(5):
            memory.record_fleet(self.fleet())
            values.append(memory.confidence())
        self.assertEqual(values, sorted(values))
        self.assertLess(values[-1], 1)

    def test_reset(self):
        memory = PlacementMemory(self.path("m.json"))
        memory.record_fleet(self.fleet())
        memory.reset()
        self.assertEqual(PlacementMemory(self.path("m.json")).games, 0)

    def test_broken_files_start_fresh(self):
        for text in ("nesamone", "[1, 2, 3]", json.dumps({"games": 3, "counts": [[1, 2]]})):
            self.write("m.json", text)
            memory = PlacementMemory(self.path("m.json"))
            self.assertEqual(memory.games, 0)
            self.assertEqual(sum(map(sum, memory.counts)), 0)


if __name__ == "__main__":
    unittest.main()