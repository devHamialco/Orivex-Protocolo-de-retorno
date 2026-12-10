"""tests/test_domain.py
Suite de pruebas unitarias automáticas para el dominio puro de ORIVEX (§4.1, §4.3).
Ejecutable directamente con python -m unittest.
"""

from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path

# Agregar raíz al sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from orivex.config import (
    COMPONENTS_FOR_VICTORY,
    INTANGIBILITY_DURATION_S,
    INITIAL_INTEGRITY,
    MIN_VICTORY_TIME_S,
    ORBIT_RADIUS_DAMAGED,
    ORBIT_RADIUS_NORMAL,
    ObjectState,
    ObjectType,
    PowerUpKind,
    SessionResult,
    ShipModel,
    calculate_score,
)
from orivex.domain.entities import (
    PlayerProfile,
    PlayerState,
    SpaceObject,
)
from orivex.domain.orbit import OrbitSystem
from orivex.domain.puzzles import TargetSelector, WirePuzzle
from orivex.domain.session import GameSession


class TestDomainOrbit(unittest.TestCase):
    """Pruebas de cinemática y navegación orbital (§3.3)."""

    def test_continuous_motion_and_inversion(self) -> None:
        orbit = OrbitSystem(model=ShipModel.LICEN_L1)
        player = PlayerState()
        init_theta = player.theta

        # Avanzar 1 segundo
        orbit.update(player, 1.0)
        self.assertNotEqual(player.theta, init_theta)

        # Inversión de sentido sin salto de posición
        theta_before = player.theta
        orbit.invert_direction(player)
        self.assertEqual(player.theta, theta_before)
        self.assertEqual(player.direction, -1)

    def test_smoothstep_radius_reduction(self) -> None:
        orbit = OrbitSystem(model=ShipModel.LICEN_L1)
        player = PlayerState()
        self.assertEqual(player.orbit_radius, ORBIT_RADIUS_NORMAL)

        # Gatillar reducción
        orbit.trigger_radius_reduction(player)
        self.assertEqual(player.target_radius, ORBIT_RADIUS_DAMAGED)

        # A mitad de transición (0.3 s de 0.6 s)
        orbit.update(player, 0.3)
        self.assertLess(player.orbit_radius, ORBIT_RADIUS_NORMAL)
        self.assertGreater(player.orbit_radius, ORBIT_RADIUS_DAMAGED)

        # Al completar transición (otros 0.35 s)
        orbit.update(player, 0.35)
        self.assertEqual(player.orbit_radius, ORBIT_RADIUS_DAMAGED)


class TestDomainCollisionsAndDamage(unittest.TestCase):
    """Pruebas de colisiones y progresión de daño (§3.6)."""

    def test_instant_defeat_on_missile(self) -> None:
        session = GameSession()
        px, py = session.orbit.get_cartesian_position(session.player)

        # Colocar un misil en las coordenadas de la nave
        missile = SpaceObject(
            obj_id=99,
            obj_type=ObjectType.MISSILE,
            variant=0,
            r=session.player.orbit_radius,
            theta=session.player.theta,
            v_radial=0.0,
            omega=0.0,
        )
        session.objects.append(missile)

        session.step(0.016)
        self.assertTrue(session.is_terminal)
        self.assertEqual(session.stats.stats.result, SessionResult.DEFEAT)
        self.assertEqual(missile.state, ObjectState.IMPACTADO)

    def test_three_debris_hits_cause_defeat(self) -> None:
        session = GameSession()

        for hit in range(1, 4):
            debris = SpaceObject(
                obj_id=100 + hit,
                obj_type=ObjectType.DEBRIS,
                variant=0,
                r=session.player.orbit_radius,
                theta=session.player.theta,
                v_radial=0.0,
                omega=0.0,
            )
            session.objects = [debris]
            session.step(0.016)

            expected_integrity = INITIAL_INTEGRITY - hit
            self.assertEqual(session.player.integrity, expected_integrity)

        self.assertTrue(session.is_terminal)
        self.assertEqual(session.stats.stats.result, SessionResult.DEFEAT)

    def test_intangibility_protects_against_threats(self) -> None:
        session = GameSession()
        session.player.is_intangible = True

        missile = SpaceObject(
            obj_id=201,
            obj_type=ObjectType.MISSILE,
            variant=0,
            r=session.player.orbit_radius,
            theta=session.player.theta,
            v_radial=0.0,
            omega=0.0,
        )
        session.objects.append(missile)

        session.step(0.016)
        self.assertFalse(session.is_terminal)
        self.assertEqual(session.player.integrity, INITIAL_INTEGRITY)
        self.assertEqual(missile.state, ObjectState.ATRAVESADO)


