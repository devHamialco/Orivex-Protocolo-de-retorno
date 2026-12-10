# ORIVEX — Game Design Document (GDD)

> **Resumen ejecutivo:** ORIVEX es un juego arcade 2D de supervivencia orbital para PC (Windows) construido en Python y Pygame. El jugador pilota una nave en órbita fija alrededor del planeta Orivex, invirtiendo su sentido de giro para esquivar misiles y chatarra espacial mientras recolecta 5 componentes útiles y resuelve micro-retos en tiempo real para reparar el comunicador y escapar con vida.

---

## 1. Ficha técnica

| Campo | Valor |
|---|---|
| **Título** | ORIVEX |
| **Género** | Arcade 2D / Supervivencia orbital / Bullet-dodge con micro-retos |
| **Plataforma** | PC (Windows) — ejecutable standalone (`ORIVEX.exe`) y fuente Python 3.12 + Pygame 2.6.1 |
| **Resolución lógica** | `1280 × 720` (16:9), ventana redimensionable con letterbox proporcional y pantalla completa |
| **Simulación** | Paso fijo determinista a `60 Hz` (`dt = 1/60 s`, corte anti-espiral `0.25 s`) |
| **Modo de juego** | Un jugador (sesiones cortas rejugables con récords por modelo de nave) |
| **Persistencia** | Local en `%APPDATA%/ORIVEX/save.json` (perfil, récords y volúmenes) |

---

## 2. Premisa y narrativa

La narrativa se presenta al inicio en **3 viñetas de bitácora oficial** (`IntroScene`) con fondos reencuadrados y el sprite de la nave elegida por el jugador:

1. **Huida hacia Orivex:** El piloto es el único superviviente de una expedición fallida. Con la nave dañada, logra escapar y pone rumbo al planeta Orivex.
2. **Fallo del comunicador:** Al llegar a órbita, el comunicador averiado impide transmitir credenciales; el sistema de defensa planetario identifica a la nave como hostil.
3. **Objetivo de supervivencia:** Las defensas abren fuego. Entre los escombros orbitales flotan componentes compatibles para reparar el comunicador. El jugador debe recuperar **5 módulos** y restablecer la comunicación antes de ser destruido.

---

## 3. Bucle principal de juego (Core Loop)

```mermaid
flowchart LR
    A[Orbitar el planeta] --> B[Leer amenazas radiales y espirales]
    B --> C[Invertir dirección de giro]
    C --> D{¿Colisión?}
    D -- Misil --> E[Explosión 2.0 s -> Derrota]
    D -- Chatarra --> F[-1 Integridad / Penalización orbital]
    D -- Pieza útil --> G[Recuperar integridad o activar Power-Up]
    G --> H[Micro-reto en panel derecho -> +1 Módulo]
    H --> I{¿5 módulos instalados?}
    I -- No --> A
    I -- Sí --> J[Victoria y desglose de puntuación]
```

**Tensión central:** La nave nunca se detiene; su único movimiento es circular alrededor del planeta. El jugador decide **cuándo invertir el sentido de giro** para esquivar amenazas y, al activar un power-up, divide su atención entre el espacio orbital (panel izquierdo) y el panel táctico de control (panel derecho).

---

## 4. Mecánicas y sistemas

### 4.1 Movimiento orbital y geometría

| Parámetro | Valor | Comportamiento |
|---|---|---|
| **Escenario orbital (izquierda)** | `853 × 720 px` (viewport HUD `800 × 640`) | Centro orbital en `(426, 360)` |
| **Panel táctico / HUD (derecha)** | `427 × 720 px` | 3 ventanas: Estado, Centro táctico/minijuego, Acciones |
| **Radio del planeta** | `130 px` | Origen de spawn de entidades (`r0 = 140 px`) |
| **Órbita normal** | `265 px` | Órbita estable inicial |
| **Órbita dañada** | `225 px` | Reducción con transición SmoothStep (`0.6 s`) al bajar a integridad `1/3` |
| **Distancia de descarte** | `570 px` | Las entidades que salen de este radio se retiran de simulación |

### 4.2 Modelos de nave y dificultad

