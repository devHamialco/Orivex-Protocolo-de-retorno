"""Persistencia local JSON atómica y tolerante a fallos (§7.6, REQ-SAVE)."""

from __future__ import annotations

import datetime
import json
import logging
import os
import shutil
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Optional

from orivex.config import SessionResult, ShipColor, ShipModel
from orivex.domain.entities import PlayerProfile
from orivex.paths import user_data_dir

logger = logging.getLogger(__name__)

SCHEMA_VERSION = 1


@dataclass
class GameSettings:
    """Configuraciones del usuario almacenadas."""
    ship_model: ShipModel = ShipModel.LICEN_L1
    ship_color: ShipColor = ShipColor.BLUE
    crew_name: str = "Tripulante"
    ship_name: str = "Nave"
    volume: float = 0.7
    music_volume: float = 0.7
    sfx_volume: float = 0.7
    muted: bool = False


@dataclass
class ModelRecord:
    """Récords independientes por modelo de nave (§3.9, §7.6)."""
    last: Optional[dict[str, Any]] = None
    best_score: Optional[int] = None
    best_time_s: Optional[float] = None


class SaveRepository:
    """Gestiona la lectura y escritura atómica del archivo save.json."""

    def __init__(self, directory: Optional[Path] = None) -> None:
        self.directory = directory or user_data_dir()
        self.save_file = self.directory / "save.json"

        self.settings = GameSettings()
        self.records: dict[str, ModelRecord] = {
            ShipModel.LICEN_L1.value: ModelRecord(),
            ShipModel.MAES_M2.value: ModelRecord(),
            ShipModel.DOCTO_D3.value: ModelRecord(),
        }

        self.load()

    def load(self) -> None:
        """Carga datos desde save.json con validación tolerante a fallos."""
        if not self.save_file.exists():
            self.save()
            return

        try:
            with open(self.save_file, "r", encoding="utf-8") as f:
                data = json.load(f)

            if not isinstance(data, dict):
                raise ValueError("El archivo JSON no contiene un diccionario raíz")

            # Cargar configuración de manera tolerante
            raw_settings = data.get("settings", {})
            if isinstance(raw_settings, dict):
                model_str = raw_settings.get("ship_model")
                if model_str in [m.value for m in ShipModel]:
                    self.settings.ship_model = ShipModel(model_str)

                color_str = raw_settings.get("ship_color")
                if color_str in [c.value for c in ShipColor]:
                    self.settings.ship_color = ShipColor(color_str)

                crew = raw_settings.get("crew_name")
                if isinstance(crew, str) and 1 <= len(crew.strip()) <= 12:
                    self.settings.crew_name = crew.strip()

                ship = raw_settings.get("ship_name")
                if isinstance(ship, str) and 1 <= len(ship.strip()) <= 12:
                    self.settings.ship_name = ship.strip()

                vol = raw_settings.get("volume")
                if isinstance(vol, (int, float)):
                    self.settings.volume = max(0.0, min(1.0, float(vol)))
                    self.settings.music_volume = self.settings.volume
                    self.settings.sfx_volume = self.settings.volume

                m_vol = raw_settings.get("music_volume")
                if isinstance(m_vol, (int, float)):
                    self.settings.music_volume = max(0.0, min(1.0, float(m_vol)))

                s_vol = raw_settings.get("sfx_volume")
                if isinstance(s_vol, (int, float)):
                    self.settings.sfx_volume = max(0.0, min(1.0, float(s_vol)))

                mute = raw_settings.get("muted")
                if isinstance(mute, bool):
                    self.settings.muted = mute

            # Cargar récords
            raw_records = data.get("records", {})
            if isinstance(raw_records, dict):
                for model in ShipModel:
                    m_val = model.value
                    if m_val in raw_records and isinstance(raw_records[m_val], dict):
                        m_data = raw_records[m_val]
                        rec = ModelRecord()
                        if isinstance(m_data.get("last"), dict):
                            rec.last = m_data["last"]
                        if isinstance(m_data.get("best_score"), int):
                            rec.best_score = m_data["best_score"]
                        if isinstance(m_data.get("best_time_s"), (int, float)):
                            rec.best_time_s = float(m_data["best_time_s"])
                        self.records[m_val] = rec

        except Exception as e:
            logger.warning("Error leyendo %s: %s. Creando respaldo y restaurando defaults.", self.save_file, e)
            self._backup_corrupt_file()
            self.save()

    def _backup_corrupt_file(self) -> None:
        """Conserva una copia del archivo corrupto con timestamp (§7.6)."""
        try:
            timestamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
            corrupt_dest = self.directory / f"save.corrupt-{timestamp}.json"
            shutil.copy2(self.save_file, corrupt_dest)
            logger.info("Respaldo guardado en: %s", corrupt_dest)
        except Exception as err:
            logger.error("No se pudo respaldar el archivo corrupto: %s", err)

    def save(self) -> None:
        """Escritura atómica mediante archivo temporal y os.replace (§7.6)."""
        data = {
            "schema_version": SCHEMA_VERSION,
            "settings": {
                "ship_model": self.settings.ship_model.value,
                "ship_color": self.settings.ship_color.value,
                "crew_name": self.settings.crew_name,
                "ship_name": self.settings.ship_name,
                "volume": round(self.settings.volume, 2),
                "music_volume": round(self.settings.music_volume, 2),
                "sfx_volume": round(self.settings.sfx_volume, 2),
                "muted": self.settings.muted,
            },
            "records": {
                m_val: asdict(rec) for m_val, rec in self.records.items()
            },
        }

        tmp_file = self.directory / "save.json.tmp"
        try:
            with open(tmp_file, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())

            os.replace(tmp_file, self.save_file)
        except Exception as e:
            logger.error("Error al guardar save.json: %s", e)
            if tmp_file.exists():
                try:
                    tmp_file.unlink()
                except OSError:
                    pass

    def record_run_result(
        self,
        model: ShipModel,
        result: SessionResult,
        score: int,
        time_s: float,
        evaded: int,
        destroyed: int,
        components: int,
        integrity: int,
        seed: int,
    ) -> None:
        """Registra el resultado de una partida y actualiza récords si fue victoria (§3.9, §7.6)."""
        timestamp = datetime.datetime.now().isoformat(timespec="seconds")
        last_entry = {
            "result": result.value,
            "score": score,
            "time_s": round(time_s, 2),
            "evaded": evaded,
            "destroyed": destroyed,
            "components": components,
            "integrity": integrity,
            "seed": seed,
            "timestamp": timestamp,
        }

        m_key = model.value
        if m_key not in self.records:
            self.records[m_key] = ModelRecord()

        rec = self.records[m_key]
        rec.last = last_entry

        # Solo las victorias compiten por récord (§3.9)
        if result == SessionResult.VICTORY:
            if rec.best_score is None or score > rec.best_score:
                rec.best_score = score
            if rec.best_time_s is None or time_s < rec.best_time_s:
                rec.best_time_s = round(time_s, 2)

        self.save()