class TestDomainPowerUpsAndPuzzles(unittest.TestCase):
    """Pruebas de power-ups, puzzle de cables y armamento (§3.8)."""

    def test_wire_puzzle_and_early_completion(self) -> None:
        session = GameSession()
        self.assertEqual(session.player.installed_components, 0)

        # Activar pieza A directamente (primer power-up alternado: Intangibilidad de 12s)
        session.powerup.activate(ObjectType.PIECE_A, session.player)
        self.assertTrue(session.powerup.is_active)
        self.assertEqual(session.powerup.remaining_time_s, 12.0)
        self.assertEqual(INTANGIBILITY_DURATION_S, 12.0)
        self.assertTrue(session.player.is_intangible)
        self.assertIsNotNone(session.powerup.wire_puzzle)

        # Resolver los 4 cables
        puzzle = session.powerup.wire_puzzle
        for left_idx in range(4):
            glyph = puzzle.left_glyphs[left_idx]
            right_idx = puzzle.right_glyphs.index(glyph)
            connected = puzzle.connect(left_idx, right_idx)
            self.assertTrue(connected)

        self.assertTrue(puzzle.is_solved)

        # Actualizar sesión para que aplique el componente
        session.step(0.1)
        self.assertEqual(session.player.installed_components, 1)

        # Verificar que la protección SIGUE activa tras resolución anticipada (OPEN-09)
        self.assertTrue(session.player.is_intangible)
        self.assertGreater(session.powerup.remaining_time_s, 0.0)

    def test_armament_target_selection_and_destruction(self) -> None:
        from orivex.domain.powerups import PowerUpKind

        session = GameSession()
        session.powerup.activate_kind(PowerUpKind.ARMAMENT, session.player)
        self.assertEqual(session.powerup.active_kind, PowerUpKind.ARMAMENT)

        # Crear una amenaza dentro de la órbita
        threat = SpaceObject(
            obj_id=301,
            obj_type=ObjectType.DEBRIS,
            variant=0,
            r=150.0,
            theta=0.0,
            v_radial=0.0,
            omega=0.0,
        )
        session.objects.append(threat)

        # El selector debe detectar la amenaza
        session.powerup.target_selector.update_candidates(session.objects, session.player.orbit_radius)
        self.assertEqual(session.powerup.target_selector.selected_target_id, 301)

        # Disparar (munición ilimitada: se pueden disparar más de 3 veces tras cooldown)
        proj = session.handle_shoot()
        self.assertIsNotNone(proj)

        # Avanzar hasta que el proyectil impacte (aprox 40-50 steps a 520 px/s)
        for _ in range(50):
            session.step(0.016)
            if threat.state == ObjectState.DESTRUIDO:
                break

        self.assertEqual(threat.state, ObjectState.DESTRUIDO)
        self.assertEqual(session.stats.stats.destroyed_threats, 1)
        self.assertEqual(session.player.installed_components, 1)

    def test_piece_a_alternates_and_piece_b_restores_orbit_or_grants_powerup(self) -> None:
        from orivex.config import ARMAMENT_COOLDOWN_S, ARMAMENT_SPAWN_INTERVAL, ORBIT_RADIUS_DAMAGED, ORBIT_RADIUS_NORMAL
        from orivex.domain.powerups import PowerUpKind

        session = GameSession()
        # 1. Pieza A alterna: Intangibilidad -> Armamento -> Intangibilidad
        session.powerup.activate(ObjectType.PIECE_A, session.player)
        self.assertEqual(session.powerup.active_kind, PowerUpKind.INTANGIBILITY)
        session.powerup.update(20.0, session.player)

        session.powerup.activate(ObjectType.PIECE_A, session.player)
        self.assertEqual(session.powerup.active_kind, PowerUpKind.ARMAMENT)

        # 2. Durante Armamento: munición ilimitada (>3 disparos) y spawn cada 2s
        threats = [
            SpaceObject(obj_id=400 + i, obj_type=ObjectType.DEBRIS, variant=0, r=150.0, theta=i * 0.5, v_radial=0.0, omega=0.0)
            for i in range(4)
        ]
        session.objects.extend(threats)
        session.powerup.target_selector.update_candidates(session.objects, session.player.orbit_radius)
        for _ in range(4):
            session.powerup.shot_cooldown = 0.0
            self.assertIsNotNone(session.handle_shoot())

        before_count = len(session.objects)
        session.step(ARMAMENT_SPAWN_INTERVAL + 0.05)
        self.assertGreater(len(session.objects), before_count)
        session.powerup.update(20.0, session.player)

        # 3. Pieza B con integridad dañada (1 -> 2 restaura radio; 2 -> 3 restaura visibilidad)
        session.player.integrity = 1
        session.player.orbit_radius = ORBIT_RADIUS_DAMAGED
        session.player.target_radius = ORBIT_RADIUS_DAMAGED
        piece_b1 = SpaceObject(
            obj_id=501, obj_type=ObjectType.PIECE_B, variant=0,
            r=session.player.orbit_radius, theta=session.player.theta, v_radial=0.0, omega=0.0,
        )
        session.objects = [piece_b1]
        session.step(0.016)
        self.assertEqual(session.player.integrity, 2)
        self.assertEqual(session.player.target_radius, ORBIT_RADIUS_NORMAL)
        self.assertFalse(session.powerup.is_active)

        piece_b2 = SpaceObject(
            obj_id=502, obj_type=ObjectType.PIECE_B, variant=0,
            r=session.player.orbit_radius, theta=session.player.theta, v_radial=0.0, omega=0.0,
        )
        session.objects = [piece_b2]
        session.step(0.016)
        self.assertEqual(session.player.integrity, 3)
        self.assertFalse(session.powerup.is_active)

        # 4. Pieza B con integridad llena (3/3) otorga power-up
        piece_b3 = SpaceObject(
            obj_id=503, obj_type=ObjectType.PIECE_B, variant=0,
            r=session.player.orbit_radius, theta=session.player.theta, v_radial=0.0, omega=0.0,
        )
        session.objects = [piece_b3]
        session.step(0.016)
        self.assertTrue(session.powerup.is_active)


