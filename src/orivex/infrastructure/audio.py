"""AudioController — Control de audio y síntesis retro (§7.5, REQ-SND, OPEN-14, OPEN-21).

Responsabilidades
----------------
- Inicializar `pygame.mixer` dentro de `try/except` con tolerancia total a fallos.
- **Modo nulo:** Si no hay tarjeta de sonido, driver de audio o dispositivo disponible
  (ej. entornos CI, Docker o Linux sin ALSA/PulseAudio), entra en modo silencioso
  sin interrumpir la simulación ni lanzar excepciones.
- **Síntesis de audio retro:** Genera efectos de sonido procedurales estilo arcade de 8 bits
  (ondas cuadradas y chirps de frecuencia modulada) si no existen archivos .wav en disco.
- Gestión de volumen, silencio (mute con tecla 'M') y persistencia.
"""

from __future__ import annotations

import math
import os
import struct
from pathlib import Path
from typing import Dict, Optional, Tuple

import pygame

from orivex.paths import ASSETS_DIR


SAMPLE_RATE = 22050
BIT_DEPTH = -16
CHANNELS = 1
DEFAULT_VOLUME = 0.7


def _generate_square_tone(
    start_freq: float,
    end_freq: float,
    duration_ms: float,
    volume: float = 0.25,
    sample_rate: int = SAMPLE_RATE,
) -> bytes:
    """Genera bytes PCM 16-bit mono con modulación lineal de tono cuadrado estilo retro."""
    n_samples = int(sample_rate * (duration_ms / 1000.0))
    if n_samples <= 0:
        return b""

    buf = bytearray()
    phase = 0.0

    for i in range(n_samples):
        t = i / float(n_samples)
        freq = start_freq + (end_freq - start_freq) * t
        phase += 2.0 * math.pi * freq / sample_rate
        # Onda cuadrada con envelope decay
        decay = 1.0 - t * 0.5
        val = int(32767 * volume * decay) if math.sin(phase) >= 0 else int(-32767 * volume * decay)
        buf.extend(struct.pack("<h", val))

    return bytes(buf)


def _generate_arpeggio(
    freqs: list[float],
    duration_per_note_ms: float,
    volume: float = 0.25,
    sample_rate: int = SAMPLE_RATE,
) -> bytes:
    """Genera una secuencia de notas cuadradas consecutivas (fanfarria o acorde arpegiado)."""
    buf = bytearray()
    for freq in freqs:
        buf.extend(_generate_square_tone(freq, freq, duration_per_note_ms, volume, sample_rate))
    return bytes(buf)


