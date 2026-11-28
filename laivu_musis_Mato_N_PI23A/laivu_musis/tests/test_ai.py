"""Kompiuterio priešininko testai."""

import os
import random
import statistics
import tempfile
import unittest

from ai import DIFFICULTIES, EasyAI, HardAI, LearningAI, MediumAI
from board import Board
from memory import PlacementMemory

CORNER_ROWS = range(1, 10)
CORNER_COLS = range(0, 9)


def random_board():
    board = Board()
    board.place_fleet_randomly()
    return board


def corner_board():
    """Žaidėjas laivus deda apatinėje kairėje 9x9 srityje."""
    import settings as S
    while True:
        board = Board()
        complete = True
        for length in S.SHIP_LENGTHS:
            placed = False
            for _ in range(1000):
                horizontal = random.random() < 0.5
                r, c = random.choice(CORNER_ROWS), random.choice(CORNER_COLS)
                cells = [(r, c + i) if horizontal else (r + i, c) for i in range(length)]
                if all(a in CORNER_ROWS and b in CORNER_COLS for a, b in cells) and board.place_ship(cells):
                    placed = True
                    break
            if not placed:
                complete = False
                break
        if complete:
            return board


def clone(board):
    copy = Board()
    for ship in board.ships:
        copy.place_ship(ship.cells)
    return copy


def shots_to_win(test, ai, board):
    """Kiek šūvių AI prireikia nuskandinti visą laivyną. Tikrina, kad šūviai teisėti."""
    shots = 0
    while not board.all_sunk():
        result = board.shoot(ai.choose_shot(board))
        test.assertIsNotNone(result, "AI šovė į jau šautą langelį arba už lauko")
        shots += 1
        test.assertLessEqual(shots, 100)
    return shots


class LevelTests(unittest.TestCase):
    def test_every_level_finishes_games_with_legal_shots(self):
        random.seed(1)
        for cls in (EasyAI, MediumAI, HardAI, LearningAI):
            for _ in range(15):
                shots_to_win(self, cls(), random_board())

    def test_difficulty_list_is_complete(self):
        self.assertEqual([d[0] for d in DIFFICULTIES], ["easy", "medium", "hard", "learning"])

    def test_levels_get_stronger(self):
        random.seed(11)
        averages = {}
        for cls in (EasyAI, MediumAI, HardAI):
            averages[cls] = statistics.mean(shots_to_win(self, cls(), random_board()) for _ in range(60))
        self.assertGreater(averages[EasyAI], averages[MediumAI])
        self.assertGreater(averages[MediumAI], averages[HardAI])

    def test_medium_shoots_next_to_a_hit(self):
        board = Board()
        board.place_ship([(4, 4), (4, 5), (4, 6)])
        board.shoot((4, 5))
        for _ in range(30):
            r, c = MediumAI().choose_shot(board)
            self.assertEqual(abs(r - 4) + abs(c - 5), 1)

    def test_hard_continues_along_the_ship(self):
        board = Board()
        board.place_ship([(4, 3), (4, 4), (4, 5), (4, 6), (4, 7)])
        board.shoot((4, 4))
        board.shoot((4, 5))
        for _ in range(10):
            self.assertIn(HardAI().choose_shot(board), [(4, 3), (4, 6)])


class LearningTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.memory = PlacementMemory(os.path.join(tmp.name, "memory.json"))

    def train(self, games):
        for _ in range(games):
            self.memory.record_fleet(corner_board())

    def test_without_experience_it_behaves_like_hard(self):
        board = random_board()
        self.assertEqual(LearningAI(None).placement_weight([(0, 0), (0, 1)]), 1.0)
        self.assertEqual(LearningAI(self.memory).placement_weight([(0, 0), (0, 1)]), 1.0)
        self.assertEqual(HardAI().placement_weight([(0, 0)]), 1.0)
        self.assertIsNotNone(board.shoot(LearningAI(self.memory).choose_shot(board)))

    def test_first_shots_go_to_remembered_region(self):
        random.seed(4)
        self.train(20)
        for _ in range(20):
            r, c = LearningAI(self.memory).choose_shot(random_board())
            self.assertIn(r, CORNER_ROWS)
            self.assertIn(c, CORNER_COLS)

    def test_learning_beats_hard_against_a_predictable_player(self):
        random.seed(7)
        self.train(15)
        hard, learning = [], []
        for _ in range(40):
            board = corner_board()
            hard.append(shots_to_win(self, HardAI(), clone(board)))
            learning.append(shots_to_win(self, LearningAI(self.memory), clone(board)))
        self.assertLess(statistics.mean(learning), statistics.mean(hard))

    def test_ai_uses_snapshot_taken_at_creation(self):
        ai = LearningAI(self.memory)
        self.train(10)                      # atmintis keičiasi jau sukūrus AI
        self.assertEqual(ai.placement_weight([(5, 0), (5, 1)]), 1.0)


if __name__ == "__main__":
    unittest.main()