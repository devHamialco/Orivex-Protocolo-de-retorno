"""InputAdapter — Traducción de eventos Pygame a acciones del juego (§3.2, REQ-INPUT).

Convención de entrada
--------------------
- Los eventos físicos (teclado, ratón) se traducen a *acciones* abstractas que
  la escena o el director de simulación consumen.
- Las acciones son strings: ``"INVERT_DIR"``, ``"CYCLE_TARGET_L"``, etc.
- Cada escena / modo operativo decide qué hacer con cada acción.

Acción ↔ Mapeo de teclas (REQ-INPUT, OPEN-12)
----------------------------------------------
| Acción         | Tecla          | Comentario                              |
|----------------|----------------|-----------------------------------------|
| INVERT_DIR     | ESPACIO        | SOLO KEYDOWN; una pulsación = un giro   |
| CYCLE_TARGET_L | Flecha izq.     | Modo armamento: recorrer objetivos        |
| CYCLE_TARGET_R | Flecha der.     | Modo armamento: recorrer objetivos        |
| SHOOT          | ENTER (numérico)| Modo armamento: disparar                |
| PAUSE          | P / ESC        | Pausa / reanudar / salir al menú        |
| MUTE           | Botón silencio | Conmuta mute sin perder volumen previo    |
| VOL_UP / VOL_DN| Rueda ratón /  | Ajustar volumen (bonus)                 |

Detalle OPEN-12
---------------
- ESPACIO invierte el sentido **solo en el evento `KEYDOWN`**, un giro por pulsación,
  ignorando teclas mantenidas y la repetición del sistema.
- Si hay varios eventos en el mismo frame, se aplican en orden.
- En menú, ESPACIO escribe un espacio en un campo de texto enfocado y no tiene otra función.
"""

from __future__ import annotations

from typing import Dict, Optional, Tuple

import pygame

from orivex.config import (
    ShipModel,
)


# ---------------------------------------------------------------------------
# Acciones posibles (compatibles con la constante REQ-INPUT / SDD §3.2)
# ---------------------------------------------------------------------------

class Action:
    """Acciones estandarizadas que el InputAdapter puede generar."""

    INVERT_DIR = "INVERT_DIR"          # ESPACIO: invertir sentido orbital
    CYCLE_TARGET_L = "CYCLE_TARGET_L"  # Flecha izq: objetivo anterior (armamento)
    CYCLE_TARGET_R = "CYCLE_TARGET_R"  # Flecha der: objetivo siguiente (armamento)
    SHOOT = "SHOOT"                    # ENTER: disparar proyectil
    PAUSE = "PAUSE"                    # P o ESC: pausar
    TOGGLE_MUTE = "TOGGLE_MUTE"        # Botón silencio
    VOL_UP = "VOL_UP"                  # Rueda hacia arriba
    VOL_DOWN = "VOL_DOWN"              # Rueda hacia abajo
    TEXT_INPUT = "TEXT_INPUT"          # Carácter para campos de texto
    NOTHING = "NOTHING"                # Sin acción relevante


# ---------------------------------------------------------------------------
# InputAdapter
# ---------------------------------------------------------------------------

