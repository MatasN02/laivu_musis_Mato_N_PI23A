"""Žaidimo konstantos: matmenys, spalvos, laivų ilgiai."""

# --- Laukas ---
GRID_SIZE = 10          # 10x10 langelių
CELL = 40               # vieno langelio dydis pikseliais
BOARD_PX = GRID_SIZE * CELL

# --- Lango išdėstymas ---
MARGIN = 50             # kraštinė paraštė (čia telpa eilučių numeriai)
GAP = 90                # tarpas tarp dviejų laukų
TOP = 120               # vieta viršuje (pavadinimas, būsena, stulpelių raidės)
BOTTOM = 100            # vieta apačioje (pagalbos tekstas)

WIDTH = MARGIN * 2 + BOARD_PX * 2 + GAP
HEIGHT = TOP + BOARD_PX + BOTTOM

PLAYER_BOARD_POS = (MARGIN, TOP)
ENEMY_BOARD_POS = (MARGIN + BOARD_PX + GAP, TOP)

FPS = 60

# --- Laivai (klasikinė versija) ---
# Vienas 4 langelių, du 3, trys 2 ir keturi 1 langelio laivai (iš viso 20 langelių).
# Klasikinė taisyklė: laivai negali liestis nei kraštais, nei kampais (žr. board.py).
SHIP_LENGTHS = [4, 3, 3, 2, 2, 2, 1, 1, 1, 1]

# --- Taisyklė: pataikęs šauna dar kartą, kol prašauna ---
# True  = pataikymas suteikia papildomą šūvį (kas pataikė, tas tęsia)
# False = klasikinė taisyklė, ėjimai kaitaliojasi po kiekvieno šūvio
EXTRA_TURN_ON_HIT = True

# --- Priešo laivyno išdėstymas ---
# True = kompiuterio laivai niekada nestovi tuose pačiuose langeliuose, kur žaidėjo laivai
# (nesvarbu, ar žaidėjas juos dėjo ranka, ar atsitiktinai). Taip partija įdomesnė, nes
# priešo laivynas negali kartoti žaidėjo išdėstymo. False = priešo laivynas visiškai atsitiktinis.
ENEMY_AVOIDS_PLAYER_CELLS = True

# --- Kompiuterio ėjimo pauzė (ms), kad matytųsi, jog jis „galvoja“ ---
# (vertimo raktas iš i18n.py, milisekundės) – galima keisti nustatymų meniu
AI_DELAY_OPTIONS = [("delay.fast", 300), ("delay.normal", 700), ("delay.slow", 1200)]

# --- AI atmintis (lygis „Mokantis“) ---
# Kuo didesnis K, tuo daugiau partijų reikia, kol AI pradeda stipriai pasitikėti atmintimi.
MEMORY_CONFIDENCE_K = 4
# Mažiausias langelio svoris: net jei žaidėjas ten niekada nededa laivų, AI vis tiek
# gali ten šauti (žaidėjas gali pakeisti įpročius).
MEMORY_MIN_FACTOR = 0.15

# --- Istorija ---
HISTORY_LIMIT = 500     # kiek partijų daugiausia saugoma faile
HISTORY_SHOWN = 10      # kiek paskutinių partijų rodoma ekrane

# --- Spalvos (RGB) ---
BG = (15, 30, 50)
WATER = (30, 90, 150)
GRID_LINE = (15, 50, 100)
SHIP = (130, 140, 150)
SHIP_SUNK = (120, 30, 30)
HIT = (220, 50, 50)
MISS = (235, 240, 245)
HOVER = (255, 255, 255)
TEXT = (235, 240, 245)
TEXT_DIM = (150, 165, 185)
BTN = (35, 70, 115)
BTN_HOVER = (55, 105, 165)
BTN_BORDER = (90, 140, 200)
BTN_SELECTED = (70, 130, 200)
BTN_DISABLED = (28, 42, 62)
PREVIEW_OK = (90, 200, 120)
PREVIEW_BAD = (220, 80, 80)
HEAT_COLD = (25, 50, 85)
HEAT_HOT = (245, 175, 60)
WIN = (120, 220, 140)
LOSE = (240, 120, 110)