"""Tests para el flujo de escenas y menús (§6.1, §7.1, §7.3, §7.4, OPEN-20, OPEN-24)."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ["SDL_VIDEODRIVER"] = "dummy"

_SRC = str(Path(__file__).resolve().parent.parent / "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

import pygame
pygame.init()

from orivex.app import GameApp
from orivex.config import ShipColor, ShipModel
from orivex.domain.statistics import RunStatistics
from orivex.infrastructure.input import Action
from orivex.presentation.layout import PANEL_LEFT_WIDTH
from orivex.presentation.scenes import (
    DefeatScene,
    IntroScene,
    MenuScene,
    SceneId,
    TutorialScene,
    VictoryScene,
)


class TestSceneFlow(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self._patcher = patch(
            "orivex.infrastructure.persistence.user_data_dir",
            return_value=Path(self._tmpdir.name),
        )
        self._patcher.start()
        self.app = GameApp()
        self.surface = self.app.screen

    def tearDown(self):
        self._patcher.stop()
        self._tmpdir.cleanup()

    def test_menu_scene_interactions(self):
        menu = MenuScene(self.app)

        # 1. Cambiar modelo con puntero (Maes-M2)
        click_m2 = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=menu._model_rects[1].center)
        menu.handle_event([click_m2])
        self.assertEqual(self.app.ship_model, ShipModel.MAES_M2)

        # 2. Cambiar color con puntero
        prev_color = self.app.ship_color
        click_c2 = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=menu._color_rects[1].center)
        menu.handle_event([click_c2])
        self.assertNotEqual(self.app.ship_color, prev_color)

        # 3. Edición de texto tripulante
        menu.active_input = "crew"
        self.app.crew_name = "Piloto"
        ev_a = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_a, unicode="A")
        menu.handle_event([ev_a])
        self.assertEqual(self.app.crew_name, "PilotoA")

        # 4. ENTER transiciona a INTRO
        menu.active_input = None
        ev_enter = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)
        next_scene = menu.handle_event([ev_enter])
        self.assertEqual(next_scene, SceneId.INTRO)

        # 5. Botón INICIO regresa a la pantalla inicial y dibujado de menú
        click_title = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=menu._title_btn.center)
        self.assertEqual(menu.handle_event([click_title]), SceneId.TITLE)
        menu.draw(self.surface)

        # 6. Pantalla inicial: botón SALIR devuelve SceneId.QUIT
        title = self.app._ensure_scene(SceneId.TITLE)
        title.draw(self.surface)
        click_exit = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=title._exit_btn.center)
        self.assertEqual(title.handle_event([click_exit]), SceneId.QUIT)

    def test_intro_scene_progression_and_skip(self):
        intro = IntroScene(self.app, scene_idx=0)
        intro.draw(self.surface)

        # ESPACIO NO debe avanzar la presentación
        ev_space = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE)
        self.assertIsNone(intro.handle_event([ev_space]))
        self.assertEqual(intro.scene_idx, 0)

        # Avanzar de entrada 0 a 1 con ENTER
        ev_enter = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)
        res1 = intro.handle_event([ev_enter])
        self.assertIsNone(res1)
        self.assertEqual(intro.scene_idx, 1)

        # Botón REGRESAR vuelve de 1 a 0, y en 0 vuelve a MENU
        click_back = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=intro._back_btn.center)
        self.assertIsNone(intro.handle_event([click_back]))
        self.assertEqual(intro.scene_idx, 0)
        self.assertEqual(intro.handle_event([click_back]), SceneId.MENU)

        # Avanzar 0 -> 1 -> 2 -> TUTORIAL
        intro.handle_event([ev_enter])
        intro.handle_event([ev_enter])
        self.assertEqual(intro.scene_idx, 2)
        intro.draw(self.surface)
        res3 = intro.handle_event([ev_enter])
        self.assertEqual(res3, SceneId.TUTORIAL)

        # Botón OMITIR salta directo a PLAYING (omite el tutorial)
        intro2 = IntroScene(self.app, scene_idx=0)
        click_skip = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=intro2._skip_btn.center)
        self.assertEqual(intro2.handle_event([click_skip]), SceneId.PLAYING)

    def test_first_intro_ship_is_in_upper_right_corner(self):
        intro = IntroScene(self.app, scene_idx=0)
        surface = pygame.Surface((1280, 720))
        sprite_color = (255, 0, 255)
        intro._draw_left_panel(surface, sprite_color)

        upper_right = pygame.Rect(PANEL_LEFT_WIDTH - 243, 10, 243, 150)
        old_position = pygame.Rect(400, 300, 220, 150)
        upper_right_pixels = sum(
            surface.get_at((x, y))[:3] == sprite_color
            for x in range(upper_right.left, upper_right.right)
            for y in range(upper_right.top, upper_right.bottom)
        )
        old_position_pixels = sum(
            surface.get_at((x, y))[:3] == sprite_color
            for x in range(old_position.left, old_position.right)
            for y in range(old_position.top, old_position.bottom)
        )
        self.assertGreater(upper_right_pixels, 0)
        self.assertEqual(old_position_pixels, 0)

    def test_tutorial_scene_progression_and_skip(self):
        tut = TutorialScene(self.app)
        # Al abrir el tutorial (pág. 1), la nave entra desde el borde izquierdo hacia la órbita
        x0, _y0, _h0 = tut._get_demo_ship_pose()
        self.assertLess(x0, 50.0)
        tut.draw(self.surface)
        tut.update(tut.DEMO_ENTRY_DURATION + 0.05)
        self.assertEqual(tut.demo_entry_t, 1.0)
        x1, _y1, _h1 = tut._get_demo_ship_pose()
        self.assertAlmostEqual(x1, tut.DEMO_CENTER[0], delta=5.0)
        tut.draw(self.surface)

        # ESPACIO invierte la nave en la simulación y NO avanza la página
        initial_dir = tut.demo_dir
        ev_space = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE)
        self.assertIsNone(tut.handle_event([ev_space]))
        self.assertEqual(tut.page, 0)
        self.assertEqual(tut.demo_dir, -initial_dir)

        # Avanzar 4 páginas con botón SIGUIENTE (y simular update + draw en cada una)
        click_next = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=tut._next_btn.center)
        for p in range(3):
            self.assertEqual(tut.page, p)
            tut.update(0.1)
            tut.draw(self.surface)
            self.assertIsNone(tut.handle_event([click_next]))

        self.assertEqual(tut.page, 3)
        tut.update(0.1)
        tut.draw(self.surface)

        # Botón REGRESAR vuelve a página 2
        click_back = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=tut._back_btn.center)
        self.assertIsNone(tut.handle_event([click_back]))
        self.assertEqual(tut.page, 2)
        self.assertIsNone(tut.handle_event([click_next]))
        self.assertEqual(tut.page, 3)

        # En página 4, ENTER dispara en la simulación y el botón JUGAR inicia PLAYING
        ev_enter = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)
        self.assertIsNone(tut.handle_event([ev_enter]))
        self.assertGreaterEqual(len(tut.demo_projectiles), 1)
        self.assertEqual(tut.handle_event([click_next]), SceneId.PLAYING)

        # Botón OMITIR salta directo a PLAYING; REGRESAR en página 0 vuelve a INTRO
        tut2 = TutorialScene(self.app)
        self.assertEqual(tut2.handle_event([click_back]), SceneId.INTRO)
        click_skip = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=tut2._skip_btn.center)
        self.assertEqual(tut2.handle_event([click_skip]), SceneId.PLAYING)

    def test_tutorial_page2_collision_consequences_and_integrity_meter(self):
        tut = TutorialScene(self.app)
        tut.page = 1
        tut._reset_demo()
        self.assertEqual(tut.demo_integrity, 3)

        # 1. Impacto con chatarra -> integridad baja a 2 (órbita oculta, radio aún normal)
        tut.demo_objects = [{
            "id": 901, "kind": "debris", "r": tut.demo_orbit_radius,
            "theta": tut.demo_theta, "v_r": 0.0, "rot": 0.0,
        }]
        tut.update(0.016)
        self.assertEqual(tut.demo_integrity, 2)
        self.assertEqual(tut.demo_target_radius, tut.DEMO_ORBIT_RADIUS)
        tut.draw(self.surface)

        # 2. Segundo impacto con chatarra -> integridad baja a 1 y la órbita se contrae
        tut.demo_objects = [{
            "id": 902, "kind": "debris", "r": tut.demo_orbit_radius,
            "theta": tut.demo_theta, "v_r": 0.0, "rot": 0.0,
        }]
        tut.update(0.016)
        self.assertEqual(tut.demo_integrity, 1)
        self.assertEqual(tut.demo_target_radius, tut.DEMO_ORBIT_RADIUS_DAMAGED)
        tut.draw(self.surface)

        # 3. Impacto con misil -> derrota instantánea (integridad 0) y reinicio tras 1.8s
        tut.demo_objects = [{
            "id": 903, "kind": "missile", "r": tut.demo_orbit_radius,
            "theta": tut.demo_theta, "v_r": 0.0, "rot": 0.0,
        }]
        tut.update(0.016)
        self.assertEqual(tut.demo_integrity, 0)
        self.assertGreater(tut.demo_reset_timer, 0.0)
        self.assertEqual(len(tut.demo_objects), 0)
        tut.draw(self.surface)

        tut.update(2.0)
        self.assertEqual(tut.demo_integrity, 3)
        self.assertEqual(tut.demo_orbit_radius, tut.DEMO_ORBIT_RADIUS)

    def test_tutorial_page3_interactive_wire_puzzle(self):
        tut = TutorialScene(self.app)
        tut.page = 2
        tut._reset_demo()
        tut.draw(self.surface)

        # Arrastrar terminal izquierdo 0 hacia su glifo coincidente en la columna derecha
        glyph = tut.demo_wire_puzzle.left_glyphs[0]
        right_idx = tut.demo_wire_puzzle.right_glyphs.index(glyph)
        start_pos = (tut.demo_wire_widget.left_x, tut.demo_wire_widget.y_positions[0])
        end_pos = (tut.demo_wire_widget.right_x, tut.demo_wire_widget.y_positions[right_idx])

        tut.handle_event([
            pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=start_pos),
            pygame.event.Event(pygame.MOUSEMOTION, pos=end_pos),
            pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=end_pos),
        ])
        self.assertIn(0, tut.demo_wire_puzzle.connections)
        self.assertEqual(tut.demo_wire_puzzle.connections[0], right_idx)
        tut.draw(self.surface)

    def test_victory_scene_score_formula(self):
        # Simular estadísticas finales: 10 evadidas, 2 destruidas, t=200s
        stats = RunStatistics()
        stats.evaded_threats = 10
        stats.destroyed_threats = 2
        stats.time_s = 200.0
        self.app.last_session_stats = stats

        vic = VictoryScene(self.app)
        vic.draw(self.surface)

        # Score = 50*E + 150*D + 1000*C + 500*I + max(0, 300 - T) * 10
        self.assertEqual(vic.final_score, 8300)

        # Reintentar con botón puntero
        click_retry = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=vic._retry_btn.center)
        self.assertEqual(vic.handle_event([click_retry]), SceneId.PLAYING)

        # Salir al menú con 'ESC'
        ev_esc = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)
        self.assertEqual(vic.handle_event([ev_esc]), SceneId.MENU)

    def test_defeat_scene_score_formula(self):
        stats = RunStatistics()
        stats.evaded_threats = 4
        stats.destroyed_threats = 1
        stats.time_s = 50.0
        stats.installed_components = 1
        self.app.last_session_stats = stats

        def_scene = DefeatScene(self.app)
        def_scene.draw(self.surface)

        self.assertEqual(def_scene.final_score, 1350)

        # SPACE no debe sacar de la pantalla de Game Over hacia el menú
        ev_space = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE)
        self.assertIsNone(def_scene.handle_event([ev_space]))

        click_retry = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=def_scene._retry_btn.center)
        self.assertEqual(def_scene.handle_event([click_retry]), SceneId.PLAYING)

    def test_playing_defeat_shows_explosion_for_2s_before_gameover(self):
        from orivex.config import ObjectType
        from orivex.domain.entities import SpaceObject

        playing = self.app._ensure_scene(SceneId.PLAYING, fresh=True)
        # Colocar un misil directo sobre la nave
        p = playing.session.player
        playing.session.objects.append(
            SpaceObject(
                obj_id=777,
                obj_type=ObjectType.MISSILE,
                variant=0,
                r=p.orbit_radius,
                theta=p.theta,
                v_radial=0.0,
                omega=0.0,
            )
        )
        # Al impactar, inicia explosión de 2.0 s y NO pasa inmediatamente a DEFEAT
        res_hit = playing.update(1.0 / 60.0)
        self.assertIsNone(res_hit)
        self.assertGreater(playing._defeat_anim_timer, 0.0)
        self.assertIsNotNone(playing._explosion_pos)
        playing.draw(self.surface)

        # A 1.0 s sigue en explosión
        self.assertIsNone(playing.update(1.0))
        playing.draw(self.surface)

        # Al cumplirse los 2.0 s transiciona a DEFEAT
        self.assertEqual(playing.update(1.05), SceneId.DEFEAT)

    def test_pause_anticheat_and_time_freeze_ac19(self):
        playing_scene = self.app._ensure_scene(SceneId.PLAYING)

        # 1. Simular pausa
        playing_scene.paused = True
        initial_time = playing_scene.session.stats.stats.time_s

        # 2. Intentar avanzar el tiempo en pausa
        playing_scene.update(1.0)
        # El tiempo de simulación no debe haber avanzado
        self.assertEqual(playing_scene.session.stats.stats.time_s, initial_time)

        # 3. Dibujar en pausa y ajustar sliders independientes de música y efectos
        playing_scene.draw(self.surface)
        self.assertTrue(playing_scene.paused)
        # Botones de pausa deben vivir dentro del panel derecho (x >= PANEL_LEFT_WIDTH)
        self.assertGreaterEqual(playing_scene._resume_btn_rect.left, PANEL_LEFT_WIDTH)
        self.assertGreaterEqual(playing_scene._exit_menu_btn_rect.left, PANEL_LEFT_WIDTH)

        # Ajustar volumen de música al ~25 % y SFX al ~90 % de forma independiente
        m_rect = playing_scene._music_slider_rect
        s_rect = playing_scene._sfx_slider_rect
        playing_scene.handle_event([
            pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(m_rect.left + int(m_rect.width * 0.25), m_rect.centery)),
            pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=(m_rect.left + int(m_rect.width * 0.25), m_rect.centery)),
            pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(s_rect.left + int(s_rect.width * 0.90), s_rect.centery)),
            pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=(s_rect.left + int(s_rect.width * 0.90), s_rect.centery)),
        ])
        self.assertAlmostEqual(playing_scene.audio.get_music_volume(), 0.25, delta=0.05)
        self.assertAlmostEqual(playing_scene.audio.get_sfx_volume(), 0.90, delta=0.05)
        playing_scene.draw(self.surface)

        # 4. Botón REANUDAR despausa; ESC en pausa regresa al menú
        click_resume = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=playing_scene._resume_btn_rect.center)
        self.assertIsNone(playing_scene.handle_event([click_resume]))
        self.assertFalse(playing_scene.paused)

        playing_scene.paused = True
        ev_esc = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)
        self.assertEqual(playing_scene.handle_event([ev_esc]), SceneId.MENU)

    def test_global_mute_shared_and_ad_target_keys(self):
        playing_scene = self.app._ensure_scene(SceneId.PLAYING)
        self.assertIs(playing_scene.audio, self.app.audio)

        was_muted = self.app.audio.is_muted()
        self.app.audio.toggle_mute()
        self.assertNotEqual(playing_scene.audio.is_muted(), was_muted)

        # A y D reemplazan flechas para seleccionar objetivo; F/P/flechas no disparan acciones
        self.assertEqual(playing_scene.input.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_a)), Action.CYCLE_TARGET_L)
        self.assertEqual(playing_scene.input.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_d)), Action.CYCLE_TARGET_R)
        self.assertIsNone(playing_scene.input.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_f)))
        self.assertIsNone(playing_scene.input.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_p)))
        self.assertIsNone(playing_scene.input.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_LEFT)))
        self.assertIsNone(playing_scene.input.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT)))

    def test_pointer_interactions_menu_intro_and_playing(self):
        menu = MenuScene(self.app)
        # Clic en segundo modelo (Maes-M2)
        click_m2 = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=menu._model_rects[1].center)
        menu.handle_event([click_m2])
        self.assertEqual(self.app.ship_model, ShipModel.MAES_M2)

        # Clic en tercer color (orange)
        click_c3 = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=menu._color_rects[2].center)
        menu.handle_event([click_c3])
        self.assertEqual(self.app.ship_color, ShipColor.ORANGE.value)

        # Clic en botón Tutorial
        click_tut = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=menu._tutorial_btn.center)
        self.assertEqual(menu.handle_event([click_tut]), SceneId.TUTORIAL)

        # Clic en botón Iniciar Misión
        click_start = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=menu._start_btn.center)
        self.assertEqual(menu.handle_event([click_start]), SceneId.INTRO)

        # Clic izquierdo en escenario de PlayingScene invierte órbita
        playing = self.app._ensure_scene(SceneId.PLAYING)
        prev_dir = playing.session.player.direction
        click_stage = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(200, 300))
        playing.handle_event([click_stage])
        self.assertEqual(playing.session.player.direction, -prev_dir)

        # Clic en botón Pausa y luego Salir al Menú
        click_pause = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=playing._pause_btn_rect.center)
        playing.handle_event([click_pause])
        self.assertTrue(playing.paused)

        click_exit = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=playing._exit_menu_btn_rect.center)
        self.assertEqual(playing.handle_event([click_exit]), SceneId.MENU)

    def test_playing_scene_persists_across_frames_and_orbits(self):
        self.app._change_scene(SceneId.PLAYING)
        s1 = self.app._ensure_scene(SceneId.PLAYING)
        theta0 = s1.session.player.theta
        s1.update(0.1)
        s2 = self.app._ensure_scene(SceneId.PLAYING)
        self.assertIs(s1, s2, "_ensure_scene no debe recrear PlayingScene en cada frame")
        self.assertNotEqual(s2.session.player.theta, theta0, "La nave debe avanzar en su órbita")

    def test_title_scene_starts_and_navigates_to_menu(self):
        self.assertEqual(self.app.current_scene_name, SceneId.TITLE)
        title = self.app._ensure_scene(SceneId.TITLE)
        title.draw(self.surface)
        click_start = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=title._start_btn.center)
        self.assertEqual(title.handle_event([click_start]), SceneId.MENU)


if __name__ == "__main__":
    unittest.main()
