"""Controlador de power-ups y reglas de instalación (§3.7, §3.8)."""

from __future__ import annotations

import math
import random
from typing import Optional

from orivex.config import (
    ARMAMENT_CHARGES,
    ARMAMENT_COOLDOWN_S,
    ARMAMENT_DURATION_S,
    INTANGIBILITY_DURATION_S,
    PROJECTILE_SPEED,
    ObjectType,
    PowerUpKind,
)
from orivex.domain.entities import PlayerState, ProjectileState, SpaceObject
from orivex.domain.puzzles import TargetSelector, WirePuzzle


class PowerUpController:
    """Gestiona el ciclo de vida, temporizadores y efectos de los power-ups."""

    def __init__(self, rng: Optional[random.Random] = None) -> None:
        self.rng = rng or random.Random()
        self.active_kind: Optional[PowerUpKind] = None
        self.remaining_time_s: float = 0.0

        # Sub-estados específicos
        self.wire_puzzle: Optional[WirePuzzle] = None
        self.target_selector: Optional[TargetSelector] = None
        self.charges: int = 0
        self.shot_cooldown: float = 0.0
        self.component_installed_in_current_powerup: bool = False
        self.next_proj_id: int = 1
        self._next_powerup_kind: PowerUpKind = PowerUpKind.INTANGIBILITY

    @property
    def is_active(self) -> bool:
        """Indica si hay un power-up en ejecución."""
        return self.active_kind is not None and self.remaining_time_s > 0.0

    def can_collect_piece(self) -> bool:
        """Regla de exclusión mutua: no se puede recoger otra pieza si ya hay un power-up activo."""
        return not self.is_active

    def activate_kind(self, kind: PowerUpKind, player: PlayerState) -> None:
        """Activa explícitamente un tipo de power-up (Intangibilidad o Armamento)."""
        if not self.can_collect_piece():
            return

        self.component_installed_in_current_powerup = False

        if kind == PowerUpKind.INTANGIBILITY:
            self.active_kind = PowerUpKind.INTANGIBILITY
            self.remaining_time_s = INTANGIBILITY_DURATION_S
            self.wire_puzzle = WirePuzzle(self.rng)
            self.target_selector = None
            player.is_intangible = True
        elif kind == PowerUpKind.ARMAMENT:
            self.active_kind = PowerUpKind.ARMAMENT
            self.remaining_time_s = ARMAMENT_DURATION_S
            self.wire_puzzle = None
            self.target_selector = TargetSelector()
            self.charges = ARMAMENT_CHARGES
            self.shot_cooldown = 0.0
            player.is_intangible = False

    def activate(self, piece_type: ObjectType, player: PlayerState) -> None:
        """Inicia un power-up alternando Intangibilidad y Armamento en cada activación."""
        if not self.can_collect_piece():
            return

        kind = self._next_powerup_kind
        self._next_powerup_kind = (
            PowerUpKind.ARMAMENT if kind == PowerUpKind.INTANGIBILITY else PowerUpKind.INTANGIBILITY
        )
        self.activate_kind(kind, player)

    def update(self, dt: float, player: PlayerState) -> None:
        """Actualiza temporizadores y condiciones de finalización."""
        if not self.is_active:
            player.is_intangible = False
            return

        self.remaining_time_s -= dt
        if self.shot_cooldown > 0.0:
            self.shot_cooldown = max(0.0, self.shot_cooldown - dt)

        # 1. Chequeo de puzzle de cables (Intangibilidad)
        if self.active_kind == PowerUpKind.INTANGIBILITY:
            if self.wire_puzzle and self.wire_puzzle.is_solved and not self.component_installed_in_current_powerup:
                player.installed_components += 1
                self.component_installed_in_current_powerup = True
            # La intangibilidad dura los 15 s completos incluso si se resuelve antes
            player.is_intangible = True

        # 2. Expiración de tiempo
        if self.remaining_time_s <= 0.0:
            self.remaining_time_s = 0.0
            self.active_kind = None
            self.wire_puzzle = None
            self.target_selector = None
            player.is_intangible = False

    def notify_threat_destroyed(self, player: PlayerState) -> None:
        """Notifica la destrucción de una amenaza durante armamento."""
        if self.active_kind == PowerUpKind.ARMAMENT and not self.component_installed_in_current_powerup:
            player.installed_components += 1
            self.component_installed_in_current_powerup = True

    def trigger_shot(
        self,
        player_x: float,
        player_y: float,
        target_id: int,
        target_x: float,
        target_y: float,
    ) -> Optional[ProjectileState]:
        """Dispara un proyectil teledirigido si hay cargas y un objetivo válido."""
        if self.active_kind != PowerUpKind.ARMAMENT:
            return None

        if self.shot_cooldown > 0.0:
            return None

        self.shot_cooldown = ARMAMENT_COOLDOWN_S

        # Rumbo inicial hacia el objetivo en coordenadas cartesianas globales
        dx = target_x - player_x
        dy = target_y - player_y
        heading = math.atan2(dy, dx)

        proj = ProjectileState(
            proj_id=self.next_proj_id,
            target_id=target_id,
            x=player_x,
            y=player_y,
            speed=PROJECTILE_SPEED,
            heading=heading,
            is_active=True,
        )
        self.next_proj_id += 1
        return proj
