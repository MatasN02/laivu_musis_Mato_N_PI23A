"""Kalbų testai: abi kalbos pilnos, o pasirinkus anglų kalbą nelieka lietuviškų tekstų."""

import os
import random
import re
import tempfile
import unittest
from types import SimpleNamespace as NS

import pygame

import i18n
import main
from tests import fake_pygame

LT_LETTERS = set("ąčęėįšųūžĄČĘĖĮŠŲŪŽ")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def placeholders(text):
    return set(re.findall(r"\{(\w+)\}", text))


def words(language):
    """Visi žodžiai (4+ raidžių) iš vienos kalbos žodyno, mažosiomis raidėmis."""
    found = set()
    for text in i18n.TEXTS[language].values():
        found |= {w.lower() for w in re.findall(r"[^\W\d_]{4,}", re.sub(r"\{\w+\}", " ", text))}
    return found


# Lietuviški žodžiai, kurių nėra angliškame žodyne: jų angliškoje sąsajoje būti negali.
LT_ONLY_WORDS = words("lt") - words("en")


class DictionaryTests(unittest.TestCase):
    def test_both_languages_have_the_same_keys(self):
        lt, en = set(i18n.TEXTS["lt"]), set(i18n.TEXTS["en"])
        self.assertEqual(lt - en, set(), "nėra angliško vertimo")
        self.assertEqual(en - lt, set(), "nėra lietuviško teksto")

    def test_placeholders_match_between_languages(self):
        for key, text in i18n.TEXTS["lt"].items():
            self.assertEqual(placeholders(text), placeholders(i18n.TEXTS["en"][key]), key)

    def test_english_texts_are_really_translated(self):
        for key, text in i18n.TEXTS["lt"].items():
            if text == i18n.TEXTS["en"][key]:
                self.assertTrue(key.startswith("lang.") or not any(ch.isalpha() for ch in text),
                                f"{key}: neišversta: {text}")

    def test_english_texts_have_no_lithuanian_letters(self):
        for key, text in i18n.TEXTS["en"].items():
            if key == "lang.lt":
                continue            # pačios kalbos pavadinimas – „Lietuvių“
            self.assertFalse(LT_LETTERS & set(text), f"{key}: {text}")

    def test_every_key_used_in_the_code_exists(self):
        used = set()
        for name in ("main.py", "ui.py"):
            with open(os.path.join(HERE, name), encoding="utf-8") as f:
                code = f.read()
            used |= set(re.findall(r'tr\(\s*"([^"]+)"', code))
            used |= set(re.findall(r'"((?:note|msg|place|game|mem|res|hist|set|col|btn|shots|tab)\.[a-z.]+)"', code))
        for key in used:
            self.assertIn(key, i18n.TEXTS["lt"], key)
        for diff in ("easy", "medium", "hard", "learning"):
            for part in ("name", "desc"):
                self.assertIn(f"diff.{diff}.{part}", i18n.TEXTS["en"])
        for key, _ in main.S.AI_DELAY_OPTIONS:
            self.assertIn(key, i18n.TEXTS["en"])

    def test_lithuanian_word_list_is_meaningful(self):
        for word in ("sunkumas", "šūviai", "pergalė", "nustatymai", "partija"):
            self.assertTrue(any(w.startswith(word[:5]) for w in LT_ONLY_WORDS), word)

    def test_fallbacks(self):
        i18n.set_language("xx")
        self.assertEqual(i18n.get_language(), "lt")
        self.assertEqual(i18n.tr("nera.tokio.rakto"), "nera.tokio.rakto")
        i18n.set_language("lt")


class EveryScreenInEnglishTests(unittest.TestCase):
    """Nupiešia visus ekranus angliškai ir tikrina, kad nė vienas tekstas nėra lietuviškas."""

    def setUp(self):
        random.seed(3)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.game = main.Game(data_dir=tmp.name)
        self.game.cycle_language()
        self.assertEqual(self.game.language, "en")
        self.seen = []
        real = fake_pygame.Font.render

        def recording(font, text, antialias, color):
            self.seen.append(text)
            return real(font, text, antialias, color)

        fake_pygame.Font.render = recording
        self.addCleanup(setattr, fake_pygame.Font, "render", real)
        self.addCleanup(i18n.set_language, "lt")

    def draw_with_hover_on_every_button(self):
        g = self.game
        self.seen.clear()
        for btn, _ in g.current_buttons() or [(None, None)]:
            pygame.mouse.pos = (btn.x + 3, btn.y + 3) if btn else (0, 0)
            g.draw()
        pygame.mouse.pos = (5, 5)
        return list(self.seen)

    def check(self, label):
        texts = self.draw_with_hover_on_every_button()
        self.assertTrue(texts, label)
        for text in texts:
            self.assertFalse(LT_LETTERS & set(text), f"{label}: lietuviškas tekstas {text!r}")
            found = LT_ONLY_WORDS & {w.lower() for w in re.findall(r"[^\W\d_]{4,}", text)}
            self.assertFalse(found, f"{label}: lietuviški žodžiai {sorted(found)} tekste {text!r}")

    def test_menu_difficulty_and_settings(self):
        for state in ("menu", "difficulty", "settings"):
            self.game.state = state
            self.check(state)

    def test_whole_session(self):
        g = self.game

        def press(label):
            for btn, action in g.current_buttons():
                if btn.text.startswith(label):
                    g.handle_event(NS(type=pygame.MOUSEBUTTONDOWN, button=1,
                                      pos=(btn.x + btn.w // 2, btn.y + btn.h // 2)))
                    return
            self.fail(label)

        g.state = "menu"
        press("Play")
        self.check("difficulty")
        press("Learning")
        self.check("placing (empty)")
        g.place_at((0, 0))
        self.check("placing (partial)")
        g.place_at((0, 1))                       # liečiasi su pirmuoju laivu
        self.assertEqual(g.message, i18n.TEXTS["en"]["place.bad"])
        self.check("placing (bad spot)")
        press("Random")
        self.check("placing (complete)")
        press("Start game")
        self.check("playing")
        g.state = "menu"
        g.refresh_save()
        self.check("menu with a saved game")
        press("Resume game")
        for _ in range(400):
            if g.state != "playing":
                break
            if g.turn == "player":
                free = [(r, c) for r in range(10) for c in range(10) if (r, c) not in g.enemy.shots]
                g.player_shoot(random.choice(free))
                self.check("playing / messages")
            g.update(16)
        self.assertIn(g.state, ("won", "lost"))
        self.check("end banner")
        for tab in ("history", "records", "memory", "shots"):
            g.state = "results"
            g.set_tab(tab)
            self.check(f"results/{tab}")
        for diff in ("easy", "medium", "hard", "learning"):
            for mode in ("early", "order", "calc"):
                g.set_shots_diff(diff)
                g.set_shots_mode(mode)
                self.check(f"results/shots/{diff}/{mode}")
        g.state = "results"
        g.set_tab("history")
        press("Clear history")
        self.check("results (confirm)")


if __name__ == "__main__":
    unittest.main()