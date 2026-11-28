"""Garsai. Visi efektai sintezuojami kodu, todėl jokių garso failų nereikia."""

import io
import math
import random
import struct
import wave

import pygame

RATE = 22050


# ---------- Garso sintezė (grynas Python, be papildomų bibliotekų) ----------
def _tone(freq, dur, vol=1.0, decay=6.0):
    """Sinusinis tonas, kurio garsumas eksponentiškai silpsta."""
    n = int(RATE * dur)
    return [vol * math.sin(2 * math.pi * freq * i / RATE) * math.exp(-decay * i / n)
            for i in range(n)]


def _sweep(f0, f1, dur, vol=1.0, decay=3.0):
    """Tonas, kurio dažnis slenka nuo f0 iki f1 (bumbsėjimas, kritimas)."""
    n = int(RATE * dur)
    out, phase = [], 0.0
    for i in range(n):
        phase += 2 * math.pi * (f0 + (f1 - f0) * i / n) / RATE
        out.append(vol * math.sin(phase) * math.exp(-decay * i / n))
    return out


def _noise(dur, vol=1.0, decay=5.0, smooth=0.0, seed=1):
    """Triukšmas (purslai, sprogimas). Kuo didesnis smooth (0..1), tuo dumblesnis garsas."""
    rng = random.Random(seed)       # fiksuotas seed – garsas visada vienodas
    n = int(RATE * dur)
    out, prev = [], 0.0
    for i in range(n):
        prev = smooth * prev + (1 - smooth) * rng.uniform(-1, 1)
        out.append(prev * math.exp(-decay * i / n))
    peak = max(abs(s) for s in out) or 1.0
    return [vol * s / peak for s in out]


def _mix(*tracks):
    """Sudeda kelis garsus vienu metu."""
    n = max(len(t) for t in tracks)
    return [sum(t[i] for t in tracks if i < len(t)) for i in range(n)]


def _seq(*tracks):
    """Sujungia garsus vieną po kito."""
    return [s for t in tracks for s in t]


def _wav(samples, level=0.8):
    """Paverčia garso mėginius WAV baitais (16 bitų, mono), didžiausias garsumas = level."""
    peak = max(abs(s) for s in samples) or 1.0
    scale = level / peak
    ints = [int(s * scale * 32767) for s in samples]
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(struct.pack(f"<{len(ints)}h", *ints))
    return buf.getvalue()


def build_sounds():
    """Sukuria visus žaidimo garsus: {pavadinimas: WAV baitai}."""
    return {
        "click": _wav(_tone(880, 0.05, 1.0, 8), 0.35),
        "rotate": _wav(_tone(660, 0.06, 1.0, 8), 0.30),
        "place": _wav(_mix(_tone(180, 0.15, 0.8, 7), _noise(0.05, 0.3, 8, 0.6)), 0.60),
        "error": _wav(_sweep(220, 110, 0.18, 1.0, 2), 0.50),
        "miss": _wav(_mix(_noise(0.45, 0.7, 5, 0.75), _sweep(700, 250, 0.2, 0.25, 6))),
        "hit": _wav(_mix(_noise(0.5, 0.9, 4, 0.9), _sweep(160, 45, 0.5, 0.8, 3))),
        "sunk": _wav(_mix(_noise(0.9, 1.0, 3, 0.92), _sweep(260, 35, 0.9, 0.9, 2.5))),
        "win": _wav(_seq(*[_tone(f, 0.16, 0.6, 3) for f in (523, 659, 784, 1047)])),
        "lose": _wav(_seq(*[_tone(f, 0.26, 0.6, 3) for f in (392, 330, 262, 196)])),
    }


# ---------- Grotuvas ----------
class SoundManager:
    """Groja garsus. Jei nėra garso įrenginio, žaidimas tiesiog veikia be garso."""

    def __init__(self, enabled=True):
        self.enabled = enabled
        self.sounds = {}
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            for name, data in build_sounds().items():
                self.sounds[name] = pygame.mixer.Sound(file=io.BytesIO(data))
        except Exception as e:      # garsas nėra būtinas, todėl klaida žaidimo nenulaužia
            print(f"Garsas išjungtas: {e}")
            self.sounds = {}

    @property
    def available(self):
        return bool(self.sounds)

    def play(self, name):
        if self.enabled and name in self.sounds:
            self.sounds[name].play()