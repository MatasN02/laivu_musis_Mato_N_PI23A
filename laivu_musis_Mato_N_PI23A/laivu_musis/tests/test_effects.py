"""Vaizdo efektų testai."""

import random
import unittest

import pygame

import settings as S
from effects import (EffectManager, Explosion, Splash, SunkFlash, cell_center, draw_waves,
                     lerp_color)


class HelperTests(unittest.TestCase):
    def test_lerp_color_endpoints_and_middle(self):
        self.assertEqual(lerp_color((0, 0, 0), (100, 200, 50), 0), (0, 0, 0))
        self.assertEqual(lerp_color((0, 0, 0), (100, 200, 50), 1), (100, 200, 50))
        self.assertEqual(lerp_color((0, 0, 0), (100, 200, 50), 0.5), (50, 100, 25))

    def test_lerp_color_is_clamped(self):
        self.assertEqual(lerp_color((10, 10, 10), (20, 20, 20), -5), (10, 10, 10))
        self.assertEqual(lerp_color((10, 10, 10), (20, 20, 20), 5), (20, 20, 20))

    def test_cell_center(self):
        self.assertEqual(cell_center((50, 120), (0, 0)), (70, 140))
        self.assertEqual(cell_center((50, 120), (2, 3)), (50 + 3 * S.CELL + 20, 120 + 2 * S.CELL + 20))


class EffectTests(unittest.TestCase):
    def setUp(self):
        random.seed(2)
        self.screen = pygame.display.set_mode((S.WIDTH, S.HEIGHT))

    def effects(self):
        return [Splash((100, 100)), Explosion((100, 100)),
                SunkFlash([pygame.Rect(10, 10, 34, 34), pygame.Rect(50, 10, 34, 34)])]

    def test_effects_start_alive_and_expire(self):
        for effect in self.effects():
            self.assertTrue(effect.alive)
            effect.update(effect.duration)
            self.assertFalse(effect.alive)
            self.assertEqual(effect.progress, 1.0)

    def test_progress_never_exceeds_one(self):
        effect = Splash((0, 0))
        effect.update(effect.duration * 5)
        self.assertEqual(effect.progress, 1.0)

    def test_drawing_works_during_the_whole_life(self):
        for effect in self.effects():
            while effect.alive:
                effect.draw(self.screen)
                effect.update(40)

    def test_explosion_particles_fly_and_fall(self):
        explosion = Explosion((100, 100))
        self.assertEqual(len(explosion.particles), 16)
        start_vy = [p[3] for p in explosion.particles]
        explosion.update(200)
        self.assertTrue(any((p[0], p[1]) != (100, 100) for p in explosion.particles))
        self.assertTrue(all(p[3] > vy for p, vy in zip(explosion.particles, start_vy)))

    def test_manager_removes_finished_effects(self):
        manager = EffectManager()
        manager.add(Splash((0, 0)))           # 600 ms
        manager.add(SunkFlash([]))            # 900 ms
        manager.update(700)
        self.assertEqual(len(manager.effects), 1)
        manager.update(300)
        self.assertEqual(manager.effects, [])

    def test_manager_clear_and_draw(self):
        manager = EffectManager()
        for effect in self.effects():
            manager.add(effect)
        manager.draw(self.screen)
        manager.clear()
        self.assertEqual(manager.effects, [])

    def test_waves_draw_at_any_time(self):
        for t in (0, 123, 99999):
            draw_waves(self.screen, (50, 120, S.BOARD_PX, S.BOARD_PX), t)


if __name__ == "__main__":
    unittest.main()