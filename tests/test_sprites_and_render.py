"""Tests para sprites, AssetManager y Renderer (§7.2, §7.3, OPEN-19)."""

import os
import unittest
os.environ["SDL_VIDEODRIVER"] = "dummy"

import pygame
pygame.init()

from orivex.infrastructure.assets import AssetManager
from orivex.presentation.renderer import Renderer
from orivex.presentation.layout import PANEL_LEFT_WIDTH
from orivex.domain.session import GameSession, PlayerProfile
from orivex.domain.entities import PlayerState, SpaceObject, ObjectType, ObjectState
from orivex.config import ShipColor, ShipModel


class TestAssetsAndRenderer(unittest.TestCase):
    def setUp(self):
        self.am = AssetManager()
        self.renderer = Renderer()
        self.surface = pygame.Surface((1280, 720))

    def test_all_manifest_sprites_load(self):
        expected_keys = [
            "Licen-L1", "Maes-M2", "Docto-D3",
            "intro12:Licen-L1", "intro12:Maes-M2", "intro12:Docto-D3",
            "intro3:Licen-L1", "intro3:Maes-M2", "intro3:Docto-D3",
            "debris_0", "debris_1", "debris_2", "debris_3", "debris_4",
            "missile", "piece_a", "piece_b",
            "planet", "emblem",
            "icon_play", "icon_pause", "icon_stop", "icon_skip",
            "icon_back", "icon_retry", "icon_audio_on", "icon_audio_off", "icon_info",
        ]
        for key in expected_keys:
            sprite = self.am.get_sprite(key)
            self.assertIsNotNone(sprite, f"Sprite {key} debió cargarse")
            w, h = sprite.get_size()
            self.assertGreater(w, 0, f"Ancho de {key} debe ser > 0")
            self.assertGreater(h, 0, f"Alto de {key} debe ser > 0")

    def test_sprite_binary_mask_recolor(self):
        # Recolorear Licen-L1 a verde radar
        green = (167, 255, 0)
        recolored = self.am.get_sprite("Licen-L1", color=green, scale=(36, 42))
        self.assertEqual(recolored.get_size(), (36, 42))

        # Verificar que solo existan pixels transparentes o del color verde exacto
        w, h = recolored.get_size()
        for x in range(w):
            for y in range(h):
                c = recolored.get_at((x, y))
                if c[3] > 0:
                    self.assertEqual((c[0], c[1], c[2]), green, f"Pixel ({x},{y}) no es del color exacto")

    def test_renderer_renders_full_scene(self):
        session = GameSession(profile=PlayerProfile(ship_color=ShipColor.BLUE, ship_model=ShipModel.LICEN_L1))
        # Avanzar unos pasos para que el director genere objetos
        for _ in range(120):
            session.step(1 / 60)

        self.renderer.render(self.surface, session, target_pos=(426, 200), time_s=2.0)

        # Verificar que se dibujó algo en el panel izquierdo y derecho
        left_sub = self.surface.subsurface(pygame.Rect(0, 0, PANEL_LEFT_WIDTH, 720))
        right_sub = self.surface.subsurface(pygame.Rect(PANEL_LEFT_WIDTH, 0, 1280 - PANEL_LEFT_WIDTH, 720))

        self.assertGreater(pygame.mask.from_surface(left_sub).count(), 0)
        self.assertGreater(pygame.mask.from_surface(right_sub).count(), 0)

    def test_emblem_two_tone_preserves_internal_details(self):
        orange = (255, 90, 31)
        dark = (16, 24, 32)
        emblem = self.am.get_sprite("emblem", color=orange, scale=(72, 48))
        has_light = False
        has_dark = False
        for x in range(emblem.get_width()):
            for y in range(emblem.get_height()):
                c = emblem.get_at((x, y))
                if c[3] > 0:
                    rgb = (c[0], c[1], c[2])
                    if rgb == orange:
                        has_light = True
                    elif rgb == dark:
                        has_dark = True
        self.assertTrue(has_light, "El emblema debe contener el color contextual")
        self.assertTrue(has_dark, "El emblema debe preservar detalles oscuros internos y no ser una silueta plana")

    def test_debris_two_tone_preserves_internal_details(self):
        yellow = (239, 232, 4)
        dark = (16, 24, 32)
        for sprite_name in ("debris_3", "debris_4"):
            sprite = self.am.get_sprite(sprite_name, color=yellow, scale=(48, 48))
            has_light = False
            has_dark = False
            for x in range(sprite.get_width()):
                for y in range(sprite.get_height()):
                    c = sprite.get_at((x, y))
                    if c[3] > 0:
                        rgb = (c[0], c[1], c[2])
                        if rgb == yellow:
                            has_light = True
                        elif rgb == dark:
                            has_dark = True
            self.assertTrue(has_light, f"{sprite_name} debe contener el color de chatarra")
            self.assertTrue(has_dark, f"{sprite_name} debe preservar los trazos internos oscuros")

    def test_renderer_applies_selected_ship_color_and_model(self):
        session = GameSession(
            profile=PlayerProfile(ship_color=ShipColor.ORANGE, ship_model=ShipModel.DOCTO_D3)
        )
        self.renderer.render(self.surface, session, time_s=0.0)
        self.assertEqual(self.renderer.ship_color, (255, 90, 31))

        # Verificar que el sprite de la nave en su posición inicial contiene píxeles naranja
        from orivex.config import ORBIT_RADIUS_NORMAL
        ship_y = int(360 - ORBIT_RADIUS_NORMAL)
        found_orange = False
        for x in range(406, 446):
            for y in range(max(0, ship_y - 20), ship_y + 20):
                if self.surface.get_at((x, y))[:3] == (255, 90, 31):
                    found_orange = True
                    break
            if found_orange:
                break
        self.assertTrue(found_orange, "La nave en partida debe dibujarse con el color elegido por el usuario")


if __name__ == "__main__":
    unittest.main()
