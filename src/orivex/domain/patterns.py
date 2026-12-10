"""Validador de patrones de aparición para SpawnDirector (§3.5).

Proporiona la función pura ``has_escape_strategy`` que usa el mismo algoritmo
discretizado que ``tools/validate_director.py`` pero con el estado real de la nave
y su horizonte de maniobra, para validar oleadas en tiempo de ejecución.
"""

from __future__ import annotations

import math
from typing import List, Dict

from orivex.config import (
    HITBOX_SHIP,
    HITBOX_DEBRIS,
    HITBOX_MISSILE,
    ObjectState,
    ObjectType,
    OMEGA_SHIP_BASE,
    SIMULATION_DT,
    SPAWN_R0,
    V_RADIAL_OBJ_BASE,
)

# Mapeo de ObjectType a radio de hitbox (misma convención que validate_director.py)
_HITBOX_BY_TYPE: Dict[ObjectType, float] = {
    ObjectType.DEBRIS: HITBOX_DEBRIS,
    ObjectType.MISSILE: HITBOX_MISSILE,
}


def _t_cross(orbit_radius: float, speed_factor: float = 1.0, start_r: float = SPAWN_R0) -> float:
    """Tiempo de aproximación desde start_r al radio objetivo escalado por speed_factor."""
    v_radial = V_RADIAL_OBJ_BASE * speed_factor
    return max(0.0, (orbit_radius - start_r) / v_radial)


def _forbidden_windows(
    threat: object,
    orbit_radius: float,
    speed_factor: float = 1.0,
) -> list[tuple[float, float]]:
    """Calcula la ventana prohibida alrededor del ángulo de cruce de una amenaza."""
    if getattr(threat, "state", None) != ObjectState.ACTIVO:
        return []
    r = getattr(threat, "r", None)
    if r is None or r > getattr(threat, "pass_threshold", float("inf")):
        return []
    t_cross = _t_cross(orbit_radius, speed_factor, start_r=r)
    theta_cross = (getattr(threat, "theta", 0.0) + getattr(threat, "omega", 0.0) * t_cross) % (2 * math.pi)
    hitbox_threat = _HITBOX_BY_TYPE.get(getattr(threat, "obj_type", None), 0.0)
    hb_sum = HITBOX_SHIP + hitbox_threat
    if hb_sum <= 0:
        return []
    d_theta = hb_sum / orbit_radius
    return [(theta_cross, d_theta)]


def has_escape_strategy(
    threats: List[object],
    ship_theta: float,
    ship_direction: int,
    orbit_radius: float,
    speed_factor: float = 1.0,
) -> bool:
    """Devuelve True si existe al menos una maniobra segura desde ``ship_theta``."""
    omega_ship = OMEGA_SHIP_BASE * speed_factor
    t_cross_val = _t_cross(orbit_radius, speed_factor)
    dt = SIMULATION_DT
    steps = int(math.ceil(t_cross_val / dt)) + 1

    # Ventanas prohibidas por amenaza
    forbidden: list[tuple[float, float]] = []
    for t in threats:
        forbidden.extend(_forbidden_windows(t, orbit_radius, speed_factor))

    # Maniobras desde la posición real de la nave: mantener sentido, invertir ya, o invertir a 25%/50%/75%
    switch_fractions = (None, 0.0, 0.25, 0.5, 0.75)

    for switch_frac in switch_fractions:
        theta_ship = ship_theta % (2 * math.pi)
        hit = False
        for step in range(steps):
            t = step * dt
            if switch_frac is not None and t >= t_cross_val * switch_frac:
                direction = -ship_direction
            else:
                direction = ship_direction
            theta_ship = (theta_ship + direction * omega_ship * dt) % (2 * math.pi)

            # Verificar colisión en la ventana de cruce
            if abs(t - t_cross_val) <= 0.1:
                for fc, fd in forbidden:
                    diff = abs((theta_ship - fc + math.pi) % (2 * math.pi) - math.pi)
                    if diff < fd:
                        hit = True
                        break
            if hit:
                break
        if not hit:
            return True
    return False