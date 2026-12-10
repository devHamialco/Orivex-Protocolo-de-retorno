# Documentación Integral de Ingeniería de Software — ORIVEX

# Índice

1. [Introducción y contextualización](#1-introducción-y-contextualización)
   - [1.1. Descripción general del proyecto](#11-descripción-general-del-proyecto)
   - [1.2. Contexto de desarrollo](#12-contexto-de-desarrollo)
   - [1.3. Motivación y relevancia](#13-motivación-y-relevancia)
2. [Planteamiento del problema](#2-planteamiento-del-problema)
   - [2.1. Identificación de la problemática](#21-identificación-de-la-problemática)
   - [2.2. Usuarios y partes interesadas](#22-usuarios-y-partes-interesadas)
   - [2.3. Justificación de la solución](#23-justificación-de-la-solución)
3. [Objetivos y alcance](#3-objetivos-y-alcance)
   - [3.1. Objetivo general](#31-objetivo-general)
   - [3.2. Objetivos específicos](#32-objetivos-específicos)
   - [3.3. Alcance y restricciones](#33-alcance-y-restricciones)
4. [Especificación de requisitos](#4-especificación-de-requisitos)
   - [4.1. Requisitos funcionales](#41-requisitos-funcionales)
   - [4.2. Requisitos no funcionales](#42-requisitos-no-funcionales)
   - [4.3. Reglas de negocio y criterios de aceptación](#43-reglas-de-negocio-y-criterios-de-aceptación)
5. [Metodología de desarrollo](#5-metodología-de-desarrollo)
   - [5.1. Enfoque metodológico](#51-enfoque-metodológico)
   - [5.2. Planificación y etapas de desarrollo](#52-planificación-y-etapas-de-desarrollo)
   - [5.3. Organización y gestión de recursos](#53-organización-y-gestión-de-recursos)
6. [Arquitectura y diseño del sistema](#6-arquitectura-y-diseño-del-sistema)
   - [6.1. Arquitectura y componentes](#61-arquitectura-y-componentes)
   - [6.2. Diseño y gestión de datos](#62-diseño-y-gestión-de-datos)
   - [6.3. Diseño de interfaces e interacción](#63-diseño-de-interfaces-e-interacción)
7. [Implementación y decisiones de ingeniería](#7-implementación-y-decisiones-de-ingeniería)
   - [7.1. Stack tecnológico y entorno de desarrollo](#71-stack-tecnológico-y-entorno-de-desarrollo)
   - [7.2. Soluciones técnicas y lógica del sistema](#72-soluciones-técnicas-y-lógica-del-sistema)
   - [7.3. Decisiones de ingeniería y compromisos técnicos](#73-decisiones-de-ingeniería-y-compromisos-técnicos)
8. [Pruebas y validación](#8-pruebas-y-validación)
   - [8.1. Estrategia y entorno de pruebas](#81-estrategia-y-entorno-de-pruebas)
   - [8.2. Casos de prueba y resultados](#82-casos-de-prueba-y-resultados)
   - [8.3. Incidencias y acciones correctivas](#83-incidencias-y-acciones-correctivas)
9. [Resultados, evidencias y limitaciones](#9-resultados-evidencias-y-limitaciones)
   - [9.1. Producto final y cumplimiento de objetivos](#91-producto-final-y-cumplimiento-de-objetivos)
   - [9.2. Evidencias y distribución del producto](#92-evidencias-y-distribución-del-producto)
   - [9.3. Limitaciones y oportunidades de mejora](#93-limitaciones-y-oportunidades-de-mejora)
10. [Conclusiones y aprendizajes](#10-conclusiones-y-aprendizajes)
    - [10.1. Evaluación del proceso de desarrollo](#101-evaluación-del-proceso-de-desarrollo)
    - [10.2. Conocimientos y competencias adquiridas](#102-conocimientos-y-competencias-adquiridas)
    - [10.3. Reflexión y conclusiones finales](#103-reflexión-y-conclusiones-finales)
11. [Referencias](#referencias)
12. [Anexos](#anexos)

---

## 1. Introducción y contextualización

### 1.1. Descripción general del proyecto

**ORIVEX** es un videojuego arcade 2D de supervivencia orbital desarrollado en Python `3.12` y Pygame `2.6.1` para sistemas de escritorio Windows, distribuible como ejecutable standalone (`ORIVEX.exe`).

El jugador asume el mando de una nave dañada que orbita alrededor del planeta Orivex mientras el sistema de defensa planetario la identifica erróneamente como hostil debido a un comunicador averiado. Con una mecánica central de **inversión de dirección orbital** (`ESPACIO` o clic izquierdo), el jugador debe esquivar misiles letales y chatarra espacial, recolectar piezas útiles que activan **micro-retos en tiempo real** en el panel derecho (*Intangibilidad + puzzle de cables* y *Armamento defensivo + disparo teledirigido*) e instalar **5 módulos** para restablecer la comunicación y ganar la partida.

Sus características distintivas son:
- Simulación física determinista a `60 Hz` completamente desacoplada de Pygame.
- Dificultad progresiva integrada en la elección de nave (`Licen-L1`, `Maes-M2`, `Docto-D3`).
- Interfaz táctica *dark-mode* con marcos HUD dedicados por color de nave y paleta cromática dinámica.
- Tutorial interactivo jugable de 4 páginas y sistema de audio normalizado a `-16.0 dBFS`.

### 1.2. Contexto de desarrollo

El proyecto fue concebido y desarrollado en el marco del programa educativo de **Ingeniería de Software** de la **Universidad Autónoma de Occidente** (`[Por completar: Asignatura, Asesor académico y Periodo]`), bajo la autoría de **Hadasa Miriam Alanis Contreras**.

El desarrollo abarcó el ciclo completo de ingeniería: especificación técnica (`docs/SDDv1.md`), diseño de juego (`docs/GDD.md`), diseño e integración de recursos gráficos y sonoros, implementación modular por capas, sesiones iterativas de *playtesting* con ajuste de balance y usabilidad, verificación mediante pruebas unitarias y empaquetado final para distribución.

### 1.3. Motivación y relevancia

En el ámbito del desarrollo de videojuegos indie y de formación en ingeniería de software, es habitual acoplar la lógica de juego directamente al motor gráfico, dificultando las pruebas automatizadas, el mantenimiento y el ajuste de dificultad. ORIVEX aborda este desafío demostrando que un videojuego interactivo en tiempo real puede diseñarse con **arquitectura limpia por capas**, validación matemática de físicas (anti-tunneling) y herramientas reproducibles de calidad (normalización de audio y empaquetado standalone), produciendo simultáneamente una experiencia jugable ágil, clara y rejugable.

---

## 2. Planteamiento del problema

### 2.1. Identificación de la problemática

Al diseñar un juego arcade 2D de reflejos rápidos con multitarea (esquivar amenazas mientras se operan minijuegos tácticos), surgen cuatro problemas técnicos y de diseño concretos:

1. **Legibilidad bajo alta densidad visual:** mezclar nave, chatarra, misiles y piezas útiles con colores fijos genera confusión cuando el jugador personaliza el color de su nave.
2. **Acoplamiento entre simulación y renderizado:** vincular la física al framerate variable provoca comportamientos inconsistentes, *tunneling* de proyectiles/amenazas y bloquea las pruebas unitarias automatizadas.
3. **Curva de aprendizaje y balance:** sin un tutorial interactivo y sin una calibración real de radios orbitales, tiempos de power-up y concurrencia de amenazas, los jugadores nuevos pierden sin comprender las reglas.
4. **Inconsistencia audiovisual y de distribución:** diferencias de hasta `~20 dB` entre pistas musicales y efectos de sonido degradan la precisión del mezclador de volumen, y requerir la instalación manual de Python/Pygame impide compartir el juego con usuarios finales.

### 2.2. Usuarios y partes interesadas

| Actor | Perfil | Necesidades principales |
|---|---|---|
| **Jugador final** | Usuarios de PC Windows aficionados a juegos arcade de reflejos y puntuación | Controles inmediatos, claridad visual, dificultad escalable, audio balanceado y ejecución con doble clic (`ORIVEX.exe`) |
| **Playtesters** | Evaluadores externos durante las iteraciones de prueba | Feedback claro de daño/integridad, tutorial comprensible, margen de reacción justo en órbita reducida y colores sin ambigüedad |
| **Desarrolladora / Mantenedora** | Ingeniera de software responsable del proyecto | Código modular testeable, separación de capas, herramientas automatizadas de build y normalización de assets |
| **Evaluadores académicos** | Docentes / asesores de Ingeniería de Software | Evidencia trazable de requisitos, arquitectura, pruebas, decisiones de ingeniería y producto entregable funcional |

### 2.3. Justificación de la solución

Frente a usar un motor monolítico o scripts acoplados, la solución implementada en Python + Pygame con arquitectura por capas y herramientas auxiliares (`tools/`) permite:
- Probar la lógica pura (`domain/`) en segundos sin ventana gráfica (`SDL_VIDEODRIVER=dummy`).
- Ajustar balance y arte desde una única fuente de verdad (`config.py` y `assets/manifest.json`).
- Empaquetar una distribución autocontenida (`dist/ORIVEX.exe`, `61.61 MB`) sin dependencias externas para el jugador final.

---

## 3. Objetivos y alcance

### 3.1. Objetivo general

Diseñar, implementar, validar y empaquetar **ORIVEX**, un videojuego arcade 2D de supervivencia orbital para Windows, aplicando principios de arquitectura limpia, diseño centrado en el jugador y prácticas verificables de ingeniería de software.

### 3.2. Objetivos específicos

1. Implementar un núcleo de simulación determinista a `60 Hz` desacoplado de la capa gráfica, que gestione movimiento orbital, trayectorias de amenazas, colisiones con prioridad, integridad progresiva y power-ups.
2. Diseñar una interfaz táctica *dark-mode* en resolución lógica `1280 × 720` con escalado proporcional, marcos HUD por color de nave y paleta dinámica que preserve la legibilidad de cada rol.
3. Incorporar un flujo completo de experiencia de usuario: portada, menú de personalización y récords, narrativa de 3 bitácoras, tutorial interactivo de 4 páginas, pausa con controles independientes de Música/SFX y pantallas de resultado.
4. Integrar y normalizar el catálogo completo de audio (música y 11 efectos de sonido) a `-16.0 dBFS` con tolerancia a fallos (modo nulo).
5. Validar el sistema mediante pruebas unitarias automatizadas, sesiones de *playtesting* y herramientas de compilación standalone (`--onedir` y `--onefile`).

### 3.3. Alcance y restricciones

- **Incluido en el alcance:** juego completo para un jugador en Windows; 3 modelos de nave con dificultad diferenciada; 3 paletas dinámicas; 2 power-ups con micro-retos interactivos; sistema de puntuación oficial y récords locales por modelo; tutorial interactivo; normalizador de audio; ejecutable standalone `--onefile` (`dist/ORIVEX.exe`).
- **Excluido del alcance:** multijugador en red, tablas de clasificación en la nube, soporte nativo de mandos/gamepad, reasignación personalizada de teclas y compilación empaquetada para macOS/Linux.
- **Restricciones:** resolución lógica fija `1280 × 720` (escalada por letterbox); persistencia exclusivamente local en JSON; uso de bibliotecas ligeras (`pygame==2.6.1` en tiempo de ejecución).

---

## 4. Especificación de requisitos

### 4.1. Requisitos funcionales

| ID | Requisito funcional | Estado |
|---|---|---|
| **RF-01** | Permitir personalizar modelo de nave (`Licen-L1`, `Maes-M2`, `Docto-D3`), color (`Azul`, `Verde`, `Naranja`), nombre de tripulante y nombre de nave en el menú principal | Implementado |
| **RF-02** | Ejecutar una introducción narrativa de 3 bitácoras con navegación Adelante/Atrás/Saltar y sprite de la nave elegida | Implementado |
| **RF-03** | Proveer un tutorial interactivo de 4 páginas con simulación en vivo (entrada orbital Bézier, colisiones reales, puzzle de cables y disparo) | Implementado |
| **RF-04** | Controlar la nave en órbita circular continua invirtiendo su sentido mediante `ESPACIO` o clic izquierdo | Implementado |
| **RF-05** | Generar oleadas de misiles y chatarra espacial con trayectorias radiales/espirales y verificación de ruta de escape, escaladas por modelo de nave | Implementado |
| **RF-06** | Aplicar daño diferenciado: impacto de misil = derrota inmediata (con explosión de `2.0 s`); impacto de chatarra = `-1` integridad (`3/3 → 2/3` oculta guía orbital, `2/3 → 1/3` contrae órbita a `225 px`, `1/3 → 0/3` derrota) | Implementado |
| **RF-07** | Emitir Piezas A (activan power-up alternado: Intangibilidad `12 s` o Armamento `10 s`) y Piezas B (recuperan `+1` integridad y radio orbital, u otorgan power-up si integridad es `3/3`) | Implementado |
| **RF-08** | Permitir instalar 5 módulos mediante micro-retos de power-up (puzzle de cables en Intangibilidad; apuntado `A`/`D` y disparo `ENTER`/`W`/clic derecho con cámara lenta `0.30×` en Armamento) para alcanzar la victoria | Implementado |
| **RF-09** | Pausar/reanudar la simulación con congelamiento estricto desde el panel derecho, ofreciendo deslizadores independientes de volumen de Música y SFX | Implementado |
| **RF-10** | Calcular la puntuación oficial y persistir localmente mejores puntajes, mejores tiempos y configuración por modelo de nave | Implementado |

### 4.2. Requisitos no funcionales

| Categoría | Requisito no funcional | Implementación verificada |
|---|---|---|
| **Rendimiento** | Simulación estable a `60 Hz` con renderizado fluido y caché de sprites/superficies | Acumulador de paso fijo (`dt = 1/60 s`, tope `0.25 s`) y caché en `AssetManager` |
| **Confiabilidad** | Tolerancia a fallos de audio y persistencia sin cerrar el juego abruptamente | `AudioController` con modo nulo y respaldo procedural; guardado atómico en `SaveRepository` |
| **Usabilidad** | Legibilidad cromática en cualquier combinación de nave y escalado sin distorsión | Paleta dinámica (`PALETTE_ROLES`), contraste por luminancia en botones y letterbox 16:9 |
| **Mantenibilidad** | Separación estricta de dominio, presentación e infraestructura | Paquetes independientes bajo `src/orivex/` y configuración centralizada en `config.py` |
| **Portabilidad / Despliegue** | Ejecución autónoma en Windows sin instalar Python ni dependencias | Resolución de rutas `sys._MEIPASS` en `paths.py` y empaquetado PyInstaller `--onefile` |

### 4.3. Reglas de negocio y criterios de aceptación

- **Prioridad de colisiones en un mismo tick:** `Misil > Pieza útil > Chatarra`.
- **Invariante anti-tunneling:** `assert_no_tunneling()` valida al cargar `config.py` que para los 3 modelos el desplazamiento relativo máximo por tick (`simulation_dt = 1/60 s`) sea estrictamente menor que la suma mínima de hitboxes (`HITBOX_SHIP + min(HITBOX_DEBRIS, HITBOX_MISSILE) = 44 px`).
- **Concurrencia por fases:** `0–60 s` máximo `4` objetos activos simultáneos; `>= 60 s` máximo `6` objetos activos simultáneos.
- **Condición de victoria:** alcanzar `5` módulos instalados (`COMPONENTS_FOR_VICTORY = 5`).
- **Fórmula oficial de puntuación:**
  $$\text{Score} = 50E + 150D + 1000C + \begin{cases} 500I + \max(0,\, 300 - T) \cdot 10 & \text{si Victoria} \\ 0 & \text{si Derrota} \end{cases}$$
- **Criterios de aceptación:** los 22 criterios formales (`AC-01` a `AC-22`) están documentados en `tests/acceptance_criteria.md`.

---

## 5. Metodología de desarrollo

### 5.1. Enfoque metodológico

Se aplicó un enfoque **iterativo e incremental orientado a especificación (Spec-Driven Development)** combinado con validación temprana por *playtesting*. Se eligió este modelo porque los videojuegos requieren equilibrar rigor arquitectónico (reglas matemáticas de colisión, spawn y estado) con iteraciones rápidas sobre sensaciones de juego (*game feel*, legibilidad visual, curva de dificultad y mezcla de audio).

### 5.2. Planificación y etapas de desarrollo

| Etapa | Actividades principales | Entregables |
|---|---|---|
| **1. Especificación y diseño** | Definición de reglas, geometría, paleta, entidades y criterios de aceptación | `docs/SDDv1.md` |
| **2. Núcleo de dominio** | Simulación orbital a `60 Hz`, director de spawn, colisiones, puzzles, power-ups y pruebas unitarias | `src/orivex/domain/*`, `tests/test_domain.py`, `tools/validate_director.py` |
| **3. Presentación e infraestructura** | Escenas, renderizador 2D, widgets, HUD, `AssetManager`, `AudioController` y persistencia JSON | `src/orivex/presentation/*`, `src/orivex/infrastructure/*` |
| **4. Playtesting y refinamiento UX** | Rediseño UI *dark-mode* + marcos HUD gráficos, tutorial interactivo de 4 páginas, ajuste de órbita dañada (`225 px`), pausa en panel derecho, chatarra amarilla `#EFE804` en nave naranja, disparo con `W`/clic derecho y recoloreo de dos tonos | Actualizaciones en `scenes.py`, `renderer.py`, `assets.py`, `config.py` |
| **5. Audio, documentación y empaquetado** | Integración de 11 SFX, normalización a `-16.0 dBFS`, GDD, documentación integral, licencia y compilación standalone | `tools/normalize_audio.py`, `docs/GDD.md`, `docs/documentacion_integral.md`, `dist/ORIVEX.exe` |

### 5.3. Organización y gestión de recursos

- **Control de versiones:** repositorio Git local con commits convencionales enfocados por unidad de trabajo.
- **Recursos multimedia:** catálogo estructurado en `assets/` con mapa de recortes en `assets/manifest.json` y efectos en `assets/sound_effects/`.
- **Automatización:** scripts reproducibles en `tools/` para validación del director, normalización de sonoridad y construcción de ejecutables.

---

## 6. Arquitectura y diseño del sistema

### 6.1. Arquitectura y componentes

El sistema aplica una **arquitectura limpia por capas** donde el dominio no importa ni depende de Pygame:

```mermaid
flowchart TB
    subgraph Presentation["Capa de Presentación (src/orivex/app.py & presentation/)"]
        APP[GameApp — Máquina de escenas]
        SC[Escenas: Title, Menu, Intro, Tutorial, Playing, Victory, Defeat]
        REN[Renderer & HUD & Widgets]
    end

    subgraph Domain["Capa de Dominio (src/orivex/domain/) — Sin Pygame"]
        SES[GameSession — Tick fijo 60 Hz]
        ORB[OrbitController]
        SPW[SpawnDirector]
        COL[CollisionSystem]
        PWR[PowerUpManager & WirePuzzle]
        STA[StatisticsTracker]
    end

    subgraph Infra["Capa de Infraestructura (src/orivex/infrastructure/)"]
        AST[AssetManager — manifest.json & two-tone]
        AUD[AudioController — Mixer & modo nulo]
        PER[SaveRepository — JSON atómico]
        INP[InputAdapter]
    end

    APP --> SC --> REN
    SC --> SES
    SES --> ORB & SPW & COL & PWR & STA
    REN --> AST
    APP --> AUD & PER
    SC --> INP
```

| Módulo | Archivo(s) | Responsabilidad |
|---|---|---|
| **Orquestador** | `src/orivex/app.py` | Bucle principal, escalado 16:9, transiciones de escena y sincronización de música/SFX |
| **Sesión de juego** | `src/orivex/domain/session.py` | Paso determinista de simulación (`step(dt)`), estado de jugador, proyectiles y victoria/derrota |
| **Generación** | `src/orivex/domain/spawning.py`, `patterns.py` | Oleadas de amenazas, fases de concurrencia, piezas alcanzables y garantía de escape |
| **Power-Ups** | `src/orivex/domain/powerups.py` | Intangibilidad (`12 s`, `WirePuzzle`) y Armamento (`10 s`, `TargetSelector`) |
| **Render y HUD** | `src/orivex/presentation/renderer.py`, `hud.py`, `widgets.py`, `layout.py` | Dibujado de escenario orbital, marcos HUD por color, tarjetas y widgets interactivos |
| **Recursos** | `src/orivex/infrastructure/assets.py`, `audio.py`, `persistence.py` | Recorte/recoloreo de sprites, reproducción de audio normalizado y guardado seguro |

### 6.2. Diseño y gestión de datos

La persistencia se gestiona mediante `SaveRepository` en `%APPDATA%/ORIVEX/save.json` (con respaldo local y escritura atómica por archivo temporal para evitar corrupción ante cierres inesperados):

- **`settings`:** `ship_model`, `ship_color`, `crew_name`, `ship_name`, `volume`, `music_volume`, `sfx_volume`, `muted`.
- **`records`:** diccionario indexado por modelo (`Licen-L1`, `Maes-M2`, `Docto-D3`) con `best_score`, `best_time_s` y resumen de `last` (`result`, `score`, `time_s`).
- **`assets/manifest.json`:** fuente declarativa de coordenadas `[x, y, w, h]` y `bg_colorkey` para naves, intros, obstáculos/piezas, planeta, emblema y 16 iconos de botones.

### 6.3. Diseño de interfaces e interacción

- **Layout dividido 2/3 – 1/3 (`1280 × 720`):** el panel izquierdo (`853 × 720`, viewport HUD `800 × 640`) concentra la acción orbital; el panel derecho (`427 × 720`) funciona como tablero táctico constante en todas las escenas (Estado arriba, Contenido/Minijuego/Volumen en el centro y Acciones abajo).
- **Jerarquía visual y accesibilidad:** contraste calculado por luminancia en botones (`BaseWidget.contrast_text_color`), estados de *hover* consistentes, pausa integrada sin tapar el escenario y paleta dinámica que asigna amarillo `#EFE804` a la chatarra cuando la nave es naranja para evitar confusión con piezas o escudos.
- **Entrada dual:** inversión orbital por `ESPACIO` o clic izquierdo; disparo de armamento por `ENTER`, `W` o clic derecho; selección de objetivo con `A`/`D`; interacción por arrastre en el puzzle de cables.

---

## 7. Implementación y decisiones de ingeniería

### 7.1. Stack tecnológico y entorno de desarrollo

| Componente | Versión | Rol |
|---|---|---|
| Python | `3.12.10` | Runtime y lenguaje principal |
| Pygame | `2.6.1` (SDL `2.28.4`) | Ventana, gráficos 2D, eventos y audio |
| NumPy | `2.x` | Análisis de señal PCM en `tools/normalize_audio.py` |
| FFmpeg | Instalado en sistema | Transcodificación y normalización de audio a `-16.0 dBFS` |
| PyInstaller | `6.22.3` | Generación de binarios Windows (`--onedir` y `--onefile`) |
| `unittest` | Stdlib Python 3.12 | Pruebas unitarias automatizadas |

### 7.2. Soluciones técnicas y lógica del sistema

1. **Bucle de paso fijo a `60 Hz`:** `PlayingScene` acumula el `dt` real (acotado a `0.25 s`) y ejecuta `session.step(1/60)` en incrementos constantes, desacoplando la física de la tasa de refresco del monitor.
2. **Recoloreo de dos tonos (`AssetManager._recolor_two_tone`):** para emblema, naves de intro y chatarra (`debris_0..4`), el sprite se escala primero con `pygame.transform.smoothscale` y se aplican dos máscaras con umbrales estrictos (`base_mask` en `alpha >= 180` para trazos oscuros `(16, 24, 32)` y `light_mask` en `RGB >= 165, alpha >= 220` para el relleno contextual), eliminando halos de antialiasing y evitando siluetas planas.
3. **Continuidad C¹ en entrada orbital Bézier:** en la página 1 del tutorial, la curva cuadrática usa parámetro lineal `u = entry_t` con duración exacta `T = 2 * P1_offset_x / (omega * R)` y transferencia del remanente sub-frame a `theta`, garantizando empalme exacto de tangente y velocidad sin frenado previo.
4. **Normalización de audio por RMS activo + limitador suave:** `tools/normalize_audio.py` decodifica cualquier WAV (16/24-bit PCM o 32-bit float) o MP3 con FFmpeg, mide el RMS activo por encima de `-50 dBFS` (evitando sesgos por silencios en SFX cortos de `0.2–0.5 s`) y aplica ganancia + `alimiter` en `-1.0 dBFS`.

### 7.3. Decisiones de ingeniería y compromisos técnicos

| ADR | Decisión | Alternativa descartada | Justificación y compromiso |
|---|---|---|---|
| **ADR-01** | Dominio puro sin imports de Pygame | Lógica embebida en sprites `pygame.sprite.Sprite` | Permite pruebas deterministas rápidas y validación anti-tunneling, a cambio de mantener sincronizado el renderizador con el estado de dominio |
| **ADR-02** | Pausa integrada en el panel derecho con sliders independientes de Música/SFX | Modal centrado sobre el espacio orbital | Conserva la identidad del panel derecho como tablero de control y evita ocultar el contexto de la partida |
| **ADR-03** | Eliminación de la fase de concurrencia `>= 120 s` y aumento de órbita dañada a `225 px` | Mantener 3 fases hasta 8 objetos y radio de `170 px` | El *playtesting* demostró que `170 px` dejaba margen de reacción insuficiente; el ajuste mejora la justicia percibida sin perder tensión |
| **ADR-04** | Detención explícita de `defeat`/`victory` en `GameApp._change_scene` | Reproducir fanfarrias por `pygame.mixer.music` | Mantenerlas como SFX preserva el canal de música y `AudioController.stop()` garantiza corte limpio al salir por botones o teclado |
| **ADR-05** | Empaquetado PyInstaller `--onefile` (`61.61 MB`) | Distribución solo por código fuente | Facilita distribución directa a evaluadores/jugadores con un arranque levemente mayor al descomprimir en temporal |

---

## 8. Pruebas y validación

### 8.1. Estrategia y entorno de pruebas

La verificación combinó tres niveles:
1. **Pruebas unitarias automatizadas (`unittest`):** ejecutadas en entorno headless (`SDL_VIDEODRIVER=dummy`) sobre `tests/test_domain.py`, `tests/test_audio.py`, `tests/test_sprites_and_render.py` y `tests/test_scene_flow.py`.
2. **Validación cinemática y de recursos:** comprobación automática `assert_no_tunneling()` al importar `config.py`, inspección de bounding boxes por píxel en `manifest.json` y auditoría de niveles dBFS con `tools/normalize_audio.py --dry-run`.
3. **Pruebas manuales de *playtesting* y empaquetado:** validación iterativa con tester externo de controles, colores, ritmo de dificultad, audio y ejecución del binario `dist/ORIVEX.exe`.

### 8.2. Casos de prueba y resultados

Resultado de la ejecución completa de la suite (`$env:PYTHONPATH="src"; python -m unittest discover -s tests -p "test_*.py" -v`):

| Módulo de pruebas | Total | Aprobados | Fallidos | Cobertura principal |
|---|---:|---:|---:|---|
| `tests/test_domain.py` | 13 | **13** | 0 | Órbita, SmoothStep, colisiones, intangibilidad, armamento, puzzle de cables, piezas A/B y victoria |
| `tests/test_audio.py` | 8 | **8** | 0 | Inicialización, modo nulo, mute, clamping, ciclo de música y corte de `defeat`/`victory` al cambiar escena |
| `tests/test_sprites_and_render.py` | 6 | **6** | 0 | Carga de todo `manifest.json`, recoloreo binario, dos tonos en emblema y chatarra, render completo |
| `tests/test_scene_flow.py` | 14 | **12** | 2* | Navegación de escenas, pausa anti-cheat, tutorial interactivo, explosión `2.0 s` y fórmulas de puntaje |
| **Total** | **41** | **39** | **2\*** | **95.1% aprobados** (100% dominio, audio y sprites) |

*\*Los 2 fallos registrados en `test_scene_flow.py` corresponden a aserciones heredadas no actualizadas tras ajustes visuales intencionales: (1) `test_first_intro_ship_is_in_upper_right_corner`, debido a que la posición de la nave en `IntroScene.SHIP_POS_ISO[0]` fue reubicada manualmente para mejorar el encuadre; y (2) `test_tutorial_scene_progression_and_skip`, debido a que la transferencia sub-frame C¹ en la entrada orbital avanza `15.9 px` ya dentro de la órbita al cruzar `entry_t == 1.0`.*

### 8.3. Incidencias y acciones correctivas

| Incidencia detectada | Causa raíz | Acción correctiva aplicada | Verificación |
|---|---|---|---|
| Sprites nuevos de chatarra se veían como siluetas planas y con halo exterior | Recoloreo binario y umbrales laxos (`alpha >= 127`, `RGB >= 120`) + `scale` nearest-neighbor | Inclusión de `"debris_"` en `is_two_tone`, escalado con `smoothscale` y umbrales estrictos (`alpha >= 180` / `RGB >= 165, alpha >= 220`) + ajuste de rects en `manifest.json` | 6/6 en `test_sprites_and_render.py` + preview visual |
| `gameover.wav` seguía sonando al regresar al menú | Reproducción en canal `pygame.mixer.Sound` sin parada al salir de `DefeatScene` | Nuevo método `AudioController.stop()` invocado en `GameApp._change_scene` al salir de `DEFEAT`/`VICTORY` | 8/8 en `test_audio.py` |
| Diferencia de hasta `19.6 dB` entre música y SFX (`-28.5` a `-8.9 dBFS`) | Assets originales grabados/exportados con niveles dispares | Creación de `tools/normalize_audio.py` y normalización de los 13 archivos a `-16.0 dBFS` con limitador `-1.0 dBFS` | Tabla post-normalización (`-15.7` a `-17.7 dBFS`) + `test_audio.py` |
| Recorte del nuevo planeta `1678 × 937` | `planet.rect` antiguo (`[361, 128, 813, 804]`) desfasado | Actualización de `manifest.json` a `[404, 35, 869, 867]` | 6/6 en `test_sprites_and_render.py` |
| Chatarra verde confusa con nave naranja | Reuso de verde radar para chatarra en paleta naranja | Asignación de amarillo alerta `#EFE804` (`COLOR_YELLOW`) para chatarra en `ShipColor.ORANGE` | Validado en playtesting |
| Frenado brusco antes de iniciar la órbita en tutorial y tráiler | Ease-out cuadrático con derivada `0` en `t = 1` | Parámetro lineal con duración exacta para continuidad C¹ y transferencia de `dt` remanente | Verificado numéricamente frame a frame |

---

## 9. Resultados, evidencias y limitaciones

### 9.1. Producto final y cumplimiento de objetivos

Se obtuvo una versión `1.0` funcional y distribuible de **ORIVEX**, cumpliendo todos los objetivos específicos: simulación determinista a `60 Hz`, interfaz táctica completa con marcos HUD por color, tutorial interactivo de 4 páginas, audio balanceado a `-16.0 dBFS`, suite automatizada y binario standalone sin dependencias.

### 9.2. Evidencias y distribución del producto

- **Ejecutable standalone (`--onefile`):** `dist/ORIVEX.exe` (`61.61 MB`, compilado con PyInstaller `6.22.3`).
- **Licenciamiento y colaboración:** `LICENSE` (**PolyForm Noncommercial License 1.0.0**) y `CONTRIBUTING.md` (política de autoría y acuerdo comercial previo por escrito con colaboradores).
- **Documentación de respaldo en repositorio:** `README.md`, `docs/GDD.md`, `docs/SDDv1.md`, `tests/acceptance_criteria.md`.
- **Repositorio / Release pública:** `[Por completar: URL del repositorio GitHub y Release]`

### 9.3. Limitaciones y oportunidades de mejora

- **Deuda técnica puntual:** actualizar las 2 aserciones desfasadas en `tests/test_scene_flow.py` para llevar la suite al `100%` (`41/41`).
- **Restricciones actuales:** soporte empaquetado exclusivo para Windows 64-bit, sin soporte de gamepad ni sincronización de récords en línea.
- **Evolución futura:** modo supervivencia infinito tras instalar los 5 módulos, nuevos tipos de obstáculos/jefes orbitales, soporte de control/mando y empaquetado para Linux y macOS.

---

## 10. Conclusiones y aprendizajes

### 10.1. Evaluación del proceso de desarrollo

La combinación de una especificación técnica inicial (`SDDv1.md`), separación estricta de capas y ciclos cortos de *playtesting* resultó altamente efectiva. Tener el dominio desacoplado de Pygame permitió iterar sobre balance, colores, audio y UI sin romper las reglas centrales de simulación ni perder trazabilidad.

### 10.2. Conocimientos y competencias adquiridas

- Diseño e implementación de arquitectura limpia por capas aplicada a videojuegos en tiempo real.
- Programación de simulaciones deterministas a paso fijo (`60 Hz`), detección de colisiones circulares, validación anti-tunneling y curvas paramétricas con continuidad C¹.
- Procesamiento de spritesheets, máscaras de umbral de dos tonos y diseño de interfaces tácticas con contraste adaptativo.
- Ingeniería de audio aplicada a juegos (medición RMS activa, limitación de picos y automatización con FFmpeg).
- Pruebas automatizadas headless con `unittest` y empaquetado standalone multi-asset con PyInstaller.

### 10.3. Reflexión y conclusiones finales

ORIVEX demuestra que la calidad de un videojuego no depende únicamente de sus gráficos, sino de la disciplina de ingeniería que sostiene su arquitectura, su respuesta a los controles, su equilibrio sonoro y su capacidad de evolucionar a partir de la retroalimentación real de los jugadores. El proyecto consolida competencias técnicas y de diseño directamente transferibles a entornos profesionales de desarrollo de software.

---

## Referencias

- Pygame Community. (2026). *Pygame 2.6.1 Documentation*. https://www.pygame.org/docs/
- Python Software Foundation. (2026). *Python 3.12 Documentation*. https://docs.python.org/3.12/
- PyInstaller Development Team. (2026). *PyInstaller Manual*. https://pyinstaller.org/en/stable/
- FFmpeg Project. (2026). *FFmpeg Audio Filters Documentation (`volume`, `alimiter`)*. https://ffmpeg.org/ffmpeg-filters.html
- Martin, R. C. (2017). *Clean Architecture: A Craftsman's Guide to Software Structure and Design*. Prentice Hall.
- Documentación interna del proyecto: `docs/SDDv1.md` y `docs/GDD.md`.

---

## Anexos

- **Anexo A — Game Design Document actualizado:** [`docs/GDD.md`](GDD.md)
- **Anexo B — Especificación de Diseño de Software (v1.1):** [`docs/SDDv1.md`](SDDv1.md)
- **Anexo C — Matriz de criterios de aceptación (`AC-01` a `AC-22`):** [`tests/acceptance_criteria.md`](../tests/acceptance_criteria.md)
- **Anexo D — Presentación de repositorio (README):** [`README.md`](../README.md)
- **Anexo E — Catálogo de licencias de recursos externos:** [`assets/LICENSES.md`](../assets/LICENSES.md)
