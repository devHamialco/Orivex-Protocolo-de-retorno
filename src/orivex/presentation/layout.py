"""Layout — Geometría, tokens visuales y disposición de la interfaz (§7.1, OPEN-01, OPEN-24).

Define la resolución lógica, dimensiones de paneles, posiciones y tamaños de
las tarjetas del panel derecho, la geometría del escenario orbital y los tokens
de color y tipografía compartidos por ``widgets.py`` y ``hud.py``.

Convenios
---------
- Resolución lógica fija: 1280 × 720 px (16:9).
- Panel izquierdo (escenario orbital): 853 px ancho.
- Panel derecho (panel de control): 427 px ancho.
- Los paneles no son redimensionables en el MVP.
- Todo el contenido se escala enteramente (letterbox entero) — no se admite
  escala no entera en el MVP.
"""

from __future__ import annotations

import math
from typing import Dict, Tuple

import pygame

# -------------------------------------------------------------------------
# Resolución lógica y dimensiones de paneles
# -------------------------------------------------------------------------

SCREEN_LOGICAL_WIDTH = 1280
SCREEN_LOGICAL_HEIGHT = 720

PANEL_LEFT_WIDTH = 853   # ≈ 2/3 de la pantalla (escenario orbital)
PANEL_RIGHT_WIDTH = 427  # ≈ 1/3 de la pantalla (panel de control)
PANEL_DIVIDER_X = PANEL_LEFT_WIDTH

assert PANEL_LEFT_WIDTH + PANEL_RIGHT_WIDTH == SCREEN_LOGICAL_WIDTH, (
    "Los paneles deben sumar el ancho total de la resolución lógica"
)

# -------------------------------------------------------------------------
# Espaciado y métricas alineadas a los recursos HUD (hud_azul/verde/naranja.jpg)
# -------------------------------------------------------------------------

CARD_MARGIN = 12              # Margen exterior estándar
CARD_PADDING = 14             # Margen interior estándar dentro de cada ventana HUD
CARD_HEADER_BAND_HEIGHT = 28  # Altura de la barra superior de título en widgets
CARD_INNER_WIDTH = 362        # Ancho útil de referencia en panel derecho

# Ventana interior del escenario orbital (panel izquierdo del marco HUD)
HUD_LEFT_VIEWPORT_RECT = pygame.Rect(16, 24, 800, 640)

# Coordenadas de pantalla (1280×720) medidas sobre hud_azul/verde/naranja.jpg
CARD_HEADER_SCREEN_RECT = pygame.Rect(884, 18, 358, 106)   # Ventana superior derecha
CARD_CENTER_SCREEN_RECT = pygame.Rect(888, 174, 348, 348)  # Ventana central derecha
CARD_FOOTER_SCREEN_RECT = pygame.Rect(884, 582, 362, 104)  # Ventana inferior derecha

# Versiones relativas al panel derecho (compatibilidad con escenas y helpers)
CARD_HEADER_RECT = CARD_HEADER_SCREEN_RECT.move(-PANEL_LEFT_WIDTH, 0)
CARD_CENTER_RECT = CARD_CENTER_SCREEN_RECT.move(-PANEL_LEFT_WIDTH, 0)
CARD_FOOTER_RECT = CARD_FOOTER_SCREEN_RECT.move(-PANEL_LEFT_WIDTH, 0)


def to_right_panel_screen(rect: pygame.Rect) -> pygame.Rect:
    """Convierte un rectángulo relativo al panel derecho a coordenadas de pantalla.

    Es idempotente: si el rectángulo ya está desplazado al panel derecho
    (``rect.left >= PANEL_LEFT_WIDTH``), se devuelve una copia sin modificar.
    """
    if rect.left >= PANEL_LEFT_WIDTH:
        return rect.copy()
    return rect.move(PANEL_LEFT_WIDTH, 0)


# -------------------------------------------------------------------------
# Geometría del escenario orbital (§3.3, §7.1)
# -------------------------------------------------------------------------

ORBIT_CENTER_X = PANEL_LEFT_WIDTH // 2       # 426
ORBIT_CENTER_Y = SCREEN_LOGICAL_HEIGHT // 2  # 360

PLANET_RADIUS = 130          # Radio del planeta (px)
ORBIT_RADIUS_NORMAL = 265    # Radio orbital nominal ajustado al marco HUD
ORBIT_RADIUS_DAMAGED = 225   # Radio orbital reducido con margen justo de reacción

