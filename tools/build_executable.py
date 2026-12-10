"""Script de construcción de binario standalone con PyInstaller (§7.7, REQ-DEP).

Genera la distribución ejecutable de ORIVEX en la carpeta `dist/ORIVEX/`
con todos los assets empaquetados e independientes de Python instalado.

Uso:
    python tools/build_executable.py [--onefile]
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def build(onefile: bool = False) -> int:
    print("=" * 60)
    print("  ORIVEX // Construcción de Ejecutable Standalone")
    print("=" * 60)

    # Verificar que existen los assets y el manifiesto
    assets_dir = PROJECT_ROOT / "assets"
    manifest_file = assets_dir / "manifest.json"
    if not manifest_file.is_file():
        print(f"ERROR: No se encontró el manifiesto de assets en {manifest_file}")
        return 1

    entry_point = PROJECT_ROOT / "run_orivex.py"
    if not entry_point.is_file():
        print(f"ERROR: No se encontró el entrypoint en {entry_point}")
        return 1

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--name", "ORIVEX",
        "--paths", str(PROJECT_ROOT / "src"),
        "--add-data", f"{assets_dir};assets",
        "--windowed",  # Sin ventana de consola en producción
    ]

    if onefile:
        cmd.append("--onefile")
    else:
        cmd.append("--onedir")

    cmd.append(str(entry_point))

    print(f"Ejecutando comando PyInstaller:\n{' '.join(cmd)}\n")
    ret = subprocess.run(cmd, cwd=str(PROJECT_ROOT))
    if ret.returncode != 0:
        print("\nERROR: Falló la compilación de PyInstaller.")
        return ret.returncode

    dist_dir = PROJECT_ROOT / "dist" / "ORIVEX"
    exe_file = dist_dir / "ORIVEX.exe" if not onefile else PROJECT_ROOT / "dist" / "ORIVEX.exe"

    if exe_file.exists():
        print("\n" + "=" * 60)
        print("  CONSTRUCCIÓN EXITOSA")
        print(f"  Ejecutable generado en: {exe_file}")
        print("=" * 60)
        return 0
    else:
        print(f"\nADVERTENCIA: No se encontró el ejecutable en {exe_file}")
        return 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Empaquetar ORIVEX con PyInstaller")
    parser.add_argument("--onefile", action="store_true", help="Generar un único archivo .exe")
    args = parser.parse_args()

    sys.exit(build(onefile=args.onefile))
