"""Coordinador del bucle de simulación de partida (§3.6, §4.2, §5.3)."""

from __future__ import annotations

import math
import random
from typing import List, Optional

from orivex.config import (
    ARMAMENT_SHIP_SPEED_SCALE,
    ARMAMENT_SPAWN_INTERVAL,
    COMPONENTS_FOR_VICTORY,
    INITIAL_INTEGRITY,
    MIN_VICTORY_TIME_S,
    SIMULATION_DT,
    ObjectState,
    ObjectType,
    PowerUpKind,
    SessionResult,
    ShipModel,
)
from orivex.domain.collisions import CollisionSystem
from orivex.domain.entities import (
    PlayerProfile,
    PlayerState,
    ProjectileState,
    SpaceObject,
)
from orivex.domain.orbit import OrbitSystem
from orivex.domain.powerups import PowerUpController
from orivex.domain.spawning import SpawnDirector
from orivex.domain.statistics import StatisticsSystem
from orivex.domain.trajectories import TrajectorySystem


class GameSession:
    """Mantiene el estado y orquesta el orden de resolución de 9 pasos en cada tick (§3.6)."""

    def __init__(
        self,
        profile: Optional[PlayerProfile] = None,
        seed: int = 42,
    ) -> None:
        self.profile = profile or PlayerProfile()
        self.seed = seed
        self.rng = random.Random(seed)

        # Estado de simulación
        self.player = PlayerState()
        self.objects: list[SpaceObject] = []
        self.projectiles: list[ProjectileState] = []

        # Sistemas de dominio
        self.orbit = OrbitSystem(model=self.profile.ship_model)
        self.traj = TrajectorySystem()
        self.collisions = CollisionSystem(self.orbit, self.traj)
        self.powerup = PowerUpController(self.rng)
        self.spawn_director = SpawnDirector(model=self.profile.ship_model, seed=seed)
        self.stats = StatisticsSystem(seed=seed)

        self.is_terminal: bool = False

    def handle_invert_direction(self) -> None:
        """Paso 1: Entrada de inversión orbital."""
        if not self.is_terminal:
            self.orbit.invert_direction(self.player)

    def handle_cycle_target(self, direction: int) -> None:
        """Paso 1: Entrada de ciclado de objetivo en armamento (+1 der, -1 izq)."""
        if not self.is_terminal and self.powerup.target_selector:
            eligible = self.powerup.target_selector.update_candidates(
                self.objects, self.player.orbit_radius
            )
            self.powerup.target_selector.cycle_target(eligible, direction)

    def handle_shoot(self) -> Optional[ProjectileState]:
        """Paso 1: Entrada de disparo en armamento."""
        if self.is_terminal or not self.powerup.target_selector:
            return None

        target_id = self.powerup.target_selector.selected_target_id
        if not target_id:
            return None

        target = next((o for o in self.objects if o.obj_id == target_id and o.state == ObjectState.ACTIVO), None)
        if not target:
            return None

        px, py = self.orbit.get_cartesian_position(self.player)
        tx, ty = self.traj.get_cartesian_position(target)
        proj = self.powerup.trigger_shot(px, py, target.obj_id, tx, ty)
        if proj:
            self.projectiles.append(proj)
        return proj

    def handle_wire_connect(self, left_idx: int, right_idx: int) -> bool:
        """Paso 1: Entrada de conexión en el minijuego de cables."""
        if not self.is_terminal and self.powerup.wire_puzzle:
            return self.powerup.wire_puzzle.connect(left_idx, right_idx)
        return False

    def step(self, dt: float = SIMULATION_DT) -> None:
        """Ejecuta un paso discreto de simulación siguiendo el orden estricto de §3.6."""
        if self.is_terminal:
            return

        self.stats.add_time(dt)
        sim_time = self.stats.stats.time_s

        # -------------------------------------------------------------
        # Paso 2: Movimiento cinemático
        # -------------------------------------------------------------
        ship_speed_scale = (
            ARMAMENT_SHIP_SPEED_SCALE
            if self.powerup.active_kind == PowerUpKind.ARMAMENT
            else 1.0
        )
        self.orbit.update(self.player, dt, speed_scale=ship_speed_scale)

        for obj in self.objects:
            if obj.state in (
                ObjectState.ACTIVO,
                ObjectState.EVADIDO,
                ObjectState.PERDIDA,
                ObjectState.ATRAVESADO,
            ):
                self.traj.update_object(obj, dt)

        # Actualizar proyectiles teledirigidos
        for proj in self.projectiles:
            if proj.is_active:
                target = next((o for o in self.objects if o.obj_id == proj.target_id), None)
                if target and target.state == ObjectState.ACTIVO:
                    tx, ty = self.traj.get_cartesian_position(target)
                    dx, dy = tx - proj.x, ty - proj.y
                    proj.heading = math.atan2(dy, dx)
                # Avanzar proyectil
                proj.x += proj.speed * math.cos(proj.heading) * dt
                proj.y += proj.speed * math.sin(proj.heading) * dt

        # -------------------------------------------------------------
        # Paso 3: Colisiones nave-objeto (misil > pieza útil > basura)
        # -------------------------------------------------------------
        contacts = self.collisions.check_ship_collisions(self.player, self.objects)
        for contact in contacts:
            if contact.obj_type == ObjectType.MISSILE:
                if self.player.is_intangible:
                    contact.state = ObjectState.ATRAVESADO
                else:
                    # Derrota inmediata por misil sin protección
                    contact.state = ObjectState.IMPACTADO
                    self._trigger_defeat()
                    return

            elif contact.obj_type == ObjectType.PIECE_A:
                if self.powerup.can_collect_piece():
                    contact.state = ObjectState.RECOGIDO
                    self.powerup.activate(contact.obj_type, self.player)

            elif contact.obj_type == ObjectType.PIECE_B:
                if self.player.integrity < INITIAL_INTEGRITY:
                    # Pieza B restaura integridad: 1→2 recupera tamaño de órbita, 2→3 recupera visualización
                    contact.state = ObjectState.RECOGIDO
                    prev_integrity = self.player.integrity
                    self.player.integrity = min(INITIAL_INTEGRITY, self.player.integrity + 1)
                    if prev_integrity == 1:
                        self.orbit.trigger_radius_restoration(self.player)
                elif self.powerup.can_collect_piece():
                    # Si integridad está completa (3/3), otorga un power-up alternado
                    contact.state = ObjectState.RECOGIDO
                    self.powerup.activate(contact.obj_type, self.player)

            elif contact.obj_type == ObjectType.DEBRIS:
                if self.player.is_intangible:
                    contact.state = ObjectState.ATRAVESADO
                else:
                    contact.state = ObjectState.IMPACTADO
                    self._apply_debris_damage()
                    if self.is_terminal:
                        return

        # -------------------------------------------------------------
        # Paso 4: Impactos de proyectil
        # -------------------------------------------------------------
        proj_hits = self.collisions.check_projectile_collisions(self.projectiles, self.objects, dt)
        for proj, target in proj_hits:
            proj.is_active = False
            target.state = ObjectState.DESTRUIDO
            self.stats.register_destruction()
            self.powerup.notify_threat_destroyed(self.player)

        # -------------------------------------------------------------
        # Paso 5: Evaluación del umbral de paso (evasiones / pérdidas)
        # -------------------------------------------------------------
        prev_active_threats = {
            o.obj_id for o in self.objects
            if o.state == ObjectState.ACTIVO and o.obj_type in (ObjectType.MISSILE, ObjectType.DEBRIS)
        }
        self.collisions.evaluate_pass_thresholds(self.player, self.objects)

        for obj in self.objects:
            if obj.obj_id in prev_active_threats and obj.state == ObjectState.EVADIDO:
                self.stats.register_evasion()

        # -------------------------------------------------------------
        # Paso 6: Temporizadores de power-up y estado de puzzles
        # -------------------------------------------------------------
        self.powerup.update(dt, self.player)

        # -------------------------------------------------------------
        # Paso 7: Instalación de componentes y condición de victoria
        # -------------------------------------------------------------
        if self.player.installed_components >= COMPONENTS_FOR_VICTORY:
            if sim_time >= MIN_VICTORY_TIME_S:
                self._trigger_victory()
                return

        # -------------------------------------------------------------
        # Paso 8: Director de aparición
        # -------------------------------------------------------------
        is_pwr = self.powerup.is_active
        new_objects = self.spawn_director.update(
            dt, sim_time, self.player, self.objects, is_pwr
        )
        self.objects.extend(new_objects)

        # Durante Armamento: generar obstáculos (misiles y chatarra) cada 2 s y actualizar blancos
        if self.powerup.active_kind == PowerUpKind.ARMAMENT:
            self._armament_spawn_timer = getattr(self, "_armament_spawn_timer", 0.0) + dt
            if self._armament_spawn_timer >= ARMAMENT_SPAWN_INTERVAL:
                self._armament_spawn_timer -= ARMAMENT_SPAWN_INTERVAL
                self.objects.extend(self.spawn_director.spawn_armament_obstacle(self.player))
            if self.powerup.target_selector:
                self.powerup.target_selector.update_candidates(self.objects, self.player.orbit_radius)
        else:
            self._armament_spawn_timer = 0.0

        # -------------------------------------------------------------
        # Paso 9: Retirada de objetos con r > 570 px
        # -------------------------------------------------------------
        self.objects = self.collisions.cull_out_of_bounds(self.objects)
        self.projectiles = [p for p in self.projectiles if p.is_active and math.hypot(p.x, p.y) <= 800.0]

    def _apply_debris_damage(self) -> None:
        """Aplica el daño progresivo de 3 niveles (§3.6)."""
        self.player.integrity -= 1
        if self.player.integrity == 2:
            # Primer impacto: oculta línea orbital (radio sin cambio)
            pass
        elif self.player.integrity == 1:
            # Segundo impacto: inicia reducción suave a radio dañado
            self.orbit.trigger_radius_reduction(self.player)
        elif self.player.integrity <= 0:
            # Tercer impacto: derrota
            self._trigger_defeat()

    def _trigger_defeat(self) -> None:
        """Pone fin a la sesión con derrota."""
        self.is_terminal = True
        self.player.integrity = max(0, self.player.integrity)
        self.stats.set_result(SessionResult.DEFEAT)

    def _trigger_victory(self) -> None:
        """Pone fin a la sesión con victoria."""
        self.is_terminal = True
        self.stats.set_result(SessionResult.VICTORY)