# Margen adicional sobre la suma de hitboxes para considerar una amenaza evadida
PASS_THRESHOLD_OFFSET = 6

# Ángulo inicial de la nave (−π/2 = posición de las 12 en punto)
INITIAL_ORBIT_ANGLE = -math.pi / 2.0

# Sentido orbital inicial: +1 = horario visual (eje Y crece hacia abajo)
INITIAL_ORBIT_DIRECTION = 1

# -------------------------------------------------------------------------
# Tokens de paleta compartidos (superficies, bordes y tipografía)
# -------------------------------------------------------------------------

# Tokens originales preservados por compatibilidad con escenas existentes
COLOR_ORBITAL_NORMAL = "#465A69"   # Gris mineral: órbita nominal y bordes base
COLOR_ORBITAL_DAMAGED = "#843E4B"  # Rojo oxidado: planeta en estado dañado
COLOR_FONDO = "#101820"            # Negro azulado: fondo espacial base

# Jerarquía tonal extendida para dar profundidad y cohesión a tarjetas y paneles
COLOR_PANEL_BG = "#0B1118"         # Fondo profundo del panel derecho y marco
COLOR_CARD_BG = "#141F2B"          # Superficie elevada de las tarjetas
COLOR_CARD_HEADER_BG = "#1B2A38"   # Banda superior de título de tarjetas
COLOR_TRACK_BG = "#0C131B"         # Fondo hundido para barras, pistas y badges
COLOR_BORDER_SUBTLE = "#263645"    # Divisores internos y rejilla de radar
COLOR_TEXT_PRIMARY = "#FFFFFF"     # Blanco puro (#FFFFFF) para máxima legibilidad
COLOR_TEXT_MUTED = "#FFFFFF"       # Blanco puro (#FFFFFF) — sin textos grises
COLOR_TEXT_DARK = "#101820"        # Texto oscuro sobre insignias luminosas

# -------------------------------------------------------------------------
# Conversión de coordenadas y carga de fuentes
# -------------------------------------------------------------------------


def logical_to_screen(lx: float, ly: float) -> Tuple[float, float]:
    """Convierte coordenadas lógicas (1280×720) a coordenadas de pantalla.

    En el MVP la conversión es directa (1:1); la firma se conserva para futuro
    escalado entero con letterbox.
    """
    return (lx, ly)


def screen_to_logical(sx: float, sy: float) -> Tuple[float, float]:
    """Convierte coordenadas de pantalla a coordenadas lógicas (inversa)."""
    return (sx, sy)


_FONT_FILES: Dict[str, str] = {
    "Oxanium": "fonts/Oxanium.ttf",
    "Press Start 2P": "fonts/PressStart2P-Regular.ttf",
}
_FONT_CACHE: Dict[Tuple[str, int, bool], pygame.font.Font] = {}


def load_font(name: str, size: int, bold: bool = False) -> pygame.font.Font:
    """Carga una fuente empaquetada desde assets/fonts con caché y fallback seguro.

    Aplica un factor de legibilidad (1.35x, tope 64 px) para Oxanium sin
    desbordar tarjetas. Si la fuente o el módulo de rutas no están disponibles,
    recurre a ``SysFont`` o a la fuente integrada de Pygame.
    """
    scaled_size = min(64, max(8, int(round(size * 1.35)))) if name == "Oxanium" else max(8, size)
    key = (name, scaled_size, bold)
    cached = _FONT_CACHE.get(key)
    if cached is not None:
        return cached

    font: pygame.font.Font | None = None
    rel_path = _FONT_FILES.get(name)
    if rel_path is not None:
        try:
            from orivex.paths import resource_path

            font_path = resource_path(rel_path)
            if font_path.is_file():
                font = pygame.font.Font(str(font_path), scaled_size)
                if bold:
                    font.set_bold(True)
        except Exception:  # noqa: BLE001 - fallback seguro si falta el asset o paths
            font = None

    if font is None:
        try:
            font = pygame.font.SysFont(name, scaled_size, bold=bold)
        except Exception:  # noqa: BLE001
            font = pygame.font.Font(None, scaled_size)

    _FONT_CACHE[key] = font
    return font


