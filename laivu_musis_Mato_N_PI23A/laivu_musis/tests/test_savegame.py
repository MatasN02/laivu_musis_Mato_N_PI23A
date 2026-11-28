"""Partijos išsaugojimo ir įkėlimo testai (įskaitant sugadintų failų atmetimą)."""

import json
import os
import random
import tempfile
import unittest

from board import Board
from savegame import board_from_dict, board_to_dict, delete_save, load_game, save_game

LEVELS = ["easy", "medium", "hard", "learning"]


def sample_state():
    """Neužbaigta partija: abu laivynai išdėstyti, padaryti keli šūviai."""
    player, enemy = Board(), Board()
    player.place_fleet_randomly()
    enemy.place_fleet_randomly()
    player_ship = player.ships[0].cells
    enemy_ship = enemy.ships[0].cells
    for cell in [player_ship[0], (9, 9), (9, 8)]:
        player.shoot(cell)
    for cell in [enemy_ship[0], enemy_ship[1], (0, 9)]:
        enemy.shoot(cell)
    return {
        "difficulty": "hard", "turn": "computer", "message": "Tavo ėjimas.",
        "player": player, "enemy": enemy,
        "player_shots": 3, "player_hits": 2, "computer_shots": 3,
        "elapsed": 42.5, "fleet_manual": True,
    }


class SaveGameTestCase(unittest.TestCase):
    def setUp(self):
        random.seed(3)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = os.path.join(tmp.name, "save.json")

    def tamper(self, change):
        """Išsaugo tinkamą partiją, pakeičia failo turinį ir grąžina, ką įkėlė load_game."""
        save_game(self.path, sample_state())
        with open(self.path, encoding="utf-8") as f:
            data = json.load(f)
        change(data)
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        return load_game(self.path, LEVELS)


class RoundTripTests(SaveGameTestCase):
    def test_everything_survives_save_and_load(self):
        state = sample_state()
        self.assertTrue(save_game(self.path, state))
        loaded = load_game(self.path, LEVELS)
        self.assertIsNotNone(loaded)
        for key in ("difficulty", "turn", "message", "player_shots", "player_hits",
                    "computer_shots", "elapsed", "fleet_manual"):
            self.assertEqual(loaded[key], state[key], key)
        self.assertEqual(board_to_dict(loaded["player"]), board_to_dict(state["player"]))
        self.assertEqual(board_to_dict(loaded["enemy"]), board_to_dict(state["enemy"]))
        self.assertRegex(loaded["saved_at"], r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$")

    def test_hits_are_restored_inside_ships(self):
        state = sample_state()
        save_game(self.path, state)
        loaded = load_game(self.path, LEVELS)
        self.assertEqual(len(loaded["enemy"].ships[0].hits), 2)

    def test_missing_file_gives_none(self):
        self.assertIsNone(load_game(self.path, LEVELS))

    def test_delete_removes_file_and_is_safe_to_repeat(self):
        save_game(self.path, sample_state())
        delete_save(self.path)
        self.assertFalse(os.path.exists(self.path))
        delete_save(self.path)          # antras kartas neturi mesti klaidos

    def test_board_round_trip_keeps_shot_order_and_kinds(self):
        board = sample_state()["player"]
        copy = board_from_dict(board_to_dict(board))
        self.assertEqual(copy.shots, board.shots)


class RejectionTests(SaveGameTestCase):
    def test_garbage_text(self):
        with open(self.path, "w", encoding="utf-8") as f:
            f.write("nesamone {{")
        self.assertIsNone(load_game(self.path, LEVELS))

    def test_json_that_is_not_an_object(self):
        with open(self.path, "w", encoding="utf-8") as f:
            f.write("[1, 2, 3]")
        self.assertIsNone(load_game(self.path, LEVELS))

    def test_wrong_version(self):
        self.assertIsNone(self.tamper(lambda d: d.update(version=99)))

    def test_unknown_difficulty(self):
        self.assertIsNone(self.tamper(lambda d: d.update(difficulty="nezinomas")))

    def test_invalid_turn(self):
        self.assertIsNone(self.tamper(lambda d: d.update(turn="niekas")))

    def test_missing_field(self):
        self.assertIsNone(self.tamper(lambda d: d.pop("enemy")))

    def test_bad_number(self):
        self.assertIsNone(self.tamper(lambda d: d.update(player_shots="daug")))

    def test_overlapping_ships(self):
        def overlap(d):
            ships = d["player"]["ships"]
            ships[1]["cells"] = ships[0]["cells"][:len(ships[1]["cells"])]
        self.assertIsNone(self.tamper(overlap))

    def test_missing_ship(self):
        self.assertIsNone(self.tamper(lambda d: d["enemy"]["ships"].pop()))

    def test_shot_outside_board(self):
        self.assertIsNone(self.tamper(lambda d: d["player"]["shots"].append([10, 3, "miss"])))

    def test_duplicate_shot(self):
        self.assertIsNone(self.tamper(lambda d: d["player"]["shots"].append(d["player"]["shots"][0])))

    def test_hit_on_empty_water(self):
        def fake_hit(d):
            used = {tuple(c) for s in d["enemy"]["ships"] for c in s["cells"]}
            free = next((r, c) for r in range(10) for c in range(10) if (r, c) not in used)
            d["enemy"]["shots"].append([free[0], free[1], "hit"])
        self.assertIsNone(self.tamper(fake_hit))

    def test_finished_game_is_not_loadable(self):
        state = sample_state()
        for ship in state["enemy"].ships:
            for cell in ship.cells:
                state["enemy"].shoot(cell)
        save_game(self.path, state)
        self.assertIsNone(load_game(self.path, LEVELS))


if __name__ == "__main__":
    unittest.main()