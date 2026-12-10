"""HUD — Heads-Up Display que orquesta ambos paneles y widgets (§7.1, §7.2, OPEN-01, OPEN-24).

Orquesta el dibujado de:
- Panel izquierdo: campo estelar y rejilla de radar pre-renderizados, planeta con
  atmósfera y sombreado, órbitas, estela orbital, amenazas con halo y nave.
- Panel derecho: tarjetas coordinadas de cabecera, telemetría/power-up y pie
  de controles, usando las métricas y componentes de ``layout.py`` y ``widgets.py``.
- Superpuestos: alertas breves flotantes sobre el visor orbital.

El HUD no contiene lógica de juego; solo recibe el estado y dibuja.
"""

from __future__ import annotations

import logging
import math
from typing import Dict, List, Optional, Tuple

import pygame

from orivex.config import PALETTE_ROLES, ShipColor
from orivex.domain.entities import ObjectState, PlayerState, SpaceObject
from orivex.presentation.layout import (
    CARD_CENTER_RECT,
    CARD_FOOTER_RECT,
    CARD_HEADER_BAND_HEIGHT,
    CARD_HEADER_RECT,
    CARD_PADDING,
    COLOR_BORDER_SUBTLE,
    COLOR_CARD_HEADER_BG,
    COLOR_FONDO,
    COLOR_ORBITAL_DAMAGED,
    COLOR_ORBITAL_NORMAL,
    COLOR_PANEL_BG,
    COLOR_TEXT_MUTED,
    COLOR_TEXT_PRIMARY,
    COLOR_TRACK_BG,
    ORBIT_CENTER_X,
    ORBIT_CENTER_Y,
    ORBIT_RADIUS_DAMAGED,
    ORBIT_RADIUS_NORMAL,
    PANEL_DIVIDER_X,
    PANEL_LEFT_WIDTH,
    PANEL_RIGHT_WIDTH,
    PLANET_RADIUS,
    SCREEN_LOGICAL_HEIGHT,
    load_font,
    to_right_panel_screen,
)
from orivex.presentation.palette import (
    COLOR_GRIS_MINERAL,
    COLOR_ROJO_INTENSO,
    COLOR_ROJO_ODIZDO,
    get_powerup_contextual_color,
)
from orivex.presentation.widgets import (
    BaseWidget,
    BriefAlert,
    COLOR_NARANJA_AEROESPACIAL,
    COLOR_VERDE_RADAR,
    ComponentBar,
    IntegrityBar,
    PowerUpTimer,
    ThreatCounters,
)

log = logging.getLogger(__name__)

Color = pygame.Color

# -------------------------------------------------------------------------
# Constantes públicas (conservadas por compatibilidad con escenas y tests)
# -------------------------------------------------------------------------

WIDGET_BG = COLOR_FONDO
WIDGET_BORDER = COLOR_ORBITAL_NORMAL
WIDGET_TEXT = COLOR_TEXT_PRIMARY

SHIP_SIZE = 15
OBJECT_RADIUS = 6
OBJECT_VISIBLE_MARGIN = 40  # px extra más allá de la órbita en los que aún se dibuja

HUD_VERTICAL_MARGIN = 12

# Power-ups: duraciones (15 s intangibilidad, 10 s armamento) a 60 ticks/s
TICKS_PER_SECOND = 60
POWERUP_DURATION_TICKS = {
    "intangibility": 15 * TICKS_PER_SECOND,
    "armament": 10 * TICKS_PER_SECOND,
}
POWERUP_LABELS = {
    "intangibility": "INTANGIBILIDAD",
    "armament": "ARMAMENTO",
}
_KIND_ALIASES = {
    "intangibility": "intangibility",
    "intangibilidad": "intangibility",
    "armament": "armament",
    "armamento": "armament",
}

MSG_ORBIT_REDUCED = "ÓRBITA REDUCIDA"
PAUSE_ACTION = "PAUSE"


def _normalize_kind(kind: Optional[str]) -> Optional[str]:
    """Acepta 'armamento'/'armament' e 'intangibilidad'/'intangibility'."""
    if not kind:
        return None
    return _KIND_ALIASES.get(str(kind).lower())


def resolve_primary_color(ship_color) -> Color:
    """Color primario RGB de la nave desde PALETTE_ROLES (misma fuente que las escenas)."""
    try:
        key = ship_color if isinstance(ship_color, ShipColor) else ShipColor(ship_color)
    except ValueError:
        key = ShipColor.BLUE
    roles = PALETTE_ROLES.get(key, PALETTE_ROLES[ShipColor.BLUE])
    return Color(roles["primary"])


# -------------------------------------------------------------------------
# HUD
# -------------------------------------------------------------------------