# Tokens tipográficos unificados (tamaño base Oxanium antes del factor 1.35x)
FONT_DISPLAY = 32   # Titulares de pantalla (pausa, inicio, resultados)
FONT_TITLE = 19     # Cabeceras de tarjeta, contadores principales y botones destacados
FONT_VITAL = 15     # Datos vitales del HUD, etiquetas clave y cuerpo principal
FONT_LABEL = 13     # Botones compactos, controles y pies de tarjeta


def get_font(token_size: int, bold: bool = True) -> pygame.font.Font:
    """Devuelve la fuente Oxanium correspondiente a un token tipográfico."""
    return load_font("Oxanium", token_size, bold=bold)


_HUD_FRAME_FILES: Dict[str, str] = {
    "blue": "hud_azul.jpg",
    "green": "hud_verde.jpg",
    "orange": "hud_naranja.jpg",
}
_HUD_FRAME_CACHE: Dict[str, pygame.Surface | None] = {}


def color_key_from_rgb(rgb: Tuple[int, int, int]) -> str:
    """Mapea el color primario RGB a 'blue', 'green' u 'orange'."""
    if rgb == (167, 255, 0):
        return "green"
    if rgb == (255, 90, 31):
        return "orange"
    return "blue"


def load_hud_frame(color_key: str) -> pygame.Surface | None:
    """Carga, escala a 1280×720 y vuelve transparente el interior negro del marco HUD."""
    key = color_key.lower() if isinstance(color_key, str) else "blue"
    if key not in _HUD_FRAME_FILES:
        key = "blue"
    if key in _HUD_FRAME_CACHE:
        return _HUD_FRAME_CACHE[key]

    frame: pygame.Surface | None = None
    try:
        from orivex.paths import resource_path

        path = resource_path(_HUD_FRAME_FILES[key])
        if path.is_file():
            raw = pygame.image.load(str(path))
            scaled = pygame.transform.scale(raw, (SCREEN_LOGICAL_WIDTH, SCREEN_LOGICAL_HEIGHT))
            dest = pygame.Surface((SCREEN_LOGICAL_WIDTH, SCREEN_LOGICAL_HEIGHT), pygame.SRCALPHA)
            dest.blit(scaled, (0, 0))
            # Convertir el interior negro (y ruido JPEG cercano a negro) a alpha=0
            pygame.transform.threshold(dest, scaled, (0, 0, 0), (26, 26, 26), (0, 0, 0, 0), 1, None, True)
            frame = dest
    except Exception:  # noqa: BLE001
        frame = None

    _HUD_FRAME_CACHE[key] = frame
    return frame


__all__ = [
    "SCREEN_LOGICAL_WIDTH",
    "SCREEN_LOGICAL_HEIGHT",
    "PANEL_LEFT_WIDTH",
    "PANEL_RIGHT_WIDTH",
    "PANEL_DIVIDER_X",
    "CARD_MARGIN",
    "CARD_PADDING",
    "CARD_HEADER_BAND_HEIGHT",
    "CARD_INNER_WIDTH",
    "HUD_LEFT_VIEWPORT_RECT",
    "CARD_HEADER_RECT",
    "CARD_CENTER_RECT",
    "CARD_FOOTER_RECT",
    "CARD_HEADER_SCREEN_RECT",
    "CARD_CENTER_SCREEN_RECT",
    "CARD_FOOTER_SCREEN_RECT",
    "ORBIT_CENTER_X",
    "ORBIT_CENTER_Y",
    "PLANET_RADIUS",
    "ORBIT_RADIUS_NORMAL",
    "ORBIT_RADIUS_DAMAGED",
    "PASS_THRESHOLD_OFFSET",
    "INITIAL_ORBIT_ANGLE",
    "INITIAL_ORBIT_DIRECTION",
    "COLOR_ORBITAL_NORMAL",
    "COLOR_ORBITAL_DAMAGED",
    "COLOR_FONDO",
    "COLOR_PANEL_BG",
    "COLOR_CARD_BG",
    "COLOR_CARD_HEADER_BG",
    "COLOR_TRACK_BG",
    "COLOR_BORDER_SUBTLE",
    "COLOR_TEXT_PRIMARY",
    "COLOR_TEXT_MUTED",
    "COLOR_TEXT_DARK",
    "FONT_DISPLAY",
    "FONT_TITLE",
    "FONT_VITAL",
    "FONT_LABEL",
    "to_right_panel_screen",
    "logical_to_screen",
    "screen_to_logical",
    "load_font",
    "get_font",
    "color_key_from_rgb",
    "load_hud_frame",
]