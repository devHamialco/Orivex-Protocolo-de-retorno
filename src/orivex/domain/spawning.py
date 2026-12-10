"""Director de aparición premeditada de amenazas y piezas útiles (§3.5)."""

from __future__ import annotations

import math
import random
from typing import List, Optional

from orivex.config import (
    CONCURRENCY_PHASES,
    FIRST_POST_180_PIECE_TIME,
    OMEGA_OBJ_BASE,
    OMEGA_SHIP_BASE,
    PIECE_FIRST_SPAWN_TIME,
    PIECE_SPAWN_INTERVAL,
    PIECE_WINDOWS,
    POST_180_PIECE_INTERVAL,
    PRE_180_RECOVERY_INTERVAL,
    SPEED_FACTORS,
    SPAWN_R0,
    V_RADIAL_OBJ_BASE,
    WAVE_INTERVAL_MAX,
    WAVE_INTERVAL_MIN,
    ObjectState,
    ObjectType,
    ShipModel,
)
from orivex.domain.entities import PlayerState, SpaceObject
from orivex.domain.patterns import has_escape_strategy


class SpawnDirector:
    """Gestiona la generación controlada de objetos respetando invariantes de victoria y concurrencia."""

    def __init__(
        self,
        model: ShipModel = ShipModel.LICEN_L1,
        seed: int = 42,
    ) -> None:
        self.model = model
        self.speed_factor = SPEED_FACTORS[model]
        self.rng = random.Random(seed)
        self.next_obj_id = 1

        # Control de oleadas
        self.time_to_next_wave = self._sample_wave_interval()

        # Control de ventanas de piezas
        self.consumed_windows: set[int] = set()
        self.last_piece_spawn_time: float = -100.0
        self.post_180_last_piece_time: float = -100.0
        self.post_180_piece_toggle: ObjectType = ObjectType.PIECE_A

    def _sample_wave_interval(self) -> float:
        """Calcula el intervalo entre oleadas normalizado por el factor de velocidad."""
        base_interval = self.rng.uniform(WAVE_INTERVAL_MIN, WAVE_INTERVAL_MAX)
        return base_interval / self.speed_factor

    def get_concurrency_limit(self, sim_time_s: float) -> int:
        """Determina el límite de objetos ACTIVO concurrentes según la fase temporal."""
        for threshold_time, limit in CONCURRENCY_PHASES:
            if sim_time_s < threshold_time:
                return limit
        return 6

    def update(
        self,
        dt: float,
        sim_time_s: float,
        player: PlayerState,
        active_objects: list[SpaceObject],
        is_powerup_active: bool,
    ) -> list[SpaceObject]:
        """Avanza la lógica del director y emite nuevos objetos si corresponde."""
        newly_spawned: list[SpaceObject] = []
        active_count = sum(1 for o in active_objects if o.state == ObjectState.ACTIVO)
        concurrency_limit = self.get_concurrency_limit(sim_time_s)

        # 1. Comprobación de ventanas de piezas útiles
        piece = self._check_piece_spawn(sim_time_s, player, active_objects, is_powerup_active)
        if piece:
            newly_spawned.append(piece)
            active_count += 1

        # 2. Generación de oleadas de amenazas
        self.time_to_next_wave -= dt
        if self.time_to_next_wave <= 0.0:
            self.time_to_next_wave = self._sample_wave_interval()

            available_slots = concurrency_limit - active_count
            if available_slots > 0:
                threats = self._spawn_threat_wave(sim_time_s, available_slots, player)
                newly_spawned.extend(threats)

        return newly_spawned

    def _check_piece_spawn(
        self,
        sim_time_s: float,
        player: PlayerState,
        active_objects: list[SpaceObject],
        is_powerup_active: bool,
    ) -> Optional[SpaceObject]:
        """Evalúa si toca emitir una pieza útil respetando el presupuesto estricto (§3.5)."""
        # Contar piezas en vuelo (activas o en powerup)
        pieces_in_flight = sum(
            1 for o in active_objects
            if o.state == ObjectState.ACTIVO and o.obj_type in (ObjectType.PIECE_A, ObjectType.PIECE_B)
        )
        if is_powerup_active:
            pieces_in_flight += 1

        # Emisión frecuente de piezas útiles sin bloqueo artificial de 180 s (feedback de playtest)
        if sim_time_s >= PIECE_FIRST_SPAWN_TIME:
            if player.installed_components + pieces_in_flight < 5 and pieces_in_flight == 0:
                if (sim_time_s - self.last_piece_spawn_time) >= PIECE_SPAWN_INTERVAL:
                    self.last_piece_spawn_time = sim_time_s
                    p_type = self.post_180_piece_toggle
                    self.post_180_piece_toggle = (
                        ObjectType.PIECE_B if p_type == ObjectType.PIECE_A else ObjectType.PIECE_A
                    )
                    return self._create_reachable_piece(p_type, player)

        return None

    def _create_reachable_piece(self, piece_type: ObjectType, player: PlayerState) -> SpaceObject:
        """Crea una pieza con ángulo alcanzable por la nave (§3.5)."""
        v_radial = V_RADIAL_OBJ_BASE * self.speed_factor
        omega_obj = OMEGA_OBJ_BASE * self.speed_factor * self.rng.choice([1.0, -1.0])

        t_cross = (player.orbit_radius - SPAWN_R0) / v_radial
        omega_ship = OMEGA_SHIP_BASE * self.speed_factor

        # Arco alcanzable de intercepción: |delta_theta| <= omega_ship * (t_cross - 0.4s)
        max_delta = max(0.2, omega_ship * max(0.1, t_cross - 0.4))
        delta_theta = self.rng.uniform(-max_delta, max_delta)
        target_crossing_angle = player.theta + delta_theta
        initial_theta = (target_crossing_angle - omega_obj * t_cross) % (2.0 * math.pi)

        piece = SpaceObject(
            obj_id=self.next_obj_id,
            obj_type=piece_type,
            variant=0 if piece_type == ObjectType.PIECE_A else 1,
            r=SPAWN_R0,
            theta=initial_theta,
            v_radial=v_radial,
            omega=omega_obj,
            state=ObjectState.ACTIVO,
            pass_threshold=player.orbit_radius,
        )
        self.next_obj_id += 1
        return piece

    def _spawn_threat_wave(
        self,
        sim_time_s: float,
        available_slots: int,
        player: PlayerState,
    ) -> list[SpaceObject]:
        """Genera una oleada de amenazas tras validar trayectoria de escape (§3.5)."""
        if sim_time_s < 60.0:
            target_wave_size = self.rng.randint(1, 2)
            max_missiles = 1
        else:
            target_wave_size = self.rng.randint(2, 3)
            max_missiles = 1

        v_radial = V_RADIAL_OBJ_BASE * self.speed_factor
        omega_mag = OMEGA_OBJ_BASE * self.speed_factor
        wave_size_candidate = min(available_slots, target_wave_size)

        last_candidate: list[SpaceObject] = []
        for _attempt in range(8):
            base_angle = self.rng.uniform(0, 2 * math.pi)
            temp_threats: list[SpaceObject] = []
            missiles_spawned = 0

            for i in range(wave_size_candidate):
                if missiles_spawned < max_missiles and self.rng.random() < 0.35:
                    obj_type = ObjectType.MISSILE
                    variant = 0
                    missiles_spawned += 1
                else:
                    obj_type = ObjectType.DEBRIS
                    variant = self.rng.randint(0, 4)

                angle_offset = (i * 0.7) * self.rng.choice([1.0, -1.0])
                theta = (base_angle + angle_offset) % (2.0 * math.pi)
                omega = omega_mag * self.rng.choice([1.0, -1.0])

                temp_threats.append(
                    SpaceObject(
                        obj_id=0,
                        obj_type=obj_type,
                        variant=variant,
                        r=SPAWN_R0,
                        theta=theta,
                        v_radial=v_radial,
                        omega=omega,
                        state=ObjectState.ACTIVO,
                        pass_threshold=player.orbit_radius,
                    )
                )

            last_candidate = temp_threats
            if has_escape_strategy(
                temp_threats, player.theta, player.direction, player.orbit_radius, self.speed_factor
            ):
                for thr in temp_threats:
                    thr.obj_id = self.next_obj_id
                    self.next_obj_id += 1
                return temp_threats

        # --- Degradación 1: reducir a un misil máximo ---
        reduced: list[SpaceObject] = []
        m_count = 0
        for thr in last_candidate:
            if thr.obj_type == ObjectType.MISSILE and m_count < 1:
                m_count += 1
                reduced.append(thr)
            elif thr.obj_type == ObjectType.DEBRIS:
                reduced.append(thr)

        if reduced and has_escape_strategy(
            reduced, player.theta, player.direction, player.orbit_radius, self.speed_factor
        ):
            for thr in reduced:
                thr.obj_id = self.next_obj_id
                self.next_obj_id += 1
            return reduced

        # --- Degradación 2: generar UNA sola basura (siempre esquivable) ---
        single_debris = SpaceObject(
            obj_id=self.next_obj_id,
            obj_type=ObjectType.DEBRIS,
            variant=0,
            r=SPAWN_R0,
            theta=self.rng.uniform(0, 2 * math.pi),
            v_radial=v_radial,
            omega=omega_mag * self.rng.choice([1.0, -1.0]),
            state=ObjectState.ACTIVO,
            pass_threshold=player.orbit_radius,
        )
        self.next_obj_id += 1
        return [single_debris]

    def ensure_armament_targets(
        self,
        active_objects: list[SpaceObject],
        player: PlayerState,
    ) -> list[SpaceObject]:
        """Garantía de Armamento: genera de inmediato amenazas si hay menos de 2 elegibles (§3.8)."""
        eligible_count = sum(
            1 for o in active_objects
            if o.state == ObjectState.ACTIVO
            and o.obj_type in (ObjectType.MISSILE, ObjectType.DEBRIS)
            and o.r <= player.orbit_radius
        )

        needed = max(0, 2 - eligible_count)
        added: list[SpaceObject] = []

        v_radial = V_RADIAL_OBJ_BASE * self.speed_factor
        omega_mag = OMEGA_OBJ_BASE * self.speed_factor

        for _ in range(needed):
            # Preferentemente basura
            theta = self.rng.uniform(0, 2 * math.pi)
            omega = omega_mag * self.rng.choice([1.0, -1.0])
            threat = SpaceObject(
                obj_id=self.next_obj_id,
                obj_type=ObjectType.DEBRIS,
                variant=self.rng.randint(0, 4),
                r=SPAWN_R0,
                theta=theta,
                v_radial=v_radial,
                omega=omega,
                state=ObjectState.ACTIVO,
                pass_threshold=player.orbit_radius,
            )
            self.next_obj_id += 1
            added.append(threat)

        return added

    def spawn_armament_obstacle(self, player: PlayerState) -> list[SpaceObject]:
        """Genera un obstáculo (misil o chatarra) cada 2 s durante el power-up defensivo."""
        v_radial = V_RADIAL_OBJ_BASE * self.speed_factor
        omega_mag = OMEGA_OBJ_BASE * self.speed_factor
        obj_type = ObjectType.MISSILE if self.rng.random() < 0.5 else ObjectType.DEBRIS
        variant = 0 if obj_type == ObjectType.MISSILE else self.rng.randint(0, 4)

        threat = SpaceObject(
            obj_id=self.next_obj_id,
            obj_type=obj_type,
            variant=variant,
            r=SPAWN_R0,
            theta=self.rng.uniform(0, 2 * math.pi),
            v_radial=v_radial,
            omega=omega_mag * self.rng.choice([1.0, -1.0]),
            state=ObjectState.ACTIVO,
            pass_threshold=player.orbit_radius,
        )
        self.next_obj_id += 1
        return [threat]
