"""Módulo para resolución centralizada de rutas de assets y datos de usuario."""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Raíz del proyecto
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

# Directorio de assets (recursos del juego, compatible con código fuente y PyInstaller)
if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
    ASSETS_DIR = Path(sys._MEIPASS) / "assets"
else:
    ASSETS_DIR = PROJECT_ROOT / "assets"
    if not ASSETS_DIR.exists() and (PROJECT_ROOT / "resources").exists():
        # Respaldo transparente si aún no se ha renombrado resources a assets
        ASSETS_DIR = PROJECT_ROOT / "resources"


def resource_path(relative_path: str | Path) -> Path:
    """Devuelve la ruta absoluta a un recurso, compatible con desarrollo y PyInstaller."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        base_dir = Path(sys._MEIPASS) / "assets"
    else:
        base_dir = ASSETS_DIR
    return (base_dir / relative_path).resolve()


def user_data_dir() -> Path:
    """Devuelve la ruta al directorio de datos persistentes del usuario por plataforma."""
    if sys.platform.startswith("win"):
        appdata = os.environ.get("APPDATA")
        base = Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
        data_dir = base / "ORIVEX"
    elif sys.platform == "darwin":
        data_dir = Path.home() / "Library" / "Application Support" / "ORIVEX"
    else:
        # Linux / Unix XDG
        xdg_data = os.environ.get("XDG_DATA_HOME")
        if xdg_data:
            data_dir = Path(xdg_data) / "orivex"
        else:
            data_dir = Path.home() / ".local" / "share" / "orivex"

    try:
        data_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        # Respaldo tolerante si no hay permisos de escritura en la carpeta de sistema
        data_dir = PROJECT_ROOT / "user_data"
        data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir
