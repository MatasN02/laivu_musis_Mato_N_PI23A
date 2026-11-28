"""Vaizdo efektai: purslai, sprogimai, skęstantys laivai ir bangos.

Efektai yra tik vizualiniai – žaidimo logikai jokios įtakos neturi, todėl juos
galima išjungti nustatymuose.
"""

import math
import random

import pygame

import settings as S


def lerp_color(a, b, t):
    """Spalva tarp a ir b (t = 0..1)."""
    t = max(0.0, min(1.0, t))
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def cell_center(origin, cell):
    """Langelio (eilutė, stulpelis) centras ekrano pikseliais."""
    ox, oy = origin
    r, c = cell
    return (ox + c * S.CELL + S.CELL // 2, oy + r * S.CELL + S.CELL // 2)


class Effect:
    duration = 500      # ms

    def __init__(self):
        self.age = 0

    @property
    def alive(self):
        return self.age < self.duration

    @property
    def progress(self):
        """Kiek efekto jau praėjo (0..1)."""
        return min(1.0, self.age / self.duration)

    def update(self, dt):
        self.age += dt

    def draw(self, screen):
        pass


class Splash(Effect):
    """Nepataikymas: du besiplečiantys bangų žiedai."""

    duration = 600

    def __init__(self, center):
        super().__init__()
        self.center = center

    def draw(self, screen):
        for delay, max_radius in ((0.0, 24), (0.25, 18)):
            q = (self.progress - delay) / (1 - delay)
            if 0 < q < 1:
                color = lerp_color(S.MISS, S.WATER, q)
                pygame.draw.circle(screen, color, self.center, int(3 + max_radius * q), 2)


class Explosion(Effect):
    """Pataikymas: ugnies blyksnis ir skeveldros."""

    duration = 700

    def __init__(self, center):
        super().__init__()
        self.center = center
        self.particles = []     # [x, y, vx, vy]
        for _ in range(16):
            angle = random.uniform(0, 2 * math.pi)
            speed = random.uniform(30, 110)             # pikseliai per sekundę
            self.particles.append([center[0], center[1],
                                   math.cos(angle) * speed, math.sin(angle) * speed - 20])

    def update(self, dt):
        super().update(dt)
        seconds = dt / 1000
        for p in self.particles:
            p[0] += p[2] * seconds
            p[1] += p[3] * seconds
            p[3] += 160 * seconds                       # sunkis

    def draw(self, screen):
        p = self.progress
        if p < 0.4:
            q = p / 0.4
            color = lerp_color((255, 240, 150), (230, 70, 30), q)
            pygame.draw.circle(screen, color, self.center, int(6 + 14 * q))
        for x, y, _, _ in self.particles:
            color = lerp_color((255, 200, 80), (120, 40, 30), p)
            pygame.draw.circle(screen, color, (int(x), int(y)), max(1, int(4 * (1 - p))))


class SunkFlash(Effect):
    """Nuskandintas laivas: raudonas mirgėjimas."""

    duration = 900

    def __init__(self, rects):
        super().__init__()
        self.rects = rects

    def draw(self, screen):
        pulse = abs(math.sin(self.progress * math.pi * 3)) * (1 - self.progress)
        color = lerp_color(S.SHIP_SUNK, (255, 120, 80), pulse)
        for rect in self.rects:
            pygame.draw.rect(screen, color, rect, border_radius=8)


class EffectManager:
    def __init__(self):
        self.effects = []

    def add(self, effect):
        self.effects.append(effect)

    def update(self, dt):
        for effect in self.effects:
            effect.update(dt)
        self.effects = [e for e in self.effects if e.alive]

    def draw(self, screen):
        for effect in self.effects:
            effect.draw(screen)

    def clear(self):
        self.effects.clear()


def draw_waves(screen, rect, time_ms):
    """Švelniai judančios bangų linijos ant vandens. rect = (x, y, plotis, aukštis)."""
    x0, y0, width, _ = rect
    color = lerp_color(S.WATER, (255, 255, 255), 0.12)
    for row in range(S.GRID_SIZE):
        base = y0 + row * S.CELL + S.CELL // 2
        points = [(x0 + dx, base + 3 * math.sin(dx / 18 + time_ms / 450 + row * 0.9))
                  for dx in range(0, width + 1, 10)]
        pygame.draw.lines(screen, color, False, points, 1)