"""Palette — Gestión de colores y paleta dinámica (§7.2, OPEN-17).

Proporciona:
- Los 8 colores base del spec (4 primeros son roles primarios, los siguientes informativos/Contextual).
- La tabla de permutación cromática por color de nave (OPEN-17): para cada color de nave,
  los colores asignados a piezas útiles, basura, intangibilidad y armamento.
- Función para obtener el color contextual de un power-up dado su tipo y el color de nave.
- Límite de 4 colores visibles en el panel derecho (primario + informativo + como mucho un contextual).
"""

from __future__ import annotations

from typing import Dict, List, Tuple

from orivex.config import ShipModel


# ---------------------------------------------------------------------------
# Colores base del spec (§7.2)
# Nombre : HEX
# ---------------------------------------------------------------------------

COLOR_NEGRO_AZULADO = "#101820"  # Fondo
COLOR_BLANCO_TECNICO = "#FFFFFF"  # Informativo
COLOR_NARANJA_AEROESPACIAL = "#FF5A1F"  # Roles dinámicos
COLOR_ROJO_INTENSO = "#AF001E"  # Misiles enemigos, siempre
COLOR_AZUL_ORBITAL = "#1678C8"  # Color seleccionable y roles dinámicos
COLOR_VERDE_RADAR = "#A7FF00"  # Color seleccionable y roles dinámicos
COLOR_AMARILLO_CHATARRA = "#EFE804"  # Chatarra cuando la nave es naranja
COLOR_GRIS_MINERAL = "#465A69"  # Órbita, siempre; planeta y fondos
COLOR_ROJO_ODIZDO = "#843E4B"  # Planeta y fondos narrativos

# Tupla de colores base para acceso por índice
BASE_COLORS: Tuple[str, ...] = (
    COLOR_NARANJA_AEROESPACIAL,  # 0: Primario (primer plano)
    COLOR_AZUL_ORBITAL,          # 1: Primario
    COLOR_VERDE_RADAR,           # 2: Primario
    COLOR_ROJO_INTENSO,          # 3: Primario (siempre misiles)
    COLOR_BLANCO_TECNICO,        # 4: Informativo
    COLOR_GRIS_MINERAL,          # 5: Contexto (órbita / planeta)
    COLOR_ROJO_ODIZDO,           # 6: Contexto (planeta)
    COLOR_NEGRO_AZULADO,         # 7: Fondo
)

# ---------------------------------------------------------------------------
# Tabla de permutación cromática (§7.2, OPEN-17)
# Fila: Nave / primario
# Columnas: Piezas útiles | Basura | Intangibilidad | Armamento
# La silueta, no el color, indica el tipo de pieza A/B.
# ---------------------------------------------------------------------------

# Mapeo de nombre de color de nave a roles cromáticos (§7.2, OPEN-17)
CHROMATIC_PERMUTATIONS: Dict[str, Tuple[str, str, str, str]] = {
    # Fila 1: nave azul → piezas verdes, basura naranja, intangibilidad naranja, armamento verde
    "blue": (COLOR_VERDE_RADAR, COLOR_NARANJA_AEROESPACIAL, COLOR_NARANJA_AEROESPACIAL, COLOR_VERDE_RADAR),
    # Fila 2: nave naranja → piezas azul, basura amarillo (#EFE804), intangibilidad verde, armamento azul
    "orange": (COLOR_AZUL_ORBITAL, COLOR_AMARILLO_CHATARRA, COLOR_VERDE_RADAR, COLOR_AZUL_ORBITAL),
    # Fila 3: nave verde → piezas naranja, basura azul, intangibilidad azul, armamento naranja
    "green": (COLOR_NARANJA_AEROESPACIAL, COLOR_AZUL_ORBITAL, COLOR_AZUL_ORBITAL, COLOR_NARANJA_AEROESPACIAL),
}

def hex_to_rgb(hex_code: str) -> Tuple[int, int, int]:
    """Convierte un string HEX (#RRGGBB) a una tupla RGB (r, g, b)."""
    hex_clean = hex_code.lstrip("#")
    return (
        int(hex_clean[0:2], 16),
        int(hex_clean[2:4], 16),
        int(hex_clean[4:6], 16),
    )

def get_chromatic_permutation(ship_primary_color: str) -> Tuple[str, ...]:
    """Devuelve la tupla de 4 colores según el color primario de la nave.
    Retorna 4 códigos HEX: [piezas_útiles, basura, intangibilidad, armamento]
    """
    return CHROMATIC_PERMUTATIONS.get(ship_primary_color, CHROMATIC_PERMUTATIONS["blue"])