class AudioController:
    """Controlador central de audio de ORIVEX con soporte de modo nulo y sintetizador retro."""

    def __init__(self, assets_directory: Optional[Path] = None) -> None:
        base_dir = (assets_directory or ASSETS_DIR)
        self.base_assets_dir = base_dir
        self.assets_dir = base_dir / "audio"
        self._initialized: bool = False
        self._null_mode: bool = False
        self._muted: bool = False
        self._volume: float = DEFAULT_VOLUME
        self._music_volume: float = DEFAULT_VOLUME
        self._sfx_volume: float = DEFAULT_VOLUME
        self._music_volume_scale: float = 0.9
        self._music_paused: bool = False
        self._current_music: Optional[str] = None

        self._sounds: Dict[str, pygame.mixer.Sound] = {}

    def init(self) -> None:
        """Intenta inicializar el subsistema mixer de Pygame. Si falla, entra en modo nulo seguro."""
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(
                    frequency=SAMPLE_RATE,
                    size=BIT_DEPTH,
                    channels=CHANNELS,
                    buffer=512,
                )
            self._initialized = True
            self._null_mode = False
            self._load_or_synthesize_sounds()
            self.set_volume(self._volume)
        except Exception:
            # Fallo de hardware de audio: modo nulo
            self._initialized = False
            self._null_mode = True

    SFX_FILE_MAP: Dict[str, str] = {
        "invert_orbit": "redirection.wav",
        "shoot": "shootsound.wav",
        "destroy": "destruction.wav",
        "explosion": "explosion.wav",
        "impact": "lost_integrity.wav",
        "hit_debris": "lost_integrity.wav",
        "fix_integrity": "fix_integrity.wav",
        "intangibility": "intangibilty.mp3",
        "power_up": "intangibilty.mp3",
        "armament": "defenseup.wav",
        "piece_collect": "new_module.wav",
        "component_installed": "new_module.wav",
        "victory": "victory.wav",
        "defeat": "gameover.wav",
    }

    def _load_or_synthesize_sounds(self) -> None:
        """Carga efectos reales desde assets/sound_effects/ (o assets/audio/) con fallback procedural."""
        if self._null_mode or not self._initialized:
            return

        sfx_dir = self.base_assets_dir / "sound_effects"
        sound_keys = [
            "click_ui",
            "target_change",
            "wire_connect",
            "invert_orbit",
            "shoot",
            "impact",
            "hit_debris",
            "fix_integrity",
            "destroy",
            "explosion",
            "piece_collect",
            "component_installed",
            "power_up",
            "intangibility",
            "armament",
            "victory",
            "defeat",
        ]

        loaded_by_file: Dict[str, pygame.mixer.Sound] = {}
        for key in sound_keys:
            loaded = False
            mapped_name = self.SFX_FILE_MAP.get(key)
            if mapped_name:
                if mapped_name in loaded_by_file:
                    self._sounds[key] = loaded_by_file[mapped_name]
                    loaded = True
                else:
                    sfx_path = sfx_dir / mapped_name
                    if sfx_path.is_file():
                        try:
                            snd = pygame.mixer.Sound(str(sfx_path))
                            loaded_by_file[mapped_name] = snd
                            self._sounds[key] = snd
                            loaded = True
                        except Exception:
                            loaded = False

            # Respaldo: archivo .wav en assets/audio/
            if not loaded:
                wav_path = self.assets_dir / f"{key}.wav"
                if wav_path.is_file():
                    try:
                        snd = pygame.mixer.Sound(str(wav_path))
                        self._sounds[key] = snd
                        loaded = True
                    except Exception:
                        loaded = False

            # Si no existe archivo físico, sintetizar onda procedural (§7.5)
            if not loaded:
                synth_snd = self._synthesize_sound(key)
                if synth_snd is not None:
                    self._sounds[key] = synth_snd

    def _synthesize_sound(self, key: str) -> Optional[pygame.mixer.Sound]:
        """Sintetiza efectos de sonido procedurales retro para cada acción del juego."""
        try:
            if key == "click_ui":
                raw = _generate_square_tone(1200, 1000, 20, volume=0.2)
            elif key == "invert_orbit":
                raw = _generate_square_tone(350, 750, 45, volume=0.25)
            elif key == "shoot":
                raw = _generate_square_tone(1400, 250, 60, volume=0.3)
            elif key == "wire_connect":
                raw = _generate_arpeggio([587, 880], 40, volume=0.3)
            elif key == "impact":
                raw = _generate_square_tone(140, 50, 120, volume=0.35)
            elif key == "destroy":
                raw = _generate_square_tone(300, 40, 160, volume=0.4)
            elif key == "piece_collect":
                raw = _generate_arpeggio([523, 659, 784, 1046], 35, volume=0.3)
            elif key == "power_up":
                raw = _generate_arpeggio([440, 554, 659, 880], 45, volume=0.3)
            elif key == "victory":
                raw = _generate_arpeggio([523, 659, 784, 1046, 1318], 80, volume=0.35)
            elif key == "defeat":
                raw = _generate_arpeggio([330, 293, 261, 164], 110, volume=0.35)
            else:
                raw = _generate_square_tone(440, 440, 50, volume=0.2)

            return pygame.mixer.Sound(buffer=raw)
        except Exception:
            return None

    def play(self, sound_name: str) -> None:
        """Reproduce un efecto de sonido si el audio está activo y no está silenciado."""
        if self._null_mode or not self._initialized or self._muted:
            return

        snd = self._sounds.get(sound_name)
        if snd is not None:
            try:
                snd.play()
            except Exception:
                pass

    def stop(self, sound_name: str) -> None:
        """Detiene la reproducción de un efecto de sonido específico si está activo."""
        if self._null_mode or not self._initialized:
            return

        snd = self._sounds.get(sound_name)
        if snd is not None:
            try:
                snd.stop()
            except Exception:
                pass

    def _apply_volumes(self) -> None:
        """Aplica los volúmenes independientes de efectos y música al mixer."""
        if self._null_mode or not self._initialized:
            return
        sfx_actual = 0.0 if self._muted else self._sfx_volume
        music_actual = 0.0 if self._muted else (self._music_volume * self._music_volume_scale)
        for snd in self._sounds.values():
            try:
                snd.set_volume(sfx_actual)
            except Exception:
                pass
        try:
            pygame.mixer.music.set_volume(music_actual)
        except Exception:
            pass

    def set_volume(self, volume: float) -> None:
        """Establece el volumen maestro (0.0 .. 1.0) sincronizando música y efectos."""
        clamped = max(0.0, min(1.0, float(volume)))
        self._volume = clamped
        self._music_volume = clamped
        self._sfx_volume = clamped
        self._apply_volumes()

    def set_music_volume(self, volume: float) -> None:
        """Establece el volumen independiente de la música (0.0 .. 1.0)."""
        self._music_volume = max(0.0, min(1.0, float(volume)))
        self._apply_volumes()

    def get_music_volume(self) -> float:
        """Devuelve el volumen actual de música (0.0 .. 1.0)."""
        return self._music_volume

    def set_sfx_volume(self, volume: float) -> None:
        """Establece el volumen independiente de los efectos de sonido (0.0 .. 1.0)."""
        self._sfx_volume = max(0.0, min(1.0, float(volume)))
        self._apply_volumes()

    def get_sfx_volume(self) -> float:
        """Devuelve el volumen actual de efectos de sonido (0.0 .. 1.0)."""
        return self._sfx_volume

    def play_music(self, filename: str, loops: int = -1) -> None:
        """Carga y reproduce una pista de música desde assets/ sin reiniciar si ya suena."""
        if self._null_mode or not self._initialized:
            self._current_music = filename
            return

        try:
            if self._current_music == filename and pygame.mixer.music.get_busy():
                if self._music_paused:
                    self.unpause_music()
                return

            track_path = self.base_assets_dir / filename
            if not track_path.is_file():
                return

            pygame.mixer.music.load(str(track_path))
            actual_vol = 0.0 if self._muted else self._music_volume
            pygame.mixer.music.set_volume(actual_vol * self._music_volume_scale)
            pygame.mixer.music.play(loops=loops)
            self._current_music = filename
            self._music_paused = False
        except Exception:
            pass

    def stop_music(self) -> None:
        """Detiene la música de fondo actual."""
        self._current_music = None
        self._music_paused = False
        if self._initialized and not self._null_mode:
            try:
                pygame.mixer.music.stop()
            except Exception:
                pass

    def get_volume(self) -> float:
        """Devuelve el volumen maestro actual."""
        return self._volume

    def toggle_mute(self) -> bool:
        """Conmuta el estado de silencio (True = Muteado, False = Desmuteado)."""
        self._muted = not self._muted
        self._apply_volumes()
        return self._muted

    def is_muted(self) -> bool:
        """Indica si el audio está silenciado o en modo nulo."""
        return self._muted or self._null_mode

    def pause_music(self) -> None:
        """Pausa la música de fondo si estuviera sonando."""
        if self._initialized and not self._null_mode:
            try:
                pygame.mixer.music.pause()
                self._music_paused = True
            except Exception:
                pass

    def unpause_music(self) -> None:
        """Reanuda la música de fondo."""
        if self._initialized and not self._null_mode:
            try:
                pygame.mixer.music.unpause()
                self._music_paused = False
            except Exception:
                pass

    def is_music_paused(self) -> bool:
        """Devuelve si la música está pausada."""
        return self._music_paused
