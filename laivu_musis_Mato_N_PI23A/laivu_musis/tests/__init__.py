"""Automatiniai testai.

Visi testai veikia su dirbtine Pygame versija (be lango ir be garso įrenginio), todėl
juos galima paleisti bet kur. Ji įjungiama čia, prieš importuojant žaidimo modulius.

Paleidimas (iš projekto aplanko, kuriame yra main.py):
    python -m unittest discover -s tests -t . -v
"""

import sys

from . import fake_pygame

sys.modules["pygame"] = fake_pygame.make()