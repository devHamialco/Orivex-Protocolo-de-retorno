"""Métricas, contadores y cálculo de resultados de partida (§3.9)."""

from __future__ import annotations

from orivex.config import SessionResult, calculate_score
from orivex.domain.entities import PlayerState, RunStatistics


class StatisticsSystem:
    """Acumula eventos de la partida y calcula la puntuación oficial."""

    def __init__(self, seed: int = 0) -> None:
        self.stats = RunStatistics(seed=seed)

    def add_time(self, dt: float) -> None:
        """Añade tiempo de simulación activa (las pausas no suman)."""
        if self.stats.result == SessionResult.IN_PROGRESS:
            self.stats.time_s += dt

    def register_evasion(self) -> None:
        """Registra una amenaza evadida exitosamente."""
        if self.stats.result == SessionResult.IN_PROGRESS:
            self.stats.evaded_threats += 1

    def register_destruction(self) -> None:
        """Registra una amenaza destruida por armamento."""
        if self.stats.result == SessionResult.IN_PROGRESS:
            self.stats.destroyed_threats += 1

    def set_result(self, result: SessionResult) -> None:
        """Fija el resultado terminal de la sesión."""
        self.stats.result = result

    def get_final_score(self, player: PlayerState) -> int:
        """Calcula la puntuación formal según el estado final."""
        return calculate_score(
            result=self.stats.result,
            evaded=self.stats.evaded_threats,
            destroyed=self.stats.destroyed_threats,
            components=player.installed_components,
            integrity=player.integrity,
            time_s=self.stats.time_s,
        )