La dificultad no usa un menú aparte: está integrada en la elección del **modelo de nave**, que escala linealmente las velocidades de la nave, las amenazas y la cadencia entre oleadas.

| Modelo | Dificultad | Factor de velocidad (`f`) | Velocidad angular nave (`rad/s`) | Velocidad radial objetos (`px/s`) |
|---|---|---:|---:|---:|
| **`Licen-L1`** | Baja | `1.00×` | `3.20` | `90.0` |
| **`Maes-M2`** | Media | `1.20×` | `3.84` | `108.0` |
| **`Docto-D3`** | Alta | `1.40×` | `4.48` | `126.0` |

### 4.3 Entidades, colisiones e integridad

Las hitboxes son circulares con validación matemática anti-tunneling a 60 Hz (`desplazamiento_max < suma_hitboxes`). En caso de contacto simultáneo en un mismo tick, se resuelve por prioridad: **Misil > Pieza útil > Chatarra**.

| Entidad | Hitbox | Efecto al impactar con la nave |
|---|---:|---|
| **Nave del jugador** | `26 px` | Inicia con **3/3 de integridad** y **0/5 módulos** |
| **Misil enemigo** | `18 px` | **Derrota instantánea** (salvo bajo Intangibilidad, que lo atraviesa sin daño) |
| **Chatarra espacial** (5 variantes) | `20 px` | **-1 integridad** (salvo bajo Intangibilidad) |
| **Pieza A** (módulo) | `24 px` | Activa un **Power-Up** alternando entre *Intangibilidad* y *Armamento* |
| **Pieza B** (reparación) | `24 px` | Si integridad `< 3`: recupera **+1 integridad** (`1→2` restaura radio orbital; `2→3` restaura la guía visual de órbita). Si integridad `== 3`: otorga Power-Up |
| **Proyectil aliado** | `6 px` | Teledirigido a `780 px/s`; destruye el misil o chatarra seleccionada |

**Degradación progresiva por daño (integridad):**

- **`3/3` (Estable):** órbita normal (`265 px`) con aro guía visible.
- **`2/3` (Advertencia):** órbita normal (`265 px`), se oculta el aro guía orbital.
- **`1/3` (Crítica):** la órbita se contrae suavemente a `225 px`, reduciendo el margen de reacción.
- **`0/3` (Destrucción):** animación de explosión de `2.0 s` y transición a pantalla de Derrota.

### 4.4 Power-Ups y micro-retos

Cada power-up permite instalar **1 módulo** del comunicador (se requieren **5 módulos** para ganar, sin bloqueo artificial de tiempo mínimo).

| Power-Up | Duración | Efecto en órbita | Micro-reto para instalar +1 módulo |
|---|---:|---|---|
| **Intangibilidad** | `12 s` | Escudo energético (`r = 52 px`); la nave atraviesa misiles y chatarra sin daño | **Puzzle de cables** en el panel derecho: conectar correctamente los pares de figuras antes de que expire el tiempo |
| **Armamento defensivo** | `10 s` | Cámara lenta en la nave (`0.30×`), munición ilimitada (`cooldown 0.35 s`) y aparición de obstáculos cada `2.0 s` | **Selección y disparo**: elegir objetivo con `A`/`D` y destruir amenazas con `ENTER`, `W` o clic derecho |

### 4.5 Director de generación (Spawn Director) y pacing

- **Fases de concurrencia:**
  - `0 – 60 s`: máximo **4** objetos activos simultáneos.
  - `>= 60 s`: máximo **6** objetos activos simultáneos.
- **Oleadas de amenazas:** intervalos aleatorios entre `2.5 / f` y `4.0 / f` segundos, combinando trayectorias radiales y espirales (`0.80 × f rad/s`), verificando siempre existencia de ventana de escape.
- **Piezas útiles:** primera aparición a los `14.0 s` y luego cada `22.0 s` (máximo 1 pieza en vuelo/power-up activo a la vez), generadas en trayectoria alcanzable.

### 4.6 Sistema de puntuación

La puntuación oficial (`calculate_score`) premia supervivencia, precisión y eficiencia:

| Concepto | Puntos | Aplica en |
|---|---:|---|
| Amenaza evadida | `+50` | Victoria y Derrota |
| Amenaza destruida (Armamento) | `+150` | Victoria y Derrota |
| Módulo instalado | `+1000` | Victoria y Derrota |
| Integridad restante | `+500 × integridad` | Solo Victoria |
| Bonus de tiempo | `max(0, 300 - tiempo_s) × 10` | Solo Victoria |

Se guarda automáticamente el **mejor puntaje**, el **mejor tiempo** y el resumen de la **última partida** de forma independiente para cada modelo de nave (`Licen-L1`, `Maes-M2`, `Docto-D3`).

---

## 5. Controles

| Acción | Teclado | Ratón |
|---|---|---|
| Invertir sentido de órbita | `ESPACIO` | Clic izquierdo (en escenario) |
| Cambiar objetivo (Armamento) | `A` / `D` | — |
| Disparar proyectil (Armamento) | `ENTER` o `W` | Clic derecho |
| Conectar cables (Intangibilidad) | — | Arrastrar con clic izquierdo |
| Pausar / Reanudar partida | `ESC` | Botón de Pausa en panel derecho |
| Silenciar / Activar audio | `M` | Botón de Audio en panel derecho |
| Pantalla completa | `F11` | — |

---

## 6. Flujo de escenas y experiencia de usuario

```mermaid
flowchart TD
    T[TitleScene — Portada] --> M[MenuScene — Hangar y récords]
    M --> I[IntroScene — Bitácora 3 viñetas]
    M --> TU[TutorialScene — 4 páginas interactivas]
    M --> P[PlayingScene — Partida activa]
    I --> TU
    I --> P
    TU --> P
    P -- 5 módulos --> V[VictoryScene — Desglose y récords]
    P -- Misil o 0/3 integridad --> D[DefeatScene — Pantalla completa]
    V --> P
    V --> M
    D --> P
    D --> M
```

- **Menú principal (`MenuScene`):** selección de modelo de nave, color (azul, verde, naranja), nombre del piloto y nombre de la nave, vista previa y panel de récords por modelo.
- **Tutorial interactivo (`TutorialScene`, 4 páginas):**
  1. *Órbita e inversión:* simulación en vivo con entrada curva Bézier C¹ desde el borde izquierdo.
  2. *Amenazas e integridad:* colisiones reales con chatarra/misiles reflejadas en la barra de integridad del panel derecho.
  3. *Intangibilidad y cables:* escudo activo + `WirePuzzleWidget` completamente jugable.
  4. *Armamento defensivo:* apuntado y disparo real con proyectiles sobre amenazas en vivo.
- **Pausa integrada:** al pausar, el juego mantiene el escenario congelado a la izquierda y convierte el **panel derecho** en panel de control con estado de pausa, **deslizadores independientes de Música y Efectos**, y botones de *Reanudar* / *Menú principal*.
- **Pantallas de fin:** `VictoryScene` muestra el arte de victoria (`victory.png`) en el viewport izquierdo y desglose completo a la derecha; `DefeatScene` muestra `gameoverscreen.png` a pantalla completa con botones centrados de *Reintentar* y *Menú*.

---

## 7. Dirección de arte e interfaz (UI/UX)

- **Identidad visual:** interfaz táctica *dark-mode* de superficies elevadas (`#0B1118` fondo de panel, `#141F2B` tarjetas, `#0C131B` pistas hundidas, acentos de esquina) enmarcada por **3 marcos HUD gráficos dedicados** según el color de nave (`hud_azul.jpg`, `hud_verde.jpg`, `hud_naranja.jpg`).
- **Tipografía unificada:** escala consistente de tokens (`FONT_DISPLAY`, `FONT_TITLE`, `FONT_VITAL`, `FONT_LABEL`) con contraste automático por luminancia en botones.
- **Recoloreo de dos tonos (`_recolor_two_tone`):** los sprites de emblema, naves de intro y chatarra (`debris_0..4`) preservan sus trazos oscuros internos `(16, 24, 32)` sobre el color de rol contextual, evitando siluetas planas y halos en bordes.
- **Paleta dinámica por color de nave** (evita confusión visual entre nave, amenazas y piezas):

