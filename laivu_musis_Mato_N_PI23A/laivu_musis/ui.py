"""Paprasti sąsajos elementai (mygtukai)."""

import pygame

import settings as S


class Button:
    def __init__(self, text, center, size=(320, 54), hint="", enabled=True, selected=False):
        self.text = text
        self.hint = hint
        self.enabled = enabled      # išjungtas mygtukas nupieštas blausiai ir nereaguoja
        self.selected = selected    # pažymėtas (pvz., aktyvi kortelė)
        self.w, self.h = size
        self.x = center[0] - self.w // 2
        self.y = center[1] - self.h // 2

    def contains(self, pos):
        px, py = pos
        return self.x <= px < self.x + self.w and self.y <= py < self.y + self.h

    def draw(self, screen, font, mouse_pos):
        if not self.enabled:
            color, text_color = S.BTN_DISABLED, S.TEXT_DIM
        elif self.selected:
            color, text_color = S.BTN_SELECTED, S.TEXT
        elif self.contains(mouse_pos):
            color, text_color = S.BTN_HOVER, S.TEXT
        else:
            color, text_color = S.BTN, S.TEXT
        rect = (self.x, self.y, self.w, self.h)
        pygame.draw.rect(screen, color, rect, border_radius=10)
        pygame.draw.rect(screen, S.BTN_BORDER, rect, 2, border_radius=10)
        surf = font.render(self.text, True, text_color)
        screen.blit(surf, surf.get_rect(center=(self.x + self.w // 2, self.y + self.h // 2)))