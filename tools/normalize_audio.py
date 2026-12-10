"""Utilidad de normalización de audio para la música y los efectos de sonido de ORIVEX.

Mide los niveles de RMS activo y pico (dBFS) de todas las pistas musicales en ``assets/``
y los efectos en ``assets/sound_effects/``, y los normaliza a una sonoridad objetivo
unificada usando ``ffmpeg`` con limitador suave de pico para evitar saturación (clipping).

Uso:
    python tools/normalize_audio.py --dry-run
    python tools/normalize_audio.py
    python tools/normalize_audio.py --target-db -16.0
"""

from __future__ import annotations

import argparse
import math
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Optional

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ASSETS_DIR = PROJECT_ROOT / "assets"
SFX_DIR = ASSETS_DIR / "sound_effects"
SUPPORTED_EXTS = {".wav", ".mp3", ".ogg"}

DEFAULT_TARGET_RMS_DB = -16.0
DEFAULT_PEAK_CEILING_LINEAR = 0.891  # ~ -1.0 dBFS
SILENCE_GATE_LINEAR = 10.0 ** (-50.0 / 20.0)


@dataclass(frozen=True)
class AudioStats:
    path: Path
    duration_s: float
    rms_db: float
    active_rms_db: float
    peak_db: float


def _require_ffmpeg() -> str:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError(
            "ffmpeg is required to normalize audio files (supports 16/24-bit PCM, "
            "32-bit float WAV, and MP3). Install ffmpeg and retry."
        )
    return ffmpeg


def collect_audio_files(assets_dir: Path = ASSETS_DIR) -> List[Path]:
    """Devuelve la lista ordenada de pistas musicales en assets/ y SFX en assets/sound_effects/."""
    files: List[Path] = []
    if assets_dir.is_dir():
        for p in sorted(assets_dir.iterdir()):
            if p.is_file() and p.suffix.lower() in SUPPORTED_EXTS:
                files.append(p)
    sfx_dir = assets_dir / "sound_effects"
    if sfx_dir.is_dir():
        for p in sorted(sfx_dir.iterdir()):
            if p.is_file() and p.suffix.lower() in SUPPORTED_EXTS:
                files.append(p)
    return files


def measure_audio(path: Path, ffmpeg_bin: str) -> AudioStats:
    """Decodifica cualquier archivo de audio soportado a PCM float32 vía ffmpeg y calcula métricas dBFS."""
    cmd = [
        ffmpeg_bin,
        "-v", "error",
        "-i", str(path),
        "-f", "f32le",
        "-acodec", "pcm_f32le",
        "-ac", "2",
        "-ar", "44100",
        "pipe:1",
    ]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
    samples = np.frombuffer(proc.stdout, dtype=np.float32)
    if samples.size == 0:
        return AudioStats(path=path, duration_s=0.0, rms_db=-999.0, active_rms_db=-999.0, peak_db=-999.0)

    duration_s = (samples.size / 2) / 44100.0
    abs_samples = np.abs(samples)
    peak = float(np.max(abs_samples))
    rms = float(np.sqrt(np.mean(np.square(samples, dtype=np.float64))))

    active = samples[abs_samples >= SILENCE_GATE_LINEAR]
    if active.size > 0:
        active_rms = float(np.sqrt(np.mean(np.square(active, dtype=np.float64))))
    else:
        active_rms = rms

    def _to_db(val: float) -> float:
        return 20.0 * math.log10(val) if val > 0.0 else -999.0

    return AudioStats(
        path=path,
        duration_s=duration_s,
        rms_db=_to_db(rms),
        active_rms_db=_to_db(active_rms),
        peak_db=_to_db(peak),
    )