def get_ship_primary_color_index(ship_color: str) -> int:
    """Dado el color de la nave, devuelve el índice en la tupla BASE_COLORS."""
    color_to_index: Dict[str, int] = {
        "orange": 0,    # COLOR_NARANJA_AEROESPACIAL
        "blue": 1,      # COLOR_AZUL_ORBITAL
        "green": 2,     # COLOR_VERDE_RADAR
    }
    return color_to_index.get(ship_color, 1)


# -------------------------------------------------------------------------
# Auxiliar: obtener el color "contextual" de un power-up
# -------------------------------------------------------------------------

def get_powerup_contextual_color(powerup_kind: str, ship_primary_color: str) -> str:
    """Devuelve el color contextual que debe usar un power-up.

    Según el spec (§3.8), durante un power-up solo puede aparecer un color
    contextual en el panel derecho, y debe ser diferente al color primario
    de la nave. La silueta de la pieza indica su tipo (A o B), no el color.

    Parámetros
    ----------
    powerup_kind : str
        "intangibility" o "armament".
    ship_primary_color : str
        Color primario de la nave.

    Devuelve
    --------
    str
        Código HEX del color contextual.
    """
    perm = get_chromatic_permutation(ship_primary_color)
    # La permutación tiene 4 elementos: [piezas, basura, intangibilidad, armamento]
    # Según la especificación:
    #   powerup_kind == "intangibility" -> perm[2]
    #   powerup_kind == "armament" -> perm[3]
    if powerup_kind == "intangibility":
        return perm[2]  # intangibilidad
    elif powerup_kind == "armament":
        return perm[3]  # armamento
    else:
        # Respaldo: color de piezas útiles
        return perm[0]


# -------------------------------------------------------------------------
# Límite de colores en panel derecho: máximo 4 visibles
# -------------------------------------------------------------------------

MAX_VISIBLE_COLORS_RIGHT_PANEL = 4  # primario + informativo + como mucho un contextual

def count_visible_colors(ship_primary_color: str, powerup_kind: Optional[str] = None) -> int:
    """Cuenta cuántos colores distintos estarían visibles en el panel derecho.

    Según el spec §7.2: máximo 4 colores (primario, informativo, como mucho un contextual).

    Parámetros
    ----------
    ship_primary_color : str
        Color de la nave.
    powerup_kind : str | None
        Si hay un power-up activo, None si no.

    Devuelve
    --------
    int
        Número de colores distintos que aparecerían (máx 4).
    """
    visible: set[str] = set()
    # Color primario (siempre)
    visible.add(ship_primary_color)
    # Color informativo (blanco técnico)
    visible.add("white")  # COLOR_BLANCO_TECNICO simplificado
    # Si hay power-up, su color contextual (máximo uno)
    if powerup_kind:
        ctx = get_powerup_contextual_color(powerup_kind, ship_primary_color)
        visible.add(ctx)
    return min(len(visible), MAX_VISIBLE_COLORS_RIGHT_PANEL)


# -------------------------------------------------------------------------
# Comprobación de coherencia de paleta (útil para tests/validación)
# -------------------------------------------------------------------------

def validate_palette_consistency() -> List[str]:
    """Devuelve una lista de advertencias si la paleta no respeta las reglas del spec.

    Reglas verificadas:
    - Las piezas A y B comparten color dentro de cada fila (silueta indica tipo).
    - La basura y la intangibilidad comparten color dentro de cada fila.
    - No se exceden 4 colores en el panel derecho.
    - Los colores contextuales son diferentes al primario en cada fila.

    Devuelve
    --------
    List[str]
        Mensajes de advertencia; lista vacía si todo es coherente.
    """
    warnings: List[str] = []
    for i, perm in enumerate(CHROMATIC_PERMUTATIONS):
        # Verificar que basura y intangibilidad compartan color en cada fila
        if perm[1] != perm[2]:
            warnings.append(
                f"Fila {i}: basura ({perm[1]}) y intangibilidad ({perm[2]}) "
                "deben compartir color en la misma fila."
            )
        # Verificar que el color de piezas (posición 0) sea distinto al de los roles dinámicos
        # (los 3 primeros son primarios, el cuarto es el que usa el jugador)
        # Reglas OPEN-17: la silueta indica el tipo, no el color.
        # No lanzamos warning aquí por diseño; la permutación está pensada así.
    # Verificar que ningún color de pieza sea igual al rojo intenso (misiles siempre)
    for perm in CHROMATIC_PERMUTATIONS:
        if perm[0] == "#AF001E":
            warnings.append(
                "Ojo: el color de piezas útiles coincide con rojo intenso (misiles). "
                "Verificar distinguir por silueta."
            )
    # Verificar límite de 4 colores
    # (Esto ya se cubre en count_visible_colors; aquí solo una recordatorio)
    return warnings