"""Kompiuterio priešininkas: keturi sunkumo lygiai.

Visi lygiai naudoja tik tą informaciją, kurią turėtų ir žmogus: kur jau šauta,
kur pataikyta ir kurie laivai nuskandinti. Dabartinės partijos priešo laivų
padėties jie nežino.

- Lengvas:    šaudo atsitiktinai.
- Vidutinis:  atsitiktinai ieško, o pataikęs šaudo aplink pataikytą langelį.
- Sunkus:     kiekvienam langeliui skaičiuoja, kiek laivų išdėstymų per jį galimi
              (tikimybių metodas), ir šauna ten, kur tikimybė didžiausia.
- Mokantis:   kaip sunkus, bet papildomai žino, kur žaidėjas ankstesnėse partijose
              dažniausiai dėjo laivus, todėl pirmiausia šaudo ten.
"""

import random
from collections import Counter

from settings import GRID_SIZE

DIRECTIONS = [(-1, 0), (1, 0), (0, -1), (0, 1)]


# ---------- Pagalbinės funkcijos ----------
def _unshot_cells(board):
    return [
        (r, c)
        for r in range(GRID_SIZE)
        for c in range(GRID_SIZE)
        if (r, c) not in board.shots
    ]


def _unresolved_hits(board):
    """Pataikymai į laivus, kurie dar NENUSKANDINTI (juos reikia „baigti“)."""
    return {
        cell
        for cell, kind in board.shots.items()
        if kind == "hit" and not board.ship_at(cell).is_sunk
    }


def _neighbors(cell):
    r, c = cell
    for dr, dc in DIRECTIONS:
        n = (r + dr, c + dc)
        if 0 <= n[0] < GRID_SIZE and 0 <= n[1] < GRID_SIZE:
            yield n


# ---------- Lygiai ----------
class BaseAI:
    def __init__(self, memory=None):
        self.memory = memory        # naudoja tik lygis „Mokantis“

    def choose_shot(self, board):
        raise NotImplementedError


class EasyAI(BaseAI):
    """Lengvas: atsitiktinis šūvis į langelį, į kurį dar nešauta."""

    def choose_shot(self, board):
        return random.choice(_unshot_cells(board))


class MediumAI(BaseAI):
    """Vidutinis: ieško atsitiktinai, pataikęs šaudo į gretimus langelius."""

    def choose_shot(self, board):
        hits = _unresolved_hits(board)
        candidates = [
            n for h in hits for n in _neighbors(h) if n not in board.shots
        ]
        if candidates:
            return random.choice(candidates)
        return random.choice(_unshot_cells(board))


class HardAI(BaseAI):
    """Sunkus: tikimybių metodas.

    Kiekvienam likusiam (nenuskandintam) laivui peržiūrimos visos vietos, kuriose
    jis dar galėtų stovėti (neužeina ant prašautų langelių ir nuskandintų laivų).
    Kiekvienas langelis gauna taškų pagal tai, kiek tokių vietų per jį eina.
    Vietos, einančios per dar nebaigtus pataikymus, vertinamos daug daugiau,
    todėl pataikęs priešininkas natūraliai tęsia laivo kryptimi.
    """

    HIT_WEIGHT = 50

    def placement_weight(self, cells):
        """Kiek ši laivo vieta tikėtina pagal išankstines žinias (sunkiam lygiui visada 1)."""
        return 1.0

    def score_table(self, board):
        """Kiekvieno dar nešauto langelio įvertis: kuo didesnis, tuo labiau tikėtina, kad ten laivas."""
        shots = board.shots
        hits = _unresolved_hits(board)
        sunk_cells = {c for s in board.ships if s.is_sunk for c in s.cells}
        remaining = [s.length for s in board.ships if not s.is_sunk]

        score = {}
        for length, count in Counter(remaining).items():
            for r in range(GRID_SIZE):
                for c in range(GRID_SIZE):
                    for horizontal in (True, False):
                        if horizontal:
                            cells = [(r, c + i) for i in range(length)]
                        else:
                            cells = [(r + i, c) for i in range(length)]
                        if cells[-1][0] >= GRID_SIZE or cells[-1][1] >= GRID_SIZE:
                            continue
                        if any(shots.get(x) == "miss" or x in sunk_cells for x in cells):
                            continue
                        overlap = sum(1 for x in cells if x in hits)
                        weight = count * (1 + self.HIT_WEIGHT * overlap) * self.placement_weight(cells)
                        for x in cells:
                            if x not in shots:
                                score[x] = score.get(x, 0) + weight
        return score

    def choose_shot(self, board):
        score = self.score_table(board)
        if not score:
            return random.choice(_unshot_cells(board))
        best = max(score.values())
        return random.choice([cell for cell, v in score.items() if v == best])


class LearningAI(HardAI):
    """Mokantis: sunkus lygis + žinios, kur žaidėjas dažniausiai deda laivus.

    Kiekviena galima laivo vieta gauna svorį pagal tai, kiek dažnai žaidėjas ankstesnėse
    partijose laivus statė per tuos langelius. Taip AI pirmiausia šaudo ten, kur laivai
    labiausiai tikėtini, ir rečiau – ten, kur žaidėjas laivų paprastai nededa.
    """

    def __init__(self, memory=None):
        super().__init__(memory)
        # „Nuotrauka“ padaroma partijos pradžioje: AI žino tik tai, ko išmoko iš
        # ankstesnių partijų, o ne dabartinį išdėstymą.
        self.factors = memory.factor_table() if memory is not None else {}

    def placement_weight(self, cells):
        if not self.factors:
            return 1.0
        return sum(self.factors[c] for c in cells) / len(cells)


# (raktas, pavadinimas, aprašymas, klasė)
DIFFICULTIES = [
    ("easy", "Lengvas", "Kompiuteris šaudo atsitiktinai.", EasyAI),
    ("medium", "Vidutinis", "Pataikęs kompiuteris šaudo aplink pataikytą langelį.", MediumAI),
    ("hard", "Sunkus", "Kompiuteris skaičiuoja tikimybes ir tęsia laivo kryptimi.", HardAI),
    ("learning", "Mokantis",
     "Sunkaus lygio algoritmas + tavo laivų dėliojimo įpročiai (mokosi po kiekvienos partijos).",
     LearningAI),
]