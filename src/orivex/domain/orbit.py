"""Cinemática orbital y navegación de la nave (§3.3, §3.6)."""

from __future__ import annotations

import math

from orivex.config import (
    ORBIT_RADIUS_DAMAGED,
    ORBIT_RADIUS_NORMAL,
    ORBIT_RADIUS_TRANSITION_S,
    PLANET_CENTER_X,
    PLANET_CENTER_Y,
    SPEED_FACTORS,
    OMEGA_SHIP_BASE,
    ShipModel,
)
from orivex.domain.entities import PlayerState


class OrbitSystem:
    """Gestiona la cinemática de la nave en órbita y la reducción suave de radio."""

    def __init__(
        self,
        center_x: float = PLANET_CENTER_X,
        center_y: float = PLANET_CENTER_Y,
        model: ShipModel = ShipModel.LICEN_L1,
    ) -> None:
        self.center_x = center_x
        self.center_y = center_y
        self.speed_factor = SPEED_FACTORS[model]
        self.omega = OMEGA_SHIP_BASE * self.speed_factor

    def update(self, player: PlayerState, dt: float, speed_scale: float = 1.0) -> None:
        """Avanza la nave en la órbita e interpola la transición de radio."""
        # 1. Movimiento angular continuo (escalable, ej. cámara lenta en Armamento)
        player.theta = (player.theta + player.direction * self.omega * speed_scale * dt) % (2.0 * math.pi)

        # 2. Transición suave de radio (SmoothStep)
        if player.orbit_radius != player.target_radius:
            player.radius_transition_timer += dt
            t_norm = min(1.0, player.radius_transition_timer / ORBIT_RADIUS_TRANSITION_S)
            # Función SmoothStep pura: 3t^2 - 2t^3
            smooth_t = 3.0 * (t_norm ** 2) - 2.0 * (t_norm ** 3)
            player.orbit_radius = (
                player.radius_transition_start
                + (player.target_radius - player.radius_transition_start) * smooth_t
            )
            if t_norm >= 1.0:
                player.orbit_radius = player.target_radius

    def invert_direction(self, player: PlayerState) -> None:
        """Invierte el sentido orbital inmediatamente sin salto de posición (§3.3)."""
        player.direction = -player.direction

    def trigger_radius_reduction(self, player: PlayerState) -> None:
        """Inicia la transición cinemática hacia el radio dañado (§3.6)."""
        player.radius_transition_start = player.orbit_radius
        player.target_radius = ORBIT_RADIUS_DAMAGED
        player.radius_transition_timer = 0.0

    def trigger_radius_restoration(self, player: PlayerState) -> None:
        """Restaura suavemente el radio orbital a su tamaño original tras reparar integridad."""
        player.radius_transition_start = player.orbit_radius
        player.target_radius = ORBIT_RADIUS_NORMAL
        player.radius_transition_timer = 0.0

    def get_cartesian_position(self, player: PlayerState) -> tuple[float, float]:
        """Calcula las coordenadas (x, y) en píxeles a partir del ángulo y radio actual."""
        x = self.center_x + player.orbit_radius * math.cos(player.theta)
        y = self.center_y + player.orbit_radius * math.sin(player.theta)
        return (x, y)