class HUD:
    """Display HUD que orquesta el dibujo de todos los elementos de interfaz."""

    def __init__(self, ship_primary_color: str = "blue") -> None:
        self.ship_primary_color = ship_primary_color
        self._primary = resolve_primary_color(ship_primary_color)

        # Jerarquía tipográfica coordinada con widgets.py
        self.font_small = self._load_safe_font("Press Start 2P", 14)
        self.font_card_title = self._load_safe_font("Oxanium", 11, bold=True)
        self.font_label = self._load_safe_font("Oxanium", 10, bold=True)
        self.font_value = self._load_safe_font("Oxanium", 13, bold=True)
        self.font_caption = self._load_safe_font("Oxanium", 9)

        # Rectángulos de tarjetas en coordenadas absolutas (única fuente: layout.py)
        self._header = to_right_panel_screen(CARD_HEADER_RECT)
        self._center = to_right_panel_screen(CARD_CENTER_RECT)
        self._footer = to_right_panel_screen(CARD_FOOTER_RECT)

        h, c, f = self._header, self._center, self._footer
        inner_x = h.left + CARD_PADDING
        inner_w = h.width - CARD_PADDING * 2

        # Widgets de la tarjeta de cabecera (alineados a la misma rejilla)
        self.integrity_bar = IntegrityBar(
            x=inner_x,
            y=h.top + CARD_HEADER_BAND_HEIGHT + 30,
            bar_width=inner_w,
            bar_height=22,
            segment_count=3,
        )
        self.component_bar = ComponentBar(
            x=inner_x,
            y=h.top + CARD_HEADER_BAND_HEIGHT + 82,
            bar_width=inner_w,
            bar_height=22,
            segment_count=5,
        )
        self.counters = ThreatCounters(
            x=inner_x,
            y=h.top + CARD_HEADER_BAND_HEIGHT + 132,
            font=self.font_value,
            surface_size=(inner_w, 54),
            label_font=self.font_caption,
        )

        # Temporizadores de power-up en el tercio inferior de la tarjeta central
        timer_y = c.bottom - 44
        self._timers: Dict[str, PowerUpTimer] = {
            kind: PowerUpTimer(
                x=c.left + CARD_PADDING,
                y=timer_y,
                bar_width=c.width - CARD_PADDING * 2,
                bar_height=16,
                max_ticks=ticks,
            )
            for kind, ticks in POWERUP_DURATION_TICKS.items()
        }

        # Alerta flotante centrada sobre la zona superior del visor orbital
        self.alert = BriefAlert(
            x=ORBIT_CENTER_X,
            y=36,
            font=self.font_small,
        )

        # Botón de pausa dentro de la tarjeta de pie
        self.pause_rect = pygame.Rect(
            f.left + CARD_PADDING,
            f.top + CARD_HEADER_BAND_HEIGHT + 18,
            150,
            40,
        )
        self._pause_hovered = False

        # Estado reflejado de la partida
        self._player: Optional[PlayerState] = None
        self._objects: List[SpaceObject] = []
        self._integrity = 3
        self._components = 0
        self._orbit_radius = float(ORBIT_RADIUS_NORMAL)
        self._orbit_reduced = False
        self._powerup_kind: Optional[str] = None
        self._powerup_remaining_ticks = 0
        self._alert_msg = ""
        self._frame = 0

        self._text_cache: Dict[Tuple[int, str, Tuple[int, int, int, int]], pygame.Surface] = {}

        # Superficies pre-renderizadas para 60 FPS fluidos
        self._left_backdrop = self._build_left_backdrop()
        self._planet_normal = self._build_planet_surface(damaged=False)
        self._planet_damaged = self._build_planet_surface(damaged=True)

    @staticmethod
    def _load_safe_font(name: str, size: int, bold: bool = False) -> pygame.font.Font:
        try:
            return load_font(name, size, bold=bold)
        except Exception as exc:  # noqa: BLE001 - la fuente nunca debe tumbar el juego
            log.warning("Fuente '%s' no disponible, usando respaldo de pygame: %s", name, exc)
            return pygame.font.Font(None, size)

    # -----------------------------------------------------------------
    # API pública
    # -----------------------------------------------------------------

    def set_ship_color(self, ship_primary_color: str) -> None:
        """Cambia el color de la nave sin recrear el HUD."""
        self.ship_primary_color = ship_primary_color
        self._primary = resolve_primary_color(ship_primary_color)

    def update(
        self,
        player: PlayerState,
        active_objects: List[SpaceObject],
        powerup_active: bool,
        powerup_kind: Optional[str],
        powerup_remaining_s: Optional[float] = None,
        evaded_total: Optional[int] = None,
        destroyed_total: Optional[int] = None,
    ) -> None:
        """Actualiza los valores internos a partir del estado de la partida."""
        self._frame += 1
        self._player = player
        self._objects = active_objects

        self._integrity = player.integrity
        self._components = player.installed_components
        self._orbit_radius = float(player.orbit_radius)
        self._orbit_reduced = player.orbit_radius < ORBIT_RADIUS_NORMAL - 1

        self.integrity_bar.set_integrity(player.integrity)
        self.component_bar.set_components(player.installed_components)

        if evaded_total is None:
            evaded_total = sum(1 for o in active_objects if o.state == ObjectState.EVADED)
        if destroyed_total is None:
            destroyed_total = sum(1 for o in active_objects if o.state == ObjectState.DESTROYED)
        self.counters.update(evaded_total, destroyed_total)

        kind = _normalize_kind(powerup_kind) if powerup_active else None
        self._powerup_kind = kind
        if kind:
            full = POWERUP_DURATION_TICKS[kind]
            if powerup_remaining_s is None:
                ticks = full
            else:
                ticks = int(max(0.0, min(powerup_remaining_s * TICKS_PER_SECOND, full)))
            self._powerup_remaining_ticks = ticks
            self._timers[kind].set_ticks(ticks)
        else:
            self._powerup_remaining_ticks = 0

        # Alerta: se dispara al entrar en estado de órbita reducida y se desvanece suavemente
        wanted = MSG_ORBIT_REDUCED if self._orbit_reduced else ""
        if wanted != self._alert_msg:
            self._alert_msg = wanted
            self.alert.set_message(wanted, COLOR_ROJO_INTENSO if wanted else WIDGET_TEXT)
        self.alert.update()

    def handle_event(self, events: List[pygame.event.Event]) -> Optional[str]:
        """Gestiona hover y clic en el botón de pausa; devuelve PAUSE_ACTION al hacer clic."""
        for event in events:
            if event.type == pygame.MOUSEMOTION:
                self._pause_hovered = self.pause_rect.collidepoint(event.pos)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if self.pause_rect.collidepoint(event.pos):
                    return PAUSE_ACTION
        return None

    def draw(self, surface: pygame.Surface) -> None:
        """Dibuja todo el HUD sobre la superficie lógica (1280×720)."""
        self._draw_left_panel(surface)
        self._draw_right_panel(surface)
        self._draw_panel_divider(surface)
        self.alert.draw(surface)

    # -----------------------------------------------------------------
    # Pre-renderizado del escenario orbital (rendimiento constante)
    # -----------------------------------------------------------------

    def _build_left_backdrop(self) -> pygame.Surface:
        """Genera una sola vez el fondo espacial, campo estelar y rejilla de radar."""
        surf = pygame.Surface((PANEL_LEFT_WIDTH, SCREEN_LOGICAL_HEIGHT))
        surf.fill(Color(COLOR_FONDO))

        center = (ORBIT_CENTER_X, ORBIT_CENTER_Y)

        # Halo ambiental sutil alrededor de la zona orbital
        glow = pygame.Surface((PANEL_LEFT_WIDTH, SCREEN_LOGICAL_HEIGHT), pygame.SRCALPHA)
        for radius, alpha in ((360, 14), (310, 16), (240, 18), (175, 22)):
            pygame.draw.circle(glow, (28, 52, 74, alpha), center, radius)
        surf.blit(glow, (0, 0))

        # Campo estelar determinista (sin depender de random global)
        for idx in range(95):
            sx = (idx * 173 + 41) % (PANEL_LEFT_WIDTH - 24) + 12
            sy = (idx * 251 + 83) % (SCREEN_LOGICAL_HEIGHT - 24) + 12
            dist = math.hypot(sx - ORBIT_CENTER_X, sy - ORBIT_CENTER_Y)
            if dist < PLANET_RADIUS + 26:
                continue
            tier = idx % 5
            if tier == 0:
                star_col = (195, 220, 245)
                pygame.draw.circle(surf, star_col, (sx, sy), 2)
            elif tier in (1, 2):
                star_col = (120, 148, 175)
                surf.set_at((sx, sy), star_col)
                surf.set_at((sx + 1, sy), (70, 92, 114))
            else:
                surf.set_at((sx, sy), (72, 95, 118))

        # Rejilla polar de radar muy sutil
        grid_col = Color(COLOR_BORDER_SUBTLE)
        for ref_r in (175, ORBIT_RADIUS_DAMAGED, 340):
            pygame.draw.circle(surf, grid_col, center, ref_r, 1)

        # Ejes radiales cardinales y diagonales desde el borde del planeta hasta r=340
        for deg in range(0, 360, 45):
            rad = math.radians(deg)
            cos_a, sin_a = math.cos(rad), math.sin(rad)
            p0 = (int(ORBIT_CENTER_X + (PLANET_RADIUS + 14) * cos_a), int(ORBIT_CENTER_Y + (PLANET_RADIUS + 14) * sin_a))
            p1 = (int(ORBIT_CENTER_X + 340 * cos_a), int(ORBIT_CENTER_Y + 340 * sin_a))
            pygame.draw.line(surf, (24, 36, 48), p0, p1, 1)

        # Escuadras de visor en las esquinas del panel izquierdo
        viewport_frame = pygame.Rect(14, 14, PANEL_LEFT_WIDTH - 28, SCREEN_LOGICAL_HEIGHT - 28)
        BaseWidget.draw_corner_brackets(surf, viewport_frame, COLOR_ORBITAL_NORMAL, length=16, thickness=2)

        tag = self.font_caption.render("SECTOR ORBITAL // RADAR TÁCTICO", True, Color(COLOR_TEXT_MUTED))
        surf.blit(tag, (26, 22))
        return surf

    def _build_planet_surface(self, damaged: bool) -> pygame.Surface:
        """Pre-renderiza el planeta con atmósfera, volumen esférico y relieve sutil."""
        margin = 34
        size = (PLANET_RADIUS + margin) * 2
        surf = pygame.Surface((size, size), pygame.SRCALPHA)
        cx = cy = size // 2
        r = PLANET_RADIUS

        base_col = Color(COLOR_ROJO_ODIZDO if damaged else COLOR_GRIS_MINERAL)
        atmo_col = Color(COLOR_ROJO_INTENSO if damaged else "#3A6B8F")
        dark_col = BaseWidget.blend_color(base_col, COLOR_FONDO, 0.52)
        light_col = BaseWidget.blend_color(base_col, COLOR_TEXT_PRIMARY, 0.28)
        band_col = BaseWidget.blend_color(base_col, COLOR_FONDO, 0.25)

        # Atmósfera exterior en capas translúcidas
        for extra, alpha in ((26, 18), (16, 32), (8, 52)):
            pygame.draw.circle(surf, (atmo_col.r, atmo_col.g, atmo_col.b, alpha), (cx, cy), r + extra)

        # Cuerpo principal del planeta
        pygame.draw.circle(surf, base_col, (cx, cy), r)

        # Franjas y cráteres sutiles dentro del disco
        detail_layer = pygame.Surface((size, size), pygame.SRCALPHA)
        for dy, h in ((-52, 16), (-12, 22), (34, 14)):
            pygame.draw.rect(detail_layer, (band_col.r, band_col.g, band_col.b, 85), (cx - r, cy + dy, r * 2, h))
        for ox, oy, cr in ((-42, -30, 18), (28, -46, 11), (36, 26, 22), (-24, 48, 14)):
            pygame.draw.circle(detail_layer, (dark_col.r, dark_col.g, dark_col.b, 105), (cx + ox, cy + oy), cr)
            pygame.draw.circle(detail_layer, (light_col.r, light_col.g, light_col.b, 55), (cx + ox - 2, cy + oy - 2), cr, 1)

        # Sombreado esférico (terminador en la mitad inferior derecha)
        pygame.draw.circle(detail_layer, (dark_col.r, dark_col.g, dark_col.b, 125), (cx + 28, cy + 28), r)

        # Recorte circular exacto al disco del planeta
        mask = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.circle(mask, (255, 255, 255, 255), (cx, cy), r)
        detail_layer.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        surf.blit(detail_layer, (0, 0))

        # Borde iluminado superior izquierdo
        arc_rect = pygame.Rect(cx - r, cy - r, r * 2, r * 2)
        pygame.draw.arc(surf, light_col, arc_rect, math.radians(105), math.radians(215), 2)
        pygame.draw.circle(surf, BaseWidget.blend_color(base_col, COLOR_TEXT_PRIMARY, 0.18), (cx, cy), r, 1)

        return surf

    # -----------------------------------------------------------------
    # Panel izquierdo (escenario orbital)
    # -----------------------------------------------------------------

    def _draw_left_panel(self, surface: pygame.Surface) -> None:
        center = (ORBIT_CENTER_X, ORBIT_CENTER_Y)
        surface.blit(self._left_backdrop, (0, 0))

        # Planeta centrado
        planet_surf = self._planet_damaged if self._orbit_reduced else self._planet_normal
        surface.blit(planet_surf, planet_surf.get_rect(center=center))

        # Órbita nominal (más tenue cuando está reducida)
        nominal_col = Color(COLOR_BORDER_SUBTLE if self._orbit_reduced else COLOR_ORBITAL_NORMAL)
        pygame.draw.circle(surface, nominal_col, center, ORBIT_RADIUS_NORMAL, 1)
        for deg in (0, 90, 180, 270):
            rad = math.radians(deg)
            p0 = (int(ORBIT_CENTER_X + (ORBIT_RADIUS_NORMAL - 5) * math.cos(rad)), int(ORBIT_CENTER_Y + (ORBIT_RADIUS_NORMAL - 5) * math.sin(rad)))
            p1 = (int(ORBIT_CENTER_X + (ORBIT_RADIUS_NORMAL + 5) * math.cos(rad)), int(ORBIT_CENTER_Y + (ORBIT_RADIUS_NORMAL + 5) * math.sin(rad)))
            pygame.draw.line(surface, nominal_col, p0, p1, 1)

        # Órbita reducida activa con pulso sutil de advertencia
        if self._orbit_reduced:
            pulse = 0.5 + 0.5 * math.sin(self._frame * 0.1)
            r_int = int(self._orbit_radius)
            warn_halo = BaseWidget.blend_color(COLOR_ROJO_INTENSO, COLOR_FONDO, 0.55 - 0.2 * pulse)
            pygame.draw.circle(surface, warn_halo, center, r_int + 2, 1)
            pygame.draw.circle(surface, Color(COLOR_ROJO_INTENSO), center, r_int, 2)

        self._draw_objects(surface)
        self._draw_ship(surface)

    @staticmethod
    def _polar_to_screen(r: float, theta: float) -> Tuple[float, float]:
        return ORBIT_CENTER_X + r * math.cos(theta), ORBIT_CENTER_Y + r * math.sin(theta)

    def _draw_objects(self, surface: pygame.Surface) -> None:
        """Dibuja amenazas y piezas orbitales con halo, silueta geométrica y núcleo."""
        limit = ORBIT_RADIUS_NORMAL + OBJECT_VISIBLE_MARGIN
        threat_col = Color(COLOR_ROJO_INTENSO)
        threat_core = Color(COLOR_NARANJA_AEROESPACIAL)
        piece_col = Color(COLOR_VERDE_RADAR)

        for obj in self._objects:
            if obj.state in (ObjectState.EVADED, ObjectState.DESTROYED):
                continue
            theta = getattr(obj, "theta", None)
            if theta is None or obj.r > limit:
                continue

            x, y = self._polar_to_screen(obj.r, theta)
            ix, iy = int(x), int(y)

            # Diferencia visual sutil si la entidad expone tipo de pieza/powerup
            kind_attr = str(getattr(obj, "kind", getattr(obj, "object_type", ""))).lower()
            is_piece = any(tok in kind_attr for tok in ("power", "piece", "pieza", "intang", "armam", "comp"))

            if is_piece:
                halo = BaseWidget.blend_color(piece_col, COLOR_FONDO, 0.65)
                pygame.draw.circle(surface, halo, (ix, iy), OBJECT_RADIUS + 4, 1)
                pts = [(ix, iy - 6), (ix + 6, iy), (ix, iy + 6), (ix - 6, iy)]
                pygame.draw.polygon(surface, piece_col, pts)
                pygame.draw.circle(surface, Color(COLOR_TEXT_PRIMARY), (ix, iy), 2)
            else:
                # Estela corta hacia afuera (dirección radial)
                tx = int(x + math.cos(theta) * 9)
                ty = int(y + math.sin(theta) * 9)
                pygame.draw.line(surface, BaseWidget.blend_color(threat_col, COLOR_FONDO, 0.55), (ix, iy), (tx, ty), 2)
                # Halo + silueta de amenaza + núcleo brillante
                pygame.draw.circle(surface, BaseWidget.blend_color(threat_col, COLOR_FONDO, 0.6), (ix, iy), OBJECT_RADIUS + 3, 1)
                pygame.draw.circle(surface, threat_col, (ix, iy), OBJECT_RADIUS)
                pygame.draw.circle(surface, threat_core, (ix, iy), max(2, OBJECT_RADIUS // 2))

    def _draw_ship(self, surface: pygame.Surface) -> None:
        """Dibuja la nave con estela orbital, propulsor animado, fuselaje y aura de power-up."""
        player = self._player
        if player is None:
            return

        theta = player.theta
        direction = getattr(player, "direction", 1) or 1
        r = player.orbit_radius
        px, py = self._polar_to_screen(r, theta)

        # Estela orbital sutil detrás de la nave
        for step in range(1, 7):
            trail_theta = theta - direction * step * 0.032
            tx_pos, ty_pos = self._polar_to_screen(r, trail_theta)
            fade = 1.0 - (step / 7.5)
            trail_col = BaseWidget.blend_color(COLOR_FONDO, self._primary, fade * 0.7)
            pygame.draw.circle(surface, trail_col, (int(tx_pos), int(ty_pos)), max(1, 3 - step // 3))

        # Vectores tangente (proa) y normal (alas)
        tx, ty = -math.sin(theta) * direction, math.cos(theta) * direction
        nx, ny = -ty, tx
        s = SHIP_SIZE

        # Llama del propulsor con ligero parpadeo
        flicker = 0.78 + 0.22 * math.sin(self._frame * 0.45)
        flame_len = s * (0.9 + 0.35 * flicker)
        flame_pts = [
            (px - tx * s * 0.55 + nx * s * 0.22, py - ty * s * 0.55 + ny * s * 0.22),
            (px - tx * flame_len, py - ty * flame_len),
            (px - tx * s * 0.55 - nx * s * 0.22, py - ty * s * 0.55 - ny * s * 0.22),
        ]
        pygame.draw.polygon(surface, BaseWidget.blend_color(self._primary, COLOR_TEXT_PRIMARY, 0.55), flame_pts)

        # Alas traseras (tono ligeramente más oscuro para contraste)
        wing_col = BaseWidget.blend_color(self._primary, COLOR_FONDO, 0.28)
        wing_pts = [
            (px + tx * s * 0.35, py + ty * s * 0.35),
            (px - tx * s * 0.68 + nx * s * 0.85, py - ty * s * 0.68 + ny * s * 0.85),
            (px - tx * s * 0.48, py - ty * s * 0.48),
            (px - tx * s * 0.68 - nx * s * 0.85, py - ty * s * 0.68 - ny * s * 0.85),
        ]
        pygame.draw.polygon(surface, wing_col, wing_pts)

        # Fuselaje principal
        hull_pts = [
            (px + tx * s * 1.05, py + ty * s * 1.05),
            (px - tx * s * 0.62 + nx * s * 0.46, py - ty * s * 0.62 + ny * s * 0.46),
            (px - tx * s * 0.42, py - ty * s * 0.42),
            (px - tx * s * 0.62 - nx * s * 0.46, py - ty * s * 0.62 - ny * s * 0.46),
        ]
        pygame.draw.polygon(surface, self._primary, hull_pts)
        pygame.draw.polygon(surface, BaseWidget.blend_color(self._primary, COLOR_TEXT_PRIMARY, 0.5), hull_pts, 1)

        # Cabina luminosa
        cockpit = (int(px + tx * s * 0.22), int(py + ty * s * 0.22))
        pygame.draw.circle(surface, Color(COLOR_TEXT_PRIMARY), cockpit, 3)

        # Aura visual cuando hay un power-up activo
        if self._powerup_kind:
            ctx_color = Color(get_powerup_contextual_color(self._powerup_kind, self.ship_primary_color))
            pulse = int(2 * math.sin(self._frame * 0.16))
            if self._powerup_kind == "intangibility":
                pygame.draw.circle(surface, ctx_color, (int(px), int(py)), s + 7 + pulse, 2)
            else:
                # Retícula ofensiva alrededor de la nave durante Armamento
                aim_rect = pygame.Rect(int(px) - (s + 8), int(py) - (s + 8), (s + 8) * 2, (s + 8) * 2)
                BaseWidget.draw_corner_brackets(surface, aim_rect, ctx_color, length=6, thickness=2)

    # -----------------------------------------------------------------
    # Panel derecho (tarjetas de control)
    # -----------------------------------------------------------------

    def _draw_panel_divider(self, surface: pygame.Surface) -> None:
        """Dibuja el separador vertical entre el visor orbital y el panel de control."""
        pygame.draw.line(
            surface,
            Color(COLOR_BORDER_SUBTLE),
            (PANEL_DIVIDER_X, 0),
            (PANEL_DIVIDER_X, SCREEN_LOGICAL_HEIGHT),
            2,
        )
        # Línea de acento sutil centrada verticalmente
        accent = BaseWidget.blend_color(self._primary, COLOR_BORDER_SUBTLE, 0.5)
        pygame.draw.line(surface, accent, (PANEL_DIVIDER_X, 260), (PANEL_DIVIDER_X, 460), 2)

    def _draw_right_panel(self, surface: pygame.Surface) -> None:
        # Fondo del panel derecho
        panel_rect = pygame.Rect(PANEL_LEFT_WIDTH, 0, PANEL_RIGHT_WIDTH, SCREEN_LOGICAL_HEIGHT)
        BaseWidget.draw_rect_filled(surface, panel_rect, COLOR_PANEL_BG)

        self._draw_header_card(surface)
        self._draw_center_card(surface)
        self._draw_footer_card(surface)

    def _draw_header_card(self, surface: pygame.Surface) -> None:
        h = self._header
        inner_x = h.left + CARD_PADDING
        inner_right = h.right - CARD_PADDING

        BaseWidget.draw_card(
            surface,
            h,
            title="ESTADO DE NAVE",
            accent_color=self._primary,
            font=self.font_card_title,
        )

        # Fila 1: Integridad
        y_int_lbl = self.integrity_bar.y - 19
        surface.blit(self._text("INTEGRIDAD", COLOR_TEXT_MUTED, self.font_label), (inner_x, y_int_lbl))
        int_val_color = COLOR_ROJO_INTENSO if self._integrity <= 1 else COLOR_TEXT_PRIMARY
        int_val = self._text(f"{self._integrity}/{self.integrity_bar.max_segments}", int_val_color, self.font_label)
        surface.blit(int_val, (inner_right - int_val.get_width(), y_int_lbl))
        self.integrity_bar.draw(surface, self._primary)

        # Fila 2: Componentes
        y_comp_lbl = self.component_bar.y - 19
        surface.blit(self._text("COMPONENTES", COLOR_TEXT_MUTED, self.font_label), (inner_x, y_comp_lbl))
        comp_val = self._text(
            f"{self._components}/{self.component_bar.max_segments}",
            self._primary if self._components >= self.component_bar.max_segments else COLOR_TEXT_PRIMARY,
            self.font_label,
        )
        surface.blit(comp_val, (inner_right - comp_val.get_width(), y_comp_lbl))
        self.component_bar.draw(surface, self._primary)

        # Separador sutil antes de los contadores
        div_y = self.counters.y - 12
        pygame.draw.line(surface, Color(COLOR_BORDER_SUBTLE), (inner_x, div_y), (inner_right, div_y), 1)

        # Fila 3: Contadores de amenazas
        self.counters.draw(surface, self._primary)

    def _draw_center_card(self, surface: pygame.Surface) -> None:
        c = self._center
        inner_x = c.left + CARD_PADDING
        inner_w = c.width - CARD_PADDING * 2
        kind = self._powerup_kind

        if kind:
            ctx_color = Color(get_powerup_contextual_color(kind, self.ship_primary_color))
            BaseWidget.draw_card(
                surface,
                c,
                title=f"SISTEMA ACTIVO · {POWERUP_LABELS[kind]}",
                accent_color=ctx_color,
                font=self.font_card_title,
            )

            # Insignia central de estado y cuenta regresiva
            seconds = math.ceil(self._powerup_remaining_ticks / TICKS_PER_SECOND)
            status_box = pygame.Rect(inner_x, c.top + CARD_HEADER_BAND_HEIGHT + 22, inner_w, 122)
            BaseWidget.draw_rect_filled(surface, status_box, COLOR_TRACK_BG)
            BaseWidget.draw_rect_outline(surface, status_box, COLOR_BORDER_SUBTLE, 1)
            BaseWidget.draw_corner_brackets(surface, status_box.inflate(-10, -10), ctx_color, length=10, thickness=2)

            mode_lbl = self._text(POWERUP_LABELS[kind], ctx_color, self.font_value)
            surface.blit(mode_lbl, (status_box.centerx - mode_lbl.get_width() // 2, status_box.top + 22))

            sub_msg = (
                "Escudo de fase activo · Evita colisiones"
                if kind == "intangibility"
                else "Sistema táctico en línea · Fija y dispara"
            )
            sub_surf = self._text(sub_msg, COLOR_TEXT_MUTED, self.font_caption)
            surface.blit(sub_surf, (status_box.centerx - sub_surf.get_width() // 2, status_box.top + 56))

            sec_surf = self._text(f"TIEMPO RESTANTE: {seconds:02d}s", COLOR_TEXT_PRIMARY, self.font_label)
            surface.blit(sec_surf, (status_box.centerx - sec_surf.get_width() // 2, status_box.top + 86))

            # Etiqueta y barra de duración al pie de la tarjeta central
            timer_lbl = self._text(f"{POWERUP_LABELS[kind]} {seconds}s", ctx_color, self.font_label)
            surface.blit(timer_lbl, (inner_x, self._timers[kind].y - 22))
            self._timers[kind].draw(surface, ctx_color)
            return

        # Modo normal: telemetría orbital y objetivo de misión
        accent = Color(COLOR_ROJO_INTENSO) if self._orbit_reduced else self._primary
        BaseWidget.draw_card(
            surface,
            c,
            title="TELEMETRÍA ORBITAL",
            accent_color=accent,
            font=self.font_card_title,
        )

        # Bloque 1: Objetivo de misión
        y = c.top + CARD_HEADER_BAND_HEIGHT + 16
        mission_box = pygame.Rect(inner_x, y, inner_w, 60)
        BaseWidget.draw_rect_filled(surface, mission_box, COLOR_TRACK_BG)
        BaseWidget.draw_rect_outline(surface, mission_box, COLOR_BORDER_SUBTLE, 1)
        pygame.draw.rect(surface, self._primary, (mission_box.left, mission_box.top, 3, mission_box.height))
        surface.blit(self._text("MISIÓN ACTUAL", COLOR_TEXT_MUTED, self.font_caption), (mission_box.left + 12, mission_box.top + 8))
        surface.blit(
            self._text(f"Reparar comunicador ({self._components}/5)", COLOR_TEXT_PRIMARY, self.font_label),
            (mission_box.left + 12, mission_box.top + 30),
        )

        # Bloque 2: Estado de órbita
        orbit_box = pygame.Rect(inner_x, mission_box.bottom + 12, inner_w, 60)
        BaseWidget.draw_rect_filled(surface, orbit_box, COLOR_TRACK_BG)
        BaseWidget.draw_rect_outline(
            surface,
            orbit_box,
            COLOR_ROJO_INTENSO if self._orbit_reduced else COLOR_BORDER_SUBTLE,
            1,
        )
        orbit_col = Color(COLOR_ROJO_INTENSO) if self._orbit_reduced else self._primary
        pygame.draw.rect(surface, orbit_col, (orbit_box.left, orbit_box.top, 3, orbit_box.height))
        surface.blit(self._text("ESTADO DE ÓRBITA", COLOR_TEXT_MUTED, self.font_caption), (orbit_box.left + 12, orbit_box.top + 8))
        orbit_status = "ÓRBITA REDUCIDA" if self._orbit_reduced else "ÓRBITA NOMINAL"
        surface.blit(self._text(orbit_status, orbit_col, self.font_label), (orbit_box.left + 12, orbit_box.top + 30))
        rad_txt = self._text(f"R = {int(round(self._orbit_radius))} px", COLOR_TEXT_MUTED, self.font_caption)
        surface.blit(rad_txt, (orbit_box.right - rad_txt.get_width() - 12, orbit_box.top + 32))

        # Bloque 3: Sentido de desplazamiento
        dir_box = pygame.Rect(inner_x, orbit_box.bottom + 12, inner_w, 60)
        BaseWidget.draw_rect_filled(surface, dir_box, COLOR_TRACK_BG)
        BaseWidget.draw_rect_outline(surface, dir_box, COLOR_BORDER_SUBTLE, 1)
        pygame.draw.rect(surface, self._primary, (dir_box.left, dir_box.top, 3, dir_box.height))
        surface.blit(self._text("VECTOR ORBITAL", COLOR_TEXT_MUTED, self.font_caption), (dir_box.left + 12, dir_box.top + 8))

        direction = getattr(self._player, "direction", 1) if self._player is not None else 1
        dir_label = "HORARIO (CW)" if (direction or 1) >= 0 else "ANTIHORARIO (CCW)"
        surface.blit(self._text(dir_label, COLOR_TEXT_PRIMARY, self.font_label), (dir_box.left + 12, dir_box.top + 30))

        # Pequeño indicador direccional vectorial a la derecha
        ind_cx, ind_cy = dir_box.right - 26, dir_box.centery
        pygame.draw.circle(surface, Color(COLOR_BORDER_SUBTLE), (ind_cx, ind_cy), 12, 1)
        arrow_y = ind_cy - 12 if (direction or 1) >= 0 else ind_cy + 12
        tip_dx = 6 if (direction or 1) >= 0 else -6
        pygame.draw.polygon(
            surface,
            self._primary,
            [(ind_cx + tip_dx, arrow_y), (ind_cx - tip_dx // 2, arrow_y - 4), (ind_cx - tip_dx // 2, arrow_y + 4)],
        )

        # Nota al pie
        hint = self._text("Recoge piezas orbitales para activar módulos", COLOR_TEXT_MUTED, self.font_caption)
        surface.blit(hint, (c.centerx - hint.get_width() // 2, c.bottom - 24))

    def _draw_footer_card(self, surface: pygame.Surface) -> None:
        f = self._footer
        inner_x = f.left + CARD_PADDING
        inner_right = f.right - CARD_PADDING

        BaseWidget.draw_card(
            surface,
            f,
            title="CONTROLES",
            accent_color=self._primary,
            font=self.font_card_title,
        )

        # Botón de pausa interactivo con icono vectorial
        BaseWidget.draw_button(
            surface,
            self.pause_rect,
            label="PAUSA",
            font=self.font_label,
            accent_color=self._primary,
            hovered=self._pause_hovered,
            icon="pause",
        )

        # Leyenda compacta de atajos alineada a la derecha del botón
        hints_x = self.pause_rect.right + 16
        hint_1 = self._text("[ESPACIO] Invertir órbita", COLOR_TEXT_PRIMARY, self.font_caption)
        hint_2 = self._text("[ESC] Menú de pausa", COLOR_TEXT_MUTED, self.font_caption)
        surface.blit(hint_1, (hints_x, self.pause_rect.top + 4))
        surface.blit(hint_2, (hints_x, self.pause_rect.top + 22))

        # Franja inferior de estado del enlace
        line_y = self.pause_rect.bottom + 14
        pygame.draw.line(surface, Color(COLOR_BORDER_SUBTLE), (inner_x, line_y), (inner_right, line_y), 1)
        footer_left = self._text("ORIVEX // HUD TÁCTICO", COLOR_TEXT_MUTED, self.font_caption)
        surface.blit(footer_left, (inner_x, line_y + 8))

        color_badge = self._text(f"NAVE: {str(self.ship_primary_color).upper()}", self._primary, self.font_caption)
        surface.blit(color_badge, (inner_right - color_badge.get_width(), line_y + 8))

    # -----------------------------------------------------------------
    # Helpers
    # -----------------------------------------------------------------

    def _text(
        self,
        text: str,
        color,
        font: Optional[pygame.font.Font] = None,
    ) -> pygame.Surface:
        """Texto renderizado con caché indexada por fuente, texto y color."""
        active_font = font or self.font_small
        rgba = tuple(Color(color))
        key = (id(active_font), text, rgba)
        surf = self._text_cache.get(key)
        if surf is None:
            if len(self._text_cache) > 192:
                self._text_cache.clear()
            surf = active_font.render(text, True, rgba)
            self._text_cache[key] = surf
        return surf