def normalize_file(
    path: Path,
    target_rms_db: float,
    ffmpeg_bin: str,
    tolerance_db: float = 0.5,
) -> tuple[AudioStats, Optional[AudioStats], float]:
    """Normaliza un archivo de audio a target_rms_db usando RMS activo y limitador suave.

    Devuelve (estadísticas_antes, estadísticas_después_o_None_si_se_omitió, ganancia_aplicada_db).
    """
    before = measure_audio(path, ffmpeg_bin)
    if before.active_rms_db <= -90.0:
        return before, None, 0.0

    gain_db = target_rms_db - before.active_rms_db
    if abs(gain_db) < tolerance_db and before.peak_db <= -0.5:
        return before, before, 0.0

    # El limitador suave evita saturación al amplificar sonidos con picos altos.
    filter_chain = (
        f"volume={gain_db:.2f}dB,"
        f"alimiter=limit={DEFAULT_PEAK_CEILING_LINEAR}:attack=2:release=40:level=false"
    )

    ext = path.suffix.lower()
    fd, tmp_name = tempfile.mkstemp(prefix=".norm_", suffix=ext, dir=str(path.parent))
    os.close(fd)
    tmp_path = Path(tmp_name)

    try:
        cmd = [
            ffmpeg_bin,
            "-y",
            "-v", "error",
            "-i", str(path),
            "-af", filter_chain,
        ]
        if ext == ".wav":
            # WAV PCM estándar de 16 bits para máxima compatibilidad con Pygame/SDL.
            cmd.extend(["-c:a", "pcm_s16le", "-ar", "44100"])
        elif ext == ".mp3":
            cmd.extend(["-c:a", "libmp3lame", "-b:a", "192k"])
        cmd.append(str(tmp_path))

        subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
        os.replace(str(tmp_path), str(path))
    except Exception:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        raise

    after = measure_audio(path, ffmpeg_bin)
    return before, after, gain_db


def _rel(path: Path) -> str:
    try:
        return str(path.relative_to(PROJECT_ROOT))
    except ValueError:
        return str(path)


def run(files: Iterable[Path], target_db: float, dry_run: bool) -> int:
    ffmpeg_bin = _require_ffmpeg()
    file_list = list(files)
    if not file_list:
        print("No audio files found.")
        return 0

    mode = "DRY-RUN" if dry_run else "NORMALIZE"
    print(f"[{mode}] Target active RMS: {target_db:.1f} dBFS | Files: {len(file_list)}")
    print(f"{'File':<42} {'Dur':>5} {'Before':>8} {'Gain':>7} {'After':>8} {'Peak':>7}")
    print("-" * 82)

    errors = 0
    for path in file_list:
        rel = _rel(path)
        try:
            if dry_run:
                st = measure_audio(path, ffmpeg_bin)
                gain = target_db - st.active_rms_db if st.active_rms_db > -90.0 else 0.0
                print(f"{rel:<42} {st.duration_s:>4.1f}s {st.active_rms_db:>7.1f} {gain:>+6.1f} {'(skip)':>8} {st.peak_db:>6.1f}")
            else:
                before, after, gain = normalize_file(path, target_db, ffmpeg_bin)
                after_db = f"{after.active_rms_db:>7.1f}" if after else "   skip"
                peak_db = f"{after.peak_db:>6.1f}" if after else f"{before.peak_db:>6.1f}"
                print(f"{rel:<42} {before.duration_s:>4.1f}s {before.active_rms_db:>7.1f} {gain:>+6.1f} {after_db} {peak_db}")
        except PermissionError:
            errors += 1
            print(f"{rel:<42} ERROR: file is locked (close the game and retry)")
        except Exception as exc:
            errors += 1
            print(f"{rel:<42} ERROR: {exc}")

    return 1 if errors else 0


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Normalize ORIVEX music and SFX loudness.")
    parser.add_argument(
        "--target-db",
        type=float,
        default=DEFAULT_TARGET_RMS_DB,
        help=f"Target active RMS in dBFS (default: {DEFAULT_TARGET_RMS_DB})",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Measure and report levels without modifying any files.",
    )
    args = parser.parse_args(argv)
    files = collect_audio_files(ASSETS_DIR)
    return run(files, target_db=args.target_db, dry_run=args.dry_run)


if __name__ == "__main__":
    sys.exit(main())
