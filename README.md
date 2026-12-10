# ORIVEX

Videojuego arcade 2D de supervivencia orbital desarrollado en Python y Pygame bajo arquitectura limpia por capas. El jugador pilota una nave en órbita fija alrededor del planeta Orivex, invirtiendo su sentido de giro para esquivar misiles y chatarra espacial mientras recolecta 5 módulos útiles y resuelve micro-retos tácticos en tiempo real para reparar el comunicador y escapar con vida.

![Vista principal de ORIVEX](assets/portada.jpeg)

## 1. Descripción general

### 1.1. Propósito

ORIVEX surge como un proyecto integral de ingeniería de software orientado a diseñar, construir, probar y distribuir un videojuego de escritorio completo de principio a fin. Busca demostrar que un título arcade con físicas deterministas a `60 Hz`, interfaz táctica reactiva, gestión de audio normalizado y empaquetado standalone puede desarrollarse aplicando separación estricta de responsabilidades (Dominio, Presentación e Infraestructura) sin depender de motores pesados.

### 1.2. Funcionalidades principales

- **Navegación orbital reactiva:** movimiento circular continuo alrededor del planeta Orivex con inversión instantánea de dirección (`ESPACIO` o clic izquierdo) y transición suave de radio orbital ante pérdida de integridad (`265 px → 225 px`).
- **Tres niveles de dificultad integrados en la nave:** selección entre `Licen-L1` (`1.00×`), `Maes-M2` (`1.20×`) y `Docto-D3` (`1.40×`), además de personalización de color (`Azul`, `Verde`, `Naranja`), nombre de piloto y nombre de nave.
- **Paleta dinámica adaptativa y marcos HUD dedicados:** el color elegido por el jugador reasigna automáticamente el marco HUD (`hud_azul.jpg`, `hud_verde.jpg`, `hud_naranja.jpg`) y los colores de chatarra, piezas y power-ups para garantizar legibilidad constante.
- **Power-Ups contextuales con micro-retos en panel derecho:**
  - _Intangibilidad (`12 s`):_ escudo energético con inmunidad total mientras se resuelve un puzzle interactivo de conexión de cables para instalar `+1` módulo.
  - _Armamento defensivo (`10 s`):_ cámara lenta en la nave (`0.30×`), munición ilimitada (`A`/`D` para fijar blanco, `ENTER`/`W`/clic derecho para disparar) y generación de amenazas cada `2.0 s` para destruir objetivos e instalar `+1` módulo.
- **Sistema de integridad y recuperación:** `3/3` niveles de integridad con degradación progresiva (pérdida de guía visual en `2/3`, contracción orbital en `1/3` y explosión de `2.0 s` en `0/3`), recuperables mediante Piezas B.
- **Flujo completo de experiencia:** portada, menú de hangar con récords por modelo, introducción narrativa de 3 bitácoras, tutorial interactivo de 4 páginas con entrada orbital Bézier C¹, pausa integrada en el panel derecho con deslizadores independientes de Música y SFX, y pantallas de Victoria y Derrota.
- **Persistencia local y audio normalizado:** guardado atómico en JSON (`%APPDATA%/ORIVEX/save.json`) y catálogo de 13 archivos de audio (2 pistas musicales + 11 efectos) normalizados a `-16.0 dBFS` con modo nulo tolerante a fallos.

## 2. Stack tecnológico

| Tecnología                           | Versión             | Propósito                                                                                          |
| :----------------------------------- | :------------------ | :------------------------------------------------------------------------------------------------- |
| Python                               | 3.12.10             | Lenguaje principal de programación (lógica de dominio, presentación, pruebas y herramientas)       |
| Pygame                               | 2.6.1               | Renderizado 2D, ventana redimensionable, bucle de eventos, sprites y subsistema de audio (`mixer`) |
| NumPy                                | 2.x                 | Procesamiento y medición de niveles RMS/Peak de audio en herramientas de normalización             |
| PyInstaller                          | 6.22.3              | Empaquetado de ejecutables standalone para Windows (`--onedir` y `--onefile`)                      |
| FFmpeg                               | Sistema             | Normalización offline de sonoridad (`-16.0 dBFS` + limitador de pico `-1.0 dBFS`)                  |
| JSON (`save.json` / `manifest.json`) | Estándar            | Persistencia local de configuración/récords y manifiesto de recortes de spritesheets               |
| `unittest`                           | Biblioteca estándar | Suite de pruebas unitarias de dominio, renderizado, audio y flujo de escenas                       |

