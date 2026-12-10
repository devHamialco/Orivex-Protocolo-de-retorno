"""GameApp — Máquina de estados y bucle principal de ORIVEX (§5.1, §5.3).

Implementa la máquina de estados definida en el SDD v1.1:
    MENU → INTRO → TUTORIAL → PLAYING ⇄ PAUSED → VICTORY/DEFEAT → MENU

Además coordina:
- Paso fijo de simulación a 60 Hz con contador entero de ticks para T.
- Acumulador con corte de 0.25 s por frame para evitar "espiral de la muerte".
- Render desacoplado de la simulación (una vez por frame, 60 FPS objetivo).
- Presentación con `Clock.tick(60)`.
- Pérdida de foco (`WINDOWFOCUSLOST`) pausa automáticamente.
- Controles en PLAYING: ESPACIO invierte sentido (KEYDOWN), ENTER dispara (modo armamento).
- Victoria: 5 componentes instalados + tiempo >= 180 s.
- Derrota: integridad 0 o impacto letal de misil sin protección.
"""

from __future__ import annotations

from typing import Optional

import math
import os
import sys
import time as TIME_MODULE

# --- Path setup para imports de orivex (layout: .../src/orivex/app.py) ---
_SRC_DIR = os.path.dirname(os.path.abspath(__file__))  # .../orivex
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)
_PROJECT_ROOT = os.path.dirname(_SRC_DIR)
if _PROJECT_ROOT not in sys.path and os.path.isdir(_PROJECT_ROOT):
    sys.path.insert(0, _PROJECT_ROOT)

import pygame

from orivex.config import (
    MIN_VICTORY_TIME_S,
    ORBIT_RADIUS_NORMAL,
    ORBIT_RADIUS_DAMAGED,
    SPEED_FACTORS,
    ShipModel,
    ShipColor,
    SessionResult,
    PowerUpKind,
    PALETTE_ROLES,
)
from orivex.domain.entities import (
    PlayerProfile,
    PlayerState,
    SpaceObject,
    ObjectState,
    ObjectType,
    ProjectileState,
)
from orivex.domain.session import GameSession
from orivex.domain.spawning import SpawnDirector
from orivex.infrastructure.assets import AssetManager
from orivex.infrastructure.audio import AudioController
from orivex.infrastructure.input import InputAdapter, Action
from orivex.infrastructure.persistence import SaveRepository
from orivex.presentation.widgets import (
    BaseWidget,
    IntegrityBar,
    ComponentBar,
    ThreatCounters,
    PowerUpTimer,
    BriefAlert,
    WirePuzzleWidget,
    ArmamentWidget,
)
from orivex.presentation.hud import HUD
from orivex.presentation.layout import (
    CARD_CENTER_SCREEN_RECT,
    CARD_FOOTER_SCREEN_RECT,
    COLOR_BORDER_SUBTLE,
    COLOR_CARD_BG,
    COLOR_PANEL_BG,
    COLOR_TRACK_BG,
    FONT_DISPLAY,
    FONT_LABEL,
    FONT_TITLE,
    FONT_VITAL,
    ORBIT_CENTER_X,
    ORBIT_CENTER_Y,
    PANEL_LEFT_WIDTH,
    SCREEN_LOGICAL_HEIGHT,
    SCREEN_LOGICAL_WIDTH,
    get_font,
    load_font,
)
from orivex.presentation.palette import (
    COLOR_NEGRO_AZULADO,
    COLOR_BLANCO_TECNICO,
    COLOR_ROJO_INTENSO,
    COLOR_GRIS_MINERAL,
    COLOR_ROJO_ODIZDO,
    COLOR_AZUL_ORBITAL,
    COLOR_VERDE_RADAR,
    COLOR_NARANJA_AEROESPACIAL,
    count_visible_colors,
)
from orivex.presentation.renderer import Renderer
from orivex.presentation.widgets import (
    BaseWidget,
    IntegrityBar,
    ComponentBar,
    ThreatCounters,
    PowerUpTimer,
    BriefAlert,
)
from orivex.presentation.scenes import (
    SceneId,
    BaseScene,
    TitleScene,
    MenuScene,
    IntroScene,
    TutorialScene,
    VictoryScene,
    DefeatScene,
)


