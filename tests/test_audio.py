"""Tests para AudioController, modo nulo y síntesis procedural retro (§7.5, REQ-SND, OPEN-14)."""

import os
import sys
import unittest
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"

_SRC = str(Path(__file__).resolve().parent.parent / "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

import pygame
from orivex.infrastructure.audio import AudioController, _generate_square_tone, _generate_arpeggio


class TestAudioController(unittest.TestCase):
    def setUp(self):
        self.audio = AudioController()
        self.audio.init()

    def test_tone_generators_produce_pcm_bytes(self):
        # Generar tono cuadrado
        raw = _generate_square_tone(440, 880, 50, volume=0.25)
        self.assertIsInstance(raw, bytes)
        self.assertGreater(len(raw), 0)

        # Generar arpegio
        arp = _generate_arpeggio([523, 659, 784], 30, volume=0.25)
        self.assertIsInstance(arp, bytes)
        self.assertGreater(len(arp), 0)

    def test_audio_controller_initialization_and_null_mode_safety(self):
        # AudioController debe estar inicializado o en modo nulo seguro sin fallar
        self.assertTrue(self.audio._initialized or self.audio._null_mode)

        # Llamar a play con cualquier clave no debe lanzar ninguna excepción
        keys = [
            "click_ui", "invert_orbit", "shoot", "wire_connect",
            "impact", "destroy", "piece_collect", "power_up",
            "victory", "defeat", "non_existent_sound"
        ]
        for k in keys:
            self.audio.play(k)

    def test_volume_clamping(self):
        self.audio.set_volume(0.5)
        self.assertAlmostEqual(self.audio.get_volume(), 0.5)

        self.audio.set_volume(-1.0)
        self.assertAlmostEqual(self.audio.get_volume(), 0.0)

        self.audio.set_volume(2.5)
        self.assertAlmostEqual(self.audio.get_volume(), 1.0)

    def test_mute_toggle(self):
        initially_muted = self.audio.is_muted()
        toggled = self.audio.toggle_mute()
        self.assertNotEqual(initially_muted, toggled)
        # Volver a conmutar
        back = self.audio.toggle_mute()
        self.assertEqual(initially_muted, back)

    def test_simulated_null_mode(self):
        # Forzar un controlador en modo nulo
        null_audio = AudioController()
        null_audio._null_mode = True
        null_audio._initialized = False

        # Ninguna operación debe lanzar error
        null_audio.play("click_ui")
        null_audio.set_volume(0.8)
        self.assertTrue(null_audio.is_muted())
        null_audio.pause_music()
        null_audio.unpause_music()
        null_audio.play_music("intro.wav")
        null_audio.stop_music()

    def test_music_playback_and_pause_lifecycle(self):
        self.audio.play_music("intro.wav")
        self.assertEqual(self.audio._current_music, "intro.wav")
        self.audio.pause_music()
        self.audio.unpause_music()
        self.audio.play_music("loopforgame.wav")
        self.assertEqual(self.audio._current_music, "loopforgame.wav")
        self.audio.stop_music()
        self.assertIsNone(self.audio._current_music)

    def test_stop_specific_sfx_calls_sound_stop_and_is_safe(self):
        from unittest.mock import MagicMock

        mock_snd = MagicMock()
        self.audio._initialized = True
        self.audio._null_mode = False
        self.audio._sounds["defeat"] = mock_snd

        self.audio.stop("defeat")
        mock_snd.stop.assert_called_once()

        # Clave inexistente y modo nulo no deben fallar
        self.audio.stop("non_existent_key")
        self.audio._null_mode = True
        self.audio.stop("defeat")
        mock_snd.stop.assert_called_once()

    def test_leaving_defeat_or_victory_stops_end_screen_audio(self):
        from unittest.mock import MagicMock
        from orivex.app import GameApp, SceneId

        app = GameApp.__new__(GameApp)
        app.audio = MagicMock()
        app._ensure_scene = MagicMock()
        app._sync_music_for_scene = MagicMock()

        app.current_scene_name = SceneId.DEFEAT
        app._change_scene(SceneId.MENU)
        app.audio.stop.assert_called_once_with("defeat")

        app.audio.reset_mock()
        app.current_scene_name = SceneId.VICTORY
        app._change_scene(SceneId.PLAYING)
        app.audio.stop.assert_called_once_with("victory")


if __name__ == "__main__":
    unittest.main()