## 3. Arquitectura del sistema

### 3.1. Diseño arquitectónico

ORIVEX implementa una **arquitectura limpia por capas** que separa el núcleo de simulación de los detalles de renderizado y del sistema operativo:

- **Configuración (`config.py`, `paths.py`):** centraliza constantes cinemáticas, hitboxes, paleta dinámica, fórmula oficial de puntuación y resolución de rutas compatible con PyInstaller (`sys._MEIPASS`).
- **Capa de Dominio (`src/orivex/domain/`):** contiene la simulación determinista a `60 Hz` sin dependencia de Pygame (`GameSession`, `OrbitController`, `SpawnDirector`, `CollisionSystem`, `PowerUpManager`, `WirePuzzle`, `StatisticsTracker`).
- **Capa de Presentación (`src/orivex/presentation/` y `src/orivex/app.py`):** gestiona la máquina de estados de escenas (`TitleScene`, `MenuScene`, `IntroScene`, `TutorialScene`, `PlayingScene`, `VictoryScene`, `DefeatScene`), el renderizador 2D (`Renderer`), el HUD (`HUD`) y los widgets interactivos (`WirePuzzleWidget`, `ArmamentWidget`).
- **Capa de Infraestructura (`src/orivex/infrastructure/`):** encapsula el acceso a spritesheets y recoloreo de dos tonos (`AssetManager`), audio con respaldo procedural y modo nulo (`AudioController`), entrada (`InputAdapter`) y persistencia atómica (`SaveRepository`).

### 3.2. Estructura del repositorio

```text
Orivex/
├── assets/                     # Spritesheets, fondos, marcos HUD, fuentes, manifest.json, música y sound_effects/
├── docs/
│   ├── documentacion_integral.md   # Documentación integral de ingeniería de software
│   ├── GDD.md                      # Game Design Document actualizado
│   └── SDDv1.md                    # Especificación de diseño técnico original (v1.1)
├── src/orivex/
│   ├── app.py                      # Coordinador GameApp y escena PlayingScene
│   ├── config.py                   # Constantes, paleta dinámica y validación anti-tunneling
│   ├── paths.py                    # Resolución portable de rutas (desarrollo y PyInstaller)
│   ├── domain/                     # Lógica pura de simulación a 60 Hz
│   ├── presentation/               # Escenas, Renderer, HUD, widgets y layout 1280×720
│   └── infrastructure/             # Assets, audio, entrada y persistencia JSON
├── tests/                          # Suite de pruebas unitarias (dominio, audio, sprites y escenas)
├── tools/
│   ├── build_executable.py         # Construcción de ejecutables --onedir y --onefile
│   ├── normalize_audio.py          # Normalizador de sonoridad a -16.0 dBFS con FFmpeg
│   └── validate_director.py        # Verificador matemático del director de generación
├── run_orivex.py                   # Punto de entrada principal desde código fuente
├── requirements.txt                # Dependencias de Python
├── CONTRIBUTING.md                 # Política de contribuciones y acuerdos comerciales
└── LICENSE                         # Licencia PolyForm Noncommercial 1.0.0
```

## 4. Instalación y ejecución

### 4.1. Requisitos previos

- **Para jugar con el ejecutable:** Windows 10/11 (64 bits), sin necesidad de instalar Python.
- **Para ejecutar desde código fuente:** Python `3.12+`, `pip` y Pygame `2.6.1` (opcionalmente `ffmpeg` y `numpy` para usar `tools/normalize_audio.py`, y `pyinstaller` para compilar ejecutables).

