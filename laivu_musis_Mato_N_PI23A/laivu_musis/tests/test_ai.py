"""Kompiuterio priešininko testai."""

import os
import random
import statistics
import tempfile
import unittest

from ai import DIFFICULTIES, EasyAI, HardAI, LearningAI, MediumAI
from board import Board
from memory import PlacementMemory

CORNER_ROWS = range(3, 10)
CORNER_COLS = range(0, 7)


def random_board():
    board = Board()
    board.place_fleet_randomly()
    return board


def corner_board():
    """Žaidėjas laivus deda apatiniame kairiajame 7x7 kampe (6x6 klasikiniam laivynui per mažai)."""
    import settings as S
    while True:
        board = Board()
        complete = True
        for length in S.SHIP_LENGTHS:
            placed = False
            for _ in range(40):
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

    def test_score_table_explains_the_choice(self):
        board = Board()
        board.place_fleet_randomly()
        scores = HardAI().score_table(board)
        self.assertEqual(set(scores), {(r, c) for r in range(10) for c in range(10)})
        self.assertGreater(scores[(4, 4)], scores[(0, 0)])      # centras tikėtinesnis už kampą
        best = max(scores.values())
        for _ in range(20):
            self.assertEqual(scores[HardAI().choose_shot(board)], best)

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
        self.assertLess(statistics.mean(learning), 0.8 * statistics.mean(hard))

    def test_remembered_cells_weigh_more_than_unused_ones(self):
        random.seed(5)
        self.train(20)
        ai = LearningAI(self.memory)
        self.assertGreater(ai.placement_weight([(9, 0), (9, 1)]), 1.5)    # žaidėjo mėgstama sritis
        self.assertLess(ai.placement_weight([(0, 9), (0, 8)]), 0.5)       # priešingas kampas
        self.assertEqual(HardAI().placement_weight([(9, 0), (9, 1)]), 1.0)

    def test_ai_uses_snapshot_taken_at_creation(self):
        ai = LearningAI(self.memory)
        self.train(10)                      # atmintis keičiasi jau sukūrus AI
        self.assertEqual(ai.placement_weight([(5, 0), (5, 1)]), 1.0)


if __name__ == "__main__":
    unittest.main()