| Color de nave | Nave (`primary`) | Chatarra (`debris`) | Piezas (`piece`) | Intangibilidad | Armamento | Misiles (fijo) |
|---|---|---|---|---|---|---|
| **Azul** | `#1678C8` Azul orbital | `#FF5A1F` Naranja | `#A7FF00` Verde radar | `#FF5A1F` Naranja | `#A7FF00` Verde radar | `#AF001E` Rojo intenso |
| **Naranja** | `#FF5A1F` Naranja | `#EFE804` Amarillo alerta | `#1678C8` Azul orbital | `#A7FF00` Verde radar | `#1678C8` Azul orbital | `#AF001E` Rojo intenso |
| **Verde** | `#A7FF00` Verde radar | `#1678C8` Azul orbital | `#FF5A1F` Naranja | `#1678C8` Azul orbital | `#FF5A1F` Naranja | `#AF001E` Rojo intenso |

---

## 8. Diseño de audio

Todo el catálogo de audio (2 pistas musicales y 11 efectos en `assets/sound_effects/`) está normalizado a **`-16.0 dBFS` de RMS activo** (con techo de pico `-1.0 dBFS`) mediante `tools/normalize_audio.py`, garantizando precisión uniforme en los controles independientes de volumen de **Música** y **Efectos**. Incluye modo nulo seguro si no hay dispositivo de audio disponible y síntesis procedural de respaldo.

| Tipo | Archivo | Evento |
|---|---|---|
| Música | `intro.wav` | Portada, Menú, Intro y Tutorial (loop) |
| Música | `loopforgame.wav` | Partida activa (loop, pausa/reanuda con el juego) |
| SFX | `redirection.wav` | Invertir sentido de órbita |
| SFX | `shootsound.wav` | Disparo de proyectil (Armamento) |
| SFX | `destruction.wav` | Destrucción de misil o chatarra |
| SFX | `explosion.wav` | Explosión de la nave en derrota |
| SFX | `lost_integrity.wav` | Impacto con chatarra (-1 integridad) |
| SFX | `fix_integrity.wav` | Recuperación de integridad (Pieza B) |
| SFX | `intangibilty.mp3` | Activación de Intangibilidad |
| SFX | `defenseup.wav` | Activación de Armamento defensivo |
| SFX | `new_module.wav` | Recolección de pieza / módulo instalado |
| SFX | `victory.wav` | Pantalla de Victoria (se detiene al salir de la escena) |
| SFX | `gameover.wav` | Pantalla de Derrota (se detiene al salir de la escena) |

---

## 9. Arquitectura técnica y herramientas

El código sigue una separación limpia por capas bajo `src/orivex/`:

| Capa | Módulos principales | Responsabilidad |
|---|---|---|
| **Configuración** | `config.py`, `paths.py` | Constantes, paleta, fórmulas de puntaje, rutas compatibles con PyInstaller |
| **Dominio** | `domain/session.py`, `orbit.py`, `spawning.py`, `collisions.py`, `powerups.py`, `entities.py`, `statistics.py` | Simulación pura a 60 Hz sin dependencia de renderizado ni audio |
| **Presentación** | `app.py`, `presentation/scenes.py`, `renderer.py`, `hud.py`, `widgets.py`, `layout.py`, `palette.py` | Máquina de escenas, renderizado 2D, HUD, minijuegos visuales y escalado |
| **Infraestructura** | `infrastructure/assets.py`, `audio.py`, `persistence.py`, `input_adapter.py` | Carga/caché de sprites (`assets/manifest.json`), mixer, guardado JSON e inputs |
| **Herramientas** | `tools/build_executable.py`, `tools/normalize_audio.py`, `tools/validate_director.py` | Empaquetado `--onedir`/`--onefile`, normalización `ffmpeg` y validación |

### Comandos principales

```bash
# Ejecutar desde código fuente
python run_orivex.py

# Correr suite de pruebas unitarias
$env:PYTHONPATH="src"; python -m unittest discover -s tests -v

# Normalizar niveles de audio a -16 dBFS
python tools/normalize_audio.py

# Generar ejecutable standalone de un solo archivo
python tools/build_executable.py --onefile
```