### 4.2. Instalación y configuración

```bash
# 1. Clonar el repositorio
git clone <URL_DEL_REPOSITORIO>
cd Orivex

# 2. (Opcional) Crear y activar un entorno virtual
python -m venv .venv
.venv\Scripts\activate

# 3. Instalar dependencias
pip install -r requirements.txt
```

### 4.3. Ejecución

```bash
# Ejecutar el juego desde código fuente
python run_orivex.py

# Ejecutar la suite de pruebas unitarias (PowerShell)
$env:PYTHONPATH="src"; python -m unittest discover -s tests -p "test_*.py" -v

# Compilar el ejecutable standalone de un solo archivo
python tools/build_executable.py --onefile
```

## 5. Demostración

### 5.1. Interfaces del sistema

- **Portada:** `assets/pantalladeinicio.jpeg`
- **Escenario orbital y HUD táctico:** partida activa con marcos dinámicos (`assets/hud_azul.jpg`, `assets/hud_verde.jpg`, `assets/hud_naranja.jpg`), panel de integridad/módulos y minijuegos en vivo.
- **Victoria y Derrota:** `assets/victory.png` y `assets/gameoverscreen.png`.

### 5.2. Acceso al producto

- **Ejecutable standalone Windows (`--onefile`):** `dist/ORIVEX.exe` (~61.6 MB, listo para distribución en GitHub Releases).
- **Enlace de GitHub Releases:** https://github.com/devHamialco/Orivex-Protocolo-de-retorno/releases/tag/v1.0.0
- **Video / Tráiler demostrativo:** https://youtu.be/OPRXGBv1zuQ

## 6. Estado del proyecto

### 6.1. Estado actual

- **Versión:** `1.0` (Release funcional completa).
- **Estado:** Completado y empaquetado como ejecutable standalone (`dist/ORIVEX.exe`). Incluye todas las escenas del flujo principal, mecánicas de juego refinadas tras sesiones de playtesting, audio normalizado a `-16.0 dBFS`, recoloreo de dos tonos en sprites y suite de pruebas automatizadas.

### 6.2. Limitaciones y mejoras futuras

- **Limitaciones actuales:** compilado y validado prioritariamente en Windows (64 bits); soporte de un solo jugador con tabla de récords local (sin sincronización en la nube); entrada enfocada en teclado y ratón (sin soporte nativo de gamepad).
- **Mejoras futuras:** soporte multiplataforma empaquetado (Linux/macOS), soporte de mando/gamepad, tabla de clasificación en línea, nuevos patrones de enemigos o modos infinitos post-victoria y reasignación personalizada de teclas.

## 7. Documentación complementaria

- [Documentación Integral de Ingeniería Implementada](docs/documentacion_integral.md)
- [Game Design Document (GDD)](docs/GDD.md)
- [Especificación de Diseño Técnico (SDD v1.1)](docs/SDDv1.md)
- [Portafolio personal](https://por-completar) _(por completar)_

## 8. Contexto académico

| Información        | Detalles                             |
| :----------------- | :----------------------------------- |
| Institución        | Universidad Autónoma de Occidente    |
| Programa educativo | Ingeniería de Software               |
| Asignatura         | Diseño y programación de videojuegos |
| Asesor académico   | Walter Abraham Bernal Diaz           |
| Periodo            | Agosto-Diciembre 2026                |

## 9. Autoría y contribuciones

| Integrante                     | Rol                                                                 | Contribuciones                                                                                                                                                                                                           |
| :----------------------------- | :------------------------------------------------------------------ | :----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Hadasa Miriam Alanis Contreras | Desarrolladora principal / Diseño de juego e ingeniería de software | Diseño conceptual y mecánico, dirección artística y assets, implementación de arquitectura por capas en Python/Pygame, sesiones de playtesting, normalización de audio, documentación técnica y empaquetado distribuible |

## 10. Licencia

Este proyecto se distribuye bajo la PolyForm Noncommercial License 1.0.0
