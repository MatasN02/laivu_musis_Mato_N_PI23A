"""Viso žaidimo srauto testai: meniu, išdėstymas, partija, išsaugojimas, nustatymai."""

import os
import random
import tempfile
import time
import unittest
from types import SimpleNamespace as NS

import pygame

import i18n
import main
import settings as S
from savegame import board_to_dict
from shotstats import EARLY


class GameTestCase(unittest.TestCase):
    def setUp(self):
        random.seed(5)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name
        self.game = main.Game(data_dir=self.dir)

    # ---------- pagalbinės funkcijos ----------
    def new_game(self):
        """Naujas žaidimo egzempliorius su tais pačiais failais (tarsi paleista iš naujo)."""
        return main.Game(data_dir=self.dir)

    def button(self, label, game=None):
        for btn, _ in (game or self.game).current_buttons():
            if btn.text.startswith(label):
                return btn
        self.fail(f"nėra mygtuko {label!r}")

    def press(self, label, game=None):
        game = game or self.game
        btn = self.button(label, game)
        game.handle_event(NS(type=pygame.MOUSEBUTTONDOWN, button=1,
                             pos=(btn.x + btn.w // 2, btn.y + btn.h // 2)))

    def key(self, key, game=None):
        (game or self.game).handle_event(NS(type=pygame.KEYDOWN, key=key))

    def place_fleet_by_hand(self, game=None):
        game = game or self.game
        # Išdėstymas rankomis: 10 laivų, tarp jų palikti tušti langeliai.
        placements = [
            (0, 0, True), (0, 5, True), (2, 0, True), (2, 4, True),
            (4, 0, True), (4, 3, True), (4, 6, True), (4, 8, True),
            (6, 0, True), (6, 2, True),
        ]
        for r, c, horizontal in placements:
            if game.horizontal != horizontal:
                game.rotate()
            game.place_at((r, c))

    def start_battle(self, level="Mokantis", by_hand=True):
        self.game.state = "menu"
        self.press("Žaisti")
        self.press(level)
        if by_hand:
            self.place_fleet_by_hand()
        else:
            self.press("Atsitiktinai")
        self.press("Pradėti")
        self.assertEqual(self.game.state, "playing")

    def shoot_random(self, game):
        free = [(r, c) for r in range(10) for c in range(10) if (r, c) not in game.enemy.shots]
        game.player_shoot(random.choice(free))

    def play_turns(self, game, count):
        for _ in range(count):
            if game.turn == "player":
                self.shoot_random(game)
            game.update(16)

    def play_out(self, game=None, limit=3000):
        game = game or self.game
        for _ in range(limit):
            if game.state != "playing":
                return
            if game.turn == "player":
                self.shoot_random(game)
            game.update(16)
        self.fail("partija nesibaigė")


class MenuTests(GameTestCase):
    def test_starts_in_menu_without_resume(self):
        self.assertEqual(self.game.state, "menu")
        self.assertFalse(self.button("Tęsti").enabled)

    def test_navigation(self):
        self.press("Rezultatai")
        self.assertEqual(self.game.state, "results")
        self.press("Atgal")
        self.press("Nustatymai")
        self.assertEqual(self.game.state, "settings")
        self.key(pygame.K_ESCAPE)
        self.assertEqual(self.game.state, "menu")
        self.press("Žaisti")
        self.assertEqual([b.text for b, _ in self.game.current_buttons()],
                         ["Lengvas", "Vidutinis", "Sunkus", "Mokantis", "Atgal"])

    def test_exit_button_and_escape_stop_the_game(self):
        self.press("Išeiti")
        self.assertFalse(self.game.running)
        other = self.new_game()
        self.key(pygame.K_ESCAPE, other)
        self.assertFalse(other.running)

    def test_every_screen_can_be_drawn(self):
        g = self.game
        for state in ("menu", "difficulty", "settings"):
            g.state = state
            g.draw()
        g.state = "results"
        for tab in ("history", "records", "memory", "shots"):
            g.set_tab(tab)
            g.draw()
        g.begin_placement(main.DIFFICULTIES[0])
        g.draw()
        self.start_battle(by_hand=False)
        self.play_turns(g, 6)
        g.draw()
        self.play_out()
        g.draw()


class PlacementTests(GameTestCase):
    def setUp(self):
        super().setUp()
        self.game.begin_placement(main.DIFFICULTIES[0])

    def test_ships_are_placed_in_order(self):
        g = self.game
        self.assertEqual(g.current_length(), 4)
        g.place_at((0, 0))
        self.assertEqual(g.player.ships[0].cells, [(0, 0), (0, 1), (0, 2), (0, 3)])
        self.assertEqual(g.current_length(), 3)

    def test_ship_is_pushed_back_from_the_edge(self):
        g = self.game
        self.assertEqual(g.preview_cells((2, 9)), [(2, 6), (2, 7), (2, 8), (2, 9)])
        g.rotate()
        self.assertEqual(g.preview_cells((9, 3)), [(6, 3), (7, 3), (8, 3), (9, 3)])

    def test_overlap_is_refused_with_a_message(self):
        g = self.game
        g.place_at((0, 0))
        g.place_at((0, 2))
        self.assertEqual(len(g.player.ships), 1)
        self.assertIn("liestųsi", g.message)

    def test_rotation_by_key_mouse_and_wheel(self):
        g = self.game
        self.assertTrue(g.horizontal)
        self.key(pygame.K_r)
        self.assertFalse(g.horizontal)
        g.handle_event(NS(type=pygame.MOUSEBUTTONDOWN, button=3, pos=(0, 0)))
        self.assertTrue(g.horizontal)
        g.handle_event(NS(type=pygame.MOUSEWHEEL, y=1))
        self.assertFalse(g.horizontal)

    def test_undo_and_clear(self):
        g = self.game
        self.place_fleet_by_hand()
        self.assertTrue(g.fleet_complete())
        self.key(pygame.K_BACKSPACE)
        self.assertEqual(len(g.player.ships), 9)
        self.press("Išvalyti")
        self.assertEqual(g.player.ships, [])
        self.assertFalse(self.button("Atšaukti").enabled)

    def test_start_is_blocked_until_the_fleet_is_complete(self):
        g = self.game
        self.assertFalse(self.button("Pradėti").enabled)
        g.place_at((0, 0))
        self.press("Pradėti")
        self.key(pygame.K_RETURN)
        self.assertEqual(g.state, "placing")
        self.place_fleet_by_hand()
        self.assertTrue(self.button("Pradėti").enabled)

    def test_random_button_marks_fleet_as_random_and_clear_resets_it(self):
        g = self.game
        self.press("Atsitiktinai")
        self.assertTrue(g.fleet_complete() and g.random_used)
        self.press("Išvalyti")
        self.assertFalse(g.random_used)

    def test_back_returns_to_difficulty_screen(self):
        self.press("Atgal")
        self.assertEqual(self.game.state, "difficulty")


class BattleTests(GameTestCase):
    def test_level_selection_creates_the_right_ai(self):
        for label, name in [("Lengvas", "EasyAI"), ("Vidutinis", "MediumAI"),
                            ("Sunkus", "HardAI"), ("Mokantis", "LearningAI")]:
            self.start_battle(label, by_hand=False)
            self.assertEqual(type(self.game.ai).__name__, name)
            self.play_out()

    def test_extra_turn_after_a_hit(self):
        self.start_battle(by_hand=False)
        g = self.game
        g.extra_turn = True
        g.player_shoot(g.enemy.ships[0].cells[0])
        self.assertEqual(g.turn, "player")
        water = next((r, c) for r in range(10) for c in range(10) if g.enemy.ship_at((r, c)) is None)
        g.player_shoot(water)
        self.assertEqual(g.turn, "computer")

    def test_classic_rule_passes_the_turn_after_a_hit(self):
        self.start_battle(by_hand=False)
        g = self.game
        g.extra_turn = False
        g.player_shoot(g.enemy.ships[0].cells[0])
        self.assertEqual(g.turn, "computer")

    def test_repeated_shot_does_not_change_anything(self):
        self.start_battle(by_hand=False)
        g = self.game
        g.player_shoot((9, 9))
        shots = g.player_shots
        g.turn = "player"
        g.player_shoot((9, 9))
        self.assertEqual(g.player_shots, shots)

    def test_restart_key_goes_back_to_placement_with_same_level(self):
        self.start_battle("Sunkus", by_hand=False)
        self.play_out()
        self.key(pygame.K_r)
        self.assertEqual(self.game.state, "placing")
        self.assertEqual(self.game.difficulty[0], "hard")
        self.assertEqual(self.game.player.ships, [])


class ShotsTabTests(GameTestCase):
    def open_shots_tab(self):
        self.game.state = "menu"
        self.press("Rezultatai")
        self.press("AI šūviai")
        self.assertEqual(self.game.results_tab, "shots")

    def test_finished_game_records_every_ai_shot(self):
        self.start_battle(by_hand=False)
        self.play_out()
        g = self.game
        key = g.difficulty[0]
        self.assertEqual(g.shot_stats.games(key), 1)
        ai_shots = list(g.player.shots)
        self.assertEqual(len(ai_shots), g.computer_shots)
        early = sum(g.shot_stats.early_share(key, (r, c)) for r in range(10) for c in range(10))
        self.assertEqual(round(early), min(EARLY, len(ai_shots)))
        self.assertEqual(g.shot_stats.top_first(key), (ai_shots[0], 1.0))
        self.assertEqual(g.shot_stats.avg_order(key, ai_shots[-1]), len(ai_shots))

    def test_statistics_are_kept_per_difficulty_and_survive_restart(self):
        self.start_battle("Lengvas", by_hand=False)
        self.play_out()
        again = self.new_game()
        self.assertEqual(again.shot_stats.games("easy"), 1)
        self.assertEqual(again.shot_stats.games("hard"), 0)

    def test_results_screen_has_a_shots_tab_with_selectors(self):
        self.open_shots_tab()
        labels = [b.text for b, _ in self.game.current_buttons()]
        for expected in ("Istorija", "Rekordai", "AI atmintis", "AI šūviai", "Lengvas", "Vidutinis",
                         "Sunkus", "Mokantis", "Vidutinė eilė", "Skaičiavimas",
                         "Išvalyti šūvių statistiką"):
            self.assertTrue(any(t.startswith(expected) for t in labels), expected)

    def test_selecting_level_and_view(self):
        self.open_shots_tab()
        g = self.game
        self.press("Vidutinė eilė")
        self.assertEqual(g.shots_mode, "order")
        self.press("Skaičiavimas")
        self.assertEqual(g.shots_mode, "calc")
        self.press("Pirmieji")
        self.assertEqual(g.shots_mode, "early")
        self.press("Lengvas")
        self.assertEqual(g.shots_diff, "easy")
        self.assertTrue(self.button("Lengvas").selected)
        self.assertFalse(self.button("Sunkus").selected)

    def test_every_view_can_be_drawn_with_and_without_data(self):
        g = self.game
        g.state = "results"
        g.set_tab("shots")

        def draw_all():
            for diff in ("easy", "medium", "hard", "learning"):
                for mode in ("early", "order", "calc"):
                    g.set_shots_diff(diff)
                    g.set_shots_mode(mode)
                    g.draw()
        draw_all()                                   # dar nėra duomenų
        self.start_battle(by_hand=False)
        self.play_out()
        g.state = "results"
        draw_all()                                   # su duomenimis

    def test_calculation_view_uses_the_real_ai(self):
        g = self.game
        g.set_shots_diff("easy")
        self.assertIsNone(g.calc_scores())           # atsitiktinis lygis neskaičiuoja
        g.set_shots_diff("hard")
        scores = g.calc_scores()
        self.assertGreater(scores[(4, 4)], scores[(0, 0)])
        g.set_shots_diff("learning")
        before = g.calc_scores()
        for _ in range(8):                           # AI išmoksta žaidėjo kampą
            fleet = main.Board()
            fleet.place_ship([(9, 0), (9, 1), (9, 2), (9, 3)])
            g.memory.record_fleet(fleet)
        after = g.calc_scores()
        ratio = lambda s: s[(9, 1)] / s[(0, 9)]
        self.assertGreater(ratio(after), ratio(before))

    def test_clear_button_needs_confirmation(self):
        self.start_battle(by_hand=False)
        self.play_out()
        self.open_shots_tab()
        g = self.game
        self.press("Išvalyti šūvių")
        self.assertEqual(g.shot_stats.games(g.difficulty[0]), 1)       # dar nieko neištrinta
        self.press("Tikrai")
        self.assertEqual(g.shot_stats.games(g.difficulty[0]), 0)

    def test_shots_tab_buttons_fit_and_do_not_overlap(self):
        for lang in ("lt", "en"):
            self.game.language = lang
            i18n.set_language(lang)
            self.game.state = "results"
            self.game.set_tab("shots")
            rects = [(b.x, b.y, b.x + b.w, b.y + b.h) for b, _ in self.game.current_buttons()]
            for x1, y1, x2, y2 in rects:
                self.assertTrue(0 <= x1 and x2 <= S.WIDTH and 0 <= y1 and y2 <= S.HEIGHT)
            for i, a in enumerate(rects):
                for b in rects[i + 1:]:
                    apart = a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1]
                    self.assertTrue(apart, f"mygtukai persidengia: {a} ir {b}")
                    
class HistoryAndLearningTests(GameTestCase):
    def test_finished_game_is_recorded_and_ai_learns(self):
        self.start_battle(by_hand=True)
        self.play_out()
        g = self.game
        self.assertEqual(len(g.history.games), 1)
        record = g.history.games[0]
        self.assertEqual(record["difficulty"], "learning")
        self.assertIn(record["result"], ("won", "lost"))
        self.assertTrue(record["manual"])
        self.assertEqual(g.memory.games, 1)
        self.assertEqual(sum(map(sum, g.memory.counts)), sum(S.SHIP_LENGTHS))
        self.assertTrue(any("AI išmoko" in note for note in g.end_notes))
        again = self.new_game()
        self.assertEqual(len(again.history.games), 1)
        self.assertEqual(again.memory.games, 1)

    def test_random_fleet_is_recorded_and_learned(self):
        self.start_battle(by_hand=False)
        self.play_out()
        g = self.game
        self.assertFalse(g.history.games[0]["manual"])
        self.assertEqual(g.memory.games, 1)
        self.assertTrue(any("AI išmoko" in note for note in g.end_notes))

    def test_memory_grows_from_manual_and_random_games(self):
        self.start_battle(by_hand=True)
        self.play_out()
        self.start_battle(by_hand=False)
        self.play_out()
        g = self.game
        self.assertEqual([r["manual"] for r in g.history.games], [True, False])
        self.assertEqual(g.memory.games, 2)
        self.assertEqual(sum(map(sum, g.memory.counts)), 2 * sum(S.SHIP_LENGTHS))
        self.assertTrue(any("random" in n or "atsitiktinio" in n for n in g.end_notes))

    def test_first_win_and_new_record_messages(self):
        g = self.game

        def win_quickly():
            self.start_battle(by_hand=False)
            for ship in g.enemy.ships:
                for cell in ship.cells:
                    if g.state == "playing":
                        g.turn = "player"
                        g.player_shoot(cell)
            self.assertEqual(g.state, "won")

        win_quickly()
        self.assertTrue(any("Pirmoji pergalė" in n for n in g.end_notes))
        win_quickly()       # vėl 20 šūvių: tai ne naujas rekordas
        self.assertFalse(any("rekord" in n.lower() for n in g.end_notes))
        self.assertEqual(g.history.records(["learning"])["learning"]["best_shots"], 20)

    def test_results_screen_clear_needs_confirmation(self):
        self.start_battle(by_hand=True)
        self.play_out()
        g = self.game
        g.state = "results"
        g.set_tab("history")
        self.press("Išvalyti istoriją")
        self.assertEqual(len(g.history.games), 1)
        self.press("Tikrai")
        self.assertEqual(g.history.games, [])
        g.set_tab("memory")
        self.press("Išvalyti AI")
        self.assertEqual(g.memory.games, 1)
        self.press("Tikrai")
        self.assertEqual(g.memory.games, 0)

    def test_switching_tab_cancels_pending_confirmation(self):
        g = self.game
        g.state = "results"
        self.press("Išvalyti istoriją")
        self.assertEqual(g.confirm, "history")
        self.press("Rekordai")
        self.assertIsNone(g.confirm)

    def test_language_and_fullscreen_can_be_toggled_and_saved(self):
        g = self.game
        g.open_settings()
        original = g.language
        g.cycle_language()
        self.assertNotEqual(g.language, original)
        self.assertEqual(self.new_game().language, g.language)
        g.toggle_fullscreen()
        self.assertTrue(g.fullscreen)
        self.assertTrue(self.new_game().fullscreen)
        g.on_key(pygame.K_F11)
        self.assertFalse(g.fullscreen)


class SaveAndResumeTests(GameTestCase):
    def snapshot(self, g):
        return (board_to_dict(g.player), board_to_dict(g.enemy), g.player_shots,
                g.player_hits, g.computer_shots, g.turn, g.difficulty[0])

    def test_battle_is_saved_from_the_first_move(self):
        self.start_battle(by_hand=False)
        self.assertTrue(os.path.exists(self.game.save_path))

    def test_resume_after_restart_restores_everything(self):
        self.start_battle("Vidutinis", by_hand=False)
        self.play_turns(self.game, 8)
        before = self.snapshot(self.game)
        restarted = self.new_game()
        self.assertTrue(self.button("Tęsti", restarted).enabled)
        self.press("Tęsti", restarted)
        self.assertEqual(restarted.state, "playing")
        self.assertEqual(self.snapshot(restarted), before)
        self.assertEqual(type(restarted.ai).__name__, "MediumAI")
        self.play_out(restarted)
        self.assertFalse(os.path.exists(restarted.save_path))
        self.assertEqual(len(restarted.history.games), 1)

    def test_escape_keeps_the_game_and_menu_offers_to_continue(self):
        self.start_battle(by_hand=False)
        self.play_turns(self.game, 3)
        before = self.snapshot(self.game)
        self.key(pygame.K_ESCAPE)
        self.assertEqual(self.game.state, "menu")
        self.assertTrue(self.button("Tęsti").enabled)
        self.press("Tęsti")
        self.assertEqual(self.game.state, "playing")
        self.assertEqual(self.snapshot(self.game), before)

    def test_save_is_deleted_when_the_game_ends(self):
        self.start_battle(by_hand=False)
        self.play_out()
        self.assertFalse(os.path.exists(self.game.save_path))
        self.key(pygame.K_ESCAPE)
        self.assertFalse(self.button("Tęsti").enabled)

    def test_resume_when_it_is_the_computers_turn(self):
        self.start_battle(by_hand=False)
        g = self.game
        g.extra_turn = False
        g.player_shoot((9, 9))
        self.assertEqual(g.turn, "computer")
        restarted = self.new_game()
        self.press("Tęsti", restarted)
        self.assertEqual(restarted.turn, "computer")
        restarted.update(16)
        self.assertEqual(restarted.computer_shots, 1)

    def test_corrupted_save_is_ignored(self):
        with open(os.path.join(self.dir, "savegame.json"), "w", encoding="utf-8") as f:
            f.write('{"version": 1, "turn": "x"}')
        restarted = self.new_game()
        self.assertIsNone(restarted.save_data)
        self.assertFalse(self.button("Tęsti", restarted).enabled)
        self.press("Tęsti", restarted)
        self.assertEqual(restarted.state, "menu")

    def test_resume_does_not_reset_the_clock(self):
        self.start_battle(by_hand=False)
        self.play_turns(self.game, 2)
        restarted = self.new_game()
        restarted.save_data["elapsed"] = 125
        restarted.resume_game()
        self.assertGreaterEqual(time.monotonic() - restarted.started_at, 125)


class SettingsTests(GameTestCase):
    def test_settings_buttons_fit_the_window_and_do_not_overlap(self):
        g = self.game
        for lang in ("lt", "en"):
            g.language = lang
            i18n.set_language(lang)
            g.state = "settings"
            rects = [(b.x, b.y, b.x + b.w, b.y + b.h) for b, _ in g.current_buttons()]
            self.assertEqual(len(rects), 7)
            for x1, y1, x2, y2 in rects:
                self.assertGreaterEqual(y1, 190)
                self.assertLessEqual(y2, S.HEIGHT - 72, "mygtukas užstoja paaiškinimo eilutę")
                self.assertTrue(0 <= x1 and x2 <= S.WIDTH)
            for i, a in enumerate(rects):
                for b in rects[i + 1:]:
                    self.assertTrue(a[3] <= b[1] or b[3] <= a[1], "mygtukai persidengia")

    def test_language_button_changes_every_visible_label(self):
        g = self.game
        g.state = "settings"
        self.assertEqual([b.text for b, _ in g.current_buttons()][4], "Kalba: Lietuvių")
        self.press("Kalba")
        self.assertEqual(g.language, "en")
        self.assertEqual(i18n.get_language(), "en")
        labels = [b.text for b, _ in g.current_buttons()]
        self.assertEqual(labels[0], "Extra shot after a hit: YES")
        self.assertEqual(labels[4], "Language: English")
        self.assertEqual(labels[-1], "Back")
        g.state = "menu"
        self.assertEqual([b.text for b, _ in g.current_buttons()],
                         ["Resume game", "Play", "Results", "Settings", "Exit"])
        g.state = "difficulty"
        self.assertEqual([b.text for b, _ in g.current_buttons()],
                         ["Easy", "Medium", "Hard", "Learning", "Back"])
        # ... ir grįžtama atgal į lietuvių kalbą
        g.state = "settings"
        self.press("Language")
        self.assertEqual((g.language, i18n.get_language()), ("lt", "lt"))
        g.state = "menu"
        self.assertEqual(self.button("Žaisti").text, "Žaisti")

    def test_chosen_language_is_used_after_restart(self):
        g = self.game
        g.cycle_language()
        again = self.new_game()
        self.assertEqual((again.language, i18n.get_language()), ("en", "en"))
        self.assertEqual(self.button("Play", again).text, "Play")

    def test_game_messages_follow_the_language(self):
        g = self.game
        g.cycle_language()
        g.state = "menu"
        self.press("Play")
        self.press("Learning")
        self.press("Random")
        self.press("Start game")
        self.assertEqual(g.state, "playing")
        self.assertEqual(g.message, "Your turn: click the right-hand board.")
        g.extra_turn = False
        g.player_shoot((9, 9))
        self.assertTrue(g.message.startswith("J10: "), g.message)
        self.assertNotIn("nepataikei", g.message)

    def test_fullscreen_uses_scaled_window_and_f11(self):
        g = self.game
        calls = []
        real = pygame.display.set_mode
        pygame.display.set_mode = lambda size, flags=0: calls.append(flags) or real(size, flags)
        try:
            g.toggle_fullscreen()
            g.on_key(pygame.K_F11)
        finally:
            pygame.display.set_mode = real
        self.assertEqual(calls, [pygame.SCALED | pygame.FULLSCREEN, pygame.SCALED])
        self.assertFalse(g.fullscreen)

    def test_settings_screen_toggles_and_persists(self):
        g = self.game
        g.state = "settings"
        self.press("Pataikęs")
        self.press("Kompiuterio")
        self.press("Garsas")
        self.press("Animacijos")
        expected = (not S.EXTRA_TURN_ON_HIT, 2, False, False)
        self.assertEqual((g.extra_turn, g.delay_index, g.sound.enabled, g.animations), expected)
        again = self.new_game()
        self.assertEqual((again.extra_turn, again.delay_index, again.sound.enabled, again.animations),
                         expected)

    def test_disabled_animations_create_no_effects(self):
        g = self.game
        g.animations = False
        self.start_battle(by_hand=False)
        self.play_turns(g, 6)
        self.assertEqual(g.fx.effects, [])

    def test_enabled_animations_create_effects(self):
        self.start_battle(by_hand=False)
        self.game.turn = "player"
        self.game.player_shoot((9, 9))
        self.assertTrue(self.game.fx.effects)

    def test_disabled_sound_stays_silent(self):
        g = self.game
        g.sound.enabled = False
        self.start_battle(by_hand=False)
        self.play_out()
        self.assertEqual(sum(s.plays for s in g.sound.sounds.values()), 0)

    def test_enabled_sound_plays_shot_and_result_sounds(self):
        self.start_battle(by_hand=False)
        self.play_out()
        self.assertGreater(self.game.sound.sounds["miss"].plays, 0)
        self.assertEqual(self.game.sound.sounds["win"].plays + self.game.sound.sounds["lose"].plays, 1)


if __name__ == "__main__":
    unittest.main()