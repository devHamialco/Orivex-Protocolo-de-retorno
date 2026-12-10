"""Configuración centralizada de ORIVEX según especificación SDD v1.1 y Anexo A.
Toda constante mantiene la indicación explícita de su estado:
[APROBADO], [PROPUESTA] o [PLAYTEST].
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum


# ==========================================
# ENUMS DE DOMINIO Y PRESENTACIÓN
# ==========================================

class ShipModel(str, Enum):
    """Modelos de nave que determinan la dificultad."""
    LICEN_L1 = "Licen-L1"  # [APROBADO] Dificultad baja / menor velocidad
    MAES_M2 = "Maes-M2"    # [APROBADO] Dificultad intermedia
    DOCTO_D3 = "Docto-D3"  # [APROBADO] Dificultad alta / mayor velocidad


class ShipColor(str, Enum):
    """Colores seleccionables para la nave."""
    BLUE = "blue"      # [APROBADO] Azul orbital (#1678C8)
    ORANGE = "orange"  # [APROBADO] Naranja aeroespacial (#FF5A1F)
    GREEN = "green"    # [APROBADO] Verde radar (#A7FF00)


class ObjectType(str, Enum):
    """Tipos de entidades dinámicas en el espacio orbital."""
    MISSILE = "missile"      # [APROBADO] Impacto letal
    DEBRIS = "debris"        # [APROBADO] Impacto de -1 integridad
    PIECE_A = "piece_a"      # [PROPUESTA] Módulo de comunicaciones (Intangibilidad)
    PIECE_B = "piece_b"      # [PROPUESTA] Batería de defensa (Armamento)


class ObjectState(str, Enum):
    """Ciclo de vida exclusivo de un objeto espacial (§3.4, §3.6)."""
    ACTIVO = "activo"
    EVADIDO = "evadido"
    DESTRUIDO = "destruido"
    IMPACTADO = "impactado"
    RECOGIDO = "recogido"
    PERDIDA = "perdida"
    ATRAVESADO = "atravesado"


class PowerUpKind(str, Enum):
    """Tipos de power-up contextuales."""
    INTANGIBILITY = "intangibility"  # [APROBADO] 15 s, inmunidad a daño y puzzle cables
    ARMAMENT = "armament"            # [APROBADO] 10 s, selección y proyectiles


class SessionResult(str, Enum):
    """Resultado final de una sesión de juego."""
    IN_PROGRESS = "in_progress"
    VICTORY = "victory"
    DEFEAT = "defeat"


# ==========================================
# PALETA DE COLORES CROMÁTICA (§7.2) [APROBADO]
# ==========================================

COLOR_BG = (16, 24, 32)          # #101820 Negro azulado (Fondo)
COLOR_WHITE = (255, 255, 255)    # #FFFFFF Blanco técnico (Informativo / neutral)
COLOR_ORANGE = (255, 90, 31)     # #FF5A1F Naranja aeroespacial
COLOR_RED = (175, 0, 30)         # #AF001E Rojo intenso (Misiles enemigos)
COLOR_DEBRIS = (255, 110, 31)    # #FF6E1F Basura espacial
COLOR_BLUE = (22, 120, 200)      # #1678C8 Azul orbital
COLOR_GREEN = (167, 255, 0)      # #A7FF00 Verde radar
COLOR_YELLOW = (239, 232, 4)     # #EFE804 Amarillo alerta (chatarra con nave naranja)
COLOR_GRAY = (70, 90, 105)       # #465A69 Gris mineral (Órbita, planeta)
COLOR_RUST = (132, 62, 75)       # #843E4B Rojo oxidado (Planeta)


# Roles dinámicos por color de nave (§7.2) [PROPUESTA RATIFICADA]
PALETTE_ROLES = {
    ShipColor.BLUE: {
        "primary": COLOR_BLUE,
        "debris": COLOR_ORANGE,
        "piece": COLOR_GREEN,
        "intangibility": COLOR_ORANGE,
        "armament": COLOR_GREEN,
    },
    ShipColor.ORANGE: {
        "primary": COLOR_ORANGE,
        "debris": COLOR_YELLOW,
        "piece": COLOR_BLUE,
        "intangibility": COLOR_GREEN,
        "armament": COLOR_BLUE,
    },
    ShipColor.GREEN: {
        "primary": COLOR_GREEN,
        "debris": COLOR_BLUE,
        "piece": COLOR_ORANGE,
        "intangibility": COLOR_BLUE,
        "armament": COLOR_ORANGE,
    },
}


# ==========================================
# CONSTANTES DE GEOMETRÍA Y PANTALLA (§7.1, Anexo A)
# ==========================================

SCREEN_WIDTH = 1280               # [PROPUESTA] Ancho lógico de ventana
SCREEN_HEIGHT = 720               # [PROPUESTA] Alto lógico de ventana
LEFT_PANEL_WIDTH = 853            # [PROPUESTA] ~2/3 escenario orbital
RIGHT_PANEL_WIDTH = 427           # [PROPUESTA] ~1/3 HUD y minijuegos

PLANET_CENTER_X = 426.0           # [PROPUESTA] Centro orbital x
PLANET_CENTER_Y = 360.0           # [PROPUESTA] Centro orbital y
PLANET_RADIUS = 130.0             # [PROPUESTA] Radio del planeta (px)

ORBIT_RADIUS_NORMAL = 265.0       # [PLAYTEST] Radio órbita base ajustado al marco HUD (px)
ORBIT_RADIUS_DAMAGED = 225.0      # [PLAYTEST] Radio órbita dañada con margen justo de reacción (px)
ORBIT_RADIUS_TRANSITION_S = 0.6   # [PROPUESTA] Duración SmoothStep reducción radio

SPAWN_R0 = 140.0                  # [PROPUESTA] Radio inicial de nacimiento de objetos
CULL_DISTANCE = 570.0             # [PROPUESTA] Distancia para descarte de entidades
PASS_THRESHOLD_MARGIN = 6.0       # [PROPUESTA] Margen para evaluar umbral de cruce


# ==========================================
# REGLAS DEL BUCLE Y SIMULACIÓN (§5.3)
# ==========================================

SIMULATION_HZ = 60                # [PROPUESTA] 60 Hz fijo
SIMULATION_DT = 1.0 / 60.0        # [PROPUESTA] dt constante
MAX_ACCUMULATOR_S = 0.25          # [PROPUESTA] Corte anti-espiral de la muerte


# ==========================================
# HITBOXES Y FÍSICA CIRCULAR (§3.6, Anexo A)
# ==========================================

HITBOX_SHIP = 26.0                # [PLAYTEST] Radio hitbox nave (sprite 64x74)
HITBOX_DEBRIS = 20.0              # [PLAYTEST] Radio hitbox basura (sprite 48x48)
HITBOX_MISSILE = 18.0             # [PLAYTEST] Radio hitbox misil (sprite 64x31)
HITBOX_PIECE = 24.0               # [PLAYTEST] Radio hitbox pieza útil (sprite 52x52)
HITBOX_PROJECTILE = 6.0           # [PROPUESTA] Radio hitbox proyectil del jugador


# ==========================================
# REGLAS DE SESIÓN Y PROGRESIÓN (§3.6, §3.7, §3.8)
# ==========================================

INITIAL_INTEGRITY = 3             # [APROBADO] Integridad máxima / inicial
COMPONENTS_FOR_VICTORY = 5        # [APROBADO] Componentes para ganar
MIN_VICTORY_TIME_S = 0.0          # [PLAYTEST] Sin bloqueo artificial de tiempo al completar 5 componentes

INTANGIBILITY_DURATION_S = 12.0   # [PLAYTEST] Duración intangibilidad (12 s, -3 s)
ARMAMENT_DURATION_S = 10.0        # [PROPUESTA] Duración armamento (s)
ARMAMENT_CHARGES = 999            # [PLAYTEST] Sin límite de 3 municiones durante Armamento
ARMAMENT_SPAWN_INTERVAL = 2.0     # [PLAYTEST] Generación de obstáculos cada 2 s en Armamento
ARMAMENT_COOLDOWN_S = 0.35        # [PROPUESTA] Cadencia mínima de disparo (s)
ARMAMENT_SHIP_SPEED_SCALE = 0.30  # [PLAYTEST] Reducción de velocidad de nave durante Armamento
PROJECTILE_SPEED = 780.0          # [PROPUESTA] Velocidad teledirigida proyectil (px/s)


# ==========================================
# DIFICULTAD Y MULTIPLICADORES (§3.1, Anexo A)
# ==========================================

SPEED_FACTORS = {
    ShipModel.LICEN_L1: 1.00,     # [PROPUESTA]
    ShipModel.MAES_M2: 1.20,      # [PROPUESTA]
    ShipModel.DOCTO_D3: 1.40,     # [PROPUESTA]
}

OMEGA_SHIP_BASE = 3.20            # [PROPUESTA] [PLAYTEST] rad/s base nave (2x)
V_RADIAL_OBJ_BASE = 90.0          # [PROPUESTA] [PLAYTEST] px/s base objetos (2x)
OMEGA_OBJ_BASE = 0.80             # [PROPUESTA] [PLAYTEST] rad/s base objetos espirales (2x)


# ==========================================
# DIRECTOR DE SPAWN (§3.5, Anexo A)
# ==========================================

CONCURRENCY_PHASES = [
    (60.0, 4),                    # [APROBADO] 0 a 60 s: máx 4 activos
    (float("inf"), 6),            # [PLAYTEST] >= 60 s: máx 6 activos (fase >= 120 s eliminada)
]

PIECE_WINDOWS = [
    (8.0, 14.0, ObjectType.PIECE_A),    # S1 [PLAYTEST]
    (22.0, 28.0, ObjectType.PIECE_B),   # S2 [PLAYTEST]
    (36.0, 42.0, ObjectType.PIECE_A),   # S3 [PLAYTEST]
    (50.0, 56.0, ObjectType.PIECE_B),   # S4 [PLAYTEST]
]

PIECE_FIRST_SPAWN_TIME = 14.0     # [PLAYTEST] Primera pieza útil a los 14 s
PIECE_SPAWN_INTERVAL = 22.0       # [PLAYTEST] Punto medio entre piezas útiles (s)
PRE_180_RECOVERY_INTERVAL = 22.0  # [PLAYTEST] Compatibilidad
FIRST_POST_180_PIECE_TIME = 14.0  # [PLAYTEST] Compatibilidad
POST_180_PIECE_INTERVAL = 22.0    # [PLAYTEST] Compatibilidad

WAVE_INTERVAL_MIN = 2.5           # [PROPUESTA] [PLAYTEST] Intervalo mínimo / f (s)
WAVE_INTERVAL_MAX = 4.0           # [PROPUESTA] [PLAYTEST] Intervalo máximo / f (s)


# ==========================================
# PUNTUACIÓN (§3.9, Anexo A) [PROPUESTA]
# ==========================================

SCORE_EVADED = 50
SCORE_DESTROYED = 150
SCORE_COMPONENT = 1000
SCORE_INTEGRITY = 500
TIME_BONUS_REF_T = 300.0          # [PLAYTEST]
TIME_BONUS_FACTOR = 10.0          # [PLAYTEST]


def calculate_score(
    result: SessionResult,
    evaded: int,
    destroyed: int,
    components: int,
    integrity: int,
    time_s: float,
) -> int:
    """Calcula la puntuación oficial según la fórmula de §3.9."""
    base = (
        SCORE_EVADED * evaded
        + SCORE_DESTROYED * destroyed
        + SCORE_COMPONENT * components
    )
    if result == SessionResult.VICTORY:
        time_bonus = max(0.0, TIME_BONUS_REF_T - time_s) * TIME_BONUS_FACTOR
        return int(base + SCORE_INTEGRITY * integrity + time_bonus)
    return int(base)


# ==========================================
# VALIDACIÓN CINEMÁTICA Y HITBOXES (§3.6)
# ==========================================

def assert_no_tunneling() -> None:
    """Verifica que el desplazamiento relativo nave-objeto en dt sea menor que la suma de hitboxes."""
    for model, f in SPEED_FACTORS.items():
        v_nave = (OMEGA_SHIP_BASE * f) * ORBIT_RADIUS_NORMAL
        v_obj = math.hypot(V_RADIAL_OBJ_BASE * f, (OMEGA_OBJ_BASE * f) * ORBIT_RADIUS_NORMAL)
        v_rel_max = v_nave + v_obj
        max_displacement = v_rel_max * SIMULATION_DT
        min_hitbox_sum = HITBOX_SHIP + min(HITBOX_DEBRIS, HITBOX_MISSILE)
        assert max_displacement < min_hitbox_sum, (
            f"Riesgo de tunneling en {model}: desp {max_displacement:.2f}px >= suma {min_hitbox_sum:.2f}px"
        )

assert_no_tunneling()
