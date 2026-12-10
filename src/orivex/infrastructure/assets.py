"""AssetManager — Carga, recorte por manifiesto y recoloreo estricto de sprites (§7.3, OPEN-19)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Optional, Tuple

import pygame

from orivex.paths import ASSETS_DIR


class AssetManager:
    """Gestor centralizado de sprites, recorte de hojas y recoloreo por máscara binaria."""

    def __init__(self, assets_directory: Optional[Path] = None) -> None:
        self.assets_dir = (assets_directory or ASSETS_DIR).resolve()
        self._raw_sheets: Dict[str, pygame.Surface] = {}
        self._sprite_cache: Dict[Tuple[str, Optional[Tuple[int, int, int]], int, Optional[Tuple[int, int]]], pygame.Surface] = {}

        # Cargar manifiesto si existe
        self.manifest: dict = {}
        manifest_path = self.assets_dir / "manifest.json"
        if manifest_path.is_file():
            try:
                with open(manifest_path, "r", encoding="utf-8") as f:
                    self.manifest = json.load(f)
            except Exception as e:
                print(f"Advertencia: no se pudo leer manifest.json: {e}")

    def _get_raw_sheet(self, filename: str) -> pygame.Surface:
        """Carga y mantiene en memoria las hojas de sprites completas sin duplicar lecturas de disco."""
        if filename not in self._raw_sheets:
            file_path = self.assets_dir / filename
            if not file_path.is_file():
                raise FileNotFoundError(f"No se encontró la hoja de assets: {file_path}")
            self._raw_sheets[filename] = pygame.image.load(str(file_path))
        return self._raw_sheets[filename]

    def get_sprite(
        self,
        sprite_name: str,
        color: Optional[Tuple[int, int, int]] = None,
        orientation: int = 0,
        scale: Optional[Tuple[int, int]] = None,
    ) -> pygame.Surface:
        """Obtiene un sprite recortado, recoloreado con máscara binaria y escalado."""
        cache_key = (sprite_name, color, orientation, scale)
        if cache_key in self._sprite_cache:
            return self._sprite_cache[cache_key]

        surf = self._extract_sprite_from_manifest(sprite_name)
        is_two_tone = sprite_name == "emblem" or sprite_name.startswith(("intro12:", "intro3:", "debris_"))

        # Para sprites de dos tonos (emblema, naves de intro y chatarra), escalar primero
        # con smoothscale y luego recolorear con umbrales estrictos para preservar trazos
        # oscuros internos y evitar halos claros en los bordes exteriores.
        if is_two_tone:
            if orientation != 0:
                surf = pygame.transform.rotate(surf, orientation)
            if scale is not None:
                surf = (
                    pygame.transform.smoothscale(surf, scale)
                    if surf.get_bitsize() in (24, 32)
                    else pygame.transform.scale(surf, scale)
                )
            if color is not None:
                surf = self._recolor_two_tone(surf, color)
            self._sprite_cache[cache_key] = surf
            return surf

        # 1. Recoloreo por máscara binaria si se solicitó color (§7.3)
        if color is not None:
            surf = self._recolor_with_mask(surf, color)

        # 2. Rotación si se solicitó (múltiplos de 90°)
        if orientation != 0:
            surf = pygame.transform.rotate(surf, orientation)

        # 3. Escala sin interpolación (pixel-art limpio)
        if scale is not None:
            surf = pygame.transform.scale(surf, scale)

        self._sprite_cache[cache_key] = surf
        return surf

    def _extract_sprite_from_manifest(self, sprite_name: str) -> pygame.Surface:
        """Recorta la región exacta del sprite según el manifiesto."""
        # 1. Naves
        ships = self.manifest.get("ships", {})
        if sprite_name in ships:
            info = ships[sprite_name]
            sheet = self._get_raw_sheet(info["file"])
            rect = pygame.Rect(*info["rect"])
            sub = sheet.subsurface(rect).copy()

            # Quitar fondo si tiene colorkey definido (ej. #101820 en player.png)
            if "bg_colorkey" in info:
                bg = tuple(info["bg_colorkey"])
                w, h = sub.get_size()
                mask = pygame.Mask((w, h))
                for x in range(w):
                    for y in range(h):
                        c = sub.get_at((x, y))
                        if abs(c[0] - bg[0]) > 10 or abs(c[1] - bg[1]) > 10 or abs(c[2] - bg[2]) > 10:
                            mask.set_at((x, y), 1)
                sub = mask.to_surface(setcolor=(255, 255, 255), unsetcolor=(0, 0, 0, 0))

            return sub

        # 2. Objetos espaciales (basura, misiles, piezas)
        objects = self.manifest.get("objects", {})
        if sprite_name in objects:
            info = objects[sprite_name]
            sheet = self._get_raw_sheet(info["file"])
            rect = pygame.Rect(*info["rect"])
            return sheet.subsurface(rect).copy()

        # 3. Planeta
        if sprite_name == "planet" and "planet" in self.manifest:
            info = self.manifest["planet"]
            sheet = self._get_raw_sheet(info["file"])
            rect = pygame.Rect(*info["rect"])
            return sheet.subsurface(rect).copy()

        # 4. Emblema
        if sprite_name == "emblem" and "emblem" in self.manifest:
            info = self.manifest["emblem"]
            sheet = self._get_raw_sheet(info["file"])
            rect = pygame.Rect(*info["rect"])
            return sheet.subsurface(rect).copy()

        # 5. Sprites de naves para escenas de introducción
        if sprite_name.startswith("intro12:"):
            model = sprite_name.split(":", 1)[1]
            info = self.manifest.get("intro_ships_12", {}).get(model)
            if info:
                sheet = self._get_raw_sheet(info["file"])
                return sheet.subsurface(pygame.Rect(*info["rect"])).copy()
        if sprite_name.startswith("intro3:"):
            model = sprite_name.split(":", 1)[1]
            info = self.manifest.get("intro_ships_3", {}).get(model)
            if info:
                sheet = self._get_raw_sheet(info["file"])
                return sheet.subsurface(pygame.Rect(*info["rect"])).copy()

        # 6. Iconos de botones UI (botones.png)
        buttons = self.manifest.get("buttons", {})
        if sprite_name in buttons:
            info = buttons[sprite_name]
            sheet = self._get_raw_sheet(info["file"])
            return sheet.subsurface(pygame.Rect(*info["rect"])).copy()

        # Respaldo si no está en manifest: intentar cargar archivo directo
        return self._get_raw_sheet(sprite_name).copy()

    @staticmethod
    def _recolor_with_mask(surface: pygame.Surface, color: Tuple[int, int, int]) -> pygame.Surface:
        """Aplica recoloración binaria estricta usando pygame.mask.to_surface.
        Garantiza que ningún pixel tenga colores intermedios fuera de la paleta (§7.2, §7.3).
        """
        mask = pygame.mask.from_surface(surface)
        recolored = mask.to_surface(setcolor=color, unsetcolor=(0, 0, 0, 0))
        return recolored

    @staticmethod
    def _recolor_two_tone(
        surface: pygame.Surface,
        light_color: Tuple[int, int, int],
        dark_color: Tuple[int, int, int] = (16, 24, 32),
    ) -> pygame.Surface:
        """Recolorea sprites de dos tonos: píxeles claros -> light_color, oscuros -> dark_color."""
        src = surface.convert_alpha() if pygame.display.get_surface() else surface
        base_mask = pygame.mask.from_surface(src, 180)
        result = base_mask.to_surface(setcolor=dark_color, unsetcolor=(0, 0, 0, 0))
        light_mask = pygame.mask.from_threshold(src, (220, 220, 220, 255), (55, 55, 55, 35))
        light_surf = light_mask.to_surface(setcolor=light_color, unsetcolor=(0, 0, 0, 0))
        result.blit(light_surf, (0, 0))
        return result

    def release(self) -> None:
        """Libera la caché de superficies."""
        self._sprite_cache.clear()
        self._raw_sheets.clear()
