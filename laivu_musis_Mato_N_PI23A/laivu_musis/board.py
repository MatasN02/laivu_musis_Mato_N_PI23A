"""Žaidimo laukas: laivų išdėstymas ir šūvių registravimas."""

import random

from settings import GRID_SIZE, SHIP_LENGTHS
from ship import Ship

MISS = "miss"
HIT = "hit"
SUNK = "sunk"


class Board:
    def __init__(self):
        self.ships = []
        self.shots = {}     # (eilutė, stulpelis) -> "hit" arba "miss"

    # ---------- Laivų išdėstymas ----------
    def occupied(self):
        return {cell for ship in self.ships for cell in ship.cells}

    @staticmethod
    def in_bounds(cell):
        r, c = cell
        return 0 <= r < GRID_SIZE and 0 <= c < GRID_SIZE

    def can_place(self, cells):
        """Tikrina ribas, persidengimą ir privalomą vandens langelį aplink laivą."""
        cells = list(cells)
        if not cells or not all(self.in_bounds(c) for c in cells):
            return False
        taken = self.occupied()
        if any(c in taken for c in cells):
            return False
        # Vieno langelio saugos zona taikoma ir įstrižai.
        for r, c in cells:
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    neighbor = (r + dr, c + dc)
                    if neighbor in taken:
                        return False
        # Laivas privalo būti vientisa tiesi atkarpa.
        rows = {r for r, _ in cells}
        cols = {c for _, c in cells}
        if len(rows) != 1 and len(cols) != 1:
            return False
        ordered = sorted(cells)
        if len(rows) == 1:
            return [c for _, c in ordered] == list(range(ordered[0][1], ordered[0][1] + len(cells)))
        ordered = sorted(cells, key=lambda cell: cell[0])
        return [r for r, _ in ordered] == list(range(ordered[0][0], ordered[0][0] + len(cells)))

    def place_ship(self, cells):
        """Deda laivą, jei galima. Grąžina True/False."""
        if not self.can_place(cells):
            return False
        self.ships.append(Ship(cells))
        return True

    def place_fleet_randomly(self, lengths=SHIP_LENGTHS, avoid=None, restarts=5000):
        """Atsitiktinai išdėsto laivyną, išlaikydamas vieno langelio tarpą.

        avoid – langeliai, kuriuose laivų būti negali (pvz., kito žaidėjo laivų vietos).
        restarts – kiek kartų daugiausia bandoma dėlioti iš naujo, kol metama RuntimeError.
        """
        lengths = list(lengths)
        avoid = set(avoid or ())
        # Perkrovimai leidžia atsitiktinai rasti sprendinį net ir tankiam laivynui.
        for _ in range(restarts):
            self.ships = []
            success = True
            for length in lengths:
                placed = False
                for _ in range(500):
                    horizontal = random.choice([True, False])
                    r = random.randrange(GRID_SIZE - (0 if horizontal else length - 1))
                    c = random.randrange(GRID_SIZE - (length - 1 if horizontal else 0))
                    cells = ([(r, c + i) for i in range(length)] if horizontal
                             else [(r + i, c) for i in range(length)])
                    if avoid and any(cell in avoid for cell in cells):
                        continue
                    if self.place_ship(cells):
                        placed = True
                        break
                if not placed:
                    success = False
                    break
            if success:
                return
        raise RuntimeError("Nepavyko atsitiktinai išdėstyti laivyno; bandykite dar kartą.")

    # ---------- Šaudymas ----------
    def ship_at(self, cell):
        for ship in self.ships:
            if cell in ship.cells:
                return ship
        return None

    def shoot(self, cell):
        """Šauna į langelį.

        Grąžina "miss", "hit" arba "sunk".
        Grąžina None, jei langelis už lauko ribų arba į jį jau šauta.
        """
        if not self.in_bounds(cell) or cell in self.shots:
            return None
        ship = self.ship_at(cell)
        if ship is None:
            self.shots[cell] = MISS
            return MISS
        ship.hit(cell)
        self.shots[cell] = HIT
        return SUNK if ship.is_sunk else HIT

    def all_sunk(self):
        return bool(self.ships) and all(s.is_sunk for s in self.ships)