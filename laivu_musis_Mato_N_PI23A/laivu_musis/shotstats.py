"""AI šūvių statistika: kur kompiuteris šaudo dažniau ir kur – pirmiausia."""

import os

import settings as S
from storage import DATA_DIR, load_json, save_json

SHOTS_FILE = os.path.join(DATA_DIR, "ai_shots.json")
EARLY = 20                  # kiek pirmųjų šūvių laikoma „ankstyvais“
GRIDS = ("early", "first", "order_sum", "order_n")


class ShotStats:
    """Kiekvienam sunkumo lygiui skaičiuoja, kur AI šaudė ankstesnėse partijose.

    Saugoma faile data/ai_shots.json. Kiekvienam langeliui laikoma:
    - early:     kiek partijų AI į jį šovė per pirmuosius EARLY šūvių;
    - first:     kiek partijų tai buvo pats pirmas šūvis;
    - order_sum: šūvių numerių suma (kartu su order_n duoda vidutinį šūvio numerį).
    """

    def __init__(self, path=SHOTS_FILE):
        self.path = path
        self.data = {}      # sunkumo raktas -> {"games": int, "early": [[..]], ...}
        self._load()

    @staticmethod
    def _empty_grid():
        return [[0] * S.GRID_SIZE for _ in range(S.GRID_SIZE)]

    def _entry(self, key):
        if key not in self.data:
            self.data[key] = {"games": 0, **{g: self._empty_grid() for g in GRIDS}}
        return self.data[key]

    def _load(self):
        raw = load_json(self.path, {})
        if not isinstance(raw, dict):
            return
        n = S.GRID_SIZE
        for key, entry in raw.items():
            try:
                games = int(entry["games"])
                grids = {g: [[int(v) for v in row] for row in entry[g]] for g in GRIDS}
                if games < 0 or any(len(grid) != n or any(len(row) != n for row in grid)
                                    for grid in grids.values()):
                    continue
            except (KeyError, TypeError, ValueError):
                continue        # sugadintas įrašas praleidžiamas
            self.data[key] = {"games": games, **grids}

    def save(self):
        save_json(self.path, self.data)

    def record_game(self, key, shots):
        """Įrašo vienos partijos AI šūvius (langelių sąrašas šaudymo tvarka)."""
        entry = self._entry(key)
        for number, (r, c) in enumerate(shots, start=1):
            entry["order_sum"][r][c] += number
            entry["order_n"][r][c] += 1
            if number <= EARLY:
                entry["early"][r][c] += 1
            if number == 1:
                entry["first"][r][c] += 1
        entry["games"] += 1
        self.save()

    def reset(self):
        self.data = {}
        self.save()

    def games(self, key):
        return self.data.get(key, {}).get("games", 0)

    def early_share(self, key, cell):
        """Dalis partijų (0..1), kuriose AI į langelį šovė per pirmuosius EARLY šūvių."""
        games = self.games(key)
        if games == 0:
            return 0.0
        r, c = cell
        return self.data[key]["early"][r][c] / games

    def avg_order(self, key, cell):
        """Vidutinis šūvio numeris, kada AI šauna į langelį (arba None, jei niekada nešovė)."""
        entry = self.data.get(key)
        r, c = cell
        if not entry or entry["order_n"][r][c] == 0:
            return None
        return entry["order_sum"][r][c] / entry["order_n"][r][c]

    def top_first(self, key):
        """Dažniausias pirmasis šūvis: (langelis, dalis partijų) arba None."""
        entry = self.data.get(key)
        if not entry or entry["games"] == 0:
            return None
        best = max(((r, c) for r in range(S.GRID_SIZE) for c in range(S.GRID_SIZE)),
                   key=lambda cell: entry["first"][cell[0]][cell[1]])
        count = entry["first"][best[0]][best[1]]
        return (best, count / entry["games"]) if count else None