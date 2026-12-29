"""Lengva Pygame kaukė: testai veikia be lango ir be garso įrenginio."""

import types


class Rect:
    def __init__(self, x=0, y=0, w=0, h=0):
        self.x, self.y, self.w, self.h = x, y, w, h

    @property
    def center(self):
        return (self.x + self.w / 2, self.y + self.h / 2)

    @center.setter
    def center(self, value):
        self.x = value[0] - self.w / 2
        self.y = value[1] - self.h / 2

    @property
    def topleft(self):
        return (self.x, self.y)

    @topleft.setter
    def topleft(self, value):
        self.x, self.y = value


class Surface:
    def __init__(self, size, flags=0, text=None):
        self.w, self.h = size
        self.text = text

    def get_rect(self, **kwargs):
        rect = Rect(0, 0, self.w, self.h)
        for key, value in kwargs.items():
            setattr(rect, key, value)
        return rect

    def fill(self, *args):
        pass

    def blit(self, *args):
        pass


class Font:
    def __init__(self, size):
        self.size = size

    def render(self, text, antialias, color):
        return Surface((len(text) * 0.55 * self.size, self.size), text=text)


class Sound:
    """Dirbtinis garsas: tik skaičiuoja, kiek kartų buvo grojamas."""

    def __init__(self, file=None, **kwargs):
        self.size = len(file.read()) if file is not None else 0
        self.plays = 0

    def play(self):
        self.plays += 1


def make():
    pg = types.ModuleType("pygame")
    pg.error = type("error", (Exception,), {})
    pg.Rect, pg.Surface, pg.SRCALPHA = Rect, Surface, 1
    pg.QUIT, pg.KEYDOWN, pg.MOUSEBUTTONDOWN, pg.MOUSEWHEEL = 1, 2, 3, 4
    pg.K_ESCAPE, pg.K_r, pg.K_BACKSPACE, pg.K_z, pg.K_RETURN, pg.K_KP_ENTER, pg.K_F11 = 27, 114, 8, 122, 13, 271, 1073741892
    pg.FULLSCREEN, pg.SCALED = 1, 2
    pg.init = pg.quit = lambda: None
    pg.display = types.SimpleNamespace(set_caption=lambda *a: None, flip=lambda: None,
                                       set_mode=lambda size, flags=0: Surface(size))
    pg.font = types.SimpleNamespace(SysFont=lambda names, size, bold=False: Font(size))
    pg.draw = types.SimpleNamespace(rect=lambda *a, **k: None, line=lambda *a, **k: None,
                                    lines=lambda *a, **k: None, circle=lambda *a, **k: None)
    pg.mouse = types.SimpleNamespace(pos=(5, 5), get_pos=lambda: pg.mouse.pos)
    pg.mixer = types.SimpleNamespace(get_init=lambda: (22050, -16, 1), init=lambda *a, **k: None, Sound=Sound)
    ticks = [0]

    def get_ticks():
        ticks[0] += 1000        # kiekvienas kvietimas "prabėga" sekundė, todėl AI pauzės nesustabdo testų
        return ticks[0]

    pg.time = types.SimpleNamespace(get_ticks=get_ticks,
                                    Clock=lambda: types.SimpleNamespace(tick=lambda fps: 16))
    pg.event = types.SimpleNamespace(get=lambda: [])
    return pg