"""Estructuras de datos y entidades del dominio de ORIVEX (§6.1, §6.2)."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

from orivex.config import (
    INITIAL_INTEGRITY,
    ORBIT_RADIUS_NORMAL,
    ObjectState,
    ObjectType,
    PowerUpKind,
    SessionResult,
    ShipColor,
    ShipModel,
)


@dataclass
class PlayerProfile:
    """Perfil del jugador y personalización acordada (§3.1)."""
    ship_model: ShipModel = ShipModel.LICEN_L1
    ship_color: ShipColor = ShipColor.BLUE
    crew_name: str = "Tripulante"
    ship_name: str = "Nave"
    military_rank: str = "Teniente"  # [PROPUESTA RATIFICADA]


@dataclass
class PlayerState:
    """Estado cinemático e integridad de la nave en la órbita (§3.3, §3.6)."""
    theta: float = -math.pi / 2.0  # Posición inicial a las 12 en punto
    orbit_radius: float = ORBIT_RADIUS_NORMAL
    target_radius: float = ORBIT_RADIUS_NORMAL
    radius_transition_timer: float = 0.0
    radius_transition_start: float = ORBIT_RADIUS_NORMAL
    direction: int = 1             # +1 horario, -1 antihorario
    integrity: int = INITIAL_INTEGRITY
    installed_components: int = 0
    is_intangible: bool = False

    @property
    def heading(self) -> float:
        """Ángulo de orientación tangencial de la proa de la nave (§3.3)."""
        return self.theta + self.direction * (math.pi / 2.0)


@dataclass
class SpaceObject:
    """Entidad dinámica que se desplaza en espiral desde el planeta (§3.4)."""
    obj_id: int
    obj_type: ObjectType
    variant: int
    r: float
    theta: float
    v_radial: float
    omega: float
    state: ObjectState = ObjectState.ACTIVO
    pass_threshold: float = ORBIT_RADIUS_NORMAL


@dataclass
class ProjectileState:
    """Proyectil teledirigido disparado durante armamento (§3.8)."""
    proj_id: int
    target_id: int
    x: float
    y: float
    speed: float
    heading: float
    is_active: bool = True


@dataclass
class RunStatistics:
    """Contadores y métricas oficiales de la partida (§3.9)."""
    time_s: float = 0.0
    evaded_threats: int = 0
    destroyed_threats: int = 0
    result: SessionResult = SessionResult.IN_PROGRESS
    seed: int = 0
