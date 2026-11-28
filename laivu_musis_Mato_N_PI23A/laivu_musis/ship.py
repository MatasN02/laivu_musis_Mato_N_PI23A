"""Laivo klasė."""


class Ship:
    """Vienas laivas: užima langelių sąrašą ir pamena, kuriuos jau pataikė."""

    def __init__(self, cells):
        self.cells = list(cells)    # [(eilutė, stulpelis), ...]
        self.hits = set()

    @property
    def length(self):
        return len(self.cells)

    def hit(self, cell):
        """Užregistruoja pataikymą. Grąžina True, jei šis langelis priklauso laivui."""
        if cell in self.cells:
            self.hits.add(cell)
            return True
        return False

    @property
    def is_sunk(self):
        return len(self.hits) == len(self.cells)
