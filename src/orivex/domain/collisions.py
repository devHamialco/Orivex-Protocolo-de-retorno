"""Detección y resolución de colisiones y umbrales de paso (§3.6)."""

from __future__ import annotations

import math
from typing import List, Tuple

from orivex.config import (
    CULL_DISTANCE,
    HITBOX_DEBRIS,
    HITBOX_MISSILE,
    HITBOX_PIECE,
    HITBOX_PROJECTILE,
    HITBOX_SHIP,
    PASS_THRESHOLD_MARGIN,
    ObjectState,
    ObjectType,
)
from orivex.domain.entities import PlayerState, ProjectileState, SpaceObject
from orivex.domain.orbit import OrbitSystem
from orivex.domain.trajectories import TrajectorySystem


def get_hitbox_radius(obj_type: ObjectType) -> float:
    """Retorna el radio de la hitbox circular según el tipo de objeto."""
    if obj_type == ObjectType.MISSILE:
        return HITBOX_MISSILE
    elif obj_type == ObjectType.DEBRIS:
        return HITBOX_DEBRIS
    elif obj_type in (ObjectType.PIECE_A, ObjectType.PIECE_B):
        return HITBOX_PIECE
    return HITBOX_DEBRIS


class CollisionSystem:
    """Gestiona la detección de contactos espaciales con orden de prioridad estricto."""

    def __init__(
        self,
        orbit_system: OrbitSystem,
        trajectory_system: TrajectorySystem,
    ) -> None:
        self.orbit = orbit_system
        self.traj = trajectory_system

    def check_ship_collisions(
        self,
        player: PlayerState,
        objects: list[SpaceObject],
    ) -> list[SpaceObject]:
        """Detecta contactos entre la nave y objetos activos, ordenados por prioridad:
        misil > pieza útil > basura (§3.6).
        """
        px, py = self.orbit.get_cartesian_position(player)
        contacts = []

        for obj in objects:
            if obj.state != ObjectState.ACTIVO:
                continue

            ox, oy = self.traj.get_cartesian_position(obj)
            dist = math.hypot(px - ox, py - oy)
            hitbox_sum = HITBOX_SHIP + get_hitbox_radius(obj.obj_type)

            if dist <= hitbox_sum:
                contacts.append(obj)

        # Ordenar contactos por prioridad: Misil (1), Pieza útil (2), Chatarra (3)
        def priority_key(item: SpaceObject) -> int:
            if item.obj_type == ObjectType.MISSILE:
                return 1
            elif item.obj_type in (ObjectType.PIECE_A, ObjectType.PIECE_B):
                return 2
            return 3

        contacts.sort(key=priority_key)
        return contacts

    def check_projectile_collisions(
        self,
        projectiles: list[ProjectileState],
        objects: list[SpaceObject],
        dt: float,
    ) -> list[tuple[ProjectileState, SpaceObject]]:
        """Verifica impactos de proyectiles teledirigidos contra sus objetivos."""
        hits = []
        obj_dict = {obj.obj_id: obj for obj in objects if obj.state == ObjectState.ACTIVO}

        for proj in projectiles:
            if not proj.is_active:
                continue

            target = obj_dict.get(proj.target_id)
            if not target:
                continue

            tx, ty = self.traj.get_cartesian_position(target)
            dist = math.hypot(proj.x - tx, proj.y - ty)
            hit_threshold = proj.speed * dt + HITBOX_PROJECTILE + get_hitbox_radius(target.obj_type)

            if dist <= hit_threshold:
                hits.append((proj, target))

        return hits

    def evaluate_pass_thresholds(
        self,
        player: PlayerState,
        objects: list[SpaceObject],
    ) -> None:
        """Evalúa si los objetos han rebasado completamente la zona de colisión de la nave (§3.4, §3.6).
        Amenazas pasan a EVADIDO; piezas útiles a PERDIDA solo tras superar orbit_radius + suma de hitboxes + margen.
        """
        for obj in objects:
            if obj.state == ObjectState.ACTIVO:
                threshold = (
                    player.orbit_radius
                    + HITBOX_SHIP
                    + get_hitbox_radius(obj.obj_type)
                    + PASS_THRESHOLD_MARGIN
                )
                if obj.r > threshold:
                    if obj.obj_type in (ObjectType.MISSILE, ObjectType.DEBRIS):
                        obj.state = ObjectState.EVADIDO
                    elif obj.obj_type in (ObjectType.PIECE_A, ObjectType.PIECE_B):
                        obj.state = ObjectState.PERDIDA

    def cull_out_of_bounds(self, objects: list[SpaceObject]) -> list[SpaceObject]:
        """Elimina de la memoria objetos que superan la distancia máxima de descarte (570 px)."""
        return [obj for obj in objects if obj.r <= CULL_DISTANCE]