# --- PlayingScene ---

class PlayingScene(BaseScene):
    """Escena de juego activo: orquesta GameSession + HUD + renderer."""

    def __init__(self, game_app: "GameApp") -> None:
        self.game_app = game_app

        # Perfil y sesión de dominio (única fuente de verdad)
        color_val = game_app.ship_color
        if isinstance(color_val, str):
            ship_color_enum = ShipColor(color_val)
        else:
            ship_color_enum = color_val

        profile = PlayerProfile(
            ship_model=game_app.ship_model,
            ship_color=ship_color_enum,
            crew_name=getattr(game_app, "crew_name", "Tripulante"),
            ship_name=getattr(game_app, "ship_name", "Nave"),
        )
        self.session = GameSession(profile=profile, seed=getattr(game_app, "seed", 42))

        # Entrada y Audio compartido con GameApp (para que mute 'M' aplique en partida)
        self.input = InputAdapter()
        self.audio = game_app.audio

        # HUD y Renderizador
        self.hud = HUD(ship_primary_color=game_app.ship_color)
        self.renderer = Renderer()
        # Minijuegos posicionados debajo de la barra de tiempo del power-up en la ventana central del HUD
        minigame_rect = pygame.Rect(
            CARD_CENTER_SCREEN_RECT.left + 4,
            CARD_CENTER_SCREEN_RECT.top + 62,
            CARD_CENTER_SCREEN_RECT.width - 8,
            CARD_CENTER_SCREEN_RECT.height - 66,
        )
        self.wire_puzzle_widget = WirePuzzleWidget(minigame_rect)
        self.armament_widget = ArmamentWidget(minigame_rect)

        # Reloj y acumulador para paso fijo (60 Hz)
        self.clock = pygame.time.Clock()
        self.sim_accumulator = 0.0
        self.paused = False

        # Secuencia de explosión antes de la pantalla de Game Over (2.0 s)
        self._defeat_anim_duration = 2.0
        self._defeat_anim_timer = 0.0
        self._explosion_pos: Optional[tuple[int, int]] = None
        self._defeat_recorded = False

        # Seguimiento de estado para audio cues
        self._prev_integrity = self.session.player.integrity
        self._prev_destroyed = self.session.stats.stats.destroyed_threats
        self._prev_components = self.session.player.installed_components
        self._prev_powerup_active = False

        # Fuentes (tokens tipográficos unificados)
        self.font_small = get_font(FONT_VITAL)
        self.font_medium = get_font(FONT_TITLE)

        # Rectángulos de botones clicables sincronizados con las ventanas del HUD
        f = CARD_FOOTER_SCREEN_RECT
        c = CARD_CENTER_SCREEN_RECT
        self._pause_btn_rect = pygame.Rect(f.left + 10, f.top + 54, 166, 40)
        self._mute_btn_rect = pygame.Rect(f.left + 186, f.top + 54, 166, 40)
        # Durante la pausa, los botones viven en el segmento inferior del panel derecho
        self._resume_btn_rect = pygame.Rect(f.left + 10, f.top + 8, f.width - 20, 42)
        self._exit_menu_btn_rect = pygame.Rect(f.left + 10, f.top + 56, f.width - 20, 38)
        # Controles de volumen independientes (música / efectos) en el segmento central
        self._music_slider_rect = pygame.Rect(c.left + 14, c.top + 106, c.width - 28, 26)
        self._sfx_slider_rect = pygame.Rect(c.left + 14, c.top + 190, c.width - 28, 26)
        self._pause_mute_btn_rect = pygame.Rect(c.left + 14, c.top + 250, c.width - 28, 42)
        self._dragging_slider: Optional[str] = None

    def _update_slider_from_x(self, kind: str, mx: int) -> None:
        rect = self._music_slider_rect if kind == "music" else self._sfx_slider_rect
        ratio = max(0.0, min(1.0, (mx - rect.left) / float(max(1, rect.width))))
        if kind == "music":
            self.audio.set_music_volume(ratio)
            self.game_app.save_repo.settings.music_volume = ratio
        else:
            self.audio.set_sfx_volume(ratio)
            self.game_app.save_repo.settings.sfx_volume = ratio

    def set_paused(self, paused: bool) -> None:
        """Cambia el estado de pausa y sincroniza la música de fondo."""
        self.paused = paused
        if paused:
            self.audio.pause_music()
        else:
            self.audio.unpause_music()

    def handle_event(self, events: list[pygame.event.Event]) -> Optional[str]:
        if self._defeat_anim_timer > 0.0:
            return None
        for event in events:
            if event.type == pygame.QUIT:
                return None

            # En pausa: todo el control vive en el panel derecho (sliders de audio + botones inferiores)
            if self.paused:
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if self._music_slider_rect.inflate(0, 12).collidepoint(event.pos):
                        self._dragging_slider = "music"
                        self._update_slider_from_x("music", event.pos[0])
                        continue
                    if self._sfx_slider_rect.inflate(0, 12).collidepoint(event.pos):
                        self._dragging_slider = "sfx"
                        self._update_slider_from_x("sfx", event.pos[0])
                        continue
                    if self._pause_mute_btn_rect.collidepoint(event.pos):
                        is_muted = self.audio.toggle_mute()
                        self.game_app.save_repo.settings.muted = is_muted
                        self.game_app.save_repo.save()
                        continue
                    if self._resume_btn_rect.collidepoint(event.pos):
                        self._dragging_slider = None
                        self.set_paused(False)
                        self.audio.play("click_ui")
                        continue
                    if self._exit_menu_btn_rect.collidepoint(event.pos):
                        self._dragging_slider = None
                        self.audio.play("click_ui")
                        return SceneId.MENU
                elif event.type == pygame.MOUSEMOTION and self._dragging_slider is not None:
                    self._update_slider_from_x(self._dragging_slider, event.pos[0])
                    continue
                elif event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self._dragging_slider is not None:
                    finished = self._dragging_slider
                    self._dragging_slider = None
                    self.game_app.save_repo.save()
                    if finished == "sfx":
                        self.audio.play("click_ui")
                    continue
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    self._dragging_slider = None
                    return SceneId.MENU

            # Clic derecho en partida: disparar proyectil defensivo
            if not self.paused and event.type == pygame.MOUSEBUTTONDOWN and event.button == 3:
                if self.session.handle_shoot() is not None:
                    self.audio.play("shoot")
                continue

            # Botones del panel derecho (Pausa / Audio) y clic en escenario para invertir órbita
            if not self.paused and event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if self._pause_btn_rect.collidepoint(event.pos):
                    self.set_paused(True)
                    self.audio.play("click_ui")
                    continue
                if self._mute_btn_rect.collidepoint(event.pos):
                    is_muted = self.audio.toggle_mute()
                    self.game_app.save_repo.settings.muted = is_muted
                    self.game_app.save_repo.save()
                    continue
                if event.pos[0] < PANEL_LEFT_WIDTH:
                    self.session.handle_invert_direction()
                    self.audio.play("invert_orbit")
                    continue

            # Interacción de ratón para el minijuego de cables (Intangibilidad, §3.8)
            is_wire_active = (
                self.session.powerup.active_kind == PowerUpKind.INTANGIBILITY
                and self.session.powerup.wire_puzzle is not None
            )
            if is_wire_active and not self.paused:
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    self.wire_puzzle_widget.handle_mouse_down(event.pos)
                elif event.type == pygame.MOUSEMOTION:
                    self.wire_puzzle_widget.handle_mouse_motion(event.pos)
                elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                    connected = self.wire_puzzle_widget.handle_mouse_up(event.pos, self.session.powerup.wire_puzzle)
                    if connected:
                        self.audio.play("wire_connect")

            action = self.input.handle_event(event)
            if action == Action.PAUSE:
                self.set_paused(not self.paused)
                continue

            if not self.paused:
                if action == Action.INVERT_DIR:
                    self.session.handle_invert_direction()
                    self.audio.play("invert_orbit")
                elif action == Action.CYCLE_TARGET_L:
                    self.session.handle_cycle_target(-1)
                elif action == Action.CYCLE_TARGET_R:
                    self.session.handle_cycle_target(1)
                elif action == Action.SHOOT:
                    if self.session.handle_shoot() is not None:
                        self.audio.play("shoot")

        return None

    def update(self, dt: float) -> Optional[str]:
        if self.paused:
            return None

        # Si la nave está explotando, esperar 2.0 s antes de pasar a Game Over
        if self._defeat_anim_timer > 0.0:
            self._defeat_anim_timer = max(0.0, self._defeat_anim_timer - dt)
            if self._defeat_anim_timer <= 0.0:
                return SceneId.DEFEAT
            return None

        # Fixed timestep acumulador (corte a 0.25 s anti-spiral of death)
        self.sim_accumulator += min(dt, 0.25)
        step_dt = 1.0 / 60.0

        while self.sim_accumulator >= step_dt:
            self.session.step(step_dt)
            self.sim_accumulator -= step_dt

            # Retroalimentación auditiva de eventos de dominio (§7.5)
            if self.session.player.integrity < self._prev_integrity:
                if self.session.player.integrity > 0:
                    self.audio.play("impact")
                self._prev_integrity = self.session.player.integrity
            elif self.session.player.integrity > self._prev_integrity:
                self.audio.play("fix_integrity")
                self._prev_integrity = self.session.player.integrity

            if self.session.stats.stats.destroyed_threats > self._prev_destroyed:
                self.audio.play("destroy")
                self._prev_destroyed = self.session.stats.stats.destroyed_threats

            if self.session.player.installed_components > self._prev_components:
                self.audio.play("piece_collect")
                self._prev_components = self.session.player.installed_components

            if self.session.powerup.is_active and not self._prev_powerup_active:
                if self.session.powerup.active_kind == PowerUpKind.ARMAMENT:
                    self.audio.play("armament")
                else:
                    self.audio.play("intangibility")
            self._prev_powerup_active = self.session.powerup.is_active

            if self.session.is_terminal:
                if not self._defeat_recorded:
                    self._defeat_recorded = True
                    self.game_app.last_session_stats = self.session.stats.stats
                    score = self.session.stats.get_final_score(self.session.player)
                    self.game_app.save_repo.record_run_result(
                        model=self.session.profile.ship_model,
                        result=self.session.stats.stats.result,
                        score=score,
                        time_s=self.session.stats.stats.time_s,
                        evaded=self.session.stats.stats.evaded_threats,
                        destroyed=self.session.stats.stats.destroyed_threats,
                        components=self.session.player.installed_components,
                        integrity=self.session.player.integrity,
                        seed=self.session.seed,
                    )

                if self.session.stats.stats.result == SessionResult.VICTORY:
                    return SceneId.VICTORY

                # Iniciar animación de explosión de 2.0 s en la posición de la nave
                p = self.session.player
                sx = int(ORBIT_CENTER_X + p.orbit_radius * math.cos(p.theta))
                sy = int(ORBIT_CENTER_Y + p.orbit_radius * math.sin(p.theta))
                self._explosion_pos = (sx, sy)
                self._defeat_anim_timer = self._defeat_anim_duration
                self.audio.stop_music()
                self.audio.play("explosion")
                return None

        return None

    def draw(self, surface: pygame.Surface) -> None:
        player = self.session.player
        active_objects = self.session.objects
        powerup_active = self.session.powerup.is_active
        powerup_kind = self.session.powerup.active_kind.value if self.session.powerup.active_kind else None

        # Determinar posición del objetivo fijado si armamento está activo
        target_pos = None
        if self.session.powerup.active_kind == PowerUpKind.ARMAMENT and self.session.powerup.target_selector:
            target_id = self.session.powerup.target_selector.selected_target_id
            target = next((o for o in self.session.objects if o.obj_id == target_id and o.state == ObjectState.ACTIVO), None)
            if target:
                target_pos = self.session.traj.get_cartesian_position(target)

        # 1. Renderizar escenario orbital y panel derecho unificado (§7.1, §7.4)
        self.renderer._audio_muted = self.audio.is_muted()
        self.renderer._mouse_pos = getattr(self.game_app, "mouse_pos", (-1, -1))
        if self._defeat_anim_timer > 0.0 and self._explosion_pos is not None:
            self.renderer._explosion_pos = self._explosion_pos
            self.renderer._explosion_progress = 1.0 - (self._defeat_anim_timer / self._defeat_anim_duration)
        else:
            self.renderer._explosion_pos = None
            self.renderer._explosion_progress = 0.0
        self.renderer.render(
            surface,
            self.session,
            target_pos=target_pos,
            time_s=self.session.stats.stats.time_s,
        )

        # 2. Renderizar minijuego activo en tarjeta central (si no está pausado, §3.8, AC-19)
        ship_color_enum = self.session.profile.ship_color
        roles = PALETTE_ROLES.get(ship_color_enum, PALETTE_ROLES[ShipColor.BLUE])

        if not self.paused:
            if self.session.powerup.active_kind == PowerUpKind.INTANGIBILITY and self.session.powerup.wire_puzzle:
                self.wire_puzzle_widget.draw(surface, self.session.powerup.wire_puzzle, roles["intangibility"], roles["primary"])
            elif self.session.powerup.active_kind == PowerUpKind.ARMAMENT:
                self.armament_widget.draw(surface, self.session.powerup, roles["armament"], roles["primary"])

        # 3. Panel de Control en Pausa (todo en el panel derecho; escenario despejado, AC-19)
        if self.paused:
            primary = roles["primary"]
            mpos = getattr(self.game_app, "mouse_pos", (-1, -1))
            font_lbl = get_font(FONT_LABEL)

            # Ventana central: ocultar minijuego (AC-19) y mostrar controles de sonido independientes
            center_rect = CARD_CENTER_SCREEN_RECT
            BaseWidget.draw_rect_filled(surface, center_rect, COLOR_PANEL_BG)

            p_msg = self.font_medium.render("SISTEMA EN PAUSA", True, primary)
            surface.blit(p_msg, (center_rect.centerx - p_msg.get_width() // 2, center_rect.top + 16))
            pygame.draw.line(
                surface, BaseWidget.to_color(COLOR_BORDER_SUBTLE),
                (center_rect.left + 14, center_rect.top + 54),
                (center_rect.right - 14, center_rect.top + 54), 2,
            )

            sliders = [
                ("MÚSICA", self.audio.get_music_volume(), self._music_slider_rect, center_rect.top + 74),
                ("EFECTOS (SFX)", self.audio.get_sfx_volume(), self._sfx_slider_rect, center_rect.top + 158),
            ]
            is_muted = self.audio.is_muted()
            for title_txt, vol_val, s_rect, lbl_y in sliders:
                pct_txt = f"{int(round(vol_val * 100))}%"
                t_s = self.font_small.render(title_txt, True, COLOR_BLANCO_TECNICO)
                v_s = self.font_small.render(pct_txt, True, COLOR_GRIS_MINERAL if is_muted else primary)
                surface.blit(t_s, (s_rect.left, lbl_y))
                surface.blit(v_s, (s_rect.right - v_s.get_width(), lbl_y))

                # Pista hundida + relleno + tirador
                BaseWidget.draw_rect_filled(surface, s_rect, COLOR_TRACK_BG)
                BaseWidget.draw_rect_outline(surface, s_rect, COLOR_BORDER_SUBTLE, 2)
                fill_col = COLOR_GRIS_MINERAL if is_muted else primary
                fill_w = int((s_rect.width - 4) * vol_val)
                if fill_w > 0:
                    BaseWidget.draw_rect_filled(surface, pygame.Rect(s_rect.left + 2, s_rect.top + 2, fill_w, s_rect.height - 4), fill_col)
                knob_x = s_rect.left + 2 + fill_w
                knob = pygame.Rect(max(s_rect.left, min(s_rect.right - 10, knob_x - 5)), s_rect.top - 2, 10, s_rect.height + 4)
                BaseWidget.draw_rect_filled(surface, knob, COLOR_BLANCO_TECNICO)

            # Botón de silencio general debajo de los sliders
            m_accent = COLOR_ROJO_INTENSO if is_muted else primary
            m_hov = self._pause_mute_btn_rect.collidepoint(mpos)
            m_bg = BaseWidget.blend_color(m_accent, COLOR_CARD_BG, 0.72) if m_hov else COLOR_TRACK_BG
            BaseWidget.draw_rect_filled(surface, self._pause_mute_btn_rect, m_bg)
            BaseWidget.draw_rect_outline(surface, self._pause_mute_btn_rect, m_accent, 2)
            BaseWidget.draw_corner_brackets(surface, self._pause_mute_btn_rect, COLOR_BLANCO_TECNICO if m_hov else m_accent, length=8, thickness=2)
            mute_lbl = font_lbl.render("SONIDO: SILENCIADO" if is_muted else "SILENCIAR TODO", True, COLOR_BLANCO_TECNICO)
            try:
                m_icon = self.renderer.asset_manager.get_sprite("icon_audio_off" if is_muted else "icon_audio_on", color=m_accent, scale=(20, 20))
                total_w = 20 + 8 + mute_lbl.get_width()
                sx = self._pause_mute_btn_rect.centerx - total_w // 2
                surface.blit(m_icon, (sx, self._pause_mute_btn_rect.centery - 10))
                surface.blit(mute_lbl, (sx + 28, self._pause_mute_btn_rect.centery - mute_lbl.get_height() // 2))
            except Exception:
                surface.blit(mute_lbl, mute_lbl.get_rect(center=self._pause_mute_btn_rect.center))

            # Ventana inferior: reemplazar controles de vuelo por REANUDAR y SALIR AL MENÚ
            footer_rect = CARD_FOOTER_SCREEN_RECT
            BaseWidget.draw_rect_filled(surface, footer_rect, COLOR_PANEL_BG)

            r_hov = self._resume_btn_rect.collidepoint(mpos)
            r_bg = BaseWidget.blend_color(primary, COLOR_BLANCO_TECNICO, 0.18) if r_hov else primary
            r_fg = BaseWidget.contrast_text_color(primary)
            BaseWidget.draw_rect_filled(surface, self._resume_btn_rect, r_bg)
            if r_hov:
                BaseWidget.draw_corner_brackets(surface, self._resume_btn_rect, COLOR_BLANCO_TECNICO, length=8, thickness=2)
            res_lbl = self.font_small.render("REANUDAR", True, r_fg)
            try:
                play_icon = self.renderer.asset_manager.get_sprite("icon_play", color=r_fg, scale=(20, 20))
                total_w = 20 + 8 + res_lbl.get_width()
                sx = self._resume_btn_rect.centerx - total_w // 2
                surface.blit(play_icon, (sx, self._resume_btn_rect.centery - 10))
                surface.blit(res_lbl, (sx + 28, self._resume_btn_rect.centery - res_lbl.get_height() // 2))
            except Exception:
                surface.blit(res_lbl, res_lbl.get_rect(center=self._resume_btn_rect.center))

            e_hov = self._exit_menu_btn_rect.collidepoint(mpos)
            e_bg = BaseWidget.blend_color(primary, COLOR_CARD_BG, 0.72) if e_hov else COLOR_TRACK_BG
            BaseWidget.draw_rect_filled(surface, self._exit_menu_btn_rect, e_bg)
            BaseWidget.draw_rect_outline(surface, self._exit_menu_btn_rect, primary if e_hov else COLOR_GRIS_MINERAL, 2)
            BaseWidget.draw_corner_brackets(surface, self._exit_menu_btn_rect, COLOR_BLANCO_TECNICO if e_hov else primary, length=8, thickness=2)
            ext_lbl = self.font_small.render("SALIR AL MENÚ", True, COLOR_BLANCO_TECNICO)
            try:
                stop_icon = self.renderer.asset_manager.get_sprite("icon_stop", color=COLOR_BLANCO_TECNICO, scale=(20, 20))
                total_w = 20 + 8 + ext_lbl.get_width()
                sx = self._exit_menu_btn_rect.centerx - total_w // 2
                surface.blit(stop_icon, (sx, self._exit_menu_btn_rect.centery - 10))
                surface.blit(ext_lbl, (sx + 28, self._exit_menu_btn_rect.centery - ext_lbl.get_height() // 2))
            except Exception:
                surface.blit(ext_lbl, ext_lbl.get_rect(center=self._exit_menu_btn_rect.center))


# --- GameApp principal ---

class GameApp:
    """Coordinador de la máquina de estados y bucle principal."""

    def __init__(self) -> None:
        SCREEN_LOGICAL_WIDTH = 1280
        SCREEN_LOGICAL_HEIGHT = 720

        pygame.init()
        pygame.display.set_caption("ORIVEX")

        self.screen = pygame.display.set_mode((SCREEN_LOGICAL_WIDTH, SCREEN_LOGICAL_HEIGHT), pygame.RESIZABLE)
        self.logical_surface = pygame.Surface((SCREEN_LOGICAL_WIDTH, SCREEN_LOGICAL_HEIGHT))
        self._viewport_rect = pygame.Rect(0, 0, SCREEN_LOGICAL_WIDTH, SCREEN_LOGICAL_HEIGHT)
        self._scale = 1.0
        self.mouse_pos = (-1, -1)
        self.clock = pygame.time.Clock()

        # Repositorio de persistencia
        self.save_repo = SaveRepository()
        self.ship_model = self.save_repo.settings.ship_model
        self.ship_color = self.save_repo.settings.ship_color.value if hasattr(self.save_repo.settings.ship_color, "value") else str(self.save_repo.settings.ship_color)
        self.crew_name = self.save_repo.settings.crew_name
        self.ship_name = self.save_repo.settings.ship_name
        self.seed = 42
        self.last_session_stats = None

        self.current_scene_name: str = SceneId.TITLE

        self.scenes: dict[str, BaseScene] = {}
        self.audio = AudioController()
        self.audio.init()
        self.audio.set_volume(self.save_repo.settings.volume)
        self.audio.set_music_volume(self.save_repo.settings.music_volume)
        self.audio.set_sfx_volume(self.save_repo.settings.sfx_volume)
        if self.save_repo.settings.muted:
            self.audio.toggle_mute()
        self.hud = HUD(ship_primary_color=self.ship_color)

    def _ensure_scene(self, scene_id: str, fresh: bool = False) -> BaseScene:
        # Escenas con estado: solo se recrean cuando se transiciona (fresh=True) o si no existen aún
        if not fresh and scene_id in self.scenes:
            return self.scenes[scene_id]

        if scene_id == SceneId.TITLE:
            s = TitleScene(self)
        elif scene_id == SceneId.PLAYING:
            s = PlayingScene(self)
        elif scene_id == SceneId.VICTORY:
            s = VictoryScene(self)
        elif scene_id == SceneId.DEFEAT:
            s = DefeatScene(self)
        elif scene_id == SceneId.MENU:
            s = MenuScene(self)
        elif scene_id == SceneId.INTRO:
            s = IntroScene(self, scene_idx=0)
        elif scene_id == SceneId.TUTORIAL:
            s = TutorialScene(self)
        else:
            s = MenuScene(self)

        self.scenes[scene_id] = s
        return s

    def _sync_music_for_scene(self, scene_name: str) -> None:
        """Selecciona la pista de música adecuada según la escena activa."""
        if scene_name in (SceneId.TITLE, SceneId.MENU, SceneId.INTRO, SceneId.TUTORIAL):
            self.audio.play_music("intro.wav", loops=-1)
        elif scene_name == SceneId.PLAYING:
            self.audio.play_music("loopforgame.wav", loops=-1)
        elif scene_name in (SceneId.VICTORY, SceneId.DEFEAT):
            self.audio.stop_music()

    def _change_scene(self, new_scene_name: str) -> None:
        if self.current_scene_name == SceneId.DEFEAT:
            self.audio.stop("defeat")
        elif self.current_scene_name == SceneId.VICTORY:
            self.audio.stop("victory")
        self.current_scene_name = new_scene_name
        # Recrear escenas con estado al entrar a ellas (nunca en mitad de un frame)
        stateful = new_scene_name in (SceneId.PLAYING, SceneId.VICTORY, SceneId.DEFEAT, SceneId.INTRO, SceneId.TUTORIAL)
        self._ensure_scene(new_scene_name, fresh=stateful)
        self._sync_music_for_scene(new_scene_name)

    def _update_viewport(self, win_w: int, win_h: int) -> None:
        """Calcula el rectángulo letterbox manteniendo relación 16:9 (1280×720)."""
        if win_w <= 0 or win_h <= 0:
            return
        scale = min(win_w / float(SCREEN_LOGICAL_WIDTH), win_h / float(SCREEN_LOGICAL_HEIGHT))
        self._scale = max(0.01, scale)
        scaled_w = max(1, int(round(SCREEN_LOGICAL_WIDTH * self._scale)))
        scaled_h = max(1, int(round(SCREEN_LOGICAL_HEIGHT * self._scale)))
        ox = (win_w - scaled_w) // 2
        oy = (win_h - scaled_h) // 2
        self._viewport_rect = pygame.Rect(ox, oy, scaled_w, scaled_h)

    def _translate_event(self, event: pygame.event.Event) -> pygame.event.Event:
        """Mapea coordenadas de ratón desde la ventana al espacio lógico 1280×720."""
        if event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEMOTION):
            if self._viewport_rect.width == SCREEN_LOGICAL_WIDTH and self._viewport_rect.height == SCREEN_LOGICAL_HEIGHT and self._viewport_rect.topleft == (0, 0):
                self.mouse_pos = event.pos
                return event
            wx, wy = event.pos
            lx = int((wx - self._viewport_rect.x) / self._scale)
            ly = int((wy - self._viewport_rect.y) / self._scale)
            lx = max(0, min(SCREEN_LOGICAL_WIDTH - 1, lx))
            ly = max(0, min(SCREEN_LOGICAL_HEIGHT - 1, ly))
            self.mouse_pos = (lx, ly)
            attrs = dict(event.dict)
            attrs["pos"] = (lx, ly)
            return pygame.event.Event(event.type, attrs)
        return event

    def run(self) -> None:
        running = True

        self._ensure_scene(self.current_scene_name)
        self._sync_music_for_scene(self.current_scene_name)
        win_w, win_h = self.screen.get_size()
        self._update_viewport(win_w, win_h)

        while running:
            raw_events = pygame.event.get()
            events: list[pygame.event.Event] = []
            for event in raw_events:
                if event.type == pygame.QUIT:
                    running = False
                    break
                elif hasattr(pygame, "VIDEORESIZE") and event.type == pygame.VIDEORESIZE:
                    self._update_viewport(event.w, event.h)
                    continue
                elif hasattr(pygame, "WINDOWSIZECHANGED") and event.type == pygame.WINDOWSIZECHANGED:
                    self._update_viewport(event.x, event.y)
                    continue
                # Pausa automática ante pérdida de foco (§7.1, AC-19)
                elif hasattr(pygame, "WINDOWFOCUSLOST") and event.type == pygame.WINDOWFOCUSLOST:
                    current_scene = self._ensure_scene(self.current_scene_name)
                    if isinstance(current_scene, PlayingScene):
                        current_scene.set_paused(True)
                events.append(self._translate_event(event))

            if not running:
                break

            current_scene = self._ensure_scene(self.current_scene_name)
            result = current_scene.handle_event(events)

            if result == SceneId.QUIT:
                running = False
                break
            if result is not None:
                self._change_scene(result)

            dt = self.clock.get_time() / 1000.0
            current_scene = self._ensure_scene(self.current_scene_name)
            update_result = current_scene.update(dt)

            if update_result == SceneId.QUIT:
                running = False
                break
            if update_result is not None:
                self._change_scene(update_result)
                current_scene = self._ensure_scene(self.current_scene_name)

            self.logical_surface.fill((0, 0, 0))
            if current_scene is not None:
                current_scene.draw(self.logical_surface)

            self.screen.fill((0, 0, 0))
            if self._viewport_rect.size == (SCREEN_LOGICAL_WIDTH, SCREEN_LOGICAL_HEIGHT):
                self.screen.blit(self.logical_surface, self._viewport_rect.topleft)
            else:
                scaled = pygame.transform.scale(self.logical_surface, self._viewport_rect.size)
                self.screen.blit(scaled, self._viewport_rect.topleft)

            pygame.display.flip()
            self.clock.tick(60)

        pygame.quit()


def main() -> None:
    import sys
    app = GameApp()
    app.run()


if __name__ == "__main__":
    main()