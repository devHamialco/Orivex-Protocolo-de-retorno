"""Trayectorias espirales y cinemática de objetos espaciales (§3.4)."""

from __future__ import annotations

import math

from orivex.config import PLANET_CENTER_X, PLANET_CENTER_Y
from orivex.domain.entities import SpaceObject


class TrajectorySystem:
    """Calcula el movimiento en espiral de las entidades que se alejan del planeta."""

    def __init__(
        self,
        center_x: float = PLANET_CENTER_X,
        center_y: float = PLANET_CENTER_Y,
    ) -> None:
        self.center_x = center_x
        self.center_y = center_y

    def update_object(self, obj: SpaceObject, dt: float) -> None:
        """Avanza un objeto en su trayectoria espiral."""
        obj.r += obj.v_radial * dt
        obj.theta = (obj.theta + obj.omega * dt) % (2.0 * math.pi)

    def get_cartesian_position(self, obj: SpaceObject) -> tuple[float, float]:
        """Calcula las coordenadas (x, y) en píxeles de un objeto espacial."""
        x = self.center_x + obj.r * math.cos(obj.theta)
        y = self.center_y + obj.r * math.sin(obj.theta)
        return (x, y)

    def get_heading(self, obj: SpaceObject) -> float:
        """Calcula el vector de dirección (heading) instantáneo del objeto en su espiral."""
        vx = obj.v_radial * math.cos(obj.theta) - obj.r * obj.omega * math.sin(obj.theta)
        vy = obj.v_radial * math.sin(obj.theta) + obj.r * obj.omega * math.cos(obj.theta)
        return math.atan2(vy, vx)
