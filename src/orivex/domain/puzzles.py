"""Minijuegos y mecánicas contextuales de power-ups (§3.8)."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Optional

from orivex.config import ObjectState, ObjectType
from orivex.domain.entities import SpaceObject


# ==========================================
# MINIJUEGO 1: CABLES / WIRE PUZZLE (§3.8, OPEN-10)
# ==========================================

GLYPHS = ["▲", "■", "◆", "●"]  # 4 símbolos geométricos retrofuturistas


@dataclass
class WireConnection:
    glyph_id: int
    left_index: int
    right_index: int
    is_connected: bool = False


class WirePuzzle:
    """Gestiona el minijuego de conexión de cables para la pieza A (Intangibilidad)."""

    def __init__(self, rng: Optional[random.Random] = None) -> None:
        self.rng = rng or random.Random()
        # 4 pares de terminales
        self.left_glyphs = list(range(4))
        self.right_glyphs = list(range(4))
        self.rng.shuffle(self.right_glyphs)

        self.connections: dict[int, int] = {}  # left_idx -> right_idx conectado
        self.is_solved: bool = False

    def connect(self, left_index: int, right_index: int) -> bool:
        """Intenta conectar un terminal izquierdo con uno derecho."""
        if self.is_solved:
            return True

        if left_index < 0 or left_index >= 4 or right_index < 0 or right_index >= 4:
            return False

        # Verificar si los glifos coinciden
        left_glyph = self.left_glyphs[left_index]
        right_glyph = self.right_glyphs[right_index]

        if left_glyph == right_glyph:
            self.connections[left_index] = right_index
            if len(self.connections) == 4:
                self.is_solved = True
            return True
        return False

    def disconnect(self, left_index: int) -> None:
        """Desconecta un terminal si se desea rehacer."""
        if not self.is_solved and left_index in self.connections:
            del self.connections[left_index]


# ==========================================
# MINIJUEGO 2: SELECCIÓN DE OBJETIVOS (§3.8, OPEN-11)
# ==========================================

class TargetSelector:
    """Gestiona la selección y ciclado de amenazas para el armamento."""

    def __init__(self) -> None:
        self.selected_target_id: Optional[int] = None

    def update_candidates(
        self,
        objects: list[SpaceObject],
        orbit_radius: float,
    ) -> list[SpaceObject]:
        """Filtra y ordena amenazas elegibles:
        - Solo misiles o basura en estado ACTIVO.
        - r <= orbit_radius (no han cruzado la órbita).
        - Ordenados por su ángulo theta absoluto alrededor del planeta (§3.8).
        """
        eligible = [
            obj for obj in objects
            if obj.state == ObjectState.ACTIVO
            and obj.obj_type in (ObjectType.MISSILE, ObjectType.DEBRIS)
            and obj.r <= orbit_radius
        ]

        # Orden estable por ángulo absoluto
        eligible.sort(key=lambda o: o.theta % (2.0 * math.pi))

        # Revalidar objetivo seleccionado
        valid_ids = {obj.obj_id for obj in eligible}
        if self.selected_target_id not in valid_ids:
            if eligible:
                # Seleccionar por defecto la más urgente (la de mayor r)
                most_urgent = max(eligible, key=lambda o: o.r)
                self.selected_target_id = most_urgent.obj_id
            else:
                self.selected_target_id = None

        return eligible

    def cycle_target(self, eligible: list[SpaceObject], direction: int) -> Optional[int]:
        """Cicla al siguiente objetivo en orden angular (+1 derecha, -1 izquierda)."""
        if not eligible:
            self.selected_target_id = None
            return None

        current_idx = 0
        for i, obj in enumerate(eligible):
            if obj.obj_id == self.selected_target_id:
                current_idx = i
                break

        next_idx = (current_idx + direction) % len(eligible)
        self.selected_target_id = eligible[next_idx].obj_id
        return self.selected_target_id