class TestDomainVictoryRestriction(unittest.TestCase):
    """Pruebas de la condición estricta de victoria (§3.5, §3.9)."""

    def test_five_components_before_180s_triggers_victory(self) -> None:
        session = GameSession()
        session.player.installed_components = 5
        session.stats.stats.time_s = 75.0

        session.step(0.016)
        self.assertTrue(session.is_terminal)
        self.assertEqual(session.stats.stats.result, SessionResult.VICTORY)

    def test_five_components_at_or_after_180s_triggers_victory(self) -> None:
        session = GameSession()
        session.player.installed_components = 5
        session.stats.stats.time_s = 182.5  # Posterior a 180 s

        session.step(0.016)
        self.assertTrue(session.is_terminal)
        self.assertEqual(session.stats.stats.result, SessionResult.VICTORY)


class TestDomainPatternValidator(unittest.TestCase):
    """Pruebas del validador de patrones en tiempo de ejecución (patterns.py)."""

    def test_speed_factor_scales_crossing_time_and_blocks_dense_ring(self) -> None:
        from orivex.config import OMEGA_OBJ_BASE, ORBIT_RADIUS_NORMAL, SPAWN_R0
        from orivex.domain.entities import ObjectState, ObjectType, SpaceObject
        from orivex.domain.patterns import _t_cross, has_escape_strategy

        self.assertAlmostEqual(_t_cross(ORBIT_RADIUS_NORMAL, 1.0), 2 * _t_cross(ORBIT_RADIUS_NORMAL, 2.0))

        # Un anillo completo de misiles alrededor de toda la órbita no tiene escape
        ring = [
            SpaceObject(
                obj_id=i + 1,
                obj_type=ObjectType.MISSILE,
                variant=0,
                r=SPAWN_R0,
                theta=(2.0 * 3.141592653589793 * i) / 24,
                v_radial=45.0 * 1.4,
                omega=OMEGA_OBJ_BASE * 1.4,
                state=ObjectState.ACTIVO,
                pass_threshold=ORBIT_RADIUS_NORMAL,
            )
            for i in range(24)
        ]
        self.assertFalse(has_escape_strategy(ring, ship_theta=0.0, ship_direction=1, orbit_radius=ORBIT_RADIUS_NORMAL, speed_factor=1.4))

    def test_armament_slows_down_ship_orbit_speed(self) -> None:
        from orivex.config import ARMAMENT_SHIP_SPEED_SCALE
        from orivex.domain.powerups import PowerUpKind

        s_norm = GameSession()
        s_arm = GameSession()
        s_arm.powerup.activate_kind(PowerUpKind.ARMAMENT, s_arm.player)

        t0_n = s_norm.player.theta
        t0_a = s_arm.player.theta
        s_norm.step(0.1)
        s_arm.step(0.1)

        d_norm = (s_norm.player.theta - t0_n) % (2.0 * 3.141592653589793)
        d_arm = (s_arm.player.theta - t0_a) % (2.0 * 3.141592653589793)
        self.assertAlmostEqual(d_arm / d_norm, ARMAMENT_SHIP_SPEED_SCALE, places=2)

    def test_object_just_outside_orbit_still_collides_before_pass_threshold(self) -> None:
        session = GameSession()
        # Objeto a orbit_radius + 15 px (aún solapa visualmente con la nave) no debe marcarse EVADIDO antes de tiempo
        debris = SpaceObject(
            obj_id=999,
            obj_type=ObjectType.DEBRIS,
            variant=0,
            r=session.player.orbit_radius + 15.0,
            theta=session.player.theta + 0.01,
            v_radial=0.0,
            omega=0.0,
            state=ObjectState.ACTIVO,
        )
        session.objects.append(debris)
        session.collisions.evaluate_pass_thresholds(session.player, session.objects)
        self.assertEqual(debris.state, ObjectState.ACTIVO)
        contacts = session.collisions.check_ship_collisions(session.player, session.objects)
        self.assertIn(debris, contacts)


if __name__ == "__main__":
    unittest.main()
