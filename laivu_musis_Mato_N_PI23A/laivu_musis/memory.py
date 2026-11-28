"""AI atmintis: išmoksta, kuriuose langeliuose žaidėjas dažniausiai deda laivus."""

import os

import settings as S
from storage import DATA_DIR, load_json, save_json

MEMORY_FILE = os.path.join(DATA_DIR, "ai_memory.json")


class PlacementMemory:
    """Skaičiuoja, kiek kartų kiekviename langelyje stovėjo žaidėjo laivas.

    Saugoma faile data/ai_memory.json, todėl žinios išlieka ir paleidus žaidimą iš naujo.
    """

    def __init__(self, path=MEMORY_FILE):
        self.path = path
        self.games = 0
        self.counts = self._empty()
        self._load()

    @staticmethod
    def _empty():
        return [[0] * S.GRID_SIZE for _ in range(S.GRID_SIZE)]

    def _load(self):
        data = load_json(self.path, {})
        try:
            counts = data["counts"]
            games = int(data["games"])
            if len(counts) == S.GRID_SIZE and all(len(row) == S.GRID_SIZE for row in counts):
                self.counts = [[int(v) for v in row] for row in counts]
                self.games = games
        except (KeyError, TypeError, ValueError):
            pass    # failo nėra arba jis blogas – pradedame nuo tuščios atminties

    def save(self):
        save_json(self.path, {"games": self.games, "counts": self.counts})

    def record_fleet(self, board):
        """Įsimena vienos partijos žaidėjo laivų išdėstymą."""
        for ship in board.ships:
            for r, c in ship.cells:
                self.counts[r][c] += 1
        self.games += 1
        self.save()

    def reset(self):
        self.games = 0
        self.counts = self._empty()
        self.save()

    def frequency(self, cell):
        """Dalis partijų (0..1), kuriose šiame langelyje buvo laivas."""
        if self.games == 0:
            return 0.0
        r, c = cell
        return self.counts[r][c] / self.games

    def confidence(self):
        """Kiek pasitikėti atmintimi (0..1). Su viena partija mažai, su daug – beveik 1."""
        return self.games / (self.games + S.MEMORY_CONFIDENCE_K)

    def factor_table(self):
        """Kiekvieno langelio svoris AI skaičiavimuose.

        Jei laivas langelyje stovi lygiai taip dažnai, kaip atsitiktinai (17 %), svoris = 1.
        Dažniau – daugiau, rečiau – mažiau. Kuo mažiau partijų, tuo svoriai arčiau 1.
        """
        base = sum(S.SHIP_LENGTHS) / (S.GRID_SIZE ** 2)
        conf = self.confidence()
        table = {}
        for r in range(S.GRID_SIZE):
            for c in range(S.GRID_SIZE):
                rel = self.frequency((r, c)) / base
                table[(r, c)] = max(S.MEMORY_MIN_FACTOR, 1 + conf * (rel - 1))
        return table