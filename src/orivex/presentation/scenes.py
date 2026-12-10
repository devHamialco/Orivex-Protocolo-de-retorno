"""Escenas del flujo de juego (§6.1, §7.1, §7.3, §7.4, OPEN-20, OPEN-24).

Contiene la implementación completa de:
- TitleScene: Pantalla de inicio.
- MenuScene: Selección de modelo, color, tripulante/nave, y récords.
- IntroScene: 3 viñetas cinematográficas de bitácora con reencuadre de fondos.
- TutorialScene: 4 páginas de aprendizaje con diagramas explicativos.
- VictoryScene / DefeatScene: Desglose de puntuación (Anexo B).

Cambios respecto a la versión anterior (resumen):
- Helpers compartidos (color primario, audio, botones, marcos, texto) en lugar
  de código copiado y pegado en cada escena.
- `render_wrapped_text` respeta saltos de línea ("\\n").
- Fondos de la intro escalados una sola vez (caché) y no en cada frame.
- La puntuación se calcula en una función pura (`ScoreBreakdown`) y usa la
  integridad real de la partida en vez de un 3 fijo.
- Los handlers ya no hacen `return None` a mitad del bucle de eventos
  (se perdían los eventos restantes del frame).
- Se eliminan imports sin uso y `except Exception: pass` silenciosos
  (ahora se registra una advertencia una sola vez por recurso).
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from typing import TYPE_CHECKING, NamedTuple, Optional, Tuple

import pygame

from orivex.config import (
    ORBIT_RADIUS_DAMAGED,
    PALETTE_ROLES,
    SPEED_FACTORS,
    ShipColor,
    ShipModel,
)
from orivex.domain.powerups import WirePuzzle
from orivex.infrastructure.assets import AssetManager
from orivex.presentation.layout import (
    CARD_CENTER_RECT,
    CARD_FOOTER_RECT,
    CARD_HEADER_RECT,
    COLOR_BORDER_SUBTLE,
    COLOR_CARD_BG,
    COLOR_PANEL_BG,
    COLOR_TRACK_BG,
    FONT_DISPLAY,
    FONT_LABEL,
    FONT_TITLE,
    FONT_VITAL,
    HUD_LEFT_VIEWPORT_RECT,
    PANEL_LEFT_WIDTH,
    SCREEN_LOGICAL_HEIGHT,
    SCREEN_LOGICAL_WIDTH,
    color_key_from_rgb,
    get_font,
    load_font,
    load_hud_frame,
)
from orivex.presentation.palette import (
    COLOR_AZUL_ORBITAL,
    COLOR_BLANCO_TECNICO,
    COLOR_GRIS_MINERAL,
    COLOR_NARANJA_AEROESPACIAL,
    COLOR_NEGRO_AZULADO,
    COLOR_ROJO_INTENSO,
    COLOR_VERDE_RADAR,
)
from orivex.presentation.renderer import draw_shield, draw_targeting_reticle
from orivex.presentation.widgets import BaseWidget, IntegrityBar, WirePuzzleWidget

if TYPE_CHECKING:
    from orivex.app import GameApp

log = logging.getLogger(__name__)

Color = Tuple[int, int, int]

# -------------------------------------------------------------------------
# Constantes
# -------------------------------------------------------------------------

COLOR_TEXT_DIM: Color = (255, 255, 255)
COLOR_TEXT_MUTED: Color = (255, 255, 255)

DEFAULT_CREW_NAME = "Piloto"
DEFAULT_SHIP_NAME = "Nave"
MAX_NAME_LEN = 12
PLAYER_RANK = "Teniente"

# Anexo B: Score = 50*E + 150*D + 1000*C + 500*I + max(0, 300 - T) * 10
POINTS_PER_EVADED = 50
POINTS_PER_DESTROYED = 150
POINTS_PER_COMPONENT = 1000
POINTS_PER_INTEGRITY = 500
TIME_BONUS_BASE_S = 300
TIME_BONUS_PER_S = 10
MAX_INTEGRITY = 3
COMPONENTS_TO_WIN = 5
CONTRACTED_ORBIT_PX = int(ORBIT_RADIUS_DAMAGED)

HEADER_RECT = CARD_HEADER_RECT.move(PANEL_LEFT_WIDTH, 0)
CENTER_RECT = CARD_CENTER_RECT.move(PANEL_LEFT_WIDTH, 0)
FOOTER_RECT = CARD_FOOTER_RECT.move(PANEL_LEFT_WIDTH, 0)

SHIP_SPECS = {
    ShipModel.LICEN_L1: ("LICEN-L1", f"DIFICULTAD: NORMAL ({SPEED_FACTORS[ShipModel.LICEN_L1]:.2f}x)"),
    ShipModel.MAES_M2: ("MAES-M2", f"DIFICULTAD: MEDIA ({SPEED_FACTORS[ShipModel.MAES_M2]:.2f}x)"),
    ShipModel.DOCTO_D3: ("DOCTO-D3", f"DIFICULTAD: ALTA ({SPEED_FACTORS[ShipModel.DOCTO_D3]:.2f}x)"),
}


class SceneId:
    """Identificadores de escenas del juego."""
    TITLE = "TITLE"
    MENU = "MENU"
    INTRO = "INTRO"
    TUTORIAL = "TUTORIAL"
    PLAYING = "PLAYING"
    VICTORY = "VICTORY"
    DEFEAT = "DEFEAT"
    QUIT = "QUIT"


# -------------------------------------------------------------------------
# Helpers de dominio de presentación (color, modelo, audio, assets)
# -------------------------------------------------------------------------

def as_ship_color(raw) -> ShipColor:
    """Normaliza str/enum a ShipColor (azul si el valor es desconocido)."""
    if isinstance(raw, ShipColor):
        return raw
    try:
        return ShipColor(raw)
    except ValueError:
        return ShipColor.BLUE


def as_ship_model(raw) -> ShipModel:
    """Normaliza str/enum a ShipModel (Licen-L1 si el valor es desconocido)."""
    if isinstance(raw, ShipModel):
        return raw
    try:
        return ShipModel(raw)
    except ValueError:
        return ShipModel.LICEN_L1


def model_value(raw) -> str:
    return as_ship_model(raw).value


def palette_roles(game_app: Optional["GameApp"]) -> dict:
    raw = getattr(game_app, "ship_color", ShipColor.BLUE) if game_app else ShipColor.BLUE
    return PALETTE_ROLES.get(as_ship_color(raw), PALETTE_ROLES[ShipColor.BLUE])


def primary_color(game_app: Optional["GameApp"]) -> Color:
    """Color primario del jugador (única fuente de verdad: PALETTE_ROLES)."""
    return palette_roles(game_app)["primary"]


def play_click(game_app: Optional["GameApp"]) -> None:
    audio = getattr(game_app, "audio", None)
    if audio is not None:
        audio.play("click_ui")


def get_asset_manager(game_app: Optional["GameApp"]) -> AssetManager:
    """Reutiliza el AssetManager de la app si existe; si no, crea uno."""
    return getattr(game_app, "asset_manager", None) or AssetManager()


def load_raw_sheet(asset_manager: AssetManager, name: str) -> pygame.Surface:
    # TODO: exponer `get_raw_sheet` público en AssetManager y retirar el acceso privado.
    getter = getattr(asset_manager, "get_raw_sheet", None) or asset_manager._get_raw_sheet
    return getter(name)


_warned_sprites: set[str] = set()


def try_sprite(asset_manager: AssetManager, name: str, **kwargs) -> Optional[pygame.Surface]:
    """Obtiene un sprite; si falla registra UNA advertencia y devuelve None."""
    try:
        return asset_manager.get_sprite(name, **kwargs)
    except Exception as exc:  # noqa: BLE001 - el arte nunca debe tumbar el juego
        if name not in _warned_sprites:
            _warned_sprites.add(name)
            log.warning("No se pudo cargar el sprite '%s': %s", name, exc)
        return None


def blit_sprite_centered(
    surface: pygame.Surface, asset_manager: AssetManager, name: str, center: Tuple[int, int], **kwargs
) -> None:
    sprite = try_sprite(asset_manager, name, **kwargs)
    if sprite is not None:
        surface.blit(sprite, sprite.get_rect(center=center))


# -------------------------------------------------------------------------
# Helpers de dibujo
# -------------------------------------------------------------------------

def draw_text(surface, font, text, color, x, y) -> None:
    surface.blit(font.render(text, True, color), (x, y))


def draw_text_centered(surface, font, text, color, center_x, y) -> None:
    rendered = font.render(text, True, color)
    surface.blit(rendered, (center_x - rendered.get_width() // 2, y))


def wrap_lines(font: pygame.font.Font, text: str, max_width: int) -> list[str]:
    lines: list[str] = []
    current: list[str] = []
    for word in text.split(" "):
        candidate = " ".join(current + [word])
        if font.size(candidate)[0] <= max_width or not current:
            current.append(word)
        else:
            lines.append(" ".join(current))
            current = [word]
    if current:
        lines.append(" ".join(current))
    return lines


def render_wrapped_text(
    surface: pygame.Surface,
    text: str,
    font: pygame.font.Font,
    color: Color,
    x: int,
    y: int,
    max_width: int,
    line_spacing: int = 5,
) -> int:
    """Texto con salto automático; respeta '\\n' (párrafos y líneas en blanco)."""
    step = font.get_linesize() + line_spacing
    curr_y = y
    for paragraph in text.split("\n"):
        if not paragraph.strip():
            curr_y += step
            continue
        for line in wrap_lines(font, paragraph, max_width):
            surface.blit(font.render(line, True, color), (x, curr_y))
            curr_y += step
    return curr_y


def draw_panel_frame(surface: pygame.Surface, primary: Color) -> None:
    """Pinta el fondo oscuro del panel derecho y superpone el marco HUD del color elegido."""
    right_rect = pygame.Rect(PANEL_LEFT_WIDTH, 0, SCREEN_LOGICAL_WIDTH - PANEL_LEFT_WIDTH, SCREEN_LOGICAL_HEIGHT)
    BaseWidget.draw_rect_filled(surface, right_rect, COLOR_PANEL_BG)
    hud_frame = load_hud_frame(color_key_from_rgb(primary))
    if hud_frame is not None:
        surface.blit(hud_frame, (0, 0))
        return
    pygame.draw.line(surface, primary, (PANEL_LEFT_WIDTH, 0), (PANEL_LEFT_WIDTH, SCREEN_LOGICAL_HEIGHT), 3)
    left_frame = pygame.Rect(12, 12, PANEL_LEFT_WIDTH - 24, SCREEN_LOGICAL_HEIGHT - 24)
    BaseWidget.draw_rect_outline(surface, left_frame, COLOR_BORDER_SUBTLE, 2)
    BaseWidget.draw_corner_brackets(surface, left_frame, primary, length=18, thickness=4)


def draw_cards(surface: pygame.Surface, primary: Color) -> None:
    """Cuando el marco HUD gráfico está activo, las ventanas ya vienen en el arte."""
    if load_hud_frame(color_key_from_rgb(primary)) is not None:
        return
    for card in (HEADER_RECT, CENTER_RECT, FOOTER_RECT):
        BaseWidget.draw_card(
            surface,
            card,
            accent_color=primary,
            bg_color=COLOR_CARD_BG,
            border_color=COLOR_BORDER_SUBTLE,
        )


def logical_mouse_pos(game_app: Optional["GameApp"]) -> Tuple[int, int]:
    """Devuelve la posición lógica (1280x720) del cursor para hover preciso."""
    pos = getattr(game_app, "mouse_pos", None) if game_app is not None else None
    if pos is not None:
        return pos
    try:
        return pygame.mouse.get_pos()
    except Exception:
        return (-1, -1)


def draw_icon_button(
    surface: pygame.Surface,
    asset_manager: AssetManager,
    rect: pygame.Rect,
    label: str,
    font: pygame.font.Font,
    *,
    text_color: Optional[Color] = None,
    icon: Optional[str] = None,
    icon_color: Optional[Color] = None,
    icon_size: int = 22,
    icon_pad: int = 8,
    fill: Optional[Color] = None,
    border: Optional[Color] = None,
    border_width: int = 2,
    hovered: bool = False,
) -> None:
    """Botón táctico dark-mode con hover real, contraste adaptativo y centrado óptico."""
    accent = border or fill or COLOR_BLANCO_TECNICO
    if fill is not None:
        bg = BaseWidget.blend_color(fill, COLOR_BLANCO_TECNICO, 0.18) if hovered else BaseWidget.to_color(fill)
        BaseWidget.draw_rect_filled(surface, rect, bg)
        if border is not None:
            BaseWidget.draw_rect_outline(surface, rect, border, border_width)
        if hovered:
            BaseWidget.draw_corner_brackets(surface, rect, COLOR_BLANCO_TECNICO, length=8, thickness=2)
        resolved_text = text_color if text_color is not None else BaseWidget.contrast_text_color(fill)
    else:
        bg = BaseWidget.blend_color(accent, COLOR_CARD_BG, 0.72) if hovered else BaseWidget.to_color(COLOR_TRACK_BG)
        BaseWidget.draw_rect_filled(surface, rect, bg)
        b_col = accent if hovered else (border if border is not None else COLOR_BORDER_SUBTLE)
        BaseWidget.draw_rect_outline(surface, rect, b_col, border_width)
        BaseWidget.draw_corner_brackets(surface, rect, COLOR_BLANCO_TECNICO if hovered else accent, length=8, thickness=2)
        resolved_text = text_color if text_color is not None else COLOR_BLANCO_TECNICO

    text = font.render(label, True, resolved_text)
    sprite = (
        try_sprite(asset_manager, icon, color=icon_color or resolved_text, scale=(icon_size, icon_size))
        if icon is not None
        else None
    )
    if sprite is not None:
        gap = max(6, min(icon_pad, 10))
        total_w = icon_size + gap + text.get_width()
        start_x = max(rect.left + 8, rect.centerx - total_w // 2)
        surface.blit(sprite, (start_x, rect.centery - icon_size // 2))
        surface.blit(text, (start_x + icon_size + gap, rect.centery - text.get_height() // 2))
    else:
        surface.blit(text, text.get_rect(center=rect.center))


def nav_button_rects() -> Tuple[pygame.Rect, pygame.Rect, pygame.Rect, pygame.Rect]:
    """(regresar, siguiente, omitir, menú) en cuadrícula 2x2 dentro de la ventana inferior HUD."""
    return (
        pygame.Rect(FOOTER_RECT.left + 10, FOOTER_RECT.top + 8, 166, 40),
        pygame.Rect(FOOTER_RECT.left + 186, FOOTER_RECT.top + 8, 166, 40),
        pygame.Rect(FOOTER_RECT.left + 10, FOOTER_RECT.top + 56, 166, 38),
        pygame.Rect(FOOTER_RECT.left + 186, FOOTER_RECT.top + 56, 166, 38),
    )


def draw_nav_buttons(
    surface, asset_manager, primary, rects, next_label, font_next, font_small,
    mouse_pos: Tuple[int, int] = (-1, -1),
) -> None:
    back_btn, next_btn, skip_btn, menu_btn = rects
    draw_icon_button(
        surface, asset_manager, back_btn, "REGRESAR", font_small,
        text_color=COLOR_BLANCO_TECNICO, icon="icon_back", icon_color=primary,
        icon_size=18, border=primary, hovered=back_btn.collidepoint(mouse_pos),
    )
    draw_icon_button(
        surface, asset_manager, next_btn, next_label, font_next,
        icon="icon_play", icon_size=18, fill=primary,
        hovered=next_btn.collidepoint(mouse_pos),
    )
    draw_icon_button(
        surface, asset_manager, skip_btn, "OMITIR", font_small,
        text_color=COLOR_BLANCO_TECNICO, icon="icon_skip", icon_color=primary,
        icon_size=18, border=primary, hovered=skip_btn.collidepoint(mouse_pos),
    )
    draw_icon_button(
        surface, asset_manager, menu_btn, "MENÚ", font_small,
        text_color=COLOR_BLANCO_TECNICO, icon="icon_stop",
        icon_size=18, border=COLOR_GRIS_MINERAL, hovered=menu_btn.collidepoint(mouse_pos),
    )


# -------------------------------------------------------------------------
# Puntuación (Anexo B) como función pura: fácil de testear
# -------------------------------------------------------------------------

@dataclass(frozen=True)
class ScoreBreakdown:
    evaded: int
    destroyed: int
    components: int
    integrity: int
    time_s: float
    victory: bool

    @property
    def time_bonus(self) -> int:
        if not self.victory:
            return 0
        return max(0, int(TIME_BONUS_BASE_S - self.time_s)) * TIME_BONUS_PER_S

    @property
    def integrity_points(self) -> int:
        return self.integrity * POINTS_PER_INTEGRITY if self.victory else 0

    @property
    def total(self) -> int:
        return (
            POINTS_PER_EVADED * self.evaded
            + POINTS_PER_DESTROYED * self.destroyed
            + POINTS_PER_COMPONENT * self.components
            + self.integrity_points
            + self.time_bonus
        )

    def rows(self) -> list[Tuple[str, str]]:
        rows = [
            (f"Evadidas ({self.evaded} x {POINTS_PER_EVADED}):", f"+{self.evaded * POINTS_PER_EVADED} pts"),
            (f"Destruidas ({self.destroyed} x {POINTS_PER_DESTROYED}):", f"+{self.destroyed * POINTS_PER_DESTROYED} pts"),
            (f"Módulos ({self.components} x {POINTS_PER_COMPONENT}):", f"+{self.components * POINTS_PER_COMPONENT} pts"),
        ]
        if self.victory:
            bonus_s = max(0, TIME_BONUS_BASE_S - int(self.time_s))
            rows.append((f"Integridad ({self.integrity}/{MAX_INTEGRITY}):", f"+{self.integrity_points} pts"))
            rows.append((f"Bonus tiempo ({bonus_s}s):", f"+{self.time_bonus} pts"))
        return rows


# -------------------------------------------------------------------------
# Base
# -------------------------------------------------------------------------

class BaseScene:
    """Interfaz común para escenas de la aplicación.

    Convención: `handle_event`/`update` devuelven el SceneId destino o None.
    El cierre de la ventana (pygame.QUIT) lo gestiona GameApp, no las escenas.
    """

    def handle_event(self, events: list[pygame.event.Event]) -> Optional[str]:
        return None

    def update(self, dt: float) -> Optional[str]:
        return None

    def draw(self, surface: pygame.Surface) -> None:
        pass


# -------------------------------------------------------------------------
# 0. Pantalla de Inicio (TitleScene)
# -------------------------------------------------------------------------

class TitleScene(BaseScene):
    """Pantalla de inicio con arte principal y botón INICIAR MISIÓN en el centro inferior."""

    # Alineado al marco inferior central de "Pantallad de inicio.png"
    START_BTN_RECT = pygame.Rect(380, 567, 520, 84)
    EXIT_BTN_RECT = pygame.Rect(1084, 646, 172, 50)

    def __init__(self, game_app: "GameApp") -> None:
        self.game_app = game_app
        self.asset_manager = get_asset_manager(game_app)
        self.font_btn = get_font(FONT_DISPLAY)
        self.font_exit = get_font(FONT_TITLE)
        self._start_btn = self.START_BTN_RECT.copy()
        self._exit_btn = self.EXIT_BTN_RECT.copy()
        self._hovered = False

        self._bg_surface: Optional[pygame.Surface] = None
        try:
            raw = load_raw_sheet(self.asset_manager, "Pantallad de inicio.png")
            self._bg_surface = pygame.transform.scale(raw, (SCREEN_LOGICAL_WIDTH, SCREEN_LOGICAL_HEIGHT))
        except Exception as exc:  # noqa: BLE001
            log.warning("Fondo de la pantalla de inicio no disponible: %s", exc)

    def handle_event(self, events: list[pygame.event.Event]) -> Optional[str]:
        for event in events:
            if event.type == pygame.MOUSEMOTION:
                self._hovered = self._start_btn.collidepoint(event.pos)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if self._start_btn.collidepoint(event.pos):
                    play_click(self.game_app)
                    return SceneId.MENU
                if self._exit_btn.collidepoint(event.pos):
                    play_click(self.game_app)
                    return SceneId.QUIT
            elif event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                    play_click(self.game_app)
                    return SceneId.MENU
                if event.key == pygame.K_ESCAPE:
                    return SceneId.QUIT
        return None

    def draw(self, surface: pygame.Surface) -> None:
        if self._bg_surface is not None:
            surface.blit(self._bg_surface, (0, 0))
        else:
            surface.fill(COLOR_NEGRO_AZULADO)

        accent = COLOR_NARANJA_AEROESPACIAL if self._hovered else COLOR_AZUL_ORBITAL
        text_color = COLOR_NEGRO_AZULADO if self._hovered else COLOR_BLANCO_TECNICO
        if self._hovered:
            BaseWidget.draw_rect_filled(surface, self._start_btn, accent)

        label = self.font_btn.render("INICIAR MISIÓN", True, text_color)
        icon_size, gap = 28, 12
        icon = try_sprite(
            self.asset_manager, "icon_play",
            color=COLOR_NEGRO_AZULADO if self._hovered else COLOR_AZUL_ORBITAL,
            scale=(icon_size, icon_size),
        )
        if icon is None:
            surface.blit(label, label.get_rect(center=self._start_btn.center))
        else:
            start_x = self._start_btn.centerx - (icon_size + gap + label.get_width()) // 2
            surface.blit(icon, (start_x, self._start_btn.centery - icon_size // 2))
            surface.blit(label, (start_x + icon_size + gap, self._start_btn.centery - label.get_height() // 2))

        # Botón SALIR en esquina inferior derecha
        draw_icon_button(
            surface, self.asset_manager, self._exit_btn, "SALIR", self.font_exit,
            text_color=COLOR_BLANCO_TECNICO, icon="icon_stop", icon_size=22, icon_pad=14,
        )


# -------------------------------------------------------------------------
# 1. Menú Principal (MenuScene) (§7.1, OPEN-24)
# -------------------------------------------------------------------------

class MenuScene(BaseScene):
    """Menú Principal con previsualización de nave, selección de color y campos de texto."""

    _FIELD_ATTR = {"crew": "crew_name", "ship": "ship_name"}
    MODEL_LABELS = ["Licen-L1", "Maes-M2", "Docto-D3"]

    def __init__(self, game_app: "GameApp") -> None:
        self.game_app = game_app
        self.asset_manager = get_asset_manager(game_app)

        self.font_title = load_font("Oxanium", 48, bold=True)
        self.font_subtitle = get_font(FONT_VITAL)
        self.font_card_title = get_font(FONT_TITLE)
        self.font_text = get_font(FONT_VITAL)
        self.font_small = get_font(FONT_LABEL)

        self.models = [ShipModel.LICEN_L1, ShipModel.MAES_M2, ShipModel.DOCTO_D3]
        self.colors = [ShipColor.BLUE, ShipColor.GREEN, ShipColor.ORANGE]

        self.active_input: Optional[str] = None  # "crew" | "ship" | None
        self.time_s = 0.0

        h, c, f = HEADER_RECT, CENTER_RECT, FOOTER_RECT
        self._crew_box = pygame.Rect(h.left + 96, h.top + 34, h.width - 106, 28)
        self._ship_box = pygame.Rect(h.left + 96, h.top + 70, h.width - 106, 28)
        self._model_rects = [pygame.Rect(c.left + 8 + i * 112, c.top + 28, 106, 26) for i in range(3)]
        self._color_rects = [pygame.Rect(c.left + 8 + i * 112, c.top + 82, 106, 26) for i in range(3)]
        self._start_btn = pygame.Rect(f.left + 10, f.top + 8, 216, 40)
        self._title_btn = pygame.Rect(f.left + 236, f.top + 8, 116, 40)
        self._tutorial_btn = pygame.Rect(f.left + 10, f.top + 56, 166, 38)
        self._audio_btn = pygame.Rect(f.left + 186, f.top + 56, 166, 38)

    # ---- lógica -----------------------------------------------------------

    def _start_mission(self) -> str:
        app = self.game_app
        app.crew_name = app.crew_name.strip() or DEFAULT_CREW_NAME
        app.ship_name = app.ship_name.strip() or DEFAULT_SHIP_NAME

        settings = app.save_repo.settings
        settings.ship_model = as_ship_model(app.ship_model)
        settings.ship_color = as_ship_color(app.ship_color)
        settings.crew_name = app.crew_name
        settings.ship_name = app.ship_name
        app.save_repo.save()
        return SceneId.INTRO

    def _handle_click(self, pos: Tuple[int, int]) -> Optional[str]:
        app = self.game_app

        for i, rect in enumerate(self._model_rects):
            if rect.collidepoint(pos):
                app.ship_model = self.models[i]
                play_click(app)
                self.active_input = None
                return None

        for i, rect in enumerate(self._color_rects):
            if rect.collidepoint(pos):
                # Se mantiene .value por compatibilidad con GameApp (str).
                app.ship_color = self.colors[i].value
                play_click(app)
                self.active_input = None
                return None

        if self._start_btn.collidepoint(pos):
            play_click(app)
            return self._start_mission()
        if self._title_btn.collidepoint(pos):
            play_click(app)
            return SceneId.TITLE
        if self._tutorial_btn.collidepoint(pos):
            play_click(app)
            return SceneId.TUTORIAL
        if self._audio_btn.collidepoint(pos):
            muted = app.audio.toggle_mute()
            app.save_repo.settings.muted = muted
            app.save_repo.save()
            return None

        if self._crew_box.collidepoint(pos):
            self.active_input = "crew"
        elif self._ship_box.collidepoint(pos):
            self.active_input = "ship"
        else:
            self.active_input = None
        return None

    def _handle_text_key(self, event: pygame.event.Event) -> None:
        attr = self._FIELD_ATTR[self.active_input]
        value: str = getattr(self.game_app, attr)

        if event.key == pygame.K_TAB:
            self.active_input = "ship" if self.active_input == "crew" else "crew"
        elif event.key in (pygame.K_RETURN, pygame.K_ESCAPE):
            self.active_input = None
        elif event.key == pygame.K_BACKSPACE:
            setattr(self.game_app, attr, value[:-1])
        else:
            ch = event.unicode
            if ch and (ch.isalnum() or ch in " -_") and len(value) < MAX_NAME_LEN:
                setattr(self.game_app, attr, value + ch)

    def handle_event(self, events: list[pygame.event.Event]) -> Optional[str]:
        for event in events:
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                target = self._handle_click(event.pos)
                if target:
                    return target
            elif event.type == pygame.KEYDOWN:
                if self.active_input is not None:
                    self._handle_text_key(event)
                elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                    return self._start_mission()
                elif event.key == pygame.K_TAB:
                    self.active_input = "crew"
        return None

    def update(self, dt: float) -> Optional[str]:
        self.time_s += dt
        return None

    # ---- dibujo -----------------------------------------------------------

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(COLOR_NEGRO_AZULADO)
        primary = primary_color(self.game_app)
        self._draw_left_panel(surface, primary)
        draw_panel_frame(surface, primary)
        draw_cards(surface, primary)
        self._draw_config_card(surface, primary)
        self._draw_records_card(surface, primary)
        self._draw_actions_card(surface, primary)

    def _draw_left_panel(self, surface: pygame.Surface, primary: Color) -> None:
        draw_text(surface, self.font_title, "ORIVEX", COLOR_BLANCO_TECNICO, 82, 74)
        draw_text(
            surface, self.font_subtitle,
            "PROTOCOLO DE RETORNO", primary, 82, 130,
        )
        emblem = try_sprite(self.asset_manager, "emblem", color=primary, scale=(148, 84))
        if emblem is not None:
            surface.blit(emblem, (634, 68))

        cx, cy, radius = HUD_LEFT_VIEWPORT_RECT.centerx, 350, 134
        pygame.draw.circle(surface, COLOR_GRIS_MINERAL, (cx, cy), radius, 1)
        for ang_deg in range(0, 360, 45):
            rad = math.radians(ang_deg + self.time_s * 15)
            pygame.draw.circle(
                surface, primary,
                (int(cx + radius * math.cos(rad)), int(cy + radius * math.sin(rad))), 3,
            )

        model = as_ship_model(self.game_app.ship_model)
        ship = try_sprite(self.asset_manager, model.value, color=primary, scale=(110, 150))
        if ship is not None:
            surface.blit(ship, ship.get_rect(center=(cx, cy)))
        else:
            pygame.draw.polygon(surface, primary, [(cx, cy - 60), (cx - 40, cy + 50), (cx + 40, cy + 50)])

        name, difficulty = SHIP_SPECS.get(model, ("LICEN-L1", "DIFICULTAD: NORMAL (1.00x)"))
        draw_text_centered(surface, self.font_card_title, name, COLOR_BLANCO_TECNICO, cx, 540)
        draw_text_centered(surface, self.font_text, difficulty, primary, cx, 574)

    def _draw_config_card(self, surface: pygame.Surface, primary: Color) -> None:
        h = HEADER_RECT
        draw_text(surface, self.font_card_title, "PILOTO Y NAVE", COLOR_BLANCO_TECNICO, h.left + 10, h.top + 4)

        blink = int(self.time_s * 4) % 2 == 0
        fields = [
            ("PILOTO:", "crew", self._crew_box),
            ("NAVE:", "ship", self._ship_box),
        ]
        for caption, key, box in fields:
            active = self.active_input == key
            cap_s = self.font_small.render(caption, True, COLOR_BLANCO_TECNICO)
            surface.blit(cap_s, (h.left + 10, box.centery - cap_s.get_height() // 2))
            BaseWidget.draw_rect_filled(surface, box, COLOR_TRACK_BG)
            BaseWidget.draw_rect_outline(surface, box, primary if active else COLOR_BORDER_SUBTLE, 2 if active else 1)
            value = getattr(self.game_app, self._FIELD_ATTR[key]) + ("_" if (active and blink) else "")
            val_s = self.font_text.render(value, True, COLOR_BLANCO_TECNICO)
            surface.blit(val_s, (box.x + 8, box.centery - val_s.get_height() // 2))

    def _draw_records_card(self, surface: pygame.Surface, primary: Color) -> None:
        c = CENTER_RECT

        # Selectores vitales de Modelo y Color dentro de la ventana central del HUD
        mpos = logical_mouse_pos(self.game_app)
        draw_text(surface, self.font_small, "MODELO", COLOR_BLANCO_TECNICO, c.left + 8, c.top + 6)
        current_model = as_ship_model(self.game_app.ship_model)
        for rect, model, label in zip(self._model_rects, self.models, self.MODEL_LABELS):
            hov = rect.collidepoint(mpos)
            if model == current_model:
                BaseWidget.draw_rect_filled(surface, rect, primary)
                txt_c = BaseWidget.contrast_text_color(primary)
            else:
                bg = BaseWidget.blend_color(primary, COLOR_CARD_BG, 0.78) if hov else COLOR_TRACK_BG
                BaseWidget.draw_rect_filled(surface, rect, bg)
                BaseWidget.draw_rect_outline(surface, rect, primary if hov else COLOR_BORDER_SUBTLE, 2 if hov else 1)
                txt_c = COLOR_BLANCO_TECNICO
            lbl_s = self.font_small.render(label, True, txt_c)
            surface.blit(lbl_s, lbl_s.get_rect(center=rect.center))

        draw_text(surface, self.font_small, "COLOR", COLOR_BLANCO_TECNICO, c.left + 8, c.top + 60)
        options = [
            ("Azul", COLOR_AZUL_ORBITAL, ShipColor.BLUE),
            ("Verde", COLOR_VERDE_RADAR, ShipColor.GREEN),
            ("Naranja", COLOR_NARANJA_AEROESPACIAL, ShipColor.ORANGE),
        ]
        current_color = as_ship_color(self.game_app.ship_color)
        for rect, (name, rgb, enum) in zip(self._color_rects, options):
            hov = rect.collidepoint(mpos)
            bg = BaseWidget.blend_color(rgb, COLOR_CARD_BG, 0.78) if hov else COLOR_TRACK_BG
            BaseWidget.draw_rect_filled(surface, rect, bg)
            pygame.draw.rect(surface, rgb, pygame.Rect(rect.x + 5, rect.centery - 6, 12, 12))
            if enum == current_color or hov:
                BaseWidget.draw_rect_outline(surface, rect, rgb, 2)
            else:
                BaseWidget.draw_rect_outline(surface, rect, COLOR_BORDER_SUBTLE, 1)
            lbl_s = self.font_small.render(name, True, COLOR_BLANCO_TECNICO)
            surface.blit(lbl_s, (rect.x + 22, rect.centery - lbl_s.get_height() // 2))

        pygame.draw.line(surface, BaseWidget.to_color(COLOR_BORDER_SUBTLE), (c.left + 8, c.top + 118), (c.right - 8, c.top + 118), 2)

        draw_text(surface, self.font_card_title, "RÉCORDS", COLOR_BLANCO_TECNICO, c.left + 8, c.top + 126)
        m_key = model_value(self.game_app.ship_model)
        rec = self.game_app.save_repo.records.get(m_key)
        best_score = f"{rec.best_score:,} pts" if (rec and rec.best_score is not None) else "---"
        best_time = f"{rec.best_time_s:.1f} s" if (rec and rec.best_time_s is not None) else "---"

        draw_text(surface, self.font_text, f"UNIDAD: {m_key}", primary, c.left + 8, c.top + 156)
        draw_text(surface, self.font_text, f"MEJOR PUNTAJE: {best_score}", COLOR_BLANCO_TECNICO, c.left + 8, c.top + 184)
        draw_text(surface, self.font_text, f"MEJOR TIEMPO: {best_time}", COLOR_BLANCO_TECNICO, c.left + 8, c.top + 212)

        if rec and rec.last:
            won = rec.last.get("result") == "victory"
            draw_text(
                surface, self.font_small,
                f"ÚLTIMA: {'VICTORIA' if won else 'DERROTA'} ({rec.last.get('score', 0)} pts)",
                COLOR_VERDE_RADAR if won else COLOR_ROJO_INTENSO, c.left + 8, c.top + 242,
            )
            draw_text(surface, self.font_small, f"FECHA: {rec.last.get('timestamp', '---')}", COLOR_BLANCO_TECNICO, c.left + 8, c.top + 266)
        else:
            draw_text(surface, self.font_small, "SIN MISIONES REGISTRADAS", COLOR_BLANCO_TECNICO, c.left + 8, c.top + 246)

        box = pygame.Rect(c.left + 8, c.top + 296, c.width - 16, 40)
        BaseWidget.draw_rect_filled(surface, box, COLOR_TRACK_BG)
        BaseWidget.draw_rect_outline(surface, box, primary, 2)
        meta_s = self.font_text.render(f"META: INSTALAR {COMPONENTS_TO_WIN} MÓDULOS", True, COLOR_BLANCO_TECNICO)
        surface.blit(meta_s, meta_s.get_rect(center=box.center))

    def _draw_actions_card(self, surface: pygame.Surface, primary: Color) -> None:
        mpos = logical_mouse_pos(self.game_app)
        draw_icon_button(
            surface, self.asset_manager, self._start_btn, "INICIAR MISIÓN", self.font_text,
            icon="icon_play", icon_size=20, fill=primary,
            hovered=self._start_btn.collidepoint(mpos),
        )
        draw_icon_button(
            surface, self.asset_manager, self._title_btn, "INICIO", self.font_small,
            text_color=COLOR_BLANCO_TECNICO, icon="icon_back", icon_color=primary, icon_size=18,
            border=primary, hovered=self._title_btn.collidepoint(mpos),
        )
        draw_icon_button(
            surface, self.asset_manager, self._tutorial_btn, "TUTORIAL", self.font_text,
            text_color=COLOR_BLANCO_TECNICO, icon="icon_info", icon_color=primary, icon_size=18,
            border=primary, hovered=self._tutorial_btn.collidepoint(mpos),
        )
        muted = self.game_app.audio.is_muted()
        border = COLOR_ROJO_INTENSO if muted else primary
        draw_icon_button(
            surface, self.asset_manager, self._audio_btn,
            "AUDIO: OFF" if muted else "AUDIO: ON", self.font_text,
            text_color=COLOR_BLANCO_TECNICO,
            icon="icon_audio_off" if muted else "icon_audio_on", icon_color=border, icon_size=18,
            border=border, hovered=self._audio_btn.collidepoint(mpos),
        )


# -------------------------------------------------------------------------
# 2. Introducción Narrativa (IntroScene) (§7.3, OPEN-20)
# -------------------------------------------------------------------------

class IntroScene(BaseScene):
    """Tres viñetas cinemáticas de bitácora con fondos reencuadrados y sprites de nave."""

    BG_FILES = ["fondointro1.png", "fondointro2.png", "fondointro3.png"]
    CROP_OFFSETS = [0, 213, 426]  # Reencuadre a 853x720 (§7.3)
    SHIP_POS_ISO = {0: (PANEL_LEFT_WIDTH - 275, 285), 1: (160, 575)}  # escenas 1 y 2 (spriteintro1-2)
    LAST_IDX = 2

    TEXTS = [
        "Bitácora de {rango} {tripulante}. La expedición ha fracasado. Soy el único superviviente y, aunque {nave} ha sufrido daños considerables, he conseguido escapar. He puesto rumbo a Orivex.",
        "Finalmente he llegado a Orivex, pero el comunicador se averió durante la expedición. No puedo transmitir mis credenciales y el sistema de defensa planetario ha identificado a {nave} como una nave hostil.",
        "Las defensas planetarias han abierto fuego. Entre los escombros orbitales he detectado componentes que podrían servirme para reparar el comunicador. Necesito recuperar cinco y restablecer la comunicación antes de que destruyan la nave.",
    ]

    def __init__(self, game_app: "GameApp", scene_idx: int = 0) -> None:
        self.game_app = game_app
        self.scene_idx = max(0, min(scene_idx, self.LAST_IDX))
        self.asset_manager = get_asset_manager(game_app)

        self.font_title = get_font(FONT_TITLE)
        self.font_text = get_font(FONT_VITAL)
        self.font_small = get_font(FONT_LABEL)

        self._nav_rects = nav_button_rects()
        self._back_btn, self._next_btn, self._skip_btn, self._menu_btn = self._nav_rects
        self._bg_cache: dict[int, Optional[pygame.Surface]] = {}

    def _get_background(self, idx: int) -> Optional[pygame.Surface]:
        """Escala y recorta el fondo al visor izquierdo del marco HUD UNA sola vez."""
        if idx in self._bg_cache:
            return self._bg_cache[idx]
        bg: Optional[pygame.Surface] = None
        try:
            raw = load_raw_sheet(self.asset_manager, self.BG_FILES[idx])
            vh = HUD_LEFT_VIEWPORT_RECT.height
            vw = HUD_LEFT_VIEWPORT_RECT.width
            scaled_w = int(raw.get_width() * (vh / raw.get_height()))
            scaled = pygame.transform.scale(raw, (scaled_w, vh))
            crop_w = min(vw, scaled_w)
            offset_x = min(self.CROP_OFFSETS[idx], max(0, scaled_w - crop_w))
            bg = scaled.subsurface(pygame.Rect(offset_x, 0, crop_w, vh)).copy()
        except Exception as exc:  # noqa: BLE001
            log.warning("Fondo de intro '%s' no disponible: %s", self.BG_FILES[idx], exc)
        self._bg_cache[idx] = bg
        return bg

    def _advance(self) -> Optional[str]:
        if self.scene_idx < self.LAST_IDX:
            self.scene_idx += 1
            return None
        return SceneId.TUTORIAL

    def _go_back(self) -> Optional[str]:
        if self.scene_idx > 0:
            self.scene_idx -= 1
            return None
        return SceneId.MENU

    def handle_event(self, events: list[pygame.event.Event]) -> Optional[str]:
        back_btn, next_btn, skip_btn, menu_btn = self._nav_rects
        for event in events:
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if back_btn.collidepoint(event.pos):
                    play_click(self.game_app)
                    target = self._go_back()
                    if target:
                        return target
                elif next_btn.collidepoint(event.pos):
                    play_click(self.game_app)
                    target = self._advance()
                    if target:
                        return target
                elif skip_btn.collidepoint(event.pos):
                    play_click(self.game_app)
                    return SceneId.PLAYING
                elif menu_btn.collidepoint(event.pos):
                    play_click(self.game_app)
                    return SceneId.MENU
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_RETURN:
                    play_click(self.game_app)
                    target = self._advance()
                    if target:
                        return target
                elif event.key == pygame.K_ESCAPE:
                    return SceneId.MENU
        return None

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(COLOR_NEGRO_AZULADO)
        primary = primary_color(self.game_app)
        self._draw_left_panel(surface, primary)
        draw_panel_frame(surface, primary)
        draw_cards(surface, primary)
        self._draw_header_card(surface, primary)
        self._draw_text_card(surface, primary)
        draw_nav_buttons(
            surface, self.asset_manager, primary, self._nav_rects,
            "SIGUIENTE" if self.scene_idx < self.LAST_IDX else "TUTORIAL",
            self.font_small, self.font_small,
            mouse_pos=logical_mouse_pos(self.game_app),
        )

    def _draw_left_panel(self, surface: pygame.Surface, primary: Color) -> None:
        bg = self._get_background(self.scene_idx)
        if bg is not None:
            surface.blit(bg, HUD_LEFT_VIEWPORT_RECT.topleft)
        else:
            pygame.draw.rect(surface, (20, 24, 30), HUD_LEFT_VIEWPORT_RECT)

        model = model_value(self.game_app.ship_model)
        if self.scene_idx in self.SHIP_POS_ISO:
            blit_sprite_centered(
                surface, self.asset_manager, f"intro12:{model}",
                self.SHIP_POS_ISO[self.scene_idx], color=primary, scale=(220, 134),
            )
        else:
            blit_sprite_centered(
                surface, self.asset_manager, f"intro3:{model}",
                (HUD_LEFT_VIEWPORT_RECT.centerx, 560), color=primary, scale=(170, 124),
            )

    def _draw_header_card(self, surface: pygame.Surface, primary: Color) -> None:
        h = HEADER_RECT
        emblem = try_sprite(self.asset_manager, "emblem", color=primary, scale=(52, 34))
        if emblem is not None:
            surface.blit(emblem, (h.right - 62, h.top + 6))

        app = self.game_app
        draw_text(surface, self.font_title, f"BITÁCORA {self.scene_idx + 1}/{self.LAST_IDX + 1}", primary, h.left + 10, h.top + 6)
        draw_text(surface, self.font_text, f"PILOTO: {PLAYER_RANK} {app.crew_name}", COLOR_BLANCO_TECNICO, h.left + 10, h.top + 42)
        draw_text(surface, self.font_text, f"NAVE: {app.ship_name} ({model_value(app.ship_model)})", COLOR_BLANCO_TECNICO, h.left + 10, h.top + 72)

    def _draw_text_card(self, surface: pygame.Surface, primary: Color) -> None:
        c = CENTER_RECT
        text = self.TEXTS[self.scene_idx].format(
            rango=PLAYER_RANK, tripulante=self.game_app.crew_name, nave=self.game_app.ship_name
        )
        draw_text(surface, self.font_title, "DESPACHO OFICIAL", primary, c.left + 10, c.top + 10)
        render_wrapped_text(
            surface, text, self.font_text, COLOR_BLANCO_TECNICO,
            c.left + 10, c.top + 46, max_width=c.width - 20, line_spacing=6,
        )
        status_box = pygame.Rect(c.left + 10, c.bottom - 42, c.width - 20, 34)
        BaseWidget.draw_rect_filled(surface, status_box, COLOR_TRACK_BG)
        BaseWidget.draw_rect_outline(surface, status_box, COLOR_ROJO_INTENSO, 2)
        st_lbl = self.font_small.render("COMUNICADOR: SIN SEÑAL", True, COLOR_ROJO_INTENSO)
        surface.blit(st_lbl, st_lbl.get_rect(center=status_box.center))


# -------------------------------------------------------------------------
# 3. Tutorial Táctico (TutorialScene) (§7.3, OPEN-20)
# -------------------------------------------------------------------------

class TutorialPage(NamedTuple):
    title: str
    text: str
    hint: str


class TutorialScene(BaseScene):
    """Cuatro páginas de simulación interactiva en vivo del juego."""

    PAGES = [
        TutorialPage(
            "1. NAVEGACIÓN Y ÓRBITA",
            "{nave} orbita automáticamente alrededor de Orivex. ¡Pruébalo ahora! Pulsa [ESPACIO] o haz clic en el espacio orbital para invertir el sentido de vuelo al instante.",
            "ESPACIO = Invertir órbita",
        ),
        TutorialPage(
            "2. AMENAZAS ESPACIALES",
            "CHATARRA: Reduce 1 de integridad (al 2.º golpe la órbita se contrae a " + str(CONTRACTED_ORBIT_PX) + " px).\n\nMISIL ROJO: Derrota instantánea al impacto. Esquiva ambos invirtiendo la órbita con [ESPACIO].",
            "Chatarra (-1) / Misil (fatal)",
        ),
        TutorialPage(
            "3. PIEZAS A Y B // INTANGIBILIDAD",
            "PIEZA A: Alterna entre 12s de Intangibilidad (escudo punteado + minijuego de 4 cables para instalar +1 componente) y Armamento Defensivo.\n\nPIEZA B: Restaura visibilidad o tamaño de la órbita. Si tu integridad está al máximo (3/3), activa un power-up.",
            "Pieza A: Power-up / Pieza B: Restaura",
        ),
        TutorialPage(
            "4. ARMAMENTO DEFENSIVO",
            "Ralentiza tu nave por 10s con munición ILIMITADA mientras salen amenazas cada 2s.\n\n¡Pruébalo aquí! Usa [A] y [D] para cambiar de objetivo y pulsa [ENTER] para disparar y sumar +1 componente.",
            "A/D: Objetivo | ENTER: Disparar",
        ),
    ]
    LAST_PAGE = len(PAGES) - 1

    DEMO_CENTER = (PANEL_LEFT_WIDTH // 2, 360)
    DEMO_ORBIT_RADIUS = 220.0
    DEMO_ORBIT_RADIUS_DAMAGED = 185.0
    DEMO_PLANET_RADIUS = 95.0
    DEMO_ENTRY_P1_OFFSET_X = 222.0
    DEMO_ENTRY_DURATION = (2.0 * DEMO_ENTRY_P1_OFFSET_X) / (1.45 * DEMO_ORBIT_RADIUS)

    def __init__(self, game_app: Optional["GameApp"] = None) -> None:
        self.game_app = game_app
        self.page = 0
        self.asset_manager = get_asset_manager(game_app)

        self.font_title = get_font(FONT_TITLE)
        self.font_card_title = get_font(FONT_VITAL)
        self.font_text = get_font(FONT_VITAL)
        self.font_small = get_font(FONT_LABEL)

        self._nav_rects = nav_button_rects()
        self._back_btn, self._next_btn, self._skip_btn, self._menu_btn = self._nav_rects
        self._bg_surface: Optional[pygame.Surface] = None
        self._bg_loaded = False

        # Estado de la simulación interactiva
        self.demo_theta: float = -math.pi / 2
        self.demo_dir: int = 1
        self.demo_time: float = 0.0
        self.demo_entry_t: float = 0.0
        self.demo_objects: list[dict] = []
        self.demo_projectiles: list[dict] = []
        self.demo_target_idx: int = 0
        self.demo_next_threat_kind: str = "debris"
        self.demo_spawn_timer: float = 0.0
        self.demo_hit_flash: float = 0.0
        self.demo_destroyed: int = 0
        self.demo_integrity: int = MAX_INTEGRITY
        self.demo_orbit_radius: float = self.DEMO_ORBIT_RADIUS
        self.demo_target_radius: float = self.DEMO_ORBIT_RADIUS
        self.demo_status_msg: str = ""
        self.demo_reset_timer: float = 0.0
        self.demo_explosion_pos: Optional[Tuple[int, int]] = None
        self.demo_wire_puzzle: WirePuzzle = WirePuzzle()
        puzzle_rect = pygame.Rect(CENTER_RECT.left + 4, CENTER_RECT.top + 62, CENTER_RECT.width - 8, CENTER_RECT.height - 66)
        self.demo_wire_widget: WirePuzzleWidget = WirePuzzleWidget(puzzle_rect)
        self.demo_puzzle_reset_timer: float = 0.0
        self._demo_next_id: int = 1
        self._reset_demo()

    def _play_sfx(self, name: str) -> None:
        audio = getattr(self.game_app, "audio", None)
        if audio is not None:
            audio.play(name)

    def _get_stage_bg(self) -> Optional[pygame.Surface]:
        if self._bg_loaded:
            return self._bg_surface
        self._bg_loaded = True
        try:
            raw = load_raw_sheet(self.asset_manager, "fondodepartida.png")
            self._bg_surface = pygame.transform.scale(raw, HUD_LEFT_VIEWPORT_RECT.size)
        except Exception as exc:  # noqa: BLE001
            log.warning("Fondo de partida para tutorial no disponible: %s", exc)
            self._bg_surface = None
        return self._bg_surface

    def _reset_demo(self) -> None:
        self.demo_objects.clear()
        self.demo_projectiles.clear()
        self.demo_target_idx = 0
        self.demo_next_threat_kind = "debris"
        self.demo_spawn_timer = 0.0
        self.demo_hit_flash = 0.0
        self.demo_integrity = MAX_INTEGRITY
        self.demo_orbit_radius = self.DEMO_ORBIT_RADIUS
        self.demo_target_radius = self.DEMO_ORBIT_RADIUS
        self.demo_status_msg = ""
        self.demo_reset_timer = 0.0
        self.demo_explosion_pos = None
        if self.page == 0:
            # Animación de incorporación a la órbita desde el borde izquierdo (solo tutorial)
            self.demo_theta = -math.pi / 2
            self.demo_dir = 1
            self.demo_entry_t = 0.0
        else:
            self.demo_entry_t = 1.0
        if self.page == 1:
            # Página 2: inicia mostrando chatarra a velocidad reducida
            self._spawn_demo_object("debris", speed=58.0, angle=0.35)
            self.demo_next_threat_kind = "missile"
        elif self.page == 2:
            # Página 3: chatarra atravesando la órbita + panel interactivo de conexión de figuras
            self._spawn_demo_object("debris", speed=62.0, angle=-0.8)
            self.demo_wire_puzzle = WirePuzzle()
            self.demo_wire_widget.dragging_left_idx = None
            self.demo_puzzle_reset_timer = 0.0
        elif self.page == 3:
            # Página 4: amenazas iniciales listas para apuntar y disparar
            self._spawn_demo_object("missile", speed=40.0, angle=0.4)
            self._spawn_demo_object("debris", speed=36.0, angle=2.5)
            self.demo_next_threat_kind = "missile"

    def _spawn_demo_object(self, kind: str, speed: float, angle: float) -> None:
        self.demo_objects.append({
            "id": self._demo_next_id,
            "kind": kind,
            "r": self.DEMO_PLANET_RADIUS + 8.0,
            "theta": angle,
            "v_r": speed,
            "rot": 0.0,
        })
        self._demo_next_id += 1

    def _invert_demo_orbit(self) -> None:
        if self.demo_entry_t < 1.0:
            self.demo_entry_t = 1.0
        self.demo_dir = -self.demo_dir
        self._play_sfx("invert_orbit")

    def _get_demo_ship_pose(self) -> Tuple[float, float, float]:
        """Devuelve (x, y, heading_rad) de la nave: entrada curva desde el borde izquierdo u órbita."""
        cx, cy = self.DEMO_CENTER
        if self.demo_entry_t < 1.0:
            # Bézier cuadrática lineal en t con empalme C1 (velocidad y tangente exactas con la órbita)
            u = self.demo_entry_t
            p0x, p0y = float(HUD_LEFT_VIEWPORT_RECT.left - 34), float(cy - 90)
            p1x, p1y = float(cx - self.DEMO_ENTRY_P1_OFFSET_X), float(cy - self.demo_orbit_radius)
            p2x, p2y = float(cx), float(cy - self.demo_orbit_radius)
            inv = 1.0 - u
            x = inv * inv * p0x + 2.0 * inv * u * p1x + u * u * p2x
            y = inv * inv * p0y + 2.0 * inv * u * p1y + u * u * p2y
            dx = 2.0 * inv * (p1x - p0x) + 2.0 * u * (p2x - p1x)
            dy = 2.0 * inv * (p1y - p0y) + 2.0 * u * (p2y - p1y)
            return x, y, math.atan2(dy, dx)

        sx = cx + self.demo_orbit_radius * math.cos(self.demo_theta)
        sy = cy + self.demo_orbit_radius * math.sin(self.demo_theta)
        heading = self.demo_theta + self.demo_dir * (math.pi / 2.0)
        return sx, sy, heading

    def _fire_demo_shot(self) -> None:
        if not self.demo_objects:
            return
        idx = self.demo_target_idx % len(self.demo_objects)
        target = self.demo_objects[idx]
        cx, cy = self.DEMO_CENTER
        sx = cx + self.DEMO_ORBIT_RADIUS * math.cos(self.demo_theta)
        sy = cy + self.DEMO_ORBIT_RADIUS * math.sin(self.demo_theta)
        self.demo_projectiles.append({
            "x": sx,
            "y": sy,
            "target_id": target["id"],
            "speed": 480.0,
        })
        self._play_sfx("shoot")

    def _advance(self) -> Optional[str]:
        if self.page < self.LAST_PAGE:
            self.page += 1
            self._reset_demo()
            return None
        return SceneId.PLAYING

    def _go_back(self) -> Optional[str]:
        if self.page > 0:
            self.page -= 1
            self._reset_demo()
            return None
        return SceneId.INTRO

    def update(self, dt: float) -> None:
        self.demo_time += dt
        if self.demo_hit_flash > 0.0:
            self.demo_hit_flash = max(0.0, self.demo_hit_flash - dt)

        # Interpolación suave del radio orbital (contracción al 2.º impacto en pág. 2)
        if abs(self.demo_orbit_radius - self.demo_target_radius) > 0.5:
            diff = self.demo_target_radius - self.demo_orbit_radius
            step_r = min(abs(diff), 120.0 * dt)
            self.demo_orbit_radius += step_r if diff > 0 else -step_r
        else:
            self.demo_orbit_radius = self.demo_target_radius

        # Animación de entrada desde el borde izquierdo antes de iniciar el giro orbital
        if self.demo_entry_t < 1.0:
            prev_t = self.demo_entry_t
            step_t = dt / self.DEMO_ENTRY_DURATION
            if prev_t + step_t < 1.0:
                self.demo_entry_t = prev_t + step_t
                return
            leftover_dt = dt - (1.0 - prev_t) * self.DEMO_ENTRY_DURATION
            self.demo_entry_t = 1.0
            dt = max(0.0, leftover_dt)

        # En página 2: pausa breve tras derrota simulada antes de reiniciar integridad y órbita
        if self.page == 1 and self.demo_reset_timer > 0.0:
            self.demo_reset_timer = max(0.0, self.demo_reset_timer - dt)
            if self.demo_reset_timer <= 0.0:
                self._reset_demo()
            return

        # Velocidad angular: normal en págs. 1-3, reducida en pág. 4 (Armamento)
        omega = 0.45 if self.page == 3 else 1.45
        self.demo_theta = (self.demo_theta + self.demo_dir * omega * dt) % (2.0 * math.pi)

        cx, cy = self.DEMO_CENTER
        ship_x = cx + self.demo_orbit_radius * math.cos(self.demo_theta)
        ship_y = cy + self.demo_orbit_radius * math.sin(self.demo_theta)

        # Actualizar objetos demo
        kept: list[dict] = []
        for obj in self.demo_objects:
            obj["r"] += obj["v_r"] * dt
            if obj["kind"] == "debris":
                obj["rot"] = (obj["rot"] + 90.0 * dt) % 360.0
            if obj["r"] > 365.0:
                continue
            ox = cx + obj["r"] * math.cos(obj["theta"])
            oy = cy + obj["r"] * math.sin(obj["theta"])
            # En página 2 (amenazas), aplicar las consecuencias reales de colisión
            if self.page == 1 and math.hypot(ox - ship_x, oy - ship_y) < 34.0:
                if obj["kind"] == "debris":
                    self.demo_integrity = max(0, self.demo_integrity - 1)
                    self.demo_hit_flash = 0.6
                    if self.demo_integrity == 2:
                        self.demo_status_msg = "¡IMPACTO DE CHATARRA! -1 Integridad: la órbita desaparece"
                        self._play_sfx("hit_debris")
                    elif self.demo_integrity == 1:
                        self.demo_target_radius = self.DEMO_ORBIT_RADIUS_DAMAGED
                        self.demo_status_msg = "¡2.º IMPACTO! -1 Integridad: la órbita se contrae"
                        self._play_sfx("hit_debris")
                    else:
                        self.demo_status_msg = "¡3.º IMPACTO! Integridad 0/3: NAVE DESTRUIDA (reiniciando...)"
                        self.demo_reset_timer = 1.8
                        self.demo_explosion_pos = (int(ship_x), int(ship_y))
                        self._play_sfx("defeat")
                else:
                    self.demo_integrity = 0
                    self.demo_hit_flash = 1.0
                    self.demo_status_msg = "¡IMPACTO DE MISIL! DERROTA INSTANTÁNEA (reiniciando...)"
                    self.demo_reset_timer = 1.8
                    self.demo_explosion_pos = (int(ship_x), int(ship_y))
                    self._play_sfx("explosion")
                continue
            kept.append(obj)
        self.demo_objects = kept

        # Generación por página
        if self.page == 1:
            if not self.demo_objects and self.demo_reset_timer <= 0.0:
                angle = (self.demo_theta + self.demo_dir * 1.1) % (2.0 * math.pi)
                if self.demo_next_threat_kind == "debris":
                    self._spawn_demo_object("debris", speed=58.0, angle=angle)
                    self.demo_next_threat_kind = "missile"
                else:
                    self._spawn_demo_object("missile", speed=78.0, angle=angle)
                    self.demo_next_threat_kind = "debris"
        elif self.page == 2:
            self.demo_spawn_timer += dt
            if self.demo_spawn_timer >= 2.2 and len(self.demo_objects) < 2:
                self.demo_spawn_timer = 0.0
                angle = (self.demo_theta + 0.6) % (2.0 * math.pi)
                self._spawn_demo_object("debris", speed=62.0, angle=angle)
            if self.demo_puzzle_reset_timer > 0.0:
                self.demo_puzzle_reset_timer = max(0.0, self.demo_puzzle_reset_timer - dt)
                if self.demo_puzzle_reset_timer <= 0.0:
                    self.demo_wire_puzzle = WirePuzzle()
                    self.demo_wire_widget.dragging_left_idx = None
        elif self.page == 3:
            self.demo_spawn_timer += dt
            if self.demo_spawn_timer >= 2.0 and len(self.demo_objects) < 4:
                self.demo_spawn_timer = 0.0
                angle = (self.demo_time * 1.7) % (2.0 * math.pi)
                kind = self.demo_next_threat_kind
                self.demo_next_threat_kind = "debris" if kind == "missile" else "missile"
                self._spawn_demo_object(kind, speed=42.0 if kind == "missile" else 36.0, angle=angle)

            # Actualizar proyectiles teledirigidos
            obj_by_id = {o["id"]: o for o in self.demo_objects}
            active_proj: list[dict] = []
            for p in self.demo_projectiles:
                target = obj_by_id.get(p["target_id"])
                if target is None:
                    continue
                tx = cx + target["r"] * math.cos(target["theta"])
                ty = cy + target["r"] * math.sin(target["theta"])
                dx, dy = tx - p["x"], ty - p["y"]
                dist = math.hypot(dx, dy)
                step = p["speed"] * dt
                if dist <= step + 16.0:
                    self.demo_objects = [o for o in self.demo_objects if o["id"] != target["id"]]
                    obj_by_id.pop(target["id"], None)
                    self.demo_destroyed += 1
                    self._play_sfx("destroy")
                else:
                    p["x"] += (dx / dist) * step
                    p["y"] += (dy / dist) * step
                    active_proj.append(p)
            self.demo_projectiles = active_proj

            if self.demo_objects:
                self.demo_target_idx %= len(self.demo_objects)
            else:
                self.demo_target_idx = 0

    def handle_event(self, events: list[pygame.event.Event]) -> Optional[str]:
        back_btn, next_btn, skip_btn, menu_btn = self._nav_rects
        for event in events:
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 3 and self.page == 3:
                self._fire_demo_shot()
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if back_btn.collidepoint(event.pos):
                    play_click(self.game_app)
                    target = self._go_back()
                    if target:
                        return target
                elif next_btn.collidepoint(event.pos):
                    play_click(self.game_app)
                    target = self._advance()
                    if target:
                        return target
                elif skip_btn.collidepoint(event.pos):
                    play_click(self.game_app)
                    return SceneId.PLAYING
                elif menu_btn.collidepoint(event.pos):
                    play_click(self.game_app)
                    return SceneId.MENU
                elif self.page == 2 and CENTER_RECT.collidepoint(event.pos):
                    self.demo_wire_widget.handle_mouse_down(event.pos)
                elif event.pos[0] < PANEL_LEFT_WIDTH:
                    self._invert_demo_orbit()
            elif event.type == pygame.MOUSEMOTION and self.page == 2:
                self.demo_wire_widget.handle_mouse_motion(event.pos)
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self.page == 2:
                if self.demo_wire_widget.handle_mouse_up(event.pos, self.demo_wire_puzzle):
                    self._play_sfx("wire_connect")
                    if self.demo_wire_puzzle.is_solved:
                        self._play_sfx("component_installed")
                        self.demo_puzzle_reset_timer = 2.0
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_SPACE:
                    # ESPACIO nunca avanza la presentación; invierte la nave en la simulación
                    self._invert_demo_orbit()
                elif self.page == 3 and event.key in (pygame.K_a, pygame.K_d):
                    if self.demo_objects:
                        step = -1 if event.key == pygame.K_a else 1
                        self.demo_target_idx = (self.demo_target_idx + step) % len(self.demo_objects)
                        self._play_sfx("target_change")
                elif self.page == 3 and event.key == pygame.K_w:
                    self._fire_demo_shot()
                elif event.key == pygame.K_RETURN:
                    if self.page == 3:
                        self._fire_demo_shot()
                    else:
                        play_click(self.game_app)
                        target = self._advance()
                        if target:
                            return target
                elif event.key == pygame.K_ESCAPE:
                    return SceneId.MENU
        return None

    # ---- dibujo -----------------------------------------------------------

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(COLOR_NEGRO_AZULADO)
        primary = primary_color(self.game_app)

        self._draw_simulation_stage(surface, primary)
        draw_panel_frame(surface, primary)
        draw_cards(surface, primary)
        self._draw_info_cards(surface, primary)
        draw_nav_buttons(
            surface, self.asset_manager, primary, self._nav_rects,
            "SIGUIENTE" if self.page < self.LAST_PAGE else "JUGAR",
            self.font_small, self.font_small,
            mouse_pos=logical_mouse_pos(self.game_app),
        )

    def _draw_simulation_stage(self, surface: pygame.Surface, primary: Color) -> None:
        surface.set_clip(HUD_LEFT_VIEWPORT_RECT)
        bg = self._get_stage_bg()
        if bg is not None:
            surface.blit(bg, HUD_LEFT_VIEWPORT_RECT.topleft)

        cx, cy = self.DEMO_CENTER
        roles = palette_roles(self.game_app)

        # Órbita (en pág. 2 se oculta al bajar de integridad 3, igual que en partida) y planeta
        if self.page != 1 or self.demo_integrity >= MAX_INTEGRITY:
            orbit_color = COLOR_ROJO_INTENSO if self.demo_hit_flash > 0.0 else COLOR_GRIS_MINERAL
            pygame.draw.circle(surface, orbit_color, (cx, cy), int(self.demo_orbit_radius), 2)
        planet = try_sprite(self.asset_manager, "planet", scale=(190, 190))
        if planet is not None:
            surface.blit(planet, planet.get_rect(center=(cx, cy)))
        else:
            pygame.draw.circle(surface, (40, 50, 70), (cx, cy), int(self.DEMO_PLANET_RADIUS))

        # Objetos demo (chatarra / misiles)
        selected_id = (
            self.demo_objects[self.demo_target_idx % len(self.demo_objects)]["id"]
            if (self.page == 3 and self.demo_objects)
            else None
        )
        for obj in self.demo_objects:
            ox = int(cx + obj["r"] * math.cos(obj["theta"]))
            oy = int(cy + obj["r"] * math.sin(obj["theta"]))
            if obj["kind"] == "debris":
                spr = try_sprite(self.asset_manager, "debris_0", color=roles["debris"], scale=(56, 42))
                if spr is not None:
                    rot_spr = pygame.transform.rotate(spr, obj["rot"])
                    surface.blit(rot_spr, rot_spr.get_rect(center=(ox, oy)))
                else:
                    pygame.draw.circle(surface, roles["debris"], (ox, oy), 16)
            else:
                spr = try_sprite(self.asset_manager, "missile", color=COLOR_ROJO_INTENSO, scale=(62, 30))
                if spr is not None:
                    rot_spr = pygame.transform.rotate(spr, -math.degrees(obj["theta"]))
                    surface.blit(rot_spr, rot_spr.get_rect(center=(ox, oy)))
                else:
                    pygame.draw.circle(surface, COLOR_ROJO_INTENSO, (ox, oy), 12)

            if obj["id"] == selected_id:
                draw_targeting_reticle(surface, ox, oy, roles["armament"], self.demo_time)

        # Proyectiles defensivos en página 4
        for p in self.demo_projectiles:
            pygame.draw.circle(surface, roles["armament"], (int(p["x"]), int(p["y"])), 6)
            pygame.draw.circle(surface, COLOR_BLANCO_TECNICO, (int(p["x"]), int(p["y"])), 3)

        # Nave orbitando (o incorporándose desde el borde izquierdo) / explosión en pág. 2
        fx, fy, heading = self._get_demo_ship_pose()
        ship_x, ship_y = int(fx), int(fy)
        if self.page == 1 and self.demo_reset_timer > 0.0 and self.demo_explosion_pos is not None:
            ex, ey = self.demo_explosion_pos
            progress = 1.0 - (self.demo_reset_timer / 1.8)
            r_outer = int(18 + progress * 44)
            r_inner = int(8 + progress * 22)
            pygame.draw.circle(surface, COLOR_ROJO_INTENSO, (ex, ey), r_outer, 4)
            pygame.draw.circle(surface, COLOR_NARANJA_AEROESPACIAL, (ex, ey), r_inner, 3)
        else:
            rot_deg = -math.degrees(heading) - 90.0
            model = model_value(getattr(self.game_app, "ship_model", ShipModel.LICEN_L1))
            ship_spr = try_sprite(self.asset_manager, model, color=primary, scale=(64, 74))
            if ship_spr is not None:
                rot_ship = pygame.transform.rotate(ship_spr, rot_deg)
                surface.blit(rot_ship, rot_ship.get_rect(center=(ship_x, ship_y)))
            else:
                pygame.draw.circle(surface, primary, (ship_x, ship_y), 16)

        # Escudo punteado grande en página 3 (Intangibilidad)
        if self.page == 2:
            draw_shield(surface, ship_x, ship_y, roles["intangibility"], self.demo_time)

        # Overlays interactivos contextuales en el escenario izquierdo
        self._draw_simulation_overlay(surface, primary, roles)
        surface.set_clip(None)

    def _draw_simulation_overlay(self, surface: pygame.Surface, primary: Color, roles: dict) -> None:
        cx = HUD_LEFT_VIEWPORT_RECT.centerx
        top_y = HUD_LEFT_VIEWPORT_RECT.top + 32
        bot_y = HUD_LEFT_VIEWPORT_RECT.bottom - 52
        if self.page == 0:
            draw_text_centered(
                surface, self.font_small, "Pulsa [ESPACIO] o haz clic aquí para invertir la dirección",
                COLOR_BLANCO_TECNICO, cx, top_y,
            )
        elif self.page == 1:
            active_kind = self.demo_objects[0]["kind"] if self.demo_objects else self.demo_next_threat_kind
            if active_kind == "debris":
                label, col = "AMENAZA ACTIVA: CHATARRA ESPACIAL (-1 INTEGRIDAD)", roles["debris"]
            else:
                label, col = "AMENAZA ACTIVA: MISIL ROJO (DERROTA INSTANTÁNEA)", COLOR_ROJO_INTENSO
            draw_text_centered(surface, self.font_card_title, label, col, cx, top_y)

            msg = self.demo_status_msg or "Usa [ESPACIO] para esquivar — o choca para ver la consecuencia"
            msg_col = COLOR_ROJO_INTENSO if (self.demo_hit_flash > 0 or self.demo_reset_timer > 0) else COLOR_BLANCO_TECNICO
            draw_text_centered(surface, self.font_small, msg, msg_col, cx, bot_y)
        elif self.page == 2:
            blit_sprite_centered(surface, self.asset_manager, "piece_a", (cx - 185, top_y + 14), color=roles["piece"], scale=(40, 40))
            draw_text(surface, self.font_small, "PIEZA A: POWER-UP", roles["piece"], cx - 156, top_y + 4)
            blit_sprite_centered(surface, self.asset_manager, "piece_b", (cx + 40, top_y + 14), color=roles["piece"], scale=(40, 40))
            draw_text(surface, self.font_small, "PIEZA B: RESTAURA", roles["piece"], cx + 68, top_y + 4)

            connected = len(self.demo_wire_puzzle.connections)
            draw_text_centered(
                surface, self.font_card_title,
                f"ESCUDO INTANGIBLE (12s)  ·  CABLES: {connected}/4",
                roles["intangibility"], cx, bot_y - 2,
            )
        elif self.page == 3:
            draw_text_centered(
                surface, self.font_card_title,
                f"ARMAMENTO (CÁMARA LENTA)  ·  DESTRUIDOS: {self.demo_destroyed}",
                roles["armament"], cx, top_y,
            )
            draw_text_centered(
                surface, self.font_small,
                "[A/D] OBJETIVO   ·   [W/ENTER/CLIC DER] DISPARAR   ·   [ESPACIO] INVERTIR",
                COLOR_BLANCO_TECNICO, cx, bot_y,
            )

    def _draw_keycap_row(
        self, surface: pygame.Surface, rect: pygame.Rect, key_txt: str, desc_txt: str, accent: Color
    ) -> None:
        BaseWidget.draw_rect_filled(surface, rect, COLOR_TRACK_BG)
        BaseWidget.draw_rect_outline(surface, rect, COLOR_BORDER_SUBTLE, 1)
        BaseWidget.draw_corner_brackets(surface, rect, accent, length=8, thickness=2)
        key_box = pygame.Rect(rect.left + 8, rect.top + 6, 114, rect.height - 12)
        BaseWidget.draw_rect_filled(surface, key_box, accent)
        k_surf = self.font_small.render(key_txt, True, BaseWidget.contrast_text_color(accent))
        surface.blit(k_surf, k_surf.get_rect(center=key_box.center))
        d_surf = self.font_text.render(desc_txt, True, COLOR_BLANCO_TECNICO)
        surface.blit(d_surf, (key_box.right + 12, rect.centery - d_surf.get_height() // 2))

    def _draw_info_cards(self, surface: pygame.Surface, primary: Color) -> None:
        h, c = HEADER_RECT, CENTER_RECT
        roles = palette_roles(self.game_app)

        # ---- Ventana superior HUD (106 px) ----
        page_titles = ("1. ÓRBITA", "2. AMENAZAS", "3. PIEZAS Y CABLES", "4. ARMAMENTO")
        page_subs = (
            "[ESPACIO] O CLIC PARA INVERTIR",
            "ESQUIVA PARA CUIDAR INTEGRIDAD",
            "UNE FIGURAS PARA +1 MÓDULO",
            "CÁMARA LENTA · TIRO ILIMITADO",
        )
        draw_text(surface, self.font_card_title, f"TUTORIAL {self.page + 1}/{len(self.PAGES)}", primary, h.left + 10, h.top + 4)
        draw_text(surface, self.font_title, page_titles[self.page], COLOR_BLANCO_TECNICO, h.left + 10, h.top + 32)
        draw_text(surface, self.font_small, page_subs[self.page], COLOR_BLANCO_TECNICO, h.left + 10, h.top + 68)

        # ---- Ventana central HUD (348 x 348) ----
        inner_x = c.left + 8
        inner_w = c.width - 16
        if self.page == 0:
            draw_text(surface, self.font_card_title, "CONTROLES DE VUELO", primary, inner_x, c.top + 10)
            self._draw_keycap_row(surface, pygame.Rect(inner_x, c.top + 54, inner_w, 52), "ESPACIO", "Invertir órbita", primary)
            self._draw_keycap_row(surface, pygame.Rect(inner_x, c.top + 122, inner_w, 52), "CLIC IZQ", "Invertir órbita", primary)
            cta = pygame.Rect(inner_x, c.top + 208, inner_w, 52)
            BaseWidget.draw_rect_filled(surface, cta, COLOR_TRACK_BG)
            BaseWidget.draw_rect_outline(surface, cta, primary, 2)
            cta_s = self.font_card_title.render("¡PRUÉBALO EN LA ÓRBITA!", True, COLOR_BLANCO_TECNICO)
            surface.blit(cta_s, cta_s.get_rect(center=cta.center))
        elif self.page == 1:
            half_w = (inner_w - 8) // 2
            d_box = pygame.Rect(inner_x, c.top + 8, half_w, 36)
            m_box = pygame.Rect(inner_x + half_w + 8, c.top + 8, half_w, 36)
            BaseWidget.draw_rect_filled(surface, d_box, COLOR_TRACK_BG)
            BaseWidget.draw_rect_outline(surface, d_box, roles["debris"], 1)
            blit_sprite_centered(surface, self.asset_manager, "debris_0", (d_box.left + 20, d_box.centery), color=roles["debris"], scale=(26, 20))
            draw_text(surface, self.font_small, "CHATARRA -1", roles["debris"], d_box.left + 38, d_box.centery - self.font_small.get_height() // 2)

            BaseWidget.draw_rect_filled(surface, m_box, COLOR_TRACK_BG)
            BaseWidget.draw_rect_outline(surface, m_box, COLOR_ROJO_INTENSO, 1)
            blit_sprite_centered(surface, self.asset_manager, "missile", (m_box.left + 22, m_box.centery), color=COLOR_ROJO_INTENSO, scale=(30, 14))
            draw_text(surface, self.font_small, "MISIL FATAL", COLOR_ROJO_INTENSO, m_box.left + 42, m_box.centery - self.font_small.get_height() // 2)

            draw_text(
                surface, self.font_card_title, f"INTEGRIDAD  {self.demo_integrity}/{MAX_INTEGRITY}",
                COLOR_BLANCO_TECNICO, inner_x, c.top + 52,
            )
            bar = IntegrityBar(inner_x, c.top + 78, bar_width=inner_w, bar_height=22, segment_count=MAX_INTEGRITY)
            bar.set_integrity(self.demo_integrity)
            bar.draw(surface, primary)

            pygame.draw.line(surface, BaseWidget.to_color(COLOR_BORDER_SUBTLE), (inner_x, c.top + 110), (c.right - 8, c.top + 110), 2)
            levels = [
                (3, "3/3", "ÓRBITA VISIBLE", primary),
                (2, "2/3", "ÓRBITA OCULTA", COLOR_NARANJA_AEROESPACIAL),
                (1, "1/3", "ÓRBITA CONTRAÍDA", COLOR_ROJO_INTENSO),
                (0, "0/3", "NAVE DESTRUIDA", COLOR_ROJO_INTENSO),
            ]
            for idx, (lvl, tag, desc, col) in enumerate(levels):
                row = pygame.Rect(inner_x, c.top + 120 + idx * 54, inner_w, 44)
                is_curr = self.demo_integrity == lvl
                bg = BaseWidget.blend_color(col, COLOR_CARD_BG, 0.72) if is_curr else COLOR_TRACK_BG
                BaseWidget.draw_rect_filled(surface, row, bg)
                BaseWidget.draw_rect_outline(surface, row, col if is_curr else COLOR_BORDER_SUBTLE, 2 if is_curr else 1)
                if is_curr:
                    BaseWidget.draw_corner_brackets(surface, row, COLOR_BLANCO_TECNICO, length=8, thickness=2)
                t_s = self.font_card_title.render(tag, True, col)
                d_s = self.font_text.render(desc, True, COLOR_BLANCO_TECNICO)
                surface.blit(t_s, (row.left + 12, row.centery - t_s.get_height() // 2))
                surface.blit(d_s, (row.left + 74, row.centery - d_s.get_height() // 2))
        elif self.page == 2:
            blit_sprite_centered(surface, self.asset_manager, "piece_a", (c.left + 24, c.top + 18), color=roles["piece"], scale=(24, 24))
            draw_text(surface, self.font_small, "PIEZA A: POWER-UP (12s/10s)", COLOR_BLANCO_TECNICO, c.left + 44, c.top + 8)
            blit_sprite_centered(surface, self.asset_manager, "piece_b", (c.left + 24, c.top + 44), color=roles["piece"], scale=(24, 24))
            draw_text(surface, self.font_small, "PIEZA B: RESTAURA ÓRBITA", COLOR_BLANCO_TECNICO, c.left + 44, c.top + 34)
            self.demo_wire_widget.draw(surface, self.demo_wire_puzzle, roles["intangibility"], primary)
        elif self.page == 3:
            ammo_box = pygame.Rect(inner_x, c.top + 8, inner_w, 38)
            BaseWidget.draw_rect_filled(surface, ammo_box, roles["armament"])
            a_txt = self.font_card_title.render("MUNICIÓN ILIMITADA (10s)", True, BaseWidget.contrast_text_color(roles["armament"]))
            surface.blit(a_txt, a_txt.get_rect(center=ammo_box.center))

            self._draw_keycap_row(surface, pygame.Rect(inner_x, c.top + 62, inner_w, 48), "A / D", "Cambiar blanco", roles["armament"])
            self._draw_keycap_row(surface, pygame.Rect(inner_x, c.top + 122, inner_w, 48), "W/ENT/DER", "Disparar (+1)", roles["armament"])
            self._draw_keycap_row(surface, pygame.Rect(inner_x, c.top + 182, inner_w, 48), "ESPACIO", "Invertir órbita", primary)

            cnt_box = pygame.Rect(inner_x, c.top + 252, inner_w, 46)
            BaseWidget.draw_rect_filled(surface, cnt_box, COLOR_TRACK_BG)
            BaseWidget.draw_rect_outline(surface, cnt_box, roles["armament"], 2)
            cnt_s = self.font_card_title.render(f"BLANCOS DESTRUIDOS: {self.demo_destroyed}", True, COLOR_BLANCO_TECNICO)
            surface.blit(cnt_s, cnt_s.get_rect(center=cnt_box.center))


# -------------------------------------------------------------------------
# 4. Fin de partida: Victoria y Derrota (§3.9, §7.3, OPEN-24)
# -------------------------------------------------------------------------

class EndScene(BaseScene):
    """Lógica y maquetación comunes de VictoryScene y DefeatScene."""

    VICTORY = False
    ACCENT: Color = COLOR_VERDE_RADAR
    BTN_TEXT_COLOR: Color = COLOR_NEGRO_AZULADO
    HEADLINE = ""
    HEADLINE_COLOR: Color = COLOR_BLANCO_TECNICO
    SUBTITLE_COLOR: Color = COLOR_VERDE_RADAR
    BREAKDOWN_TITLE = "DESGLOSE DE PUNTUACIÓN"
    SOUND = ""

    def __init__(self, game_app: "GameApp") -> None:
        self.game_app = game_app
        self.asset_manager = get_asset_manager(game_app)
        self.font_headline = get_font(FONT_DISPLAY)
        self.font_title = get_font(FONT_TITLE)
        self.font_text = get_font(FONT_VITAL)
        self.font_small = get_font(FONT_LABEL)

        self.stats = getattr(game_app, "last_session_stats", None)
        self.score = self._build_score()

        audio = getattr(game_app, "audio", None)
        if audio is not None and self.SOUND:
            audio.play(self.SOUND)

        f = FOOTER_RECT
        self._retry_btn = pygame.Rect(f.left + 10, f.top + 8, f.width - 20, 42)
        self._menu_btn = pygame.Rect(f.left + 10, f.top + 56, f.width - 20, 38)

    @property
    def final_score(self) -> int:
        return self.score.total

    def _stat(self, name: str, default):
        return getattr(self.stats, name, default) if self.stats is not None else default

    def _build_score(self) -> ScoreBreakdown:
        if self.VICTORY:
            components = COMPONENTS_TO_WIN
            integrity = max(0, min(MAX_INTEGRITY, int(self._stat("integrity", MAX_INTEGRITY))))
        else:
            components = int(self._stat("installed_components", 0))
            integrity = 0
        return ScoreBreakdown(
            evaded=int(self._stat("evaded_threats", 0)),
            destroyed=int(self._stat("destroyed_threats", 0)),
            components=components,
            integrity=integrity,
            time_s=float(self._stat("time_s", 0.0)),
            victory=self.VICTORY,
        )

    def handle_event(self, events: list[pygame.event.Event]) -> Optional[str]:
        for event in events:
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if self._retry_btn.collidepoint(event.pos):
                    play_click(self.game_app)
                    return SceneId.PLAYING
                if self._menu_btn.collidepoint(event.pos):
                    play_click(self.game_app)
                    return SceneId.MENU
            elif event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_ESCAPE):
                return SceneId.MENU
        return None

    # ---- ganchos para subclases -----------------------------------------

    def subtitle(self) -> str:
        raise NotImplementedError

    def draw_left_art(self, surface: pygame.Surface, cx: int, cy: int) -> None:
        emblem = try_sprite(self.asset_manager, "emblem", color=self.ACCENT, scale=(72, 48))
        if emblem is not None:
            surface.blit(emblem, (PANEL_LEFT_WIDTH - 100, 40))
        blit_sprite_centered(surface, self.asset_manager, "planet", (cx, cy), scale=(220, 220))

    def draw_info_card(self, surface: pygame.Surface) -> None:
        raise NotImplementedError

    # ---- dibujo -----------------------------------------------------------

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(COLOR_NEGRO_AZULADO)
        cx, cy = PANEL_LEFT_WIDTH // 2, 380

        self.draw_left_art(surface, cx, cy)
        draw_text_centered(surface, self.font_headline, self.HEADLINE, self.HEADLINE_COLOR, cx, 70)
        draw_text_centered(surface, self.font_text, self.subtitle(), self.SUBTITLE_COLOR, cx, 120)

        primary = primary_color(self.game_app)
        draw_panel_frame(surface, primary)
        draw_cards(surface, primary)
        self._draw_breakdown_card(surface)
        self.draw_info_card(surface)
        self._draw_buttons(surface)

    def _draw_breakdown_card(self, surface: pygame.Surface) -> None:
        c = CENTER_RECT
        draw_text(surface, self.font_title, self.BREAKDOWN_TITLE, self.HEADLINE_COLOR if not self.VICTORY else COLOR_BLANCO_TECNICO, c.left + 10, c.top + 10)

        y = c.top + 48
        for desc, value in self.score.rows():
            draw_text(surface, self.font_text, desc, COLOR_BLANCO_TECNICO, c.left + 10, y)
            draw_text(surface, self.font_text, value, COLOR_BLANCO_TECNICO, c.right - 96, y)
            y += 28

        pygame.draw.line(surface, COLOR_GRIS_MINERAL, (c.left + 10, y + 6), (c.right - 10, y + 6), 2)
        total_lbl = self.font_title.render("TOTAL:", True, self.ACCENT)
        total_val = self.font_title.render(f"{self.score.total:,} PTS", True, self.ACCENT)
        surface.blit(total_lbl, (c.left + 10, y + 16))
        surface.blit(total_val, (c.right - total_val.get_width() - 10, y + 16))

        if getattr(self, "is_new_record", False):
            box = pygame.Rect(c.left + 10, c.bottom - 56, c.width - 20, 44)
            BaseWidget.draw_rect_filled(surface, box, COLOR_VERDE_RADAR)
            msg = self.font_title.render("¡NUEVO RÉCORD!", True, COLOR_NEGRO_AZULADO)
            surface.blit(msg, msg.get_rect(center=box.center))

    def _draw_buttons(self, surface: pygame.Surface) -> None:
        mpos = logical_mouse_pos(self.game_app)
        draw_icon_button(
            surface, self.asset_manager, self._retry_btn, "REINTENTAR MISIÓN", self.font_title,
            icon="icon_retry", icon_size=22, fill=self.ACCENT,
            hovered=self._retry_btn.collidepoint(mpos),
        )
        draw_icon_button(
            surface, self.asset_manager, self._menu_btn, "MENÚ PRINCIPAL", self.font_text,
            text_color=COLOR_BLANCO_TECNICO, icon="icon_back", icon_size=20,
            border=COLOR_GRIS_MINERAL, hovered=self._menu_btn.collidepoint(mpos),
        )


class VictoryScene(EndScene):
    """Victoria con arte en panel izquierdo, puntuación (Anexo B), récord y reintento."""

    VICTORY = True
    ACCENT = COLOR_VERDE_RADAR
    BTN_TEXT_COLOR = COLOR_NEGRO_AZULADO
    HEADLINE = "COMUNICACIÓN RESTABLECIDA"
    HEADLINE_COLOR = COLOR_BLANCO_TECNICO
    SUBTITLE_COLOR = COLOR_VERDE_RADAR
    SOUND = "victory"

    def __init__(self, game_app: "GameApp") -> None:
        super().__init__(game_app)
        self.is_new_record = self._detect_new_record()
        self._victory_bg: Optional[pygame.Surface] = None
        try:
            raw = load_raw_sheet(self.asset_manager, "victory.png")
            self._victory_bg = pygame.transform.scale(raw, HUD_LEFT_VIEWPORT_RECT.size)
        except Exception as exc:  # noqa: BLE001
            log.warning("Fondo de victoria 'victory.png' no disponible: %s", exc)

    def _detect_new_record(self) -> bool:
        flag = self._stat("is_new_record", None)  # preferido: lo decide quien persiste
        if flag is not None:
            return bool(flag)
        rec = self.game_app.save_repo.records.get(model_value(self.game_app.ship_model))
        return rec is not None and rec.best_score == self.score.total

    def subtitle(self) -> str:
        app = self.game_app
        return f"Orivex reconoce a {app.ship_name}. Regresaste a casa, {PLAYER_RANK} {app.crew_name}."

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(COLOR_NEGRO_AZULADO)
        cx, cy = PANEL_LEFT_WIDTH // 2, 380

        if self._victory_bg is not None:
            surface.blit(self._victory_bg, HUD_LEFT_VIEWPORT_RECT.topleft)
        else:
            self.draw_left_art(surface, cx, cy)
            draw_text_centered(surface, self.font_headline, self.HEADLINE, self.HEADLINE_COLOR, cx, 70)
            draw_text_centered(surface, self.font_text, self.subtitle(), self.SUBTITLE_COLOR, cx, 120)

        primary = primary_color(self.game_app)
        draw_panel_frame(surface, primary)
        draw_cards(surface, primary)
        self._draw_breakdown_card(surface)
        self.draw_info_card(surface)
        self._draw_buttons(surface)

    def draw_left_art(self, surface: pygame.Surface, cx: int, cy: int) -> None:
        super().draw_left_art(surface, cx, cy)
        blit_sprite_centered(
            surface, self.asset_manager, model_value(self.game_app.ship_model),
            (cx, cy - 160), color=COLOR_VERDE_RADAR, scale=(50, 65),
        )

    def draw_info_card(self, surface: pygame.Surface) -> None:
        h = HEADER_RECT
        draw_text(surface, self.font_title, "TELEMETRÍA FINAL", COLOR_BLANCO_TECNICO, h.left + 10, h.top + 6)
        m, s = divmod(int(self.score.time_s), 60)
        draw_text(surface, self.font_text, f"TIEMPO: {m:02d}:{s:02d}", COLOR_BLANCO_TECNICO, h.left + 10, h.top + 42)
        draw_text(surface, self.font_text, f"MODELO: {model_value(self.game_app.ship_model)}", COLOR_VERDE_RADAR, h.left + 10, h.top + 72)


class DefeatScene(EndScene):
    """Derrota a pantalla completa con botones centrados de reintentar y menú."""

    VICTORY = False
    ACCENT = COLOR_ROJO_INTENSO
    BTN_TEXT_COLOR = COLOR_BLANCO_TECNICO
    HEADLINE = "CONTACTO PERDIDO"
    HEADLINE_COLOR = COLOR_ROJO_INTENSO
    SUBTITLE_COLOR = COLOR_BLANCO_TECNICO
    BREAKDOWN_TITLE = "DESGLOSE DE PUNTUACIÓN"
    SOUND = "defeat"

    def __init__(self, game_app: "GameApp") -> None:
        super().__init__(game_app)
        self._gameover_bg: Optional[pygame.Surface] = None
        try:
            raw = load_raw_sheet(self.asset_manager, "gameoverscreen.png")
            self._gameover_bg = pygame.transform.scale(raw, (SCREEN_LOGICAL_WIDTH, SCREEN_LOGICAL_HEIGHT))
        except Exception as exc:  # noqa: BLE001
            log.warning("Fondo de derrota 'gameoverscreen.png' no disponible: %s", exc)

        # Botones centrados en el espacio libre de gameoverscreen.png
        cx = SCREEN_LOGICAL_WIDTH // 2
        self._retry_btn = pygame.Rect(cx - 180, 326, 360, 54)
        self._menu_btn = pygame.Rect(cx - 180, 396, 360, 50)

    def subtitle(self) -> str:
        return f"La bitácora de {self.game_app.ship_name} termina aquí."

    def draw(self, surface: pygame.Surface) -> None:
        if self._gameover_bg is not None:
            mpos = logical_mouse_pos(self.game_app)
            surface.blit(self._gameover_bg, (0, 0))
            draw_icon_button(
                surface, self.asset_manager, self._retry_btn, "REINTENTAR", self.font_title,
                text_color=COLOR_BLANCO_TECNICO, icon="icon_retry", icon_size=22,
                fill=COLOR_ROJO_INTENSO, border=COLOR_BLANCO_TECNICO, border_width=2,
                hovered=self._retry_btn.collidepoint(mpos),
            )
            draw_icon_button(
                surface, self.asset_manager, self._menu_btn, "MENÚ PRINCIPAL", self.font_title,
                text_color=COLOR_BLANCO_TECNICO, icon="icon_back", icon_size=20,
                border=COLOR_BLANCO_TECNICO, border_width=2,
                hovered=self._menu_btn.collidepoint(mpos),
            )
            return
        super().draw(surface)

    def draw_info_card(self, surface: pygame.Surface) -> None:
        c = CENTER_RECT
        draw_text(surface, self.font_title, "INFORME DE MISIÓN", COLOR_BLANCO_TECNICO, c.left + 16, c.top + 16)
        m, s = divmod(int(self.score.time_s), 60)
        draw_text(surface, self.font_text, f"Supervivencia orbital: {m:02d}:{s:02d}", COLOR_BLANCO_TECNICO, c.left + 16, c.top + 50)
        draw_text(surface, self.font_small, "Causa: Falla estructural o impacto balístico no mitigado.", COLOR_BLANCO_TECNICO, c.left + 16, c.top + 80)
