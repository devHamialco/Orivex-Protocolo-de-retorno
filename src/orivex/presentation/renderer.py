"""Renderer — Renderizador Pygame que dibuja el estado de la simulación (§7.4, §7.1).

Responsabilidades
----------------
- Dibuja el panel izquierdo (escenario): planeta, nave, órbita, objetos en espiral.
- Dibuja el panel derecho (control): tarjetas de cabecera, centro, pie con widgets.
- Dibuja projectile (proyectil teledirigido), retícula, escudo de intangibilidad.
- Animaciones: explosiones, impactos, parpadeos de acuerdo a §7.4.
- Nunca usa rotozoom ni smoothscale; solo rotate/scale binario y alfa 0/255.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

import math
import pygame

from orivex.config import (
    ORBIT_RADIUS_NORMAL,
    ORBIT_RADIUS_DAMAGED,
    HITBOX_SHIP,
    HITBOX_DEBRIS,
    HITBOX_MISSILE,
    HITBOX_PIECE,
    HITBOX_PROJECTILE,
    PALETTE_ROLES,
    SPEED_FACTORS,
    COLOR_RED,
    ShipColor,
    ShipModel,
)
from orivex.domain.entities import PlayerState, SpaceObject, ObjectState, ObjectType, ProjectileState
from orivex.presentation.layout import (
    CARD_CENTER_SCREEN_RECT,
    CARD_FOOTER_SCREEN_RECT,
    CARD_HEADER_SCREEN_RECT,
    COLOR_BORDER_SUBTLE,
    COLOR_CARD_BG,
    COLOR_PANEL_BG,
    COLOR_TRACK_BG,
    FONT_LABEL,
    FONT_TITLE,
    FONT_VITAL,
    HUD_LEFT_VIEWPORT_RECT,
    ORBIT_CENTER_X,
    ORBIT_CENTER_Y,
    PLANET_RADIUS,
    PANEL_LEFT_WIDTH,
    color_key_from_rgb,
    get_font,
    load_font,
    load_hud_frame,
)
from orivex.presentation.palette import (
    COLOR_NEGRO_AZULADO,
    COLOR_BLANCO_TECNICO,
    COLOR_AZUL_ORBITAL,
    COLOR_VERDE_RADAR,
    COLOR_NARANJA_AEROESPACIAL,
    COLOR_ROJO_INTENSO,
    COLOR_ROJO_ODIZDO,
    COLOR_GRIS_MINERAL,
    count_visible_colors,
)
from orivex.presentation.widgets import (
    BaseWidget,
    IntegrityBar,
    ComponentBar,
    ThreatCounters,
    PowerUpTimer,
    BriefAlert,
)


# -------------------------------------------------------------------------
# Constantes de renderizado
# -------------------------------------------------------------------------

ROTATION_SIGN = -1  # negativo porque y de pantalla crece hacia abajo

# Radio de la órbita dibujada
ORBIT_LINE_WIDTH = 2  # píxeles

# Colores por defecto cuando no hay color de nave definido
DEFAULT_SHIP_COLOR = COLOR_AZUL_ORBITAL


# -------------------------------------------------------------------------
# Helperes de dibujo
# -------------------------------------------------------------------------

def world_to_screen(wx: float, wy: float, player: PlayerState,
                    orbit_radius: float) -> Tuple[float, float]:
    """Convierte coordenadas mundo-orbital a pantalla lógica 1280×720.

    Fórmulas (§3.3):
    - x = cx + R * cos(theta)
    - y = cy + R * sin(theta)
    - El eje y de pantalla crece hacia abajo, por lo que el sentido horario
      visual es d = +1.
    """
    cx = ORBIT_CENTER_X
    cy = ORBIT_CENTER_Y
    theta = player.theta
    d = player.direction  # +1 horario, -1 antihorario
    R = orbit_radius

    # Posición de la nave en la órbita
    x_orb = cx + R * math.cos(theta)
    y_orb = cy + R * math.sin(theta)

    # Ajuste para sentido horario visual
    if d == -1:
        theta_adj = -theta
    else:
        theta_adj = theta

    x = cx + R * math.cos(theta_adj)
    y = cy + R * math.sin(theta_adj)
    return (x, y)


def draw_space_object(surface: pygame.Surface, obj: SpaceObject,
                      player: PlayerState, orbit_radius: float,
                      ship_color: Tuple[int, int, int]) -> None:
    """Dibuja un objeto espacial (basura, pieza, misil) con silueta inconfundible (§7.2, §7.3)."""
    theta = obj.theta
    r = obj.r
    cx = ORBIT_CENTER_X
    cy = ORBIT_CENTER_Y

    # Posición en pantalla
    x = cx + r * math.cos(theta)
    y = cy + r * math.sin(theta)

    # Color y silueta por tipo
    if obj.obj_type == ObjectType.MISSILE:
        # Misil enemigo: SIEMPRE rojo intenso (§7.2)
        color = COLOR_RED
        # Silueta de punta de flecha / misil
        angle = math.atan2(y - cy, x - cx)
        tip_x = x + 10 * math.cos(angle)
        tip_y = y + 10 * math.sin(angle)
        left_x = x + 7 * math.cos(angle + 2.5)
        left_y = y + 7 * math.sin(angle + 2.5)
        right_x = x + 7 * math.cos(angle - 2.5)
        right_y = y + 7 * math.sin(angle - 2.5)
        pygame.draw.polygon(surface, color, [(tip_x, tip_y), (left_x, left_y), (right_x, right_y)])

    elif obj.obj_type == ObjectType.DEBRIS:
        # Basura: color dinámico según paleta
        color = (255, 90, 31) if ship_color == (22, 120, 200) else ((167, 255, 0) if ship_color == (255, 90, 31) else (22, 120, 200))
        # Silueta poligonal irregular (asteroide/chatarra)
        radius = int(HITBOX_DEBRIS)
        pygame.draw.circle(surface, color, (int(x), int(y)), radius)
        pygame.draw.circle(surface, (16, 24, 32), (int(x), int(y)), radius // 2)

    elif obj.obj_type == ObjectType.PIECE_A:
        # Pieza A: Módulo de Comunicación (Intangibilidad)
        color = (167, 255, 0) if ship_color == (22, 120, 200) else ((22, 120, 200) if ship_color == (255, 90, 31) else (255, 90, 31))
        # Silueta en cruz / antena
        pygame.draw.rect(surface, color, pygame.Rect(int(x) - 7, int(y) - 3, 14, 6))
        pygame.draw.rect(surface, color, pygame.Rect(int(x) - 3, int(y) - 7, 6, 14))
        pygame.draw.circle(surface, (255, 255, 255), (int(x), int(y)), 2)

    elif obj.obj_type == ObjectType.PIECE_B:
        # Pieza B: Batería de Defensa (Armamento)
        color = (167, 255, 0) if ship_color == (22, 120, 200) else ((22, 120, 200) if ship_color == (255, 90, 31) else (255, 90, 31))
        # Silueta de cápsula / batería rectangular
        pygame.draw.rect(surface, color, pygame.Rect(int(x) - 8, int(y) - 5, 16, 10))
        pygame.draw.rect(surface, (255, 255, 255), pygame.Rect(int(x) + 8, int(y) - 2, 3, 4))


def draw_orbit(surface: pygame.Surface, orbit_radius: float,
               damaged: bool = False, thickness: int = ORBIT_LINE_WIDTH) -> None:
    """Dibuja la órbita circular alrededor del planeta."""
    color = COLOR_ROJO_ODIZDO if damaged else COLOR_GRIS_MINERAL
    cx = ORBIT_CENTER_X
    cy = ORBIT_CENTER_Y
    radius = max(1, int(round(orbit_radius)))
    pygame.draw.circle(surface, color, (cx, cy), radius, thickness)


def draw_ship(surface: pygame.Surface, player: PlayerState,
              ship_color: Tuple[int, int, int], alpha: int = 255) -> None:
    """Dibuja la nave en su posición orbital actual."""
    theta = player.theta
    d = player.direction
    R = player.orbit_radius

    cx = ORBIT_CENTER_X
    cy = ORBIT_CENTER_Y
    x = cx + R * math.cos(theta)
    y = cy + R * math.sin(theta)

    ship_w = 40
    ship_h = 20

    # heading = theta + d·π/2; ángulo de rotación = -degrees(heading)
    heading = theta + d * (math.pi / 2.0)
    rotation = ROTATION_SIGN * math.degrees(heading)

    # Superficie de la nave: triángulo que apunta a la proa
    ship_surface = pygame.Surface((ship_w, ship_h), pygame.SRCALPHA)
    triangle_points = [
        (ship_w / 2, 0),       # punta adelante
        (0, ship_h),           # atrás-izquierda
        (ship_w, ship_h),      # atrás-derecha
    ]
    pygame.draw.polygon(ship_surface, ship_color, triangle_points)

    # Rotar
    rotated_ship = pygame.transform.rotate(ship_surface, rotation)
    ship_rect = rotated_ship.get_rect(center=(int(x), int(y)))

    # Alfa para intangibilidad
    if alpha < 255:
        rotated_ship.set_alpha(alpha)

    surface.blit(rotated_ship, ship_rect)


def draw_projectile(
    surface: pygame.Surface,
    proj: ProjectileState,
    player: PlayerState,
    color: Optional[Tuple[int, int, int]] = None,
) -> None:
    """Dibuja el proyectil teledirigido durante el modo armamento (orbe con núcleo blanco)."""
    px, py = int(proj.x), int(proj.y)
    orb_color = color if color is not None else COLOR_VERDE_RADAR
    pygame.draw.circle(surface, orb_color, (px, py), 7)
    pygame.draw.circle(surface, COLOR_BLANCO_TECNICO, (px, py), 3)


def draw_targeting_reticle(
    surface: pygame.Surface,
    tx: float,
    ty: float,
    color: Tuple[int, int, int],
    time_s: float,
) -> None:
    """Dibuja corchetes parpadeantes a 3 Hz sobre el objetivo fijado (§3.8, §7.4, OPEN-11)."""
    # Parpadeo a 3 Hz: medio período = 1/6 s
    if int(time_s * 6) % 2 != 0:
        return

    dist = 16
    arm = 8
    itx, ity = int(tx), int(ty)

    # Esquina superior izquierda
    pygame.draw.line(surface, color, (itx - dist, ity - dist), (itx - dist + arm, ity - dist), 2)
    pygame.draw.line(surface, color, (itx - dist, ity - dist), (itx - dist, ity - dist + arm), 2)
    # Esquina superior derecha
    pygame.draw.line(surface, color, (itx + dist, ity - dist), (itx + dist - arm, ity - dist), 2)
    pygame.draw.line(surface, color, (itx + dist, ity - dist), (itx + dist, ity - dist + arm), 2)
    # Esquina inferior izquierda
    pygame.draw.line(surface, color, (itx - dist, ity + dist), (itx - dist + arm, ity + dist), 2)
    pygame.draw.line(surface, color, (itx - dist, ity + dist), (itx - dist, ity + dist - arm), 2)
    # Esquina inferior derecha
    pygame.draw.line(surface, color, (itx + dist, ity + dist), (itx + dist - arm, ity + dist), 2)
    pygame.draw.line(surface, color, (itx + dist, ity + dist), (itx + dist, ity + dist - arm), 2)


def draw_shield(
    surface: pygame.Surface,
    sx: float,
    sy: float,
    color: Tuple[int, int, int],
    time_s: float,
) -> None:
    """Dibuja el escudo de intangibilidad: anillo punteado concéntrico más grande que la nave (§7.4)."""
    radius = 52
    num_dots = 16
    rot = time_s * 4 * math.pi  # 2 Hz
    for i in range(num_dots):
        angle = rot + i * (2 * math.pi / num_dots)
        dx = sx + radius * math.cos(angle)
        dy = sy + radius * math.sin(angle)
        pygame.draw.circle(surface, color, (int(dx), int(dy)), 4)


# -------------------------------------------------------------------------
# Renderer principal
# -------------------------------------------------------------------------

from orivex.infrastructure.assets import AssetManager

class Renderer:
    """Renderizador principal que orquesta el dibujado de ambos paneles usando sprites reales (§7.3)."""

    def __init__(self) -> None:
        self.ship_color = DEFAULT_SHIP_COLOR
        self.asset_manager = AssetManager()
        self._stage_bg: Optional[pygame.Surface] = None
        try:
            raw_bg = self.asset_manager._get_raw_sheet("fondodepartida.png")
            self._stage_bg = pygame.transform.scale(raw_bg, HUD_LEFT_VIEWPORT_RECT.size)
        except Exception:
            self._stage_bg = None

        # Widgets reutilizables del HUD alineados a las ventanas de hud_*.jpg
        inner_x = CARD_CENTER_SCREEN_RECT.left + 10
        inner_w = CARD_CENTER_SCREEN_RECT.width - 20
        self._integrity_bar = IntegrityBar(
            inner_x, CARD_CENTER_SCREEN_RECT.top + 32, bar_width=inner_w, bar_height=24, segment_count=3
        )
        self._component_bar = ComponentBar(
            inner_x, CARD_CENTER_SCREEN_RECT.top + 134, bar_width=inner_w, bar_height=24, segment_count=5
        )
        self._powerup_timer = PowerUpTimer(
            inner_x, CARD_CENTER_SCREEN_RECT.top + 38, bar_width=inner_w, bar_height=18, max_ticks=1000
        )

    def _render_left_panel(
        self,
        surface: pygame.Surface,
        player: PlayerState,
        active_objects: List[SpaceObject],
        projectiles: Optional[List[ProjectileState]] = None,
        target_pos: Optional[Tuple[float, float]] = None,
        time_s: float = 0.0,
        model_name: str = "Licen-L1",
        ship_color: Optional[Tuple[int, int, int]] = None,
        roles: Optional[dict] = None,
    ) -> None:
        """Dibuja el panel izquierdo: fondo, planeta, órbita, nave, objetos, retícula y proyectiles."""
        # Fondo de partida acotado a la ventana izquierda del marco HUD
        left_rect = pygame.Rect(0, 0, PANEL_LEFT_WIDTH, 720)
        BaseWidget.draw_rect_filled(surface, left_rect, COLOR_PANEL_BG)
        surface.set_clip(HUD_LEFT_VIEWPORT_RECT)
        if self._stage_bg is not None:
            surface.blit(self._stage_bg, HUD_LEFT_VIEWPORT_RECT.topleft)
        else:
            BaseWidget.draw_rect_filled(surface, HUD_LEFT_VIEWPORT_RECT, COLOR_NEGRO_AZULADO)

        # Planeta pixelado real (#843E4B y #465A69)
        planet_x = ORBIT_CENTER_X
        planet_y = ORBIT_CENTER_Y
        try:
            planet_surf = self.asset_manager.get_sprite("planet", scale=(PLANET_RADIUS * 2, PLANET_RADIUS * 2))
            surface.blit(planet_surf, (planet_x - PLANET_RADIUS, planet_y - PLANET_RADIUS))
        except Exception:
            planet_surface = pygame.Surface((PLANET_RADIUS * 2, PLANET_RADIUS * 2), pygame.SRCALPHA)
            pygame.draw.circle(planet_surface, (132, 62, 75), (PLANET_RADIUS, PLANET_RADIUS), PLANET_RADIUS)
            surface.blit(planet_surface, (planet_x - PLANET_RADIUS, planet_y - PLANET_RADIUS))

        # Órbita (se oculta al recibir el primer daño, §3.6 REQ-DMG)
        orbit_visible = player.integrity >= 3
        if orbit_visible:
            draw_orbit(surface, orbit_radius=player.orbit_radius, damaged=False)

        # Objetos en espiral con sprites reales (§7.2 tabla cromática)
        # Se siguen dibujando al salir de la órbita hasta que abandonan la pantalla (r > CULL_DISTANCE)
        ship_color = ship_color or self._get_ship_color(player)
        roles = roles or self._get_roles(ship_color)
        for obj in active_objects:
            if obj.state in (
                ObjectState.ACTIVO,
                ObjectState.EVADIDO,
                ObjectState.PERDIDA,
                ObjectState.ATRAVESADO,
            ):
                self._draw_object_sprite(surface, obj, ship_color, roles)

        # Retícula sobre blanco de armamento (color contextual de armamento §7.2)
        if target_pos is not None:
            tx, ty = target_pos
            draw_targeting_reticle(surface, tx, ty, roles["armament"], time_s)

        # Proyectiles
        if projectiles:
            for proj in projectiles:
                if proj.is_active:
                    draw_projectile(surface, proj, player, color=roles["armament"])

        # Nave del jugador (o explosión si acaba de ser destruida antes de Game Over)
        nx = ORBIT_CENTER_X + player.orbit_radius * math.cos(player.theta)
        ny = ORBIT_CENTER_Y + player.orbit_radius * math.sin(player.theta)
        explosion_pos = getattr(self, "_explosion_pos", None)
        if explosion_pos is not None:
            ex, ey = explosion_pos
            progress = max(0.0, min(1.0, float(getattr(self, "_explosion_progress", 0.0))))
            r_outer = int(20 + progress * 62)
            r_inner = int(10 + progress * 34)
            pygame.draw.circle(surface, COLOR_ROJO_INTENSO, (ex, ey), r_outer, 4)
            pygame.draw.circle(surface, COLOR_NARANJA_AEROESPACIAL, (ex, ey), r_inner, 3)
            if progress < 0.35:
                r_core = int(18 * (1.0 - progress / 0.35))
                if r_core > 1:
                    pygame.draw.circle(surface, COLOR_BLANCO_TECNICO, (ex, ey), r_core)
        else:
            heading = player.theta + player.direction * (math.pi / 2.0)
            rot = -math.degrees(heading) - 90.0

            try:
                base_ship = self.asset_manager.get_sprite(model_name, color=ship_color, scale=(64, 74))
                rotated = pygame.transform.rotate(base_ship, rot)
                r_rect = rotated.get_rect(center=(int(nx), int(ny)))
                surface.blit(rotated, r_rect)
            except Exception:
                draw_ship(surface, player, ship_color)

            # Escudo de intangibilidad rotando a 2 Hz (color contextual §7.2)
            if player.is_intangible:
                draw_shield(surface, nx, ny, roles["intangibility"], time_s)

        # Marco del panel izquierdo alineado con las tarjetas derechas (y=12..708) en color primario
        stage_frame = pygame.Rect(12, 12, PANEL_LEFT_WIDTH - 24, 720 - 24)
        BaseWidget.draw_rect_outline(surface, stage_frame, ship_color, 4)

        surface.set_clip(None)

    def _draw_object_sprite(
        self,
        surface: pygame.Surface,
        obj: SpaceObject,
        ship_color: Tuple[int, int, int],
        roles: Optional[dict] = None,
    ) -> None:
        """Renderiza un objeto con su sprite del asset manager siguiendo la tabla §7.2."""
        ox = ORBIT_CENTER_X + obj.r * math.cos(obj.theta)
        oy = ORBIT_CENTER_Y + obj.r * math.sin(obj.theta)
        roles = roles or self._get_roles(ship_color)

        try:
            if obj.obj_type == ObjectType.MISSILE:
                # Misiles enemigos: rojo intenso #AF001E siempre (§7.2)
                sprite = self.asset_manager.get_sprite("missile", color=COLOR_RED, scale=(64, 31))
                radial_angle = math.atan2(oy - ORBIT_CENTER_Y, ox - ORBIT_CENTER_X)
                # En obstaculos-powers.png el misil apunta ~24.5° arriba de +X
                rotated = pygame.transform.rotate(sprite, -math.degrees(radial_angle) - 24.5)
                surface.blit(rotated, rotated.get_rect(center=(int(ox), int(oy))))

            elif obj.obj_type == ObjectType.DEBRIS:
                var = getattr(obj, "variant", 0) % 5
                sprite = self.asset_manager.get_sprite(f"debris_{var}", color=roles["debris"], scale=(48, 48))
                surface.blit(sprite, sprite.get_rect(center=(int(ox), int(oy))))

            elif obj.obj_type == ObjectType.PIECE_A:
                sprite = self.asset_manager.get_sprite("piece_a", color=roles["piece"], scale=(52, 52))
                surface.blit(sprite, sprite.get_rect(center=(int(ox), int(oy))))

            elif obj.obj_type == ObjectType.PIECE_B:
                sprite = self.asset_manager.get_sprite("piece_b", color=roles["piece"], scale=(52, 52))
                surface.blit(sprite, sprite.get_rect(center=(int(ox), int(oy))))
        except Exception:
            draw_space_object(surface, obj, PlayerState(), ORBIT_RADIUS_NORMAL, ship_color)

    def _render_right_panel(
        self,
        surface: pygame.Surface,
        player: PlayerState,
        active_objects: List[SpaceObject],
        powerup_active: bool,
        powerup_kind: Optional[str],
        remaining_powerup_s: float = 0.0,
        model_name: str = "Licen-L1",
        time_s: float = 0.0,
        ship_color: Optional[Tuple[int, int, int]] = None,
        roles: Optional[dict] = None,
    ) -> None:
        """Dibuja el marco HUD por color y el contenido dentro de sus 3 ventanas derechas."""
        right_rect = pygame.Rect(PANEL_LEFT_WIDTH, 0, 1280 - PANEL_LEFT_WIDTH, 720)
        BaseWidget.draw_rect_filled(surface, right_rect, COLOR_PANEL_BG)

        ship_color = ship_color or self._get_ship_color(player)
        roles = roles or self._get_roles(ship_color)

        header_rect = CARD_HEADER_SCREEN_RECT
        center_rect = CARD_CENTER_SCREEN_RECT
        footer_rect = CARD_FOOTER_SCREEN_RECT

        hud_frame = load_hud_frame(color_key_from_rgb(ship_color))
        if hud_frame is not None:
            # Superponer el marco HUD completo (izquierda + derecha) con interior transparente
            surface.blit(hud_frame, (0, 0))
        else:
            pygame.draw.line(surface, ship_color, (PANEL_LEFT_WIDTH, 0), (PANEL_LEFT_WIDTH, 720), 3)
            for card in (header_rect, center_rect, footer_rect):
                BaseWidget.draw_card(
                    surface,
                    card,
                    accent_color=ship_color,
                    bg_color=COLOR_CARD_BG,
                    border_color=COLOR_BORDER_SUBTLE,
                )

        # -------------------------------------------------------------
        # 1. VENTANA SUPERIOR (ORIVEX, emblema, tiempo, sentido)
        # -------------------------------------------------------------
        try:
            emblem_surf = self.asset_manager.get_sprite("emblem", color=ship_color, scale=(52, 34))
            surface.blit(emblem_surf, (header_rect.right - 62, header_rect.top + 6))
        except Exception:
            pass

        font_title = get_font(FONT_TITLE)
        font_vital = get_font(FONT_VITAL)
        font_data = get_font(FONT_LABEL)

        title_surf = font_title.render("ORIVEX", True, ship_color)
        surface.blit(title_surf, (header_rect.left + 10, header_rect.top + 6))

        m, s = divmod(int(time_s), 60)
        t_surf = font_vital.render(f"TIEMPO: {m:02d}:{s:02d}", True, COLOR_BLANCO_TECNICO)
        surface.blit(t_surf, (header_rect.left + 10, header_rect.top + 42))

        direction_str = "HORARIO" if player.direction == 1 else "ANTIHORARIO"
        dir_surf = font_vital.render(f"SENTIDO: {direction_str}", True, COLOR_BLANCO_TECNICO)
        surface.blit(dir_surf, (header_rect.left + 10, header_rect.top + 72))

        # -------------------------------------------------------------
        # 2. VENTANA CENTRAL (Información vital o barra + minijuego)
        # -------------------------------------------------------------
        inner_x = center_rect.left + 10
        inner_w = center_rect.width - 20
        if powerup_active and powerup_kind:
            max_s = 12.0 if powerup_kind == "intangibility" else 10.0
            ratio = max(0.0, min(1.0, remaining_powerup_s / max_s)) if max_s > 0 else 0.0
            p_color = roles["intangibility"] if powerup_kind == "intangibility" else roles["armament"]
            p_name = "INTANGIBILIDAD" if powerup_kind == "intangibility" else "ARMAMENTO"

            p_txt = font_title.render(f"{p_name}: {remaining_powerup_s:.1f}s", True, p_color)
            surface.blit(p_txt, (inner_x, center_rect.top + 6))

            self._powerup_timer.set_ticks(int(round(ratio * self._powerup_timer.max_ticks)))
            self._powerup_timer.draw(surface, p_color)
        else:
            lbl_integ = font_vital.render(f"INTEGRIDAD  {player.integrity}/3", True, COLOR_BLANCO_TECNICO)
            surface.blit(lbl_integ, (inner_x, center_rect.top + 6))
            self._integrity_bar.set_integrity(player.integrity)
            self._integrity_bar.draw(surface, ship_color)

            badge_rect = pygame.Rect(inner_x, center_rect.top + 64, inner_w, 34)
            if player.integrity >= 3:
                BaseWidget.draw_rect_filled(surface, badge_rect, COLOR_TRACK_BG)
                BaseWidget.draw_rect_outline(surface, badge_rect, ship_color, 2)
                orb_surf = font_vital.render("ÓRBITA: ESTABLE", True, ship_color)
                surface.blit(orb_surf, orb_surf.get_rect(center=badge_rect.center))
            elif player.integrity == 2:
                BaseWidget.draw_rect_filled(surface, badge_rect, ship_color)
                orb_surf = font_vital.render("ÓRBITA: OCULTA", True, BaseWidget.contrast_text_color(ship_color))
                surface.blit(orb_surf, orb_surf.get_rect(center=badge_rect.center))
            else:
                BaseWidget.draw_rect_filled(surface, badge_rect, ship_color)
                orb_surf = font_vital.render("ÓRBITA: CONTRAÍDA", True, BaseWidget.contrast_text_color(ship_color))
                surface.blit(orb_surf, orb_surf.get_rect(center=badge_rect.center))

            lbl_comp = font_vital.render(f"MÓDULOS  {player.installed_components}/5", True, COLOR_BLANCO_TECNICO)
            surface.blit(lbl_comp, (inner_x, center_rect.top + 108))
            self._component_bar.set_components(player.installed_components)
            self._component_bar.draw(surface, ship_color)

            # Radar de amenazas activas (solo chatarra y misiles)
            r_title = font_vital.render("AMENAZAS EN RADAR", True, ship_color)
            surface.blit(r_title, (inner_x, center_rect.top + 170))

            num_debris = sum(1 for o in active_objects if o.obj_type == ObjectType.DEBRIS and o.state == ObjectState.ACTIVO)
            num_missiles = sum(1 for o in active_objects if o.obj_type == ObjectType.MISSILE and o.state == ObjectState.ACTIVO)

            rows = [
                ("debris_0", roles["debris"], (40, 30), "CHATARRA", num_debris),
                ("missile", COLOR_ROJO_INTENSO, (46, 22), "MISILES", num_missiles),
            ]
            for idx, (spr_key, spr_col, spr_sz, lbl, count) in enumerate(rows):
                row_rect = pygame.Rect(inner_x, center_rect.top + 200 + idx * 58, inner_w, 48)
                BaseWidget.draw_rect_filled(surface, row_rect, COLOR_TRACK_BG)
                BaseWidget.draw_rect_outline(surface, row_rect, COLOR_BORDER_SUBTLE, 1)
                BaseWidget.draw_corner_brackets(surface, row_rect, spr_col, length=8, thickness=2)
                try:
                    spr = self.asset_manager.get_sprite(spr_key, color=spr_col, scale=spr_sz)
                    surface.blit(spr, spr.get_rect(center=(row_rect.left + 32, row_rect.centery)))
                except Exception:
                    pygame.draw.circle(surface, spr_col, (row_rect.left + 32, row_rect.centery), 10)
                lbl_surf = font_vital.render(lbl, True, COLOR_BLANCO_TECNICO)
                cnt_surf = font_title.render(str(count), True, spr_col)
                surface.blit(lbl_surf, (row_rect.left + 68, row_rect.centery - lbl_surf.get_height() // 2))
                surface.blit(cnt_surf, (row_rect.right - cnt_surf.get_width() - 16, row_rect.centery - cnt_surf.get_height() // 2))

        # -------------------------------------------------------------
        # 3. VENTANA INFERIOR (Controles compactos + Botones)
        # -------------------------------------------------------------
        surface.blit(font_data.render("[ESPACIO/CLIC] INVERTIR", True, COLOR_BLANCO_TECNICO), (footer_rect.left + 10, footer_rect.top + 6))
        surface.blit(font_data.render("[A/D] BLANCO  [W/ENTER/DER] FUEGO", True, COLOR_BLANCO_TECNICO), (footer_rect.left + 10, footer_rect.top + 28))

        mpos = getattr(self, "_mouse_pos", (-1, -1))
        pause_btn = pygame.Rect(footer_rect.left + 10, footer_rect.top + 54, 166, 40)
        mute_btn = pygame.Rect(footer_rect.left + 186, footer_rect.top + 54, 166, 40)

        p_hov = pause_btn.collidepoint(mpos)
        p_bg = BaseWidget.blend_color(ship_color, COLOR_CARD_BG, 0.72) if p_hov else COLOR_TRACK_BG
        BaseWidget.draw_rect_filled(surface, pause_btn, p_bg)
        BaseWidget.draw_rect_outline(surface, pause_btn, ship_color, 2)
        BaseWidget.draw_corner_brackets(surface, pause_btn, COLOR_BLANCO_TECNICO if p_hov else ship_color, length=8, thickness=2)
        p_lbl = font_vital.render("PAUSA", True, COLOR_BLANCO_TECNICO)
        try:
            p_icon = self.asset_manager.get_sprite("icon_pause", color=ship_color, scale=(20, 20))
            total_w = 20 + 8 + p_lbl.get_width()
            sx = pause_btn.centerx - total_w // 2
            surface.blit(p_icon, (sx, pause_btn.centery - 10))
            surface.blit(p_lbl, (sx + 28, pause_btn.centery - p_lbl.get_height() // 2))
        except Exception:
            surface.blit(p_lbl, p_lbl.get_rect(center=pause_btn.center))

        is_muted = getattr(self, "_audio_muted", False)
        mute_label = "AUDIO: OFF" if is_muted else "AUDIO: ON"
        m_accent = COLOR_ROJO_INTENSO if is_muted else ship_color
        m_hov = mute_btn.collidepoint(mpos)
        m_bg = BaseWidget.blend_color(m_accent, COLOR_CARD_BG, 0.72) if m_hov else COLOR_TRACK_BG
        BaseWidget.draw_rect_filled(surface, mute_btn, m_bg)
        BaseWidget.draw_rect_outline(surface, mute_btn, m_accent if (m_hov or not is_muted) else COLOR_BORDER_SUBTLE, 2)
        BaseWidget.draw_corner_brackets(surface, mute_btn, COLOR_BLANCO_TECNICO if m_hov else m_accent, length=8, thickness=2)
        m_lbl = font_data.render(mute_label, True, COLOR_BLANCO_TECNICO)
        try:
            m_icon = self.asset_manager.get_sprite("icon_audio_off" if is_muted else "icon_audio_on", color=m_accent, scale=(20, 20))
            total_w = 20 + 8 + m_lbl.get_width()
            sx = mute_btn.centerx - total_w // 2
            surface.blit(m_icon, (sx, mute_btn.centery - 10))
            surface.blit(m_lbl, (sx + 28, mute_btn.centery - m_lbl.get_height() // 2))
        except Exception:
            surface.blit(m_lbl, m_lbl.get_rect(center=mute_btn.center))

    def _get_roles(self, ship_color: Optional[Tuple[int, int, int]]) -> dict:
        """Devuelve la fila de PALETTE_ROLES (§7.2) correspondiente al color primario."""
        if ship_color == (255, 90, 31):
            return PALETTE_ROLES[ShipColor.ORANGE]
        if ship_color == (167, 255, 0):
            return PALETTE_ROLES[ShipColor.GREEN]
        return PALETTE_ROLES[ShipColor.BLUE]

    def render(
        self,
        surface: pygame.Surface,
        session,
        target_pos: Optional[Tuple[float, float]] = None,
        time_s: float = 0.0,
    ) -> None:
        """Método público unificado de renderizado de la simulación completa."""
        player = session.player
        profile = getattr(session, "profile", None)
        active_objects = session.objects
        powerup_active = session.powerup.is_active
        powerup_kind = session.powerup.active_kind.value if session.powerup.active_kind else None
        remaining_powerup_s = session.powerup.remaining_time_s

        raw_model = getattr(profile, "ship_model", None)
        if raw_model is not None:
            model_name = raw_model.value if hasattr(raw_model, "value") else str(raw_model)
        else:
            model_name = getattr(player, "model_name", "Licen-L1")

        raw_color = getattr(profile, "ship_color", None)
        ship_color = self._get_ship_color(raw_color if raw_color is not None else player)
        self.ship_color = ship_color
        roles = self._get_roles(ship_color)

        self._render_left_panel(
            surface,
            player,
            active_objects,
            projectiles=session.projectiles,
            target_pos=target_pos,
            time_s=time_s,
            model_name=model_name,
            ship_color=ship_color,
            roles=roles,
        )

        self._render_right_panel(
            surface,
            player,
            active_objects,
            powerup_active=powerup_active,
            powerup_kind=powerup_kind,
            remaining_powerup_s=remaining_powerup_s,
            model_name=model_name,
            time_s=time_s,
            ship_color=ship_color,
            roles=roles,
        )

    def _get_ship_color(self, source: object) -> Tuple[int, int, int]:
        """Convierte ShipColor, nombre de color o PlayerState a tupla RGB."""
        color_map: dict[str, Tuple[int, int, int]] = {
            "orange": (255, 90, 31),
            "green": (167, 255, 0),
            "blue": (22, 120, 200),
        }
        if isinstance(source, tuple) and len(source) == 3:
            return source
        if hasattr(source, "value"):
            return color_map.get(str(source.value).lower(), (22, 120, 200))
        if isinstance(source, str):
            return color_map.get(source.lower(), (22, 120, 200))
        if hasattr(source, "ship_color"):
            return self._get_ship_color(getattr(source, "ship_color"))
        return self.ship_color if isinstance(self.ship_color, tuple) else color_map["blue"]