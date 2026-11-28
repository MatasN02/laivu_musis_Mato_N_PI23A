"""Lentos testai: laivų išdėstymas ir šaudymas."""

import unittest

import settings as S
from board import HIT, MISS, SUNK, Board


class PlacementTests(unittest.TestCase):
    def test_valid_ship_is_placed(self):
        board = Board()
        self.assertTrue(board.place_ship([(0, 0), (0, 1), (0, 2)]))
        self.assertEqual(len(board.ships), 1)

    def test_out_of_bounds_is_rejected(self):
        board = Board()
        self.assertFalse(board.place_ship([(0, 9), (0, 10)]))
        self.assertFalse(board.place_ship([(-1, 0), (0, 0)]))
        self.assertEqual(board.ships, [])

    def test_overlap_is_rejected(self):
        board = Board()
        board.place_ship([(2, 2), (2, 3), (2, 4)])
        self.assertFalse(board.place_ship([(1, 3), (2, 3)]))
        self.assertEqual(len(board.ships), 1)

    def test_touching_ships_are_rejected(self):
        board = Board()
        self.assertTrue(board.place_ship([(0, 0), (0, 1)]))
        self.assertFalse(board.place_ship([(1, 0), (1, 1)]))
        self.assertFalse(board.place_ship([(1, 2)]))

    def test_diagonal_touching_is_rejected(self):
        board = Board()
        self.assertTrue(board.place_ship([(0, 0), (0, 1)]))
        self.assertFalse(board.place_ship([(1, 2)]))

    def test_separated_ship_is_allowed(self):
        board = Board()
        self.assertTrue(board.place_ship([(0, 0), (0, 1)]))
        self.assertTrue(board.place_ship([(2, 0), (2, 1)]))

    def test_ship_must_be_straight_and_contiguous(self):
        board = Board()
        self.assertFalse(board.place_ship([(0, 0), (1, 1)]))
        self.assertFalse(board.place_ship([(4, 0), (4, 2)]))

    def test_can_place_does_not_change_board(self):
        board = Board()
        self.assertTrue(board.can_place([(4, 4), (4, 5)]))
        self.assertEqual(board.ships, [])

    def test_random_fleet_is_always_valid(self):
        for _ in range(200):
            board = Board()
            board.place_fleet_randomly()
            self.assertEqual(sorted(s.length for s in board.ships), sorted(S.SHIP_LENGTHS))
            cells = [c for s in board.ships for c in s.cells]
            self.assertEqual(len(cells), len(set(cells)), "laivai persidengia")
            self.assertEqual(len(cells), sum(S.SHIP_LENGTHS))
            self.assertTrue(all(Board.in_bounds(c) for c in cells))

    def test_random_fleet_ships_are_straight_lines(self):
        board = Board()
        board.place_fleet_randomly()
        for ship in board.ships:
            rows = {r for r, _ in ship.cells}
            cols = {c for _, c in ship.cells}
            self.assertTrue(len(rows) == 1 or len(cols) == 1)


class ClassicFleetTests(unittest.TestCase):
    def test_fleet_is_the_classic_one(self):
        self.assertEqual(sorted(S.SHIP_LENGTHS, reverse=True), [4, 3, 3, 2, 2, 2, 1, 1, 1, 1])
        self.assertEqual(sum(S.SHIP_LENGTHS), 20)

    def test_random_fleets_never_touch_each_other(self):
        for _ in range(100):
            board = Board()
            board.place_fleet_randomly()
            for i, a in enumerate(board.ships):
                for b in board.ships[i + 1:]:
                    for r, c in a.cells:
                        for dr in (-1, 0, 1):
                            for dc in (-1, 0, 1):
                                self.assertNotIn((r + dr, c + dc), b.cells)


class ShootingTests(unittest.TestCase):
    def setUp(self):
        self.board = Board()
        self.board.place_ship([(0, 0), (0, 1)])
        self.board.place_ship([(5, 5), (6, 5), (7, 5)])

    def test_miss(self):
        self.assertEqual(self.board.shoot((9, 9)), MISS)
        self.assertEqual(self.board.shots[(9, 9)], "miss")

    def test_hit_then_sunk(self):
        self.assertEqual(self.board.shoot((0, 0)), HIT)
        self.assertEqual(self.board.shoot((0, 1)), SUNK)
        self.assertTrue(self.board.ship_at((0, 0)).is_sunk)

    def test_repeated_shot_is_ignored(self):
        self.board.shoot((3, 3))
        self.assertIsNone(self.board.shoot((3, 3)))
        self.assertEqual(len(self.board.shots), 1)

    def test_shot_outside_board_is_ignored(self):
        self.assertIsNone(self.board.shoot((10, 0)))
        self.assertIsNone(self.board.shoot((-1, 5)))
        self.assertEqual(self.board.shots, {})

    def test_all_sunk_only_after_every_ship(self):
        self.assertFalse(self.board.all_sunk())
        for cell in [(0, 0), (0, 1), (5, 5), (6, 5)]:
            self.board.shoot(cell)
        self.assertFalse(self.board.all_sunk())
        self.board.shoot((7, 5))
        self.assertTrue(self.board.all_sunk())

    def test_empty_board_is_not_all_sunk(self):
        self.assertFalse(Board().all_sunk())


if __name__ == "__main__":
    unittest.main()