class InputAdapter:
    """Convierte eventos Pygame en acciones de juego.

    El mapa teclas→acción es configurable por escena y modo operativo.
    La lógica central (ESPACIO → INVERT_DIR en KEYDOWN, etc.) vive aquí
    para no duplicarla en cada escena.
    """

    def __init__(self) -> None:
        # Mapa de teclas normales a acciones (según REQ-INPUT §3.2)
        self._key_to_action: Dict[int, str] = {
            # Espacio → INVERT_DIR solo en KEYDOWN (el handler lo decidirá)
            pygame.K_SPACE: Action.INVERT_DIR,
            # A / D para cambio de objetivo (modo armamento)
            pygame.K_a: Action.CYCLE_TARGET_L,
            pygame.K_d: Action.CYCLE_TARGET_R,
            # Enter o W para disparar
            pygame.K_KP_ENTER: Action.SHOOT,
            pygame.K_RETURN: Action.SHOOT,
            pygame.K_w: Action.SHOOT,
            # ESC para pausa
            pygame.K_ESCAPE: Action.PAUSE,
        }
        # Caracteres para campos de texto (solo en menú/nombres)
        self._text_chars: Dict[int, str] = {}
        for k in [
            pygame.K_a,
            pygame.K_b,
            pygame.K_c,
            pygame.K_d,
            pygame.K_e,
            pygame.K_f,
            pygame.K_g,
            pygame.K_h,
            pygame.K_i,
            pygame.K_j,
            pygame.K_k,
            pygame.K_l,
            pygame.K_m,
            pygame.K_n,
            pygame.K_o,
            pygame.K_p,
            pygame.K_q,
            pygame.K_r,
            pygame.K_s,
            pygame.K_t,
            pygame.K_u,
            pygame.K_v,
            pygame.K_w,
            pygame.K_x,
            pygame.K_y,
            pygame.K_z,
            pygame.K_0,
            pygame.K_1,
            pygame.K_2,
            pygame.K_3,
            pygame.K_4,
            pygame.K_5,
            pygame.K_6,
            pygame.K_7,
            pygame.K_8,
            pygame.K_9,
            pygame.K_SPACE,
            pygame.K_BACKSPACE,
            pygame.K_RETURN,
            pygame.K_MINUS,
            pygame.K_PERIOD,
        ]:
            # Mapeo simple: el nombre del clave como minúscula
            self._text_chars[k] = pygame.key.name(k)

    # -----------------------------------------------------------------
    # API principal
    # -----------------------------------------------------------------

    def handle_event(self, event: pygame.event.Event) -> Optional[str]:
        """Devuelve la acción asociada al evento, o ``None`` si no es relevante."""

        if event.type == pygame.KEYDOWN:
            return self._handle_keydown(event.key)
        elif event.type == pygame.KEYUP:
            # Soltar ESPACIO no tiene acción (el spec dice "un giro por pulsación")
            return None
        elif hasattr(pygame, "TEXTINPUT") and event.type == pygame.TEXTINPUT:
            # Para eventos de texto (campos de entrada)
            return self._handle_text_event(getattr(event, "text", ""), "")
        elif event.type == pygame.MOUSEBUTTONDOWN:
            return self._handle_mouse_down(event.button)
        elif event.type == pygame.MOUSEBUTTONUP:
            return None
        elif event.type == pygame.MOUSEMOTION:
            return None
        elif event.type == pygame.MOUSEWHEEL:
            return self._handle_mouse_wheel(event.y)
        return None

    # -----------------------------------------------------------------
    # Handlers parciales
    # -----------------------------------------------------------------

    def _handle_keydown(self, key: int) -> Optional[str]:
        """Mapeo de KEYDOWN. OPEN-12: ESPACIO solo KEYDOWN, un giro."""
        action = self._key_to_action.get(key)
        if action == Action.INVERT_DIR:
            # El spec dice: "solo en KEYDOWN, un giro por pulsación,
            # ignorando teclas mantenidas y la repetición del sistema".
            # El caller (bucle principal) debe desdescartar KEYUP/autorrepeat.
            return action
        if action == Action.PAUSE:
            return action
        if action in (Action.CYCLE_TARGET_L, Action.CYCLE_TARGET_R, Action.SHOOT):
            return action
        return None

    def _handle_text_event(self, char: str, unicode: str) -> Optional[str]:
        """Eventos de entrada de texto para campos de nombre / nickname."""
        # Devolvemos el carácter para que la escena lo inserte
        return Action.TEXT_INPUT

    def _handle_mouse_down(self, button: int) -> Optional[str]:
        """Botones del ratón. El spec reserva el ratón para UI e intangibilidad."""
        # Botón izquierdo podría usarse en minijuego de conexiones (intangibilidad)
        # pero aquí solo devolvemos None y lo interpreta la escena.
        return None

    def _handle_mouse_wheel(self, y: int) -> Optional[str]:
        """Rueda del ratón: volumen arriba/abajo."""
        if y > 0:
            return Action.VOL_UP
        else:
            return Action.VOL_DOWN

    # -----------------------------------------------------------------
    # Utilidades para el caller
    # -----------------------------------------------------------------

    @staticmethod
    def is_text_key(key: int) -> bool:
        """Devuelve True si la tecla puede producir carácter de texto."""
        return key in {
            pygame.K_a,
            pygame.K_b,
            pygame.K_c,
            pygame.K_d,
            pygame.K_e,
            pygame.K_f,
            pygame.K_g,
            pygame.K_h,
            pygame.K_i,
            pygame.K_j,
            pygame.K_k,
            pygame.K_l,
            pygame.K_m,
            pygame.K_n,
            pygame.K_o,
            pygame.K_p,
            pygame.K_q,
            pygame.K_r,
            pygame.K_s,
            pygame.K_t,
            pygame.K_u,
            pygame.K_v,
            pygame.K_w,
            pygame.K_x,
            pygame.K_y,
            pygame.K_z,
            pygame.K_0,
            pygame.K_1,
            pygame.K_2,
            pygame.K_3,
            pygame.K_4,
            pygame.K_5,
            pygame.K_5,
            pygame.K_6,
            pygame.K_7,
            pygame.K_8,
            pygame.K_9,
            pygame.K_SPACE,
            pygame.K_BACKSPACE,
            pygame.K_RETURN,
            pygame.K_MINUS,
            pygame.K_PERIOD,
        }

    @staticmethod
    def normalize_text_key(key: int) -> Optional[str]:
        """Devuelve el carácter asociado a una tecla de texto, o None."""
        name = pygame.key.name(key)
        # Solo devolvemos caracteres imprimibles significativos
        if name in (
            "a",
            "b",
            "c",
            "d",
            "e",
            "f",
            "g",
            "h",
            "i",
            "j",
            "k",
            "l",
            "m",
            "n",
            "o",
            "p",
            "q",
            "r",
            "s",
            "t",
            "u",
            "v",
            "w",
            "x",
            "y",
            "z",
            "0",
            "1",
            "2",
            "3",
            "4",
            "5",
            "6",
            "7",
            "8",
            "9",
            "space",
            "backspace",
            "return",
            "-",
            ".",
        ):
            return name
        return None