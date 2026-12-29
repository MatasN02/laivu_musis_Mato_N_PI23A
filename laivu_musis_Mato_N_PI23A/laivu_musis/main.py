"""Laivų mūšis – pagrindinis failas. Paleisk: python main.py"""

import os
import sys
import time
from collections import Counter

import pygame

import settings as S
from ai import DIFFICULTIES
from board import HIT, MISS, SUNK, Board
from effects import EffectManager, Explosion, Splash, SunkFlash, cell_center, draw_waves, lerp_color
from memory import PlacementMemory
from savegame import delete_save, load_game, save_game
from shotstats import EARLY, ShotStats
from sound import SoundManager
from storage import DATA_DIR, History, load_settings, save_settings
from ui import Button
from i18n import LANGUAGES, set_language, tr

COLUMNS = "ABCDEFGHIJ"
BUTTON_SCREENS = ("menu", "difficulty", "settings", "results", "placing")
DIFF_KEYS = [d[0] for d in DIFFICULTIES]


def diff_name(key):
    """Sunkumo lygio pavadinimas dabartine kalba."""
    return tr(f"diff.{key}.name")


def coord_name(cell):
    """(2, 1) -> 'B3'."""
    r, c = cell
    return f"{COLUMNS[c]}{r + 1}"


def cell_at(pos, origin):
    """Pelės pozicija -> (eilutė, stulpelis) arba None, jei už lauko."""
    x, y = pos
    ox, oy = origin
    if ox <= x < ox + S.BOARD_PX and oy <= y < oy + S.BOARD_PX:
        return ((y - oy) // S.CELL, (x - ox) // S.CELL)
    return None


def fmt_time(seconds):
    """83 -> '1:23'."""
    if not isinstance(seconds, (int, float)):
        return "-"
    seconds = int(seconds)
    return f"{seconds // 60}:{seconds % 60:02d}"


class Game:
    # Būsenos: "menu", "difficulty", "settings", "results", "placing",
    #          "playing", "won", "lost"

    def __init__(self, data_dir=DATA_DIR):
        pygame.init()
        # Nustatymai (išsaugomi faile ir išlieka paleidus žaidimą iš naujo)
        self.settings_path = os.path.join(data_dir, "settings.json")
        cfg = load_settings(self.settings_path)
        self.language = cfg["language"]
        set_language(self.language)
        self.fullscreen = cfg["fullscreen"]
        pygame.display.set_caption(tr("window.caption"))
        self.screen = self.make_screen()
        self.clock = pygame.time.Clock()

        names = "segoeui,arial,dejavusans,freesans"
        self.font_title = pygame.font.SysFont(names, 38, bold=True)
        self.font = pygame.font.SysFont(names, 22)
        self.font_btn = pygame.font.SysFont(names, 26)
        self.font_small = pygame.font.SysFont(names, 17)
        self.font_label = pygame.font.SysFont(names, 16, bold=True)
        self.font_big = pygame.font.SysFont(names, 52, bold=True)

        # Failai (data_dir galima pakeisti, pvz., testuose)
        self.save_path = os.path.join(data_dir, "savegame.json")
        self.history = History(os.path.join(data_dir, "history.json"))
        self.memory = PlacementMemory(os.path.join(data_dir, "ai_memory.json"))
        self.shot_stats = ShotStats(os.path.join(data_dir, "ai_shots.json"))

        self.extra_turn = cfg["extra_turn"]
        self.delay_index = cfg["delay_index"]      # S.AI_DELAY_OPTIONS indeksas
        self.animations = cfg["animations"]
        self.sound = SoundManager(cfg["sound"])
        self.fx = EffectManager()
        self.anim_time = 0

        self.running = True
        self.difficulty = DIFFICULTIES[0]
        self.results_tab = "history"            # "history", "records", "memory", "shots"
        self.confirm = None                     # kurią kortelę prašoma patvirtinti išvalyti
        self.shots_diff = "hard"                # kurio lygio šūviai rodomi kortelėje „AI šūviai“
        self.shots_mode = "early"               # "early", "order" arba "calc"
        self._calc_cache = {}                   # (lygis, atminties partijos) -> įverčių lentelė
        self.save_data = None                   # neužbaigta išsaugota partija (arba None)

        # Partijos kintamieji (užpildomi begin_placement / start_battle / resume_game)
        self.player = Board()
        self.enemy = Board()
        self.ai = None
        self.horizontal = True          # laivo kryptis dėliojant
        self.random_used = False        # ar naudotas „Atsitiktinai“ (AI mokosi iš abiejų tipų)
        self.fleet_manual = False
        self.turn = "player"
        self.message = ""
        self.end_notes = []
        self.ai_ready_at = 0
        self.started_at = 0.0
        self.player_shots = 0
        self.player_hits = 0
        self.computer_shots = 0
        self.state = "menu"
        self.refresh_save()

    def make_screen(self):
        """Sukuria langą. SCALED išlaiko žaidimo išdėstymą ir pritaiko jį prie viso ekrano."""
        flags = pygame.SCALED
        if self.fullscreen:
            flags |= pygame.FULLSCREEN
        try:
            return pygame.display.set_mode((S.WIDTH, S.HEIGHT), flags)
        except pygame.error:
            self.fullscreen = False
            return pygame.display.set_mode((S.WIDTH, S.HEIGHT))

    @property
    def ai_delay(self):
        return S.AI_DELAY_OPTIONS[self.delay_index][1]

    def persist_settings(self):
        save_settings({
            "extra_turn": self.extra_turn,
            "delay_index": self.delay_index,
            "sound": self.sound.enabled,
            "animations": self.animations,
            "language": self.language,
            "fullscreen": self.fullscreen,
        }, self.settings_path)

    # ---------- Laivų išdėstymas ----------
    def begin_placement(self, difficulty=None):
        """Pereina į laivų dėliojimą (su dabar pasirinktu arba nurodytu sunkumu)."""
        if difficulty is not None:
            self.difficulty = difficulty
        self.player = Board()
        self.enemy = Board()
        self.horizontal = True
        self.random_used = False
        self.state = "placing"
        self.update_placing_message()

    def current_length(self):
        """Kito dedamo laivo ilgis arba None, jei visi jau padėti."""
        n = len(self.player.ships)
        return S.SHIP_LENGTHS[n] if n < len(S.SHIP_LENGTHS) else None

    def fleet_complete(self):
        return len(self.player.ships) == len(S.SHIP_LENGTHS)

    def preview_cells(self, anchor):
        """Langeliai, kuriuos užimtų dedamas laivas, jei pelė ties anchor.

        Jei laivas išlįstų už lauko, jis pastumiamas atgal, kad kraštuose būtų lengva dėti.
        """
        length = self.current_length()
        if length is None or anchor is None:
            return []
        r, c = anchor
        if self.horizontal:
            c = min(c, S.GRID_SIZE - length)
            return [(r, c + i) for i in range(length)]
        r = min(r, S.GRID_SIZE - length)
        return [(r + i, c) for i in range(length)]

    def update_placing_message(self):
        length = self.current_length()
        if length is None:
            self.message = tr("place.done")
        else:
            direction = tr("dir.h" if self.horizontal else "dir.v")
            self.message = tr("place.next", length=length, direction=direction)

    def place_at(self, anchor):
        cells = self.preview_cells(anchor)
        if not cells:
            return
        if self.player.place_ship(cells):
            self.sound.play("place")
            self.update_placing_message()
        else:
            self.sound.play("error")
            self.message = tr("place.bad")

    def rotate(self):
        self.sound.play("rotate")
        self.horizontal = not self.horizontal
        self.update_placing_message()

    def undo_ship(self):
        if self.player.ships:
            self.player.ships.pop()
            self.update_placing_message()

    def clear_ships(self):
        self.player = Board()
        self.random_used = False
        self.update_placing_message()

    def random_fleet(self):
        self.player = Board()
        self.player.place_fleet_randomly()
        self.random_used = True
        self.update_placing_message()

    # ---------- Partija ----------
    def make_enemy_fleet(self):
        """Atsitiktinis priešo laivynas, kuris (pagal nustatymą) nestovi žaidėjo laivų langeliuose."""
        enemy = Board()
        if S.ENEMY_AVOIDS_PLAYER_CELLS:
            player_cells = {cell for ship in self.player.ships for cell in ship.cells}
            try:
                enemy.place_fleet_randomly(avoid=player_cells, restarts=300)
                return enemy
            except RuntimeError:        # labai retas atvejis: laisvų vietų nebeužtenka
                enemy = Board()
        enemy.place_fleet_randomly()
        return enemy

    def start_battle(self):
        if not self.fleet_complete():
            return
        self.enemy = self.make_enemy_fleet()
        # AI sukuriamas PRIEŠ įrašant šį išdėstymą į atmintį, todėl jo nežino.
        self.ai = self.difficulty[3](self.memory)
        self.fleet_manual = not self.random_used
        self.turn = "player"
        self.state = "playing"
        self.message = tr("game.yourturn")
        self.end_notes = []
        self.ai_ready_at = 0
        self.player_shots = 0
        self.player_hits = 0
        self.computer_shots = 0
        self.started_at = time.monotonic()
        self.fx.clear()
        self.autosave()

    def finish_game(self, result):
        """Baigia partiją: išsaugo istoriją ir papildo AI atmintį (iš rankinio ir iš atsitiktinio išdėstymo)."""
        self.state = result
        self.sound.play("win" if result == "won" else "lose")
        delete_save(self.save_path)             # baigtos partijos tęsti nebereikia
        self.save_data = None
        duration = int(time.monotonic() - self.started_at)
        key = self.difficulty[0]
        self.end_notes = []

        if result == "won":
            best = self.history.records([key])[key]["best_shots"]
            if best is None:
                self.end_notes.append(tr("note.first"))
            elif self.player_shots < best:
                self.end_notes.append(tr("note.record", shots=self.player_shots))

        accuracy = 100 * self.player_hits / self.player_shots if self.player_shots else 0
        self.history.add({
            "date": time.strftime("%Y-%m-%d %H:%M"),
            "difficulty": key,
            "result": result,
            "shots": self.player_shots,
            "hits": self.player_hits,
            "accuracy": round(accuracy, 1),
            "ai_shots": self.computer_shots,
            "duration": duration,
            "manual": self.fleet_manual,
            "extra_turn": self.extra_turn,
        })

        # Mokomasi iš abiejų tipų išdėstymų: rankinių ir atsitiktinių.
        self.memory.record_fleet(self.player)
        kind = "note.learned.manual" if self.fleet_manual else "note.learned.random"
        self.end_notes.append(tr(kind, n=self.memory.games))
        # Kur AI šaudė (šūviai laukelyje išlieka šaudymo tvarka): rodoma kortelėje „AI šūviai“.
        self.shot_stats.record_game(key, list(self.player.shots))

    def shot_feedback(self, origin, board, cell, result, silent=False):
        """Garsas ir vaizdo efektai po šūvio (žaidimo logikos nekeičia)."""
        if not silent:
            self.sound.play(result)         # "miss", "hit" arba "sunk"
        if not self.animations:
            return
        center = cell_center(origin, cell)
        if result == MISS:
            self.fx.add(Splash(center))
            return
        self.fx.add(Explosion(center))
        if result == SUNK:
            ox, oy = origin
            rects = [pygame.Rect(ox + c * S.CELL + 3, oy + r * S.CELL + 3, S.CELL - 6, S.CELL - 6)
                     for r, c in board.ship_at(cell).cells]
            self.fx.add(SunkFlash(rects))

    def player_shoot(self, cell):
        result = self.enemy.shoot(cell)
        if result is None:
            return  # jau šauta čia
        self.player_shots += 1
        if result in (HIT, SUNK):
            self.player_hits += 1
        key = {MISS: "msg.p.miss", HIT: "msg.p.hit"}.get(result, "msg.p.sunk")
        self.message = tr(key, cell=coord_name(cell))

        finished = self.enemy.all_sunk()
        self.shot_feedback(S.ENEMY_BOARD_POS, self.enemy, cell, result, silent=finished)
        if finished:
            self.message = tr("msg.p.win")
            self.finish_game("won")
            return
        if result in (HIT, SUNK) and self.extra_turn:
            self.message += tr("msg.p.again")
        else:
            self.turn = "computer"
            self.ai_ready_at = pygame.time.get_ticks() + self.ai_delay
        self.autosave()

    def computer_shoot(self):
        cell = self.ai.choose_shot(self.player)
        result = self.player.shoot(cell)
        self.computer_shots += 1
        key = {MISS: "msg.c.miss", HIT: "msg.c.hit"}.get(result, "msg.c.sunk")
        text = tr(key, cell=coord_name(cell))

        finished = self.player.all_sunk()
        self.shot_feedback(S.PLAYER_BOARD_POS, self.player, cell, result, silent=finished)
        if finished:
            self.message = tr("msg.c.win")
            self.finish_game("lost")
            return
        if result in (HIT, SUNK) and self.extra_turn:
            self.message = text + tr("msg.c.again")
            self.ai_ready_at = pygame.time.get_ticks() + self.ai_delay
        else:
            self.message = text + tr("msg.c.yourturn")
            self.turn = "player"
        self.autosave()

    # ---------- Išsaugojimas ir tęsimas ----------
    def refresh_save(self):
        self.save_data = load_game(self.save_path, DIFF_KEYS)

    def autosave(self):
        """Išsaugo dabartinę partiją (kviečiama po kiekvieno šūvio)."""
        save_game(self.save_path, {
            "difficulty": self.difficulty[0],
            "turn": self.turn,
            "message": self.message,
            "player": self.player,
            "enemy": self.enemy,
            "player_shots": self.player_shots,
            "player_hits": self.player_hits,
            "computer_shots": self.computer_shots,
            "elapsed": time.monotonic() - self.started_at,
            "fleet_manual": self.fleet_manual,
        })

    def resume_game(self):
        data = self.save_data
        if data is None:
            return
        self.difficulty = next(d for d in DIFFICULTIES if d[0] == data["difficulty"])
        self.player = data["player"]
        self.enemy = data["enemy"]
        self.ai = self.difficulty[3](self.memory)
        self.fleet_manual = data["fleet_manual"]
        self.random_used = not self.fleet_manual
        self.player_shots = data["player_shots"]
        self.player_hits = data["player_hits"]
        self.computer_shots = data["computer_shots"]
        self.started_at = time.monotonic() - data["elapsed"]
        self.turn = data["turn"]
        self.end_notes = []
        self.fx.clear()
        if self.turn == "computer":
            self.ai_ready_at = pygame.time.get_ticks() + self.ai_delay
            self.message = tr("msg.resume.comp")
        else:
            self.message = tr("msg.resume.you")
        self.state = "playing"

    def resume_hint(self):
        d = self.save_data
        if d is None:
            return tr("resume.none")
        return tr("resume.info", difficulty=diff_name(d["difficulty"]),
                  shots=d["player_shots"], saved=d["saved_at"])

    # ---------- Meniu veiksmai ----------
    def open_menu(self):
        self.confirm = None
        self.refresh_save()
        self.state = "menu"

    def open_difficulty(self):
        self.state = "difficulty"

    def open_settings(self):
        self.state = "settings"

    def open_results(self):
        self.confirm = None
        self.shots_diff = self.difficulty[0]
        self.state = "results"

    def set_tab(self, tab):
        self.results_tab = tab
        self.confirm = None

    def set_shots_diff(self, key):
        self.shots_diff = key

    def set_shots_mode(self, mode):
        self.shots_mode = mode

    def calc_scores(self):
        """Kaip AI vertina langelius prieš pirmą šūvį (None – lygis šaudo atsitiktinai)."""
        key = (self.shots_diff, self.memory.games)
        if key not in self._calc_cache:
            entry = next(d for d in DIFFICULTIES if d[0] == self.shots_diff)
            ai = entry[3](self.memory)
            scores = None
            if hasattr(ai, "score_table"):
                board = Board()
                board.place_fleet_randomly()        # reikia tik laivų ilgių
                scores = ai.score_table(board)
            self._calc_cache[key] = scores
        return self._calc_cache[key]

    def request_clear(self):
        """Pirmas paspaudimas prašo patvirtinti, antras išvalo."""
        if self.confirm == self.results_tab:
            if self.results_tab == "history":
                self.history.clear()
            elif self.results_tab == "shots":
                self.shot_stats.reset()
            else:
                self.memory.reset()
            self.confirm = None
        else:
            self.confirm = self.results_tab

    def quit(self):
        self.running = False

    def toggle_extra_turn(self):
        self.extra_turn = not self.extra_turn
        self.persist_settings()

    def cycle_delay(self):
        self.delay_index = (self.delay_index + 1) % len(S.AI_DELAY_OPTIONS)
        self.persist_settings()

    def toggle_sound(self):
        self.sound.enabled = not self.sound.enabled
        self.persist_settings()

    def toggle_animations(self):
        self.animations = not self.animations
        self.fx.clear()
        self.persist_settings()

    def cycle_language(self):
        """Perjungia kitą kalbą; visi tekstai perpiešiami nauja kalba iškart."""
        self.language = LANGUAGES[(LANGUAGES.index(self.language) + 1) % len(LANGUAGES)]
        set_language(self.language)
        pygame.display.set_caption(tr("window.caption"))
        self.persist_settings()

    def toggle_fullscreen(self):
        self.fullscreen = not self.fullscreen
        self.screen = self.make_screen()
        self.persist_settings()

    def current_buttons(self):
        """Dabartinio ekrano mygtukai: sąrašas (mygtukas, veiksmas)."""
        cx = S.WIDTH // 2
        if self.state == "menu":
            return [
                (Button(tr("btn.resume"), (cx, 225), hint=self.resume_hint(),
                        enabled=self.save_data is not None), self.resume_game),
                (Button(tr("btn.play"), (cx, 290)), self.open_difficulty),
                (Button(tr("btn.results"), (cx, 355)), self.open_results),
                (Button(tr("btn.settings"), (cx, 420)), self.open_settings),
                (Button(tr("btn.exit"), (cx, 485)), self.quit),
            ]
        if self.state == "difficulty":
            items = []
            for i, entry in enumerate(DIFFICULTIES):
                btn = Button(tr(f"diff.{entry[0]}.name"), (cx, 225 + i * 62),
                             hint=tr(f"diff.{entry[0]}.desc"))
                items.append((btn, lambda e=entry: self.begin_placement(e)))
            back_y = 225 + len(DIFFICULTIES) * 62 + 10
            items.append((Button(tr("btn.back"), (cx, back_y)), self.open_menu))
            return items
        if self.state == "settings":
            yes_no = tr("yes" if self.extra_turn else "no")
            delay = tr(S.AI_DELAY_OPTIONS[self.delay_index][0])
            sound = tr("on.m" if self.sound.enabled else "off.m")
            anim = tr("on.f" if self.animations else "off.f")
            full = tr("on.m" if self.fullscreen else "off.m")
            sound_hint = tr("set.sound.hint" if self.sound.available else "set.sound.none")
            size = (520, 44)
            ys = [215 + i * 50 for i in range(7)]
            return [
                (Button(tr("set.extra", value=yes_no), (cx, ys[0]), size=size,
                        hint=tr("set.extra.hint")), self.toggle_extra_turn),
                (Button(tr("set.speed", value=delay), (cx, ys[1]), size=size,
                        hint=tr("set.speed.hint")), self.cycle_delay),
                (Button(tr("set.sound", value=sound), (cx, ys[2]), size=size, hint=sound_hint),
                 self.toggle_sound),
                (Button(tr("set.anim", value=anim), (cx, ys[3]), size=size,
                        hint=tr("set.anim.hint")), self.toggle_animations),
                (Button(tr("set.lang", value=tr(f"lang.{self.language}")), (cx, ys[4]), size=size,
                        hint=tr("set.lang.hint")), self.cycle_language),
                (Button(tr("set.full", value=full), (cx, ys[5]), size=size,
                        hint=tr("set.full.hint")), self.toggle_fullscreen),
                (Button(tr("btn.back"), (cx, ys[6]), size=(320, 44)), self.open_menu),
            ]
        if self.state == "results":
            tabs = [("history", tr("tab.history")), ("records", tr("tab.records")),
                    ("memory", tr("tab.memory")), ("shots", tr("tab.shots"))]
            items = []
            for i, (key, label) in enumerate(tabs):
                btn = Button(label, (cx + int((i - 1.5) * 190), 105), size=(180, 40),
                             selected=(self.results_tab == key))
                items.append((btn, lambda k=key: self.set_tab(k)))
            items.append((Button(tr("btn.back"), (cx - 250, 548), size=(200, 40)), self.open_menu))
            if self.results_tab in ("history", "memory", "shots"):
                if self.confirm == self.results_tab:
                    label = tr("res.confirm")
                elif self.results_tab == "history":
                    label = tr("res.clear.history")
                elif self.results_tab == "shots":
                    label = tr("res.clear.shots")
                else:
                    label = tr("res.clear.memory")
                items.append((Button(label, (cx + 140, 548), size=(380, 40)), self.request_clear))
            if self.results_tab == "shots":
                for i, entry in enumerate(DIFFICULTIES):        # kurio lygio šūviai
                    btn = Button(diff_name(entry[0]), (532 + i * 110, 205), size=(105, 32),
                                 selected=(self.shots_diff == entry[0]))
                    items.append((btn, lambda k=entry[0]: self.set_shots_diff(k)))
                modes = [("early", tr("shots.mode.early", n=EARLY)), ("order", tr("shots.mode.order")),
                         ("calc", tr("shots.mode.calc"))]
                for i, (mkey, label) in enumerate(modes):       # ką rodyti
                    btn = Button(label, (560 + i * 166, 245), size=(160, 32),
                                 selected=(self.shots_mode == mkey))
                    items.append((btn, lambda m=mkey: self.set_shots_mode(m)))
            return items
        if self.state == "placing":
            pcx = S.ENEMY_BOARD_POS[0] + S.BOARD_PX // 2
            has_ships = bool(self.player.ships)
            return [
                (Button(tr("btn.random"), (pcx, 285), size=(300, 42)), self.random_fleet),
                (Button(tr("btn.undo"), (pcx, 335), size=(300, 42), enabled=has_ships),
                 self.undo_ship),
                (Button(tr("btn.clear"), (pcx, 385), size=(300, 42), enabled=has_ships),
                 self.clear_ships),
                (Button(tr("btn.start"), (pcx, 445), size=(300, 50), enabled=self.fleet_complete()),
                 self.start_battle),
                (Button(tr("btn.back"), (pcx, 497), size=(300, 40)), self.open_difficulty),
            ]
        return []

    # ---------- Įvestis ----------
    def handle_event(self, event):
        if event.type == pygame.QUIT:
            self.running = False
        elif event.type == pygame.KEYDOWN:
            self.on_key(event.key)
        elif event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:
                self.on_left_click(event.pos)
            elif event.button == 3 and self.state == "placing":
                self.rotate()
        elif event.type == pygame.MOUSEWHEEL and self.state == "placing":
            self.rotate()

    def on_key(self, key):
        if key == pygame.K_F11:
            self.toggle_fullscreen()
            return
        if key == pygame.K_ESCAPE:
            if self.state == "menu":
                self.running = False
            else:
                self.open_menu()        # vyksta partija lieka išsaugota, galima tęsti
        elif self.state == "placing":
            if key == pygame.K_r:
                self.rotate()
            elif key in (pygame.K_BACKSPACE, pygame.K_z):
                self.undo_ship()
            elif key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.start_battle()
        elif key == pygame.K_r and self.state in ("playing", "won", "lost"):
            self.begin_placement()      # nauja partija (to paties sunkumo)

    def on_left_click(self, pos):
        if self.state == "playing":
            if self.turn == "player":
                cell = cell_at(pos, S.ENEMY_BOARD_POS)
                if cell is not None:
                    self.player_shoot(cell)
        elif self.state in BUTTON_SCREENS:
            if self.state == "placing":
                cell = cell_at(pos, S.PLAYER_BOARD_POS)
                if cell is not None:
                    self.place_at(cell)
                    return
            for btn, action in self.current_buttons():
                if btn.contains(pos) and btn.enabled:
                    self.sound.play("click")
                    action()
                    break

    def update(self, dt=0):
        self.anim_time += dt
        self.fx.update(dt)
        if (
            self.state == "playing"
            and self.turn == "computer"
            and pygame.time.get_ticks() >= self.ai_ready_at
        ):
            self.computer_shoot()

    # ---------- Piešimas ----------
    def draw_text(self, text, font, color, center=None, topleft=None):
        surf = font.render(text, True, color)
        rect = surf.get_rect()
        if center:
            rect.center = center
        if topleft:
            rect.topleft = topleft
        self.screen.blit(surf, rect)

    def draw_board(self, board, origin, show_ships, hover=None):
        ox, oy = origin
        cell = S.CELL
        pygame.draw.rect(self.screen, S.WATER, (ox, oy, S.BOARD_PX, S.BOARD_PX))
        if self.animations:
            draw_waves(self.screen, (ox, oy, S.BOARD_PX, S.BOARD_PX), self.anim_time)

        # Laivai (savo lauke visada, priešo – tik nuskandinti)
        for ship in board.ships:
            if show_ships or ship.is_sunk:
                color = S.SHIP_SUNK if ship.is_sunk else S.SHIP
                for r, c in ship.cells:
                    rect = pygame.Rect(ox + c * cell + 3, oy + r * cell + 3, cell - 6, cell - 6)
                    pygame.draw.rect(self.screen, color, rect, border_radius=8)

        # Šūviai
        for (r, c), kind in board.shots.items():
            cx = ox + c * cell + cell // 2
            cy = oy + r * cell + cell // 2
            if kind == "hit":
                d = cell // 2 - 9
                pygame.draw.line(self.screen, S.HIT, (cx - d, cy - d), (cx + d, cy + d), 5)
                pygame.draw.line(self.screen, S.HIT, (cx - d, cy + d), (cx + d, cy - d), 5)
            else:
                pygame.draw.circle(self.screen, S.MISS, (cx, cy), 6)

        # Žymeklis ant priešo lauko
        if hover is not None and hover not in board.shots:
            r, c = hover
            rect = pygame.Rect(ox + c * cell, oy + r * cell, cell, cell)
            pygame.draw.rect(self.screen, S.HOVER, rect, 3)

        # Tinklelis
        for i in range(S.GRID_SIZE + 1):
            pygame.draw.line(self.screen, S.GRID_LINE, (ox, oy + i * cell), (ox + S.BOARD_PX, oy + i * cell), 1)
            pygame.draw.line(self.screen, S.GRID_LINE, (ox + i * cell, oy), (ox + i * cell, oy + S.BOARD_PX), 1)

        # Koordinačių žymėjimas
        for i in range(S.GRID_SIZE):
            self.draw_text(COLUMNS[i], self.font_label, S.TEXT_DIM, center=(ox + i * cell + cell // 2, oy - 14))
            self.draw_text(str(i + 1), self.font_label, S.TEXT_DIM, center=(ox - 16, oy + i * cell + cell // 2))

    def draw_menu(self):
        cx = S.WIDTH // 2
        self.draw_text(tr("app.title"), self.font_big, S.TEXT, center=(cx, 100))
        subtitles = {"menu": "", "difficulty": tr("sub.difficulty"), "settings": tr("sub.settings")}
        if subtitles[self.state]:
            self.draw_text(subtitles[self.state], self.font_btn, S.TEXT_DIM, center=(cx, 170))

        mouse = pygame.mouse.get_pos()
        hint = ""
        for btn, _ in self.current_buttons():
            btn.draw(self.screen, self.font_btn, mouse)
            if btn.contains(mouse):
                hint = btn.hint
        if hint:
            self.draw_text(hint, self.font_small, S.TEXT_DIM, center=(cx, S.HEIGHT - 60))
        esc = tr("esc.exit" if self.state == "menu" else "esc.back")
        self.draw_text(esc, self.font_small, S.TEXT_DIM, center=(cx, S.HEIGHT - 30))

    def draw_placing(self):
        cx = S.WIDTH // 2
        px, py = S.PLAYER_BOARD_POS
        pcx = S.ENEMY_BOARD_POS[0] + S.BOARD_PX // 2

        self.draw_text(tr("place.title"), self.font_title, S.TEXT, center=(cx, 30))
        self.draw_text(self.message, self.font, S.TEXT, center=(cx, 66))
        self.draw_text(tr("place.yourfleet"), self.font_small, S.TEXT_DIM, center=(px + S.BOARD_PX // 2, py - 32))
        self.draw_text(tr("place.ships"), self.font_small, S.TEXT_DIM, center=(pcx, py - 32))
        self.draw_board(self.player, S.PLAYER_BOARD_POS, show_ships=True)

        # Dedamo laivo peržiūra po pele (žalia – galima, raudona – negalima)
        cells = self.preview_cells(cell_at(pygame.mouse.get_pos(), S.PLAYER_BOARD_POS))
        if cells:
            color = S.PREVIEW_OK if self.player.can_place(cells) else S.PREVIEW_BAD
            for r, c in cells:
                rect = pygame.Rect(px + c * S.CELL + 3, py + r * S.CELL + 3, S.CELL - 6, S.CELL - 6)
                pygame.draw.rect(self.screen, color, rect, border_radius=8)

        # Laivų sąrašas dešinėje, sugrupuotas pagal ilgį (pvz., 1 langelio laivų yra keturi)
        x0 = pcx - 150
        placed = Counter(ship.length for ship in self.player.ships)
        current = self.current_length()
        for i, (length, total) in enumerate(sorted(Counter(S.SHIP_LENGTHS).items(), reverse=True)):
            y = 128 + i * 30
            done = placed[length]
            complete = done == total
            color = S.SHIP if complete else (S.HOVER if length == current else S.TEXT_DIM)
            for k in range(length):
                rect = pygame.Rect(x0 + k * 22, y, 20, 20)
                if complete:
                    pygame.draw.rect(self.screen, color, rect, border_radius=4)
                else:
                    pygame.draw.rect(self.screen, color, rect, 2, border_radius=4)
            status = f"{done}/{total}"
            if length == current:
                status += "  " + tr("place.now")
            self.draw_text(status, self.font_small, S.TEXT_DIM, topleft=(x0 + 4 * 22 + 14, y + 1))

        mouse = pygame.mouse.get_pos()
        for btn, _ in self.current_buttons():
            btn.draw(self.screen, self.font_btn, mouse)

        y = S.TOP + S.BOARD_PX + 22
        self.draw_text(tr("place.help1"),
                       self.font_small, S.TEXT, center=(cx, y))
        self.draw_text(tr("place.help2"),
                       self.font_small, S.TEXT_DIM, center=(cx, y + 26))

    def draw_results(self):
        cx = S.WIDTH // 2
        self.draw_text(tr("res.title"), self.font_title, S.TEXT, center=(cx, 40))
        mouse = pygame.mouse.get_pos()
        for btn, _ in self.current_buttons():
            btn.draw(self.screen, self.font_small if btn.h < 36 else self.font_btn, mouse)
        if self.results_tab == "history":
            self.draw_history_tab()
        elif self.results_tab == "records":
            self.draw_records_tab()
        elif self.results_tab == "shots":
            self.draw_shots_tab()
        else:
            self.draw_memory_tab()

    def draw_history_tab(self):
        games = self.history.recent(S.HISTORY_SHOWN)
        if not games:
            self.draw_text(tr("hist.empty"), self.font, S.TEXT_DIM,
                           center=(S.WIDTH // 2, 300))
            return
        cols = [(tr("col.date"), 70), (tr("col.difficulty"), 250), (tr("col.result"), 370),
                (tr("col.shots"), 500), (tr("col.accuracy"), 590), (tr("col.duration"), 710),
                (tr("col.placement"), 800)]
        for title, x in cols:
            self.draw_text(title, self.font_small, S.TEXT_DIM, topleft=(x, 150))
        for i, g in enumerate(games):
            y = 182 + i * 30
            won = g.get("result") == "won"
            acc = g.get("accuracy")
            values = [
                (str(g.get("date", "-")), S.TEXT),
                (diff_name(g["difficulty"]) if g.get("difficulty") in DIFF_KEYS else "?", S.TEXT),
                (tr("res.won" if won else "res.lost"), S.WIN if won else S.LOSE),
                (str(g.get("shots", "-")), S.TEXT),
                (f"{acc:.0f}%" if isinstance(acc, (int, float)) else "-", S.TEXT),
                (fmt_time(g.get("duration")), S.TEXT),
                (tr("place.manual" if g.get("manual") else "place.random"), S.TEXT),
            ]
            for (_, x), (text, color) in zip(cols, values):
                self.draw_text(text, self.font_small, color, topleft=(x, y))
        total = len(self.history.games)
        self.draw_text(tr("hist.shown", shown=len(games), total=total), self.font_small,
                       S.TEXT_DIM, center=(S.WIDTH // 2, 497))

    def draw_records_tab(self):
        recs = self.history.records(DIFF_KEYS)
        cols = [(tr("col.difficulty"), 70), (tr("col.games"), 230), (tr("col.wins"), 340),
                (tr("col.winpct"), 450), (tr("col.bestshots"), 580), (tr("col.besttime"), 780)]
        for title, x in cols:
            self.draw_text(title, self.font_small, S.TEXT_DIM, topleft=(x, 150))
        for i, entry in enumerate(DIFFICULTIES):
            r = recs[entry[0]]
            y = 190 + i * 50
            pct = f"{100 * r['wins'] / r['games']:.0f}%" if r["games"] else "-"
            best = str(r["best_shots"]) if r["best_shots"] is not None else "-"
            fastest = fmt_time(r["best_time"]) if r["best_time"] is not None else "-"
            values = [diff_name(entry[0]), str(r["games"]), str(r["wins"]), pct, best, fastest]
            for (_, x), text in zip(cols, values):
                self.draw_text(text, self.font, S.TEXT, topleft=(x, y))
        self.draw_text(tr("rec.note"),
                       self.font_small, S.TEXT_DIM, center=(S.WIDTH // 2, 430))
        self.draw_text(tr("rec.total", n=len(self.history.games)),
                       self.font_small, S.TEXT_DIM, center=(S.WIDTH // 2, 458))

    def draw_memory_tab(self):
        mem = self.memory
        size = S.GRID_SIZE
        ox, oy, cell = 80, 170, 34
        freqs = {(r, c): mem.frequency((r, c)) for r in range(size) for c in range(size)}
        max_f = max(freqs.values())

        for r in range(size):
            for c in range(size):
                f = freqs[(r, c)]
                t = f / max_f if max_f > 0 else 0.0
                rect = pygame.Rect(ox + c * cell, oy + r * cell, cell - 1, cell - 1)
                pygame.draw.rect(self.screen, lerp_color(S.HEAT_COLD, S.HEAT_HOT, t), rect)
                if mem.games:
                    self.draw_text(f"{f * 100:.0f}", self.font_label, S.BG if t > 0.6 else S.TEXT,
                                   center=(ox + c * cell + cell // 2, oy + r * cell + cell // 2))
        for i in range(size):
            self.draw_text(COLUMNS[i], self.font_label, S.TEXT_DIM, center=(ox + i * cell + cell // 2, oy - 12))
            self.draw_text(str(i + 1), self.font_label, S.TEXT_DIM, center=(ox - 14, oy + i * cell + cell // 2))

        x = 480
        self.draw_text(tr("mem.title"), self.font_btn, S.TEXT, topleft=(x, 170))
        lines = [
            (tr("mem.games", n=mem.games), S.TEXT),
            (tr("mem.conf", pct=f"{mem.confidence() * 100:.0f}"), S.TEXT),
            ("", S.TEXT),
        ]
        keys = ["mem.empty1", "mem.empty2", "mem.empty3"] if mem.games == 0 else \
            ["mem.legend1", "mem.legend2", "mem.legend3", "mem.legend4"]
        lines += [(tr(k), S.TEXT_DIM) for k in keys]
        lines += [("", S.TEXT)] + [(tr(k), S.TEXT_DIM) for k in ("mem.foot1", "mem.foot2", "mem.foot3")]
        y = 210
        for text, color in lines:
            if text:
                self.draw_text(text, self.font_small, color, topleft=(x, y))
            y += 26

    def draw_shots_tab(self):
        """Kur AI šaudo: pirmieji šūviai, vidutinė šūvio eilė arba pats skaičiavimas."""
        size = S.GRID_SIZE
        ox, oy, cell = 80, 170, 34
        key, mode = self.shots_diff, self.shots_mode
        stats = self.shot_stats
        games = stats.games(key)
        cells = [(r, c) for r in range(size) for c in range(size)]
        scores = self.calc_scores() if mode == "calc" else None

        values = {}                     # langelis -> (spalvos stiprumas 0..1, užrašas)
        if mode == "early":
            raw = {pos: stats.early_share(key, pos) for pos in cells}
            top = max(raw.values())
            for pos, v in raw.items():
                values[pos] = (v / top if top > 0 else 0.0, f"{v * 100:.0f}" if games else "")
        elif mode == "order":
            raw = {pos: stats.avg_order(key, pos) for pos in cells}
            known = [v for v in raw.values() if v is not None]
            lo, hi = (min(known), max(known)) if known else (0, 0)
            for pos, v in raw.items():
                if v is None:
                    values[pos] = (0.0, "")
                else:                   # kuo anksčiau šaudoma, tuo šviesesnis langelis
                    values[pos] = (1.0 if hi == lo else (hi - v) / (hi - lo), f"{v:.0f}")
        elif scores:
            top = max(scores.values())
            for pos in cells:
                v = scores.get(pos, 0) / top
                values[pos] = (v, f"{v * 100:.0f}")
        else:                           # lengvas ir vidutinis lygis: visi langeliai vienodi
            values = {pos: (0.5, "") for pos in cells}

        for r, c in cells:
            t, text = values[(r, c)]
            rect = pygame.Rect(ox + c * cell, oy + r * cell, cell - 1, cell - 1)
            pygame.draw.rect(self.screen, lerp_color(S.HEAT_COLD, S.HEAT_HOT, t), rect)
            if text:
                self.draw_text(text, self.font_label, S.BG if t > 0.6 else S.TEXT,
                               center=(ox + c * cell + cell // 2, oy + r * cell + cell // 2))
        for i in range(size):
            self.draw_text(COLUMNS[i], self.font_label, S.TEXT_DIM, center=(ox + i * cell + cell // 2, oy - 12))
            self.draw_text(str(i + 1), self.font_label, S.TEXT_DIM, center=(ox - 14, oy + i * cell + cell // 2))

        x = 480
        self.draw_text(tr("shots.title"), self.font_btn, S.TEXT, topleft=(x, 150))
        if mode == "calc":
            lines = [(tr("shots.calc1"), S.TEXT), (tr("shots.calc2"), S.TEXT_DIM)]
            if scores is None:
                lines.append((tr("shots.calc.uniform"), S.TEXT_DIM))
            elif key == "learning":
                lines.append((tr("shots.calc.learning", n=self.memory.games), S.TEXT_DIM))
            else:
                lines.append((tr("shots.calc.hard"), S.TEXT_DIM))
        else:
            if games:
                lines = [(tr("shots.games", n=games), S.TEXT)]
                top_first = stats.top_first(key)
                if top_first:
                    lines.append((tr("shots.first", cell=coord_name(top_first[0]),
                                     pct=f"{top_first[1] * 100:.0f}"), S.TEXT))
            else:
                lines = [(tr(k), S.TEXT) for k in ("shots.empty1", "shots.empty2", "shots.empty3")]
            legend = ("shots.early1", "shots.early2") if mode == "early" else ("shots.order1", "shots.order2")
            lines += [(tr(legend[0]), S.TEXT_DIM), (tr(legend[1], n=EARLY), S.TEXT_DIM),
                      (tr("shots.bright1"), S.TEXT_DIM), (tr("shots.bright2"), S.TEXT_DIM),
                      (tr("shots.foot"), S.TEXT_DIM)]
        y = 285
        for text, color in lines:
            self.draw_text(text, self.font_small, color, topleft=(x, y))
            y += 24

    def draw_game(self):
        cx = S.WIDTH // 2
        self.draw_text(tr("app.title"), self.font_title, S.TEXT, center=(cx, 30))
        color = S.WIN if self.state == "won" else S.LOSE if self.state == "lost" else S.TEXT
        self.draw_text(self.message, self.font, color, center=(cx, 66))

        px, py = S.PLAYER_BOARD_POS
        ex, ey = S.ENEMY_BOARD_POS
        self.draw_text(tr("place.yourfleet"), self.font_small, S.TEXT_DIM, center=(px + S.BOARD_PX // 2, py - 32))
        self.draw_text(tr("game.enemy"), self.font_small, S.TEXT_DIM, center=(ex + S.BOARD_PX // 2, ey - 32))

        hover = None
        if self.state == "playing" and self.turn == "player":
            hover = cell_at(pygame.mouse.get_pos(), S.ENEMY_BOARD_POS)

        self.draw_board(self.player, S.PLAYER_BOARD_POS, show_ships=True)
        self.draw_board(self.enemy, S.ENEMY_BOARD_POS, show_ships=False, hover=hover)
        self.fx.draw(self.screen)       # sprogimai, purslai, skęstantys laivai

        # Apatinė juosta: statistika ir pagalba
        stats = tr("game.stats", difficulty=diff_name(self.difficulty[0]), shots=self.player_shots)
        if self.player_shots:
            acc = 100 * self.player_hits / self.player_shots
            stats += tr("game.stats2", hits=self.player_hits, acc=f"{acc:.0f}")
        y = S.TOP + S.BOARD_PX + 22
        self.draw_text(stats, self.font_small, S.TEXT, center=(cx, y))
        self.draw_text(tr("game.help"), self.font_small,
                       S.TEXT_DIM, center=(cx, y + 26))

        if self.state != "playing":
            won = self.state == "won"
            top = S.HEIGHT // 2 - 70
            banner = pygame.Surface((S.WIDTH, 150), pygame.SRCALPHA)
            banner.fill((8, 16, 30, 240))
            self.screen.blit(banner, (0, top))
            self.draw_text(tr("game.won" if won else "game.lost"), self.font_big,
                           S.WIN if won else S.LOSE, center=(cx, top + 45))
            for i, note in enumerate(self.end_notes):
                self.draw_text(note, self.font, S.TEXT, center=(cx, top + 100 + i * 26))

    def draw(self):
        self.screen.fill(S.BG)
        if self.state == "placing":
            self.draw_placing()
        elif self.state == "results":
            self.draw_results()
        elif self.state in ("menu", "difficulty", "settings"):
            self.draw_menu()
        else:
            self.draw_game()
        pygame.display.flip()

    # ---------- Pagrindinis ciklas ----------
    def run(self):
        dt = 0
        while self.running:
            for event in pygame.event.get():
                self.handle_event(event)
            self.update(dt)
            self.draw()
            dt = self.clock.tick(S.FPS)     # praėjusio kadro trukmė (ms) – animacijoms
        pygame.quit()
        sys.exit()


if __name__ == "__main__":
    Game().run()