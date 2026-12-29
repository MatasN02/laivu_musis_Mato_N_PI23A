"""Garso testai: sintezė ir grotuvas."""

import contextlib
import io
import struct
import unittest
import wave
from unittest import mock

import pygame

import sound

EXPECTED = {"click", "rotate", "place", "error", "miss", "hit", "sunk", "win", "lose"}


class SynthesisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sounds = sound.build_sounds()

    def test_all_sounds_exist(self):
        self.assertEqual(set(self.sounds), EXPECTED)

    def test_every_sound_is_a_valid_wav(self):
        for name, data in self.sounds.items():
            with wave.open(io.BytesIO(data)) as w:
                self.assertEqual(w.getnchannels(), 1, name)
                self.assertEqual(w.getsampwidth(), 2, name)
                self.assertEqual(w.getframerate(), sound.RATE, name)
                self.assertGreater(w.getnframes(), 500, name)

    def test_sounds_are_audible_and_never_clip(self):
        for name, data in self.sounds.items():
            with wave.open(io.BytesIO(data)) as w:
                frames = w.readframes(w.getnframes())
            samples = struct.unpack(f"<{len(frames) // 2}h", frames)
            peak = max(abs(s) for s in samples)
            self.assertGreater(peak, 5000, f"{name} per tylus")
            self.assertLess(peak, 32767, f"{name} iškraipomas")

    def test_synthesis_is_deterministic(self):
        self.assertEqual(sound.build_sounds(), self.sounds)

    def test_explosions_are_longer_than_clicks(self):
        def frames(name):
            with wave.open(io.BytesIO(self.sounds[name])) as w:
                return w.getnframes()
        self.assertGreater(frames("sunk"), frames("hit"))
        self.assertGreater(frames("hit"), frames("click"))


class SoundManagerTests(unittest.TestCase):
    def test_loads_every_sound(self):
        manager = sound.SoundManager(True)
        self.assertTrue(manager.available)
        self.assertEqual(set(manager.sounds), EXPECTED)

    def test_plays_when_enabled(self):
        manager = sound.SoundManager(True)
        manager.play("hit")
        manager.play("hit")
        self.assertEqual(manager.sounds["hit"].plays, 2)
        self.assertEqual(manager.sounds["miss"].plays, 0)

    def test_silent_when_disabled(self):
        manager = sound.SoundManager(False)
        manager.play("hit")
        self.assertEqual(manager.sounds["hit"].plays, 0)

    def test_can_be_toggled_while_running(self):
        manager = sound.SoundManager(True)
        manager.enabled = False
        manager.play("click")
        manager.enabled = True
        manager.play("click")
        self.assertEqual(manager.sounds["click"].plays, 1)

    def test_unknown_sound_name_is_ignored(self):
        sound.SoundManager(True).play("neegzistuoja")

    def test_game_survives_missing_audio_device(self):
        with mock.patch.object(pygame.mixer, "get_init", return_value=None), \
                mock.patch.object(pygame.mixer, "init", side_effect=pygame.error("nėra įrenginio")), \
                contextlib.redirect_stdout(io.StringIO()):      # nerodome pranešimo apie išjungtą garsą
            manager = sound.SoundManager(True)
        self.assertFalse(manager.available)
        manager.play("hit")             # tyliai nieko nedaro


if __name__ == "__main__":
    unittest.main()