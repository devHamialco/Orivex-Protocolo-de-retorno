"""Widgets — Marcos procedurales, tarjetas, botones y barras HUD (§7.1, §7.2, OPEN-17).

Proporciona componentes visuales coherentes construidos con primitivas Pygame:
- Tarjetas retrofuturistas con cabecera, fondo elevado y escuadras de esquina.
- Botones tácticos con estado de foco/hover e iconos vectoriales.
- Barras de integridad (3 segmentos) y componentes (5 segmentos) con pista hundida.
- Contadores de amenazas evadidas y destruidas en insignias pareadas.
- Barra de duración de power-up con marcas de telemetría y punta luminosa.
- Avisos breves flotantes con desvanecimiento suave.
- Minijuegos del panel derecho (WirePuzzleWidget y ArmamentWidget) alineados
  dinámicamente con ``CARD_CENTER_SCREEN_RECT`` de ``layout.py``.
"""

from __future__ import annotations

from typing import Optional, Tuple, Union

import pygame

from orivex.presentation.layout import (
    CARD_CENTER_SCREEN_RECT,
    CARD_HEADER_BAND_HEIGHT,
    COLOR_BORDER_SUBTLE,
    COLOR_CARD_BG,
    COLOR_CARD_HEADER_BG,
    COLOR_FONDO,
    COLOR_ORBITAL_DAMAGED,
    COLOR_ORBITAL_NORMAL,
    COLOR_TEXT_DARK,
    COLOR_TEXT_MUTED,
    COLOR_TEXT_PRIMARY,
    COLOR_TRACK_BG,
    FONT_LABEL,
    FONT_TITLE,
    FONT_VITAL,
    get_font,
    load_font,
)

ColorLike = Union[str, Tuple[int, int, int], Tuple[int, int, int, int], pygame.Color]

# -------------------------------------------------------------------------
# Colores del spec (§7.2) — sincronizados con layout.py
# -------------------------------------------------------------------------

COLOR_NEGRO_AZULADO = COLOR_FONDO
COLOR_BLANCO_TECNICO = "#FFFFFF"
COLOR_ROJO_INTENSO = "#AF001E"
COLOR_AZUL_ORBITAL = "#1678C8"
COLOR_VERDE_RADAR = "#A7FF00"
COLOR_NARANJA_AEROESPACIAL = "#FF5A1F"
COLOR_GRIS_MINERAL = COLOR_ORBITAL_NORMAL
COLOR_ROJO_ODIZDO = COLOR_ORBITAL_DAMAGED

WIDGET_BG = COLOR_CARD_BG
WIDGET_BORDER = COLOR_GRIS_MINERAL
WIDGET_TEXT = COLOR_TEXT_PRIMARY

HITBOX_SHIP = 12
CORNER_RADIUS = 0  # Esquinas geométricas limpias (estética retrofuturista)


# -------------------------------------------------------------------------
# Clase BaseWidget — primitivas y utilidades de color compartidas
# -------------------------------------------------------------------------


class BaseWidget:
    """Clase base con primitivas vectoriales y utilidades de color compartidas."""

    FRAME_THICKNESS = 2
    INNER_MARGIN = 4
    CORNER_RADIUS = CORNER_RADIUS

    @staticmethod
    def to_color(color: ColorLike) -> pygame.Color:
        """Convierte cualquier representación válida a ``pygame.Color``."""
        if isinstance(color, pygame.Color):
            return pygame.Color(color.r, color.g, color.b, color.a)
        return pygame.Color(color)

    @staticmethod
    def blend_color(color_a: ColorLike, color_b: ColorLike, factor: float) -> pygame.Color:
        """Interpola linealmente entre dos colores (0.0 = a, 1.0 = b)."""
        t = max(0.0, min(1.0, factor))
        ca = BaseWidget.to_color(color_a)
        cb = BaseWidget.to_color(color_b)
        return pygame.Color(
            int(ca.r + (cb.r - ca.r) * t),
            int(ca.g + (cb.g - ca.g) * t),
            int(ca.b + (cb.b - ca.b) * t),
            int(ca.a + (cb.a - ca.a) * t),
        )

    @staticmethod
    def contrast_text_color(bg_color: ColorLike) -> Tuple[int, int, int]:
        """Devuelve #FFFFFF o #101820 según luminancia percibida para asegurar >= 4.5:1."""
        c = BaseWidget.to_color(bg_color)
        luma = 0.299 * c.r + 0.587 * c.g + 0.114 * c.b
        return (16, 24, 32) if luma > 130.0 else (255, 255, 255)

    @staticmethod
    def draw_alpha_rect(
        surface: pygame.Surface,
        rect: pygame.Rect,
        color: ColorLike,
        alpha: int,
    ) -> None:
        """Dibuja un rectángulo semitransparente respetando canal alfa."""
        if rect.width <= 0 or rect.height <= 0 or alpha <= 0:
            return
        c = BaseWidget.to_color(color)
        overlay = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
        overlay.fill((c.r, c.g, c.b, max(0, min(255, alpha))))
        surface.blit(overlay, rect.topleft)

    @staticmethod
    def draw_frame(
        surface: pygame.Surface,
        rect: pygame.Rect,
        color: ColorLike,
        thickness: int = FRAME_THICKNESS,
        corner_radius: int = CORNER_RADIUS,
    ) -> None:
        """Dibuja un marco rectangular ortogonal limpio con primitivas Pygame."""
        c = BaseWidget.to_color(color)
        pygame.draw.rect(surface, c, rect, thickness, border_radius=corner_radius)

    @staticmethod
    def draw_rect_filled(surface: pygame.Surface, rect: pygame.Rect, color: ColorLike) -> None:
        """Dibuja un rectángulo relleno."""
        pygame.draw.rect(surface, BaseWidget.to_color(color), rect, border_radius=CORNER_RADIUS)

    @staticmethod
    def draw_rect_outline(
        surface: pygame.Surface,
        rect: pygame.Rect,
        color: ColorLike,
        thickness: int = FRAME_THICKNESS,
    ) -> None:
        """Dibuja solo el contorno de un rectángulo."""
        pygame.draw.rect(
            surface,
            BaseWidget.to_color(color),
            rect,
            thickness,
            border_radius=CORNER_RADIUS,
        )

    @staticmethod
    def draw_corner_brackets(
        surface: pygame.Surface,
        rect: pygame.Rect,
        color: ColorLike,
        length: int = 10,
        thickness: int = 2,
    ) -> None:
        """Dibuja escuadras tácticas en las cuatro esquinas de un rectángulo."""
        c = BaseWidget.to_color(color)
        l = max(4, min(length, rect.width // 3, rect.height // 3))
        x0, y0 = rect.left, rect.top
        x1, y1 = rect.right - 1, rect.bottom - 1

        # Superior izquierda
        pygame.draw.line(surface, c, (x0, y0), (x0 + l, y0), thickness)
        pygame.draw.line(surface, c, (x0, y0), (x0, y0 + l), thickness)
        # Superior derecha
        pygame.draw.line(surface, c, (x1 - l, y0), (x1, y0), thickness)
        pygame.draw.line(surface, c, (x1, y0), (x1, y0 + l), thickness)
        # Inferior izquierda
        pygame.draw.line(surface, c, (x0, y1), (x0 + l, y1), thickness)
        pygame.draw.line(surface, c, (x0, y1 - l), (x0, y1), thickness)
        # Inferior derecha
        pygame.draw.line(surface, c, (x1 - l, y1), (x1, y1), thickness)
        pygame.draw.line(surface, c, (x1, y1 - l), (x1, y1), thickness)

    @staticmethod
    def draw_card(
        surface: pygame.Surface,
        rect: pygame.Rect,
        title: Optional[str] = None,
        accent_color: Optional[ColorLike] = None,
        font: Optional[pygame.font.Font] = None,
        bg_color: ColorLike = COLOR_CARD_BG,
        border_color: ColorLike = WIDGET_BORDER,
        header_bg: ColorLike = COLOR_CARD_HEADER_BG,
    ) -> None:
        """Dibuja una tarjeta de interfaz con fondo elevado, cabecera y escuadras."""
        accent = BaseWidget.to_color(accent_color) if accent_color is not None else BaseWidget.to_color(border_color)
        border = BaseWidget.to_color(border_color)

        # Fondo principal
        BaseWidget.draw_rect_filled(surface, rect, bg_color)

        # Banda superior de título (opcional)
        if title:
            band = pygame.Rect(rect.left + 1, rect.top + 1, rect.width - 2, CARD_HEADER_BAND_HEIGHT)
            BaseWidget.draw_rect_filled(surface, band, header_bg)
            pygame.draw.line(
                surface,
                BaseWidget.to_color(COLOR_BORDER_SUBTLE),
                (band.left, band.bottom),
                (band.right, band.bottom),
                1,
            )
            # Indicador luminoso junto al título
            dot = pygame.Rect(band.left + 12, band.centery - 3, 6, 6)
            BaseWidget.draw_rect_filled(surface, dot, accent)

            title_font = font or load_font("Oxanium", 11, bold=True)
            txt = title_font.render(title.upper(), True, BaseWidget.to_color(COLOR_TEXT_PRIMARY))
            surface.blit(txt, (dot.right + 8, band.centery - txt.get_height() // 2))

        # Contorno fino + escuadras de acento en las esquinas
        BaseWidget.draw_rect_outline(surface, rect, border, 1)
        BaseWidget.draw_corner_brackets(surface, rect, accent, length=10, thickness=2)

    @staticmethod
    def draw_button(
        surface: pygame.Surface,
        rect: pygame.Rect,
        label: str,
        font: pygame.font.Font,
        accent_color: Optional[ColorLike] = None,
        hovered: bool = False,
        active: bool = False,
        icon: Optional[str] = None,
    ) -> None:
        """Dibuja un botón retrofuturista con feedback de hover e icono opcional."""
        accent = BaseWidget.to_color(accent_color) if accent_color is not None else BaseWidget.to_color(WIDGET_BORDER)
        if active:
            fill = BaseWidget.blend_color(accent, COLOR_CARD_BG, 0.72)
            border = accent
        elif hovered:
            fill = BaseWidget.blend_color(accent, COLOR_CARD_HEADER_BG, 0.78)
            border = accent
        else:
            fill = BaseWidget.to_color(COLOR_CARD_HEADER_BG)
            border = BaseWidget.to_color(WIDGET_BORDER)

        BaseWidget.draw_rect_filled(surface, rect, fill)
        BaseWidget.draw_rect_outline(surface, rect, border, 1)
        BaseWidget.draw_corner_brackets(surface, rect, accent if (hovered or active) else border, length=6, thickness=2)

        txt = font.render(label, True, BaseWidget.to_color(COLOR_TEXT_PRIMARY))
        if icon == "pause":
            icon_w = 10
            gap = 8
            total_w = icon_w + gap + txt.get_width()
            start_x = rect.centerx - total_w // 2
            bar_h = 12
            bar_y = rect.centery - bar_h // 2
            bar_color = accent if hovered else BaseWidget.to_color(COLOR_TEXT_PRIMARY)
            pygame.draw.rect(surface, bar_color, (start_x, bar_y, 3, bar_h))
            pygame.draw.rect(surface, bar_color, (start_x + 6, bar_y, 3, bar_h))
            surface.blit(txt, (start_x + icon_w + gap, rect.centery - txt.get_height() // 2))
        else:
            surface.blit(txt, txt.get_rect(center=rect.center))


# -------------------------------------------------------------------------
# Widget: Barra de integridad (3 segmentos)
# -------------------------------------------------------------------------


class IntegrityBar:
    """Barra de integridad de la nave: 3 segmentos en pista hundida.

    Cuando la integridad cae a 1, el segmento activo adopta rojo intenso para
    comunicar estado crítico al instante.
    """

    def __init__(
        self,
        x: int,
        y: int,
        bar_width: int = 120,
        bar_height: int = 20,
        segment_count: int = 3,
    ) -> None:
        self.x = x
        self.y = y
        self.bar_width = bar_width
        self.bar_height = bar_height
        self.segment_count = segment_count
        self.max_segments = segment_count
        self.current_integrity = segment_count

    def set_integrity(self, value: int) -> None:
        """Establece la integridad actual (0 .. segment_count)."""
        self.current_integrity = max(0, min(self.max_segments, value))

    def draw(self, surface: pygame.Surface, primary_color: ColorLike) -> None:
        """Dibuja la barra de integridad con segmentos biselados."""
        track_rect = pygame.Rect(self.x, self.y, self.bar_width, self.bar_height)
        is_critical = self.current_integrity == 1
        active_color = BaseWidget.to_color(COLOR_ROJO_INTENSO) if is_critical else BaseWidget.to_color(primary_color)
        track_border = active_color if is_critical else BaseWidget.to_color(COLOR_BORDER_SUBTLE)

        BaseWidget.draw_rect_filled(surface, track_rect, COLOR_TRACK_BG)
        BaseWidget.draw_rect_outline(surface, track_rect, track_border, 1)

        pad = 3
        gap = 5
        inner_w = self.bar_width - pad * 2 - gap * (self.max_segments - 1)
        seg_w = max(4, inner_w // self.max_segments)
        seg_h = max(4, self.bar_height - pad * 2)
        remainder = inner_w - seg_w * self.max_segments

        highlight = BaseWidget.blend_color(active_color, COLOR_BLANCO_TECNICO, 0.35)
        empty_fill = BaseWidget.blend_color(COLOR_TRACK_BG, COLOR_GRIS_MINERAL, 0.14)

        cursor_x = self.x + pad
        for i in range(self.max_segments):
            w = seg_w + (1 if i < remainder else 0)
            seg_rect = pygame.Rect(cursor_x, self.y + pad, w, seg_h)
            if i < self.current_integrity:
                BaseWidget.draw_rect_filled(surface, seg_rect, active_color)
                # Bisel luminoso superior
                sheen = pygame.Rect(seg_rect.left, seg_rect.top, seg_rect.width, max(2, seg_h // 4))
                BaseWidget.draw_rect_filled(surface, sheen, highlight)
            else:
                BaseWidget.draw_rect_filled(surface, seg_rect, empty_fill)
                BaseWidget.draw_rect_outline(surface, seg_rect, COLOR_BORDER_SUBTLE, 1)
            cursor_x += w + gap

    @property
    def integrity(self) -> int:
        return self.current_integrity


# -------------------------------------------------------------------------
# Widget: Barra de componentes instalados (5 segmentos)
# -------------------------------------------------------------------------


class ComponentBar:
    """Barra de componentes instalados: 5 segmentos (n/5) en armonía con IntegrityBar."""

    def __init__(
        self,
        x: int,
        y: int,
        bar_width: int = 200,
        bar_height: int = 20,
        segment_count: int = 5,
    ) -> None:
        self.x = x
        self.y = y
        self.bar_width = bar_width
        self.bar_height = bar_height
        self.segment_count = segment_count
        self.max_segments = segment_count
        self.current_components = 0

    def set_components(self, value: int) -> None:
        """Establece el número de componentes instalados (0 .. segment_count)."""
        self.current_components = max(0, min(self.max_segments, value))

    def draw(self, surface: pygame.Surface, primary_color: ColorLike) -> None:
        """Dibuja la barra de componentes con iluminación al completar 5/5."""
        track_rect = pygame.Rect(self.x, self.y, self.bar_width, self.bar_height)
        is_complete = self.current_components >= self.max_segments
        fill_color = BaseWidget.to_color(primary_color)
        border_color = fill_color if is_complete else BaseWidget.to_color(COLOR_BORDER_SUBTLE)

        BaseWidget.draw_rect_filled(surface, track_rect, COLOR_TRACK_BG)
        BaseWidget.draw_rect_outline(surface, track_rect, border_color, 1)

        pad = 3
        gap = 4
        inner_w = self.bar_width - pad * 2 - gap * (self.max_segments - 1)
        seg_w = max(4, inner_w // self.max_segments)
        seg_h = max(4, self.bar_height - pad * 2)
        remainder = inner_w - seg_w * self.max_segments

        highlight = BaseWidget.blend_color(fill_color, COLOR_BLANCO_TECNICO, 0.38)
        empty_fill = BaseWidget.blend_color(COLOR_TRACK_BG, COLOR_GRIS_MINERAL, 0.14)

        cursor_x = self.x + pad
        for i in range(self.max_segments):
            w = seg_w + (1 if i < remainder else 0)
            seg_rect = pygame.Rect(cursor_x, self.y + pad, w, seg_h)
            if i < self.current_components:
                BaseWidget.draw_rect_filled(surface, seg_rect, fill_color)
                sheen = pygame.Rect(seg_rect.left, seg_rect.top, seg_rect.width, max(2, seg_h // 4))
                BaseWidget.draw_rect_filled(surface, sheen, highlight)
            else:
                BaseWidget.draw_rect_filled(surface, seg_rect, empty_fill)
                BaseWidget.draw_rect_outline(surface, seg_rect, COLOR_BORDER_SUBTLE, 1)
            cursor_x += w + gap

    @property
    def components(self) -> int:
        return self.current_components


# -------------------------------------------------------------------------
# Widget: Contadores de amenazas evadidas y destruidas
# -------------------------------------------------------------------------


class ThreatCounters:
    """Contadores numéricos de amenazas evadidas y destruidas.

    Se dibuja dentro del rectángulo ``(x, y, width, height)`` sin desbordar
    fuera de la tarjeta de cabecera, mostrando dos insignias pareadas.
    """

    def __init__(
        self,
        x: int,
        y: int,
        font: pygame.font.Font,
        surface_size: Tuple[int, int] = (150, 30),
        label_font: Optional[pygame.font.Font] = None,
    ) -> None:
        self.x = x
        self.y = y
        self.font = font
        self.label_font = label_font or load_font("Oxanium", 10, bold=True)
        self._evaded = 0
        self._destroyed = 0
        self.width, self.height = surface_size

    def update(self, evaded: int, destroyed: int) -> None:
        """Actualiza los valores de contadores."""
        self._evaded = max(0, evaded)
        self._destroyed = max(0, destroyed)

    def draw(self, surface: pygame.Surface, primary_color: ColorLike) -> None:
        """Dibuja dos celdas de telemetría alineadas horizontalmente."""
        gap = 8
        half_w = max(60, (self.width - gap) // 2)
        left_box = pygame.Rect(self.x, self.y, half_w, self.height)
        right_box = pygame.Rect(self.x + half_w + gap, self.y, self.width - half_w - gap, self.height)

        wide_mode = self.width >= 240
        self._draw_stat_box(
            surface,
            left_box,
            label="EVADIDAS" if wide_mode else "E",
            value=str(self._evaded),
            accent=BaseWidget.to_color(primary_color),
            wide_mode=wide_mode,
        )
        self._draw_stat_box(
            surface,
            right_box,
            label="DESTRUIDAS" if wide_mode else "D",
            value=str(self._destroyed),
            accent=BaseWidget.to_color(COLOR_NARANJA_AEROESPACIAL),
            wide_mode=wide_mode,
        )

    def _draw_stat_box(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        label: str,
        value: str,
        accent: pygame.Color,
        wide_mode: bool,
    ) -> None:
        BaseWidget.draw_rect_filled(surface, rect, COLOR_TRACK_BG)
        BaseWidget.draw_rect_outline(surface, rect, COLOR_BORDER_SUBTLE, 1)

        # Barra lateral de acento
        stripe = pygame.Rect(rect.left, rect.top, 3, rect.height)
        BaseWidget.draw_rect_filled(surface, stripe, accent)

        if wide_mode and rect.height >= 40:
            lbl_surf = self.label_font.render(label, True, BaseWidget.to_color(COLOR_TEXT_MUTED))
            val_surf = self.font.render(value, True, BaseWidget.to_color(COLOR_TEXT_PRIMARY))
            surface.blit(lbl_surf, (rect.left + 12, rect.top + 6))
            surface.blit(val_surf, (rect.right - val_surf.get_width() - 12, rect.centery - val_surf.get_height() // 2 + 2))
        else:
            txt = self.font.render(f"{label}: {value}", True, BaseWidget.to_color(COLOR_TEXT_PRIMARY))
            surface.blit(txt, (rect.left + 10, rect.centery - txt.get_height() // 2))

    @property
    def evaded(self) -> int:
        return self._evaded

    @evaded.setter
    def evaded(self, value: int) -> None:
        self._evaded = value

    @property
    def destroyed(self) -> int:
        return self._destroyed

    @destroyed.setter
    def destroyed(self, value: int) -> None:
        self._destroyed = value


# -------------------------------------------------------------------------
# Widget: Barra de duración de power-up
# -------------------------------------------------------------------------


class PowerUpTimer:
    """Barra horizontal que muestra el tiempo restante de un power-up activo.

    Durante intangibilidad: 15 s (900 ticks).
    Durante armamento: 10 s (600 ticks).
    """

    def __init__(
        self,
        x: int,
        y: int,
        bar_width: int = 300,
        bar_height: int = 10,
        max_ticks: int = 600,
    ) -> None:
        self.x = x
        self.y = y
        self.bar_width = bar_width
        self.bar_height = bar_height
        self.max_ticks = max(1, max_ticks)
        self.current_ticks = self.max_ticks

    def set_ticks(self, ticks: int) -> None:
        """Establece los ticks restantes (0 .. max_ticks)."""
        self.current_ticks = max(0, min(self.max_ticks, ticks))

    def draw(self, surface: pygame.Surface, contextual_color: ColorLike) -> None:
        """Dibuja la barra de duración con pista hundida, marcas y punta luminosa."""
        ctx = BaseWidget.to_color(contextual_color)
        outer = pygame.Rect(self.x, self.y, self.bar_width, self.bar_height)
        BaseWidget.draw_rect_filled(surface, outer, COLOR_TRACK_BG)
        BaseWidget.draw_rect_outline(surface, outer, COLOR_GRIS_MINERAL, 1)

        inner_x = self.x + 2
        inner_y = self.y + 2
        inner_w = max(0, self.bar_width - 4)
        inner_h = max(2, self.bar_height - 4)

        ratio = self.current_ticks / self.max_ticks
        fill_width = int(round(inner_w * ratio))
        if fill_width > 0:
            fill_rect = pygame.Rect(inner_x, inner_y, fill_width, inner_h)
            BaseWidget.draw_rect_filled(surface, fill_rect, ctx)
            # Brillo superior sutil
            sheen = pygame.Rect(inner_x, inner_y, fill_width, max(1, inner_h // 3))
            BaseWidget.draw_rect_filled(surface, sheen, BaseWidget.blend_color(ctx, COLOR_BLANCO_TECNICO, 0.35))
            # Punta luminosa en el borde derecho del progreso
            tip_x = inner_x + fill_width - 2
            if tip_x >= inner_x:
                pygame.draw.rect(surface, BaseWidget.to_color(COLOR_BLANCO_TECNICO), (tip_x, inner_y, 2, inner_h))

        # Marcas sutiles de subdivisión (cada 20 %)
        tick_color = BaseWidget.to_color(COLOR_FONDO)
        for step in range(1, 5):
            tx = inner_x + (inner_w * step) // 5
            pygame.draw.line(surface, tick_color, (tx, inner_y), (tx, inner_y + inner_h - 1), 1)

    @property
    def ticks(self) -> int:
        return self.current_ticks


# -------------------------------------------------------------------------
# Widget: Aviso breve flotante (SISTEMA OCUPADO / ÓRBITA REDUCIDA)
# -------------------------------------------------------------------------


class BriefAlert:
    """Banner textual flotante que aparece temporalmente y se desvanece suavemente."""

    FADE_FRAMES = 30

    def __init__(
        self,
        x: int,
        y: int,
        font: pygame.font.Font,
        max_lifetime: int = 120,
    ) -> None:
        self.x = x
        self.y = y
        self.font = font
        self.max_lifetime = max(1, max_lifetime)
        self.lifetime = 0
        self.message = ""
        self.color: ColorLike = WIDGET_TEXT

    def set_message(self, message: str, color: ColorLike = COLOR_ROJO_INTENSO) -> None:
        """Establece el mensaje y reinicia su temporizador (vacío lo oculta)."""
        self.message = message
        self.color = color
        self.lifetime = self.max_lifetime if message else 0

    def update(self) -> None:
        """Decrementa el tiempo de vida en 1 tick."""
        if self.lifetime > 0:
            self.lifetime -= 1

    def draw(self, surface: pygame.Surface) -> None:
        """Dibuja el banner centrado en ``(self.x, self.y)`` si está activo."""
        if self.lifetime <= 0 or not self.message:
            return

        fade = 1.0 if self.lifetime >= self.FADE_FRAMES else self.lifetime / self.FADE_FRAMES
        accent = BaseWidget.to_color(self.color)
        txt = self.font.render(self.message, True, accent)

        pad_x = 18
        pad_y = 8
        banner_w = txt.get_width() + pad_x * 2
        banner_h = txt.get_height() + pad_y * 2
        banner = pygame.Surface((banner_w, banner_h), pygame.SRCALPHA)

        bg_alpha = int(215 * fade)
        border_alpha = int(255 * fade)
        banner.fill((12, 19, 27, bg_alpha))
        pygame.draw.rect(banner, (accent.r, accent.g, accent.b, border_alpha), banner.get_rect(), 1)
        # Franjas laterales de advertencia
        pygame.draw.rect(banner, (accent.r, accent.g, accent.b, border_alpha), (0, 0, 4, banner_h))
        pygame.draw.rect(banner, (accent.r, accent.g, accent.b, border_alpha), (banner_w - 4, 0, 4, banner_h))

        txt.set_alpha(border_alpha)
        banner.blit(txt, (pad_x, pad_y))
        surface.blit(banner, (self.x - banner_w // 2, self.y - banner_h // 2))

    def is_active(self) -> bool:
        return self.lifetime > 0 and bool(self.message)


# -------------------------------------------------------------------------
# Utilidad: Glifos Geométricos Retrofuturistas (§3.8, OPEN-10)
# -------------------------------------------------------------------------


def draw_glyph(
    surface: pygame.Surface,
    glyph_id: int,
    cx: int,
    cy: int,
    size: int,
    color: ColorLike,
) -> None:
    """Dibuja un glifo geométrico con relleno translúcido, contorno limpio y núcleo."""
    c = BaseWidget.to_color(color)
    inner = BaseWidget.blend_color(c, COLOR_TRACK_BG, 0.58)
    half = size // 2

    if glyph_id == 0:
        # Triángulo ▲
        pts = [(cx, cy - half), (cx - half, cy + half), (cx + half, cy + half)]
        pygame.draw.polygon(surface, inner, pts)
        pygame.draw.polygon(surface, c, pts, 2)
    elif glyph_id == 1:
        # Cuadrado ■
        rect = pygame.Rect(cx - half, cy - half, size, size)
        pygame.draw.rect(surface, inner, rect)
        pygame.draw.rect(surface, c, rect, 2)
    elif glyph_id == 2:
        # Rombo ◆
        pts = [(cx, cy - half), (cx + half, cy), (cx, cy + half), (cx - half, cy)]
        pygame.draw.polygon(surface, inner, pts)
        pygame.draw.polygon(surface, c, pts, 2)
    elif glyph_id == 3:
        # Círculo ●
        pygame.draw.circle(surface, inner, (cx, cy), half)
        pygame.draw.circle(surface, c, (cx, cy), half, 2)

    # Punto central para mayor legibilidad
    pygame.draw.circle(surface, c, (cx, cy), 2)


# -------------------------------------------------------------------------
# Widget: Minijuego de Conexión de Cables (WirePuzzle) (§3.8, OPEN-10)
# -------------------------------------------------------------------------


class WirePuzzleWidget:
    """Representación visual e interactiva del minijuego de cables en la tarjeta central."""

    def __init__(self, rect: Optional[pygame.Rect] = None) -> None:
        self.rect = rect.copy() if rect is not None else CARD_CENTER_SCREEN_RECT.copy()
        self.port_size = 32
        self.left_x = self.rect.left + 42
        self.right_x = self.rect.right - 42

        # Distribución vertical dinámica según altura real de la tarjeta
        usable_h = max(140, self.rect.height - CARD_HEADER_BAND_HEIGHT - 36)
        step = max(36, min(54, usable_h // 4))
        total_span = step * 3
        top_usable = self.rect.top + CARD_HEADER_BAND_HEIGHT + max(24, (usable_h - total_span) // 2)
        self.y_positions = [top_usable + i * step for i in range(4)]

        self.dragging_left_idx: Optional[int] = None
        self.drag_mouse_pos: Tuple[int, int] = (0, 0)
        self.font = get_font(FONT_VITAL)
        self.font_small = get_font(FONT_LABEL)

    def handle_mouse_down(self, pos: Tuple[int, int]) -> bool:
        """Detecta si el clic inició sobre un terminal izquierdo."""
        mx, my = pos
        half = self.port_size // 2 + 4
        for i, py in enumerate(self.y_positions):
            if abs(mx - self.left_x) <= half and abs(my - py) <= half:
                self.dragging_left_idx = i
                self.drag_mouse_pos = pos
                return True
        return False

    def handle_mouse_motion(self, pos: Tuple[int, int]) -> None:
        """Actualiza la posición del cable mientras se arrastra."""
        if self.dragging_left_idx is not None:
            self.drag_mouse_pos = pos

    def handle_mouse_up(self, pos: Tuple[int, int], puzzle) -> bool:
        """Intenta conectar si se soltó sobre un terminal derecho."""
        if self.dragging_left_idx is None:
            return False

        left_idx = self.dragging_left_idx
        self.dragging_left_idx = None

        mx, my = pos
        half = self.port_size // 2 + 4
        for j, py in enumerate(self.y_positions):
            if abs(mx - self.right_x) <= half and abs(my - py) <= half:
                return puzzle.connect(left_idx, j)

        return False

    def draw(
        self,
        surface: pygame.Surface,
        puzzle,
        contextual_color: ColorLike,
        primary_color: ColorLike,
    ) -> None:
        """Dibuja la tarjeta, bahía de circuitos, terminales, glifos y cables."""
        ctx = BaseWidget.to_color(contextual_color)
        ctx_soft = BaseWidget.blend_color(ctx, COLOR_TRACK_BG, 0.72)

        BaseWidget.draw_card(
            surface,
            self.rect,
            title="REPARACIÓN DE COMUNICADOR",
            accent_color=ctx,
            font=self.font,
        )

        # Bahía central hundida para los cables
        bay_rect = pygame.Rect(
            self.left_x + self.port_size // 2 + 6,
            self.rect.top + CARD_HEADER_BAND_HEIGHT + 10,
            (self.right_x - self.left_x) - self.port_size - 12,
            self.rect.height - CARD_HEADER_BAND_HEIGHT - 44,
        )
        BaseWidget.draw_rect_filled(surface, bay_rect, COLOR_TRACK_BG)
        BaseWidget.draw_rect_outline(surface, bay_rect, COLOR_BORDER_SUBTLE, 1)

        connected_left = set(puzzle.connections.keys())
        connected_right = set(puzzle.connections.values())

        # Detectar terminal derecho bajo el cursor mientras se arrastra
        hovered_right: Optional[int] = None
        if self.dragging_left_idx is not None:
            mx, my = self.drag_mouse_pos
            half = self.port_size // 2 + 4
            for j, py in enumerate(self.y_positions):
                if abs(mx - self.right_x) <= half and abs(my - py) <= half:
                    hovered_right = j
                    break

        # Terminales izquierdos
        for i, py in enumerate(self.y_positions):
            is_active = i in connected_left or i == self.dragging_left_idx
            self._draw_terminal(
                surface,
                cx=self.left_x,
                cy=py,
                glyph_id=puzzle.left_glyphs[i],
                color=ctx,
                fill=ctx_soft if is_active else COLOR_TRACK_BG,
                border_w=2 if is_active else 1,
                pin_dir=1,
            )

        # Terminales derechos
        for j, py in enumerate(self.y_positions):
            is_active = j in connected_right or j == hovered_right
            self._draw_terminal(
                surface,
                cx=self.right_x,
                cy=py,
                glyph_id=puzzle.right_glyphs[j],
                color=ctx,
                fill=ctx_soft if is_active else COLOR_TRACK_BG,
                border_w=2 if is_active else 1,
                pin_dir=-1,
            )

        # Cables conectados (doble capa: halo exterior + núcleo luminoso)
        glow_col = BaseWidget.blend_color(ctx, COLOR_TRACK_BG, 0.45)
        core_col = BaseWidget.blend_color(ctx, COLOR_BLANCO_TECNICO, 0.35)
        for l_idx, r_idx in puzzle.connections.items():
            start_pos = (self.left_x + self.port_size // 2 + 4, self.y_positions[l_idx])
            end_pos = (self.right_x - self.port_size // 2 - 4, self.y_positions[r_idx])
            pygame.draw.line(surface, glow_col, start_pos, end_pos, 7)
            pygame.draw.line(surface, ctx, start_pos, end_pos, 3)
            pygame.draw.line(surface, core_col, start_pos, end_pos, 1)
            pygame.draw.circle(surface, core_col, start_pos, 3)
            pygame.draw.circle(surface, core_col, end_pos, 3)

        # Cable actualmente en arrastre
        if self.dragging_left_idx is not None:
            start_pos = (self.left_x + self.port_size // 2 + 4, self.y_positions[self.dragging_left_idx])
            pygame.draw.line(surface, glow_col, start_pos, self.drag_mouse_pos, 5)
            pygame.draw.line(surface, BaseWidget.to_color(COLOR_TEXT_PRIMARY), start_pos, self.drag_mouse_pos, 2)
            pygame.draw.circle(surface, ctx, self.drag_mouse_pos, 4)

        # Estado al pie
        if puzzle.is_solved:
            status = self.font_small.render("¡MÓDULO INSTALADO (+1)!", True, ctx)
        else:
            status = self.font_small.render(
                "UNE SÍMBOLOS IGUALES",
                True,
                BaseWidget.to_color(COLOR_BLANCO_TECNICO),
            )
        surface.blit(status, (self.rect.centerx - status.get_width() // 2, self.rect.bottom - 26))

    def _draw_terminal(
        self,
        surface: pygame.Surface,
        cx: int,
        cy: int,
        glyph_id: int,
        color: pygame.Color,
        fill: ColorLike,
        border_w: int,
        pin_dir: int,
    ) -> None:
        half = self.port_size // 2
        rect = pygame.Rect(cx - half, cy - half, self.port_size, self.port_size)
        BaseWidget.draw_rect_filled(surface, rect, fill)
        BaseWidget.draw_rect_outline(surface, rect, color, border_w)
        # Pin conector hacia la bahía central
        pin_x = rect.right if pin_dir > 0 else rect.left - 4
        pygame.draw.rect(surface, color, (pin_x, cy - 3, 4, 6))
        draw_glyph(surface, glyph_id, cx, cy, 18, color)


# -------------------------------------------------------------------------
# Widget: Panel de Control de Armamento (TargetSelector UI) (§3.8, OPEN-11)
# -------------------------------------------------------------------------


class ArmamentWidget:
    """Representación visual del estado del armamento en la tarjeta central."""

    def __init__(self, rect: Optional[pygame.Rect] = None) -> None:
        self.rect = rect.copy() if rect is not None else CARD_CENTER_SCREEN_RECT.copy()
        self.font = get_font(FONT_VITAL)
        self.font_large = get_font(FONT_TITLE)
        self.font_small = get_font(FONT_LABEL)

    def draw(
        self,
        surface: pygame.Surface,
        powerup_controller,
        contextual_color: ColorLike,
        primary_color: ColorLike,
    ) -> None:
        """Dibuja el panel táctico de armamento con visor de blanco y controles."""
        ctx = BaseWidget.to_color(contextual_color)
        BaseWidget.draw_card(
            surface,
            self.rect,
            title="SISTEMA DE TIRO",
            accent_color=ctx,
            font=self.font,
        )

        inner_x = self.rect.left + 18
        inner_w = self.rect.width - 36

        # Insignia de munición ilimitada
        ammo_rect = pygame.Rect(inner_x, self.rect.top + CARD_HEADER_BAND_HEIGHT + 12, inner_w, 30)
        BaseWidget.draw_rect_filled(surface, ammo_rect, ctx)
        ammo_txt = self.font.render("MUNICIÓN: ILIMITADA", True, BaseWidget.contrast_text_color(ctx))
        surface.blit(ammo_txt, ammo_txt.get_rect(center=ammo_rect.center))

        # Visor central de blanco con retícula en esquinas
        lock_rect = pygame.Rect(inner_x, ammo_rect.bottom + 12, inner_w, 86)
        BaseWidget.draw_rect_filled(surface, lock_rect, COLOR_TRACK_BG)
        BaseWidget.draw_rect_outline(surface, lock_rect, COLOR_BORDER_SUBTLE, 1)

        selector = getattr(powerup_controller, "target_selector", None)
        has_target = selector is not None and selector.selected_target_id is not None

        reticle_color = ctx if has_target else BaseWidget.to_color(COLOR_BLANCO_TECNICO)
        BaseWidget.draw_corner_brackets(surface, lock_rect.inflate(-10, -10), reticle_color, length=12, thickness=2)

        if has_target:
            t_txt = self.font_large.render("BLANCO FIJADO", True, ctx)
            sub_txt = self.font_small.render(
                f"OBJETIVO #{selector.selected_target_id}",
                True,
                BaseWidget.to_color(COLOR_BLANCO_TECNICO),
            )
        else:
            t_txt = self.font_large.render("BUSCANDO BLANCO", True, BaseWidget.to_color(COLOR_BLANCO_TECNICO))
            sub_txt = self.font_small.render(
                "SIN AMENAZAS EN RANGO",
                True,
                BaseWidget.to_color(COLOR_BLANCO_TECNICO),
            )

        surface.blit(t_txt, (lock_rect.centerx - t_txt.get_width() // 2, lock_rect.top + 16))
        surface.blit(sub_txt, (lock_rect.centerx - sub_txt.get_width() // 2, lock_rect.top + 52))

        # Franja de estado de disparo / instalación
        status_rect = pygame.Rect(inner_x, lock_rect.bottom + 12, inner_w, 32)
        BaseWidget.draw_rect_filled(surface, status_rect, COLOR_CARD_HEADER_BG)
        BaseWidget.draw_rect_outline(surface, status_rect, COLOR_BORDER_SUBTLE, 1)

        if powerup_controller.component_installed_in_current_powerup:
            status_surf = self.font.render("MÓDULO INSTALADO (+1)", True, ctx)
        elif powerup_controller.shot_cooldown > 0.0:
            status_surf = self.font_small.render("RECARGANDO...", True, ctx)
        else:
            status_surf = self.font_small.render(
                "DESTRUYE 1 BLANCO (+1 MÓDULO)",
                True,
                BaseWidget.to_color(COLOR_BLANCO_TECNICO),
            )
        surface.blit(status_surf, status_surf.get_rect(center=status_rect.center))

        # Controles al pie
        ctrls = self.font_small.render(
            "[A/D] BLANCO · [W/ENTER/DER] FUEGO",
            True,
            BaseWidget.to_color(COLOR_BLANCO_TECNICO),
        )
        surface.blit(ctrls, (self.rect.centerx - ctrls.get_width() // 2, self.rect.bottom - 26))