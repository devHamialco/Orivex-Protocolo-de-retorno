# ORIVEX — Software Design Document (SDD) v1.1

**Estado:** especificación de diseño previa a la implementación, revisada tras la auditoría de las propuestas OPEN-01 a OPEN-24.
**Plataforma:** escritorio, Python y Pygame.
**Fuente:** conversación de planeación de ORIVEX, el SDD v1.0 y el documento de propuestas técnicas, corregido según `AUDITORIA_OPEN-01_a_24.md`. No se incorporan requisitos externos.

## Control de versiones

| Versión | Cambio |
|---|---|
| 1.0 | Especificación base con 24 puntos abiertos. |
| 1.1 | Cada punto abierto recibe una propuesta concreta, corregida según la auditoría. Se añade el anexo de parámetros (Anexo A) y el orden de resolución de eventos (§3.6). |

## Convenciones y trazabilidad

- Los identificadores `REQ-*` organizan las reglas funcionales acordadas; no representan funcionalidades nuevas.
- **[APROBADO]** (v1.0): regla acordada en la conversación original. No cambia en v1.1.
- **[PROPUESTA v1.1]**: valor o regla concreta propuesta para cerrar un punto abierto. Es el valor de trabajo recomendado, **no está aprobado** hasta que se marque **[APROBADO]**.
- **[RATIFICAR]**: propuesta v1.1 que además cambia o fija una regla de juego y necesita aprobación explícita (lista en §8.6).
- **[PLAYTEST]**: parámetro numérico que debe calibrarse jugando; el valor indicado es el punto de partida.
- **[POR DEFINIR]** / **[DECISIÓN ABIERTA]**: se mantienen para lo que sigue sin cerrar.
- Cuando una decisión posterior modifica otra anterior, prevalece la más reciente. Los ejemplos numéricos no aprobados no se convierten en constantes de producción hasta marcarse **[APROBADO]**.
- Las estructuras Python, los nombres de módulos y los diagramas son una propuesta de traducción técnica de los requisitos, no evidencia de código existente.
- Las referencias `OPEN-NN` apuntan al registro de §8.4.

## 1. Visión general y resumen del juego

### 1.1 Identidad

| Campo | Especificación |
|---|---|
| Nombre | ORIVEX |
| Género | Supervivencia arcade espacial 2D con navegación orbital y minijuegos contextuales |
| Plataforma | Escritorio |
| Tecnología | Python y Pygame |
| Perspectiva de juego | Exterior, bidimensional, cenital |
| Estética | Pixel art retrofuturista, minimalista y de alto contraste |
| Modalidad | Un jugador |
| Objetivo | Recuperar e instalar cinco componentes para reparar el comunicador y regresar al planeta de origen |
| Duración | Una partida exitosa dura al menos 180 segundos de juego; no existe un límite máximo de tiempo |

### 1.2 Premisa narrativa

El protagonista es el único superviviente de una expedición espacial originalmente compuesta por varios tripulantes. Tras escapar de los restos de la expedición, regresa a su planeta con el comunicador averiado. El sistema de defensa planetario no reconoce la nave y comienza a atacarla. El jugador debe sobrevivir en órbita y recuperar los componentes necesarios para restablecer la comunicación.

La historia se presenta mediante una bitácora personal en primera persona, narrada por el tripulante superviviente. Los nombres del tripulante y de la nave elegidos por el jugador se reflejan en la narrativa. No se requiere ampliar el universo ficticio más allá de lo necesario para explicar la situación.

La institución ficticia **Unidad Astronáutica de Orivex — UAdeO** constituye un homenaje a la Universidad Autónoma de Occidente. Su insignia es monocromática, inspirada en la mascota lince y en geometría orbital, sin reproducir literalmente el escudo universitario.

### 1.3 Core loop (REQ-CORE)

```mermaid
flowchart TD
    A[Seleccionar nave, color y nombres] --> B[Introducción y tutorial]
    B --> C[Navegar automáticamente en órbita]
    C --> D[Anticipar objetos y cambiar sentido con ESPACIO]
    D --> E{Interacción con objeto}
    E -->|Amenaza evitada| C
    E -->|Basura impacta| F[Aplicar daño progresivo]
    E -->|Misil impacta sin protección| L[Derrota]
    E -->|Pieza útil| G[Recuperación y power-up según tipo de pieza]
    F --> H{Integridad agotada?}
    H -->|Sí| L
    H -->|No| C
    G --> I[Resolver actividad contextual]
    I --> J{Cinco componentes instalados?}
    J -->|No| C
    J -->|Sí| K[Victoria]
```

**[PROPUESTA v1.1] [RATIFICAR]** (OPEN-08): existen dos tipos de pieza útil. La pieza **A** activa intangibilidad y su minijuego de conexiones; la pieza **B** activa armamento. Ambos power-ups pueden terminar en un componente instalado, pero con reglas de éxito distintas (§3.7, §3.8).

### 1.4 Propuesta de valor

La navegación se reduce a una decisión fundamental — invertir el sentido de la órbita — mientras que la trayectoria espiral de los objetos exige anticipación. Los power-ups introducen actividades paralelas en el panel de control sin detener la simulación. La dificultad aumenta mediante la velocidad y la concurrencia de objetos, no mediante controles adicionales ni aceleraciones continuas durante la partida.

## 2. Alcance: MVP y futuro

### 2.1 MVP

| ID | Capacidad |
|---|---|
| REQ-M01 | Menú de bienvenida y personalización: tres modelos, tres colores, nombre de tripulante y nombre de nave. |
| REQ-M02 | Introducción narrativa de tres escenas estáticas y tutorial. |
| REQ-M03 | Escenario orbital, movimiento automático e inversión de sentido. |
| REQ-M04 | Generación premeditada de misiles, basura espacial y componentes útiles con trayectorias espirales. |
| REQ-M05 | Integridad de tres niveles, daño progresivo y condiciones de derrota. |
| REQ-M06 | Dos power-ups independientes: intangibilidad y armamento. |
| REQ-M07 | Minijuego de conexiones y selección de objetivos. |
| REQ-M08 | Objetivo de cinco componentes instalados y duración mínima de victoria. |
| REQ-M09 | Interfaz fija de dos paneles, HUD, pausa, silencio y volumen. |
| REQ-M10 | Tres dificultades determinadas por el modelo de nave. |
| REQ-M11 | Contadores de amenazas evadidas y destruidas; último resultado y récord independiente por modelo. |
| REQ-M12 | Persistencia local JSON de configuraciones y resultados. |
| REQ-M13 | Presentación de victoria y derrota. |

### 2.2 Exclusiones y backlog

- No se utilizará EMP ni una secuencia obligatoria que convierta la resolución del minijuego de intangibilidad en recompensa de armamento.
- No habrá movimiento libre de la nave ni inversión mediante clic; el ratón se reserva para la interfaz y los minijuegos.
- No habrá aceleración progresiva de las entidades durante una partida ni límite máximo de duración.
- La introducción utiliza ilustraciones estáticas y sprites superpuestos, no una secuencia cinematográfica animada completa.
- No se requiere profundizar en el lore de la institución o del universo.
- Guardado de partidas en curso, distribución y otras ampliaciones: **[DECISIÓN ABIERTA]**. No forman parte de requisitos aprobados del MVP. No existe un backlog de expansión formalmente acordado.
- Pruebas automatizadas con `pytest` sobre la capa `domain/`: **[PROPUESTA v1.1]**, opcional y como dependencia de desarrollo. No reducen ni amplían el alcance del MVP (OPEN-23).

## 3. Mecánicas, reglas y progresión

### 3.1 Personalización y dificultad (REQ-NAVE)

| Modelo | Inspiración de la silueta | Nivel relativo de velocidad |
|---|---|---|
| Licen-L1 | Mazorca; fuselaje segmentado | Menor |
| Maes-M2 | Pez; cuerpo fusiforme, aletas y cola bifurcada | Intermedio |
| Docto-D3 | Ancla; fuselaje central y alas características | Mayor |

Cada modelo puede utilizar azul orbital `#1678C8`, naranja aeroespacial `#FF5A1F` o verde radar `#A7FF00`. El color no determina la dificultad. El modelo sí determina la velocidad angular de la nave y las velocidades de los objetos. Las velocidades permanecen constantes dentro de cada dificultad, salvo la inversión de sentido del jugador **[APROBADO]**.

No se han establecido diferencias por modelo en integridad, objetivo de reparación, temporizadores de power-up ni calendario de piezas **[APROBADO]**. Los récords son independientes para cada modelo **[APROBADO]**.

#### Factor de velocidad (OPEN-03) — [PROPUESTA v1.1] [RATIFICAR] [PLAYTEST]

Un **único factor `f` por modelo** escala a la vez la nave y los objetos, para que la dificultad crezca de forma coherente. Los valores base (f = 1.00) son: ω_nave = 1.60 rad/s, v_radial = 45 px/s y |ω_obj| = 0.40 rad/s.

| Modelo | f | ω_nave (rad/s) | Periodo orbital (s) | v_radial (px/s) | \|ω_obj\| (rad/s) |
|---|---|---|---|---|---|
| Licen-L1 | 1.00 | 1.60 | 3.93 | 45 | 0.40 |
| Maes-M2 | 1.20 | 1.92 | 3.27 | 54 | 0.48 |
| Docto-D3 | 1.40 | 2.24 | 2.80 | 63 | 0.56 |

Los multiplicadores sustituyen la propuesta de 1.00 / 1.15 / 1.30 del SDD v1.0 y la de 1.0 / 1.2 / 1.4 aplicada solo a los objetos del documento de propuestas. El signo de ω_obj (sentido de la espiral) se define por cada aparición del director.

#### Nombres y rango (OPEN-20) — [PROPUESTA v1.1]

- Rango militar fijo: **Teniente**.
- Los dos nombres (tripulante y nave) aceptan letras (incluidas acentuadas y ñ), dígitos, espacio y guion (`-`). Longitud: 1 a 12 caracteres tras recortar espacios en los extremos; no se admiten espacios dobles.
- Valores por defecto: tripulante `Tripulante`, nave `Nave`.
- Ambos nombres aparecen en la bitácora, el HUD y los resultados.

### 3.2 Controles (REQ-INPUT)

| Entrada | Acción | Contexto |
|---|---|---|
| ESPACIO | Invertir sentido de desplazamiento orbital | Partida, siempre (incluso durante un minijuego) |
| Ratón | Operar menús y controles de interfaz; arrastrar conexiones | UI e intangibilidad |
| Flecha izquierda / derecha | Cambiar el objetivo seleccionado | Armamento |
| Enter (o Enter del teclado numérico) | Disparar un proyectil al objetivo seleccionado | Armamento |
| P | Pausar / reanudar | Partida |
| Esc | Pausar; en pausa, solicitar salir al menú | Partida y pausa |
| Botón de pausa, silencio, control de volumen | Equivalentes en el panel derecho | Panel derecho |

**[PROPUESTA v1.1]** (OPEN-12): ESPACIO invierte el sentido **solo en el evento `KEYDOWN`**, un giro por pulsación, ignorando teclas mantenidas y la repetición del sistema. Si llegan varios eventos en el mismo frame, se aplican en orden. En el menú, ESPACIO escribe un espacio en un campo de texto enfocado y no tiene otra función. No se introduce F ni doble pulsación de flecha como disparador.

### 3.3 Navegación orbital (REQ-ORB)

El planeta ocupa el centro del escenario. La nave se desplaza automáticamente por una órbita circular de radio fijo para su estado de daño. ESPACIO invierte la dirección sin teletransportar la nave **[APROBADO]**.

Representación matemática (propuesta técnica, coherente con la mecánica):

- Centro del planeta: `(cx, cy)`.
- Estado de nave: ángulo `theta`, radio `R`, sentido `d` en `{-1, +1}` y velocidad angular positiva `omega`.
- Actualización: `theta += d * omega * dt`.
- Posición: `x = cx + R * cos(theta)`, `y = cy + R * sin(theta)`. El eje y de pantalla crece hacia abajo, de modo que `d = +1` es **sentido horario visual**.

**[PROPUESTA v1.1]** (OPEN-02), con el escenario en el panel izquierdo de 853 × 720 px:

| Parámetro | Valor |
|---|---|
| Centro `(cx, cy)` | (426, 360) |
| Radio del planeta | 100 px |
| Radio orbital normal `R0` | 240 px |
| Ángulo inicial `theta0` | −π/2 (posición de las 12) |
| Sentido inicial | `d = +1` (horario) |
| Unidades internas | radianes y segundos |
| Orientación del sprite | proa en la dirección de movimiento: `heading = theta + d·π/2`; ángulo de rotación en pantalla `= −degrees(heading)` si el sprite base apunta a +x |
| Giro al invertir | cambio instantáneo de 180° (sin animación de giro) |

Comprobación: la órbita completa ocupa de x = 186 a 666 y de y = 120 a 600, dentro del panel izquierdo con 120 px de margen vertical.

### 3.4 Entidades y trayectorias (REQ-OBJ)

| Tipo | Función | Variantes visuales previstas |
|---|---|---|
| Misil enemigo | Impacto letal sin protección | Sprite de misil |
| Basura espacial | Impacto de un punto de integridad; desaparece al impactar | Cinco |
| Pieza útil | Recuperación de componente y acceso al power-up correspondiente | Dos (tipo A y tipo B) |
| Proyectil del jugador | Destruir amenaza seleccionada durante armamento | Destello rectangular (ver §7.4) |

Los misiles, la basura y las piezas útiles se originan cerca del planeta y se desplazan hacia el exterior en espiral **[APROBADO]**:

```text
r(t)     = r0 + v_radial * t
theta(t) = theta0 + omega_obj * t
x(t)     = cx + r(t) * cos(theta(t))
y(t)     = cy + r(t) * sin(theta(t))
```

Las velocidades radial y angular no aumentan con el tiempo de partida **[APROBADO]**. **[PROPUESTA v1.1]**: `r0 = 110 px` (10 px por encima de la superficie del planeta); `v_radial` y `|omega_obj|` según el factor `f` (§3.1); la dirección de la espiral se asigna por aparición; el ángulo inicial lo elige el director (§3.5).

#### Hitboxes — [PROPUESTA v1.1] (OPEN-06)

Todas las colisiones son **circulares**: hay contacto si `distancia² ≤ (r_a + r_b)²`.

| Entidad | Radio de hitbox |
|---|---|
| Nave | 12 px |
| Basura espacial | 8 px |
| Misil enemigo | 8 px |
| Pieza útil | 10 px |
| Proyectil del jugador | 4 px |

El dibujo del sprite puede ser mayor o menor que la hitbox; la hitbox es la referencia de juego.

#### Umbral de paso y estados del objeto — [PROPUESTA v1.1] [RATIFICAR] (OPEN-06, OPEN-11, OPEN-13)

Un objeto "ha pasado la órbita" cuando su radio supera el **umbral único**:

```text
pass_threshold(objeto) = R_nave_actual + hb_nave + hb_objeto + 6 px
```

evaluado en cada paso de simulación con el radio vigente de la nave. Propiedad que justifica el diseño: cuando `r_obj > pass_threshold`, la distancia entre el objeto y la nave es siempre mayor que la suma de sus hitboxes, así que **ya no puede producirse colisión**. Evasión, elegibilidad de armamento y fin del riesgo ocurren en el mismo instante.

Cada objeto tiene exactamente un estado, y los estados terminales se resuelven una sola vez:

| Estado | Significado | Efecto |
|---|---|---|
| `ACTIVO` | Aún no ha pasado el umbral | Puede colisionar y ser elegible como objetivo (si es amenaza) |
| `EVADIDO` | Amenaza que superó el umbral sin contacto | +1 evadida |
| `DESTRUIDO` | Amenaza alcanzada por un proyectil | +1 destruida |
| `IMPACTO` | Basura o misil que tocó la nave sin protección | Daño o derrota; la basura se retira |
| `ATRAVESADO` | Amenaza que tocó la nave durante intangibilidad | Sin daño; no cuenta como evadida ni destruida |
| `RECOGIDA` | Pieza útil que tocó la nave con power-up inactivo | Activa el power-up de su tipo |
| `PERDIDA` | Pieza útil que superó el umbral sin recogerse | Consume su aparición |

Las piezas útiles **nunca** son objetivos de armamento y **nunca** cuentan como evadidas.

Los objetos se retiran de la simulación cuando `r > 570 px`: la esquina más alejada del panel izquierdo está a 558.5 px del centro, de modo que los objetos salen de pantalla antes de desaparecer. Al reducirse la órbita (§3.6), los objetos `ACTIVO` cuya `r` queda por encima del nuevo umbral pasan a `EVADIDO` en el mismo paso; es un comportamiento aceptado y acotado por el límite de concurrencia.

### 3.5 Director de aparición (REQ-SPAWN)

La generación es premeditada y secuencial; no depende exclusivamente del azar **[APROBADO]**. Se parte de un máximo de cuatro objetos simultáneos y se progresa hasta un máximo de ocho **[APROBADO]**. El director debe generar oportunidades de recuperación indefinidamente mientras la partida continúe y no crear patrones inevitablemente letales **[APROBADO]**.

El director usa el **tiempo de simulación** `T` (nunca el reloj de pared ni el número de frames; §5.3). Para reproducibilidad, usa un generador pseudoaleatorio con semilla fija por partida y guarda esa semilla en el resultado.

#### Límite de concurrencia y oleadas — [PROPUESTA v1.1] [RATIFICAR] (OPEN-04)

| Fase | Tiempo `T` | Límite de objetos `ACTIVO` | Tamaño de oleada | Misiles por oleada |
|---|---|---|---|---|
| 1 | 0 – 60 s | 4 | 1 – 2 | ≤ 1 |
| 2 | 60 – 120 s | 6 | 2 – 3 | ≤ 1 |
| 3 | ≥ 120 s | 8 | 3 – 4 | ≤ 2 |

- **Alcance del contador:** el límite cuenta solo objetos en estado `ACTIVO` (incluidas las piezas). Los objetos ya superados que siguen visibles hasta r = 570 px no cuentan.
- **Intervalo entre oleadas:** sorteado entre `2.5 s / f` y `4.0 s / f`, de modo que la presión de concurrencia sea comparable en los tres modelos.
- **Composición:** las oleadas se eligen de una biblioteca de patrones (individual, pareja, abanico, escalonada) con ángulos y signos de espiral parametrizados. La secuencia es premeditada: el director consume la biblioteca en orden, con variación acotada por la semilla.
- **Excepción:** las apariciones de la garantía de armamento (§3.8) pueden superar el límite hasta en +2.
- **[PLAYTEST]**: tamaños de oleada, intervalo base y mezcla de misiles.

#### Validador de patrones — [PROPUESTA v1.1] (OPEN-04)

Antes de habilitar una oleada, el director comprueba que existe **al menos una trayectoria de escape**. Para cada amenaza se calcula el instante y el ángulo en que cruzará la órbita; el ángulo prohibido en ese instante es `±(hb_nave + hb_objeto) / R` alrededor del cruce. Con la nave en su estado actual (ángulo, sentido, radio), se busca por discretización (p. ej. 360 contenedores angulares y pasos de 1/60 s) una secuencia de sentidos que evite todos los ángulos prohibidos en una ventana de 4 s. Si ninguna secuencia sobrevive, la oleada se rechaza y se remuestrea (hasta 8 intentos); si todos fallan, se genera una única basura. Los ángulos aproximadamente colindantes ("muros ineludibles") quedan descartados por esta regla.

El mismo algoritmo se implementa como herramienta de verificación offline (`tools/validate_director.py`, §4.3) contra los tres modelos y los tres estados de daño.

#### Restricción temporal de victoria — [PROPUESTA v1.1] [RATIFICAR] (OPEN-05)

Una partida exitosa no puede terminar antes de 180 segundos de juego **[APROBADO]**, y se consigue programando oportunidades, no reteniendo al jugador tras instalar el quinto componente **[APROBADO]**.

**Presupuesto de apariciones de piezas** (sustituye al esquema de reemplazos aditivos del documento de propuestas, que permitía cinco piezas antes de 180 s):

| Regla | Descripción |
|---|---|
| Ventanas S1–S4 | Antes de `T = 180 s` aparece **como máximo una pieza por ventana** y **como máximo 4 piezas en total** (reintentos incluidos): S1 en 20–30 s, S2 en 55–65 s, S3 en 95–105 s, S4 en 135–145 s. |
| Tipos | S1 = A, S2 = B, S3 = A, S4 = B; desde S5 se alterna A, B, A… |
| Fallo o pérdida antes de 180 s | La ventana queda consumida. No se genera reemplazo adelantado. |
| Desde `T = 180 s` | Se genera una pieza cuando `instaladas + en_vuelo < 5`, con separación mínima de 20 s entre apariciones y **la primera no antes de `T = 182 s`**. |
| `en_vuelo` | Pieza `ACTIVO` en pantalla, o power-up de pieza `RECOGIDA` aún en curso. |

Con esta regla, **como máximo 4 componentes pueden instalarse antes de 180 s**; el quinto aparece a partir de 182 s, así que ninguna victoria puede ocurrir antes de 180 s, ni siquiera para el jugador más rápido en Docto-D3. Verificado con una simulación (tasas de fallo del 0 % y 50 %): la victoria más temprana posible es 182.0 s antes de contar el tiempo de recogida y resolución. Esto debe comprobarse además con `tools/validate_director.py`.

**Alcanzabilidad de las piezas:** el ángulo de cruce de cada pieza lo elige el director leyendo el estado de la nave al generarla, dentro del arco `|Δθ| ≤ ω_nave · (t_cruce − 0.4 s)`. Esto evita piezas inalcanzables con la órbita dañada, donde el tiempo hasta cruzar (1.33 / 1.11 / 0.95 s) es menor que la media vuelta de la nave (1.96 / 1.64 / 1.40 s).

**Pausa:** el tiempo de pausa **no** cuenta para `T` (§5.3).

### 3.6 Daño y colisiones (REQ-DMG)

| Integridad | Estado | Efecto |
|---|---|---|
| 3/3 | Inicial | Radio normal; línea orbital visible |
| 2/3 | Primer impacto de basura | Se oculta la línea orbital; radio sin cambio |
| 1/3 | Segundo impacto de basura | Se reduce el radio orbital; línea sigue oculta |
| 0/3 | Tercer impacto de basura | Derrota |

El daño es permanente durante la partida **[APROBADO]**. Cada impacto de basura sin protección consume un punto y elimina la basura implicada. Un misil enemigo que impacta sin protección produce derrota inmediata independientemente de la integridad restante **[APROBADO]**. Durante intangibilidad no se recibe daño y no es obligatorio destruir obstáculos atravesados **[APROBADO]**.

#### Transición de radio — [PROPUESTA v1.1] [PLAYTEST] (OPEN-07)

| Parámetro | Valor |
|---|---|
| Radio reducido `R_daño` | 170 px (rango de playtest: 170–190 px) |
| Interpolación | SmoothStep puro (sin rebote ni sobreimpulso) |
| Duración | 0.6 s |
| Durante la transición | `theta` y `omega` constantes; la nave sigue activa y **vulnerable** |

Tiempo para que un objeto que nace en `r0 = 110 px` alcance la órbita: con `R = 240`, 2.89 / 2.41 / 2.06 s; con `R = 170`, 1.33 / 1.11 / 0.95 s (Licen-L1 / Maes-M2 / Docto-D3).

#### Detección y prioridad de eventos — [PROPUESTA v1.1] (OPEN-06)

A 60 Hz el desplazamiento relativo máximo nave–objeto es de 8.2 / 9.8 / 11.5 px por paso, menor que la suma mínima de hitboxes (20 px). **No se necesitan subpasos ni detección continua** para nave y objetos. El proyectil es teledirigido y comprueba impacto con `distancia ≤ paso_proyectil + suma_hitboxes`. Una aserción en configuración verifica `v_rel_max · dt < min(suma de hitboxes)` si cambian los parámetros.

**Orden de resolución en cada paso de simulación:**

1. Acciones de entrada (invertir sentido, cambiar objetivo, disparar, interacción del puzzle).
2. Movimiento: nave, transición de radio, objetos y proyectiles.
3. Colisiones nave–objeto, con prioridad **misil > pieza útil > basura**. Un misil sin protección produce derrota y detiene el paso. Durante intangibilidad, una amenaza que toca la nave pasa a `ATRAVESADO`.
4. Impactos de proyectil.
5. Evaluación del umbral de paso (evasiones, objetos `PERDIDA`).
6. Temporizadores de power-up y estado del puzzle.
7. Instalación de componentes y comprobación de victoria.
8. Director de aparición.
9. Retirada de objetos con `r > 570 px`.

Si la sesión alcanza un estado terminal, no se ejecutan más pasos ni se vuelve a contabilizar ningún resultado.

### 3.7 Recursos y reparación (REQ-REPAIR)

- Integridad inicial: 3 puntos **[APROBADO]**.
- Progreso inicial: 0 de 5 componentes instalados **[APROBADO]**.
- Las piezas útiles se generan mientras se necesiten nuevas oportunidades **[APROBADO]**, con el presupuesto de §3.5.
- Una reparación exitosa mediante el minijuego de conexiones cuenta como componente instalado; si falla, se pierde la pieza y debe obtenerse otra **[APROBADO]**.
- La quinta instalación concluye la partida con victoria, sin iniciar un power-up adicional después de alcanzar el objetivo **[APROBADO]**.

**[PROPUESTA v1.1] [RATIFICAR]** (OPEN-08): correspondencia entre piezas, power-ups e instalación.

| Pieza | Nombre | Power-up | Condición de instalación (+1 componente) |
|---|---|---|---|
| A | Módulo de comunicación | Intangibilidad (15 s) | Completar el minijuego de conexiones dentro de los 15 s |
| B | Batería de defensa | Armamento (10 s) | Destruir **al menos una** amenaza dentro de los 10 s; se instala en el instante de la primera destrucción |

Si el minijuego de conexiones falla (se agota el tiempo) o armamento no destruye ninguna amenaza, la pieza se pierde y no suma progreso. Las dos variantes de pieza comparten color en cada fila de la tabla cromática (§7.2): **la silueta, no el color, indica el tipo**. No existe economía monetaria.

### 3.8 Power-ups (REQ-PWR)

Los dos power-ups son independientes. No constituyen fases consecutivas de una habilidad combinada **[APROBADO]**.

#### Concurrencia — [PROPUESTA v1.1] [RATIFICAR] (OPEN-09)

- **Exclusión mutua:** solo puede haber un power-up activo.
- Mientras hay uno activo, una pieza útil que toca la nave **no se recoge**: la nave la atraviesa, la pieza no se consume y sigue en estado `ACTIVO`; podrá recogerse más tarde si aún no ha superado el umbral. Un aviso breve en el panel (texto informativo, sin color nuevo) indica "SISTEMA OCUPADO".
- Las ventanas de aparición están separadas al menos 20 s, más que cualquier power-up (≤ 10 s); la regla es por tanto un caso excepcional, no un mecanismo de acaparamiento.
- Visualmente solo aparece un color contextual a la vez en el panel derecho **[APROBADO]**.

#### Intangibilidad

| Aspecto | Regla |
|---|---|
| Duración | 15 segundos **[APROBADO]** |
| Protección | La nave no recibe daño **[APROBADO]** |
| Actividad | Reparar el comunicador mediante conexiones de terminales/cables, inspirado en Among Us **[APROBADO]** |
| Ubicación | Módulo contextual del panel derecho **[APROBADO]** |
| Entrada | Ratón **[APROBADO]** |
| Simulación | La nave sigue orbitando y los objetos siguen avanzando **[APROBADO]** |
| Éxito | Instalar el componente **[APROBADO]** |
| Fallo | Perder el componente; permitir futuras oportunidades **[APROBADO]** |
| Protección tras resolver antes de tiempo | **[PROPUESTA v1.1] [RATIFICAR]** La intangibilidad física dura los 15 s completos aunque el puzzle se resuelva antes; el módulo muestra "COMPLETADO". |
| ESPACIO durante la actividad | **[PROPUESTA v1.1]** Sigue invirtiendo el sentido de la nave (§3.2). |

**Minijuego de conexiones — [PROPUESTA v1.1] [PLAYTEST]** (OPEN-10):

- Cuatro pares de terminales: cuatro a la izquierda y cuatro a la derecha del módulo. El parámetro `pairs` vale 4 por defecto, con 3 como alternativa si el playtest muestra que 4 pares no caben en 15 s.
- Los pares se distinguen por **glifos geométricos dibujados con primitivas de Pygame** (triángulo, cuadrado, rombo y círculo), no con caracteres de fuente. El orden en la columna derecha se baraja en cada activación.
- Mecánica: pulsar y arrastrar con el ratón desde una terminal izquierda hasta su par derecho. Una conexión incorrecta rebota y no tiene penalización. Cuando las cuatro conexiones son correctas, el éxito es instantáneo y se instala el componente.
- Terminales, cables y glifos usan **solo** el color contextual del power-up (más el primario y el informativo ya presentes); no se añaden colores para distinguir cables.

#### Armamento

El jugador puede seleccionar amenazas válidas y dirigir un proyectil hacia el objetivo **[APROBADO]**. La selección es el minijuego de este power-up **[APROBADO]**. Son elegibles misiles y basura en estado `ACTIVO`; las piezas útiles quedan excluidas **[APROBADO]**. No se concede intangibilidad durante armamento **[APROBADO]**.

**[PROPUESTA v1.1] [RATIFICAR]** (OPEN-11):

| Aspecto | Regla |
|---|---|
| Duración | 10 s |
| Selección | Flechas izquierda/derecha recorren las amenazas elegibles ordenadas por su **ángulo absoluto** alrededor del planeta (orden estable). Al activarse se selecciona por defecto la más urgente (la de mayor `r`). |
| Retícula | Corchetes cuadrados parpadeantes (3 Hz, sin alfa) en el color de armamento sobre el objetivo seleccionado. |
| Disparo | Enter. Un disparo consume 1 de **3 cargas**; cadencia mínima de 0.35 s. Sin objetivo seleccionado, Enter no consume carga. |
| Proyectil | Teledirigido, 520 px/s, hitbox de 4 px. Impacta si `distancia ≤ 520/60 + suma de hitboxes`. |
| Objetivo que deja de ser válido | Si el objetivo pasa el umbral o es destruido antes del impacto, el proyectil continúa en su último rumbo y se retira al superar los 570 px. **La carga no se devuelve.** La fijación se cancela y se selecciona el siguiente objetivo elegible. |
| Éxito | Destruir al menos una amenaza: se instala el componente en el momento de la primera destrucción y el power-up continúa hasta agotar los 10 s. |
| Fallo | Ninguna amenaza destruida en 10 s: la pieza se pierde sin penalización adicional. |

**Garantía de armamento:** durante toda la duración del power-up debe haber **al menos 2 amenazas elegibles**. Si al activarse hay menos de 2, el director genera inmediatamente las que falten (preferentemente basura, no misiles), exentas del límite de concurrencia hasta un máximo de +2, y respeta el validador de patrones.

### 3.9 Resultado y puntuación (REQ-END)

Victoria: cinco componentes instalados, respetando el mínimo de 180 segundos **[APROBADO]**. Derrota: integridad agotada o impacto letal de misil sin protección **[APROBADO]**. Se registran por separado las amenazas evadidas y destruidas **[APROBADO]**. Los récords se separan por modelo de nave, no por color **[APROBADO]**. No hay clasificación global en línea.

**[PROPUESTA v1.1] [RATIFICAR]** (OPEN-13):

**Contabilización.** Una amenaza (misil o basura) cuenta como **evadida** en el instante en que pasa al estado `EVADIDO`, es decir, cuando supera su `pass_threshold` sin contacto. Cada objeto tiene un único estado terminal, así que no hay doble conteo. Una amenaza `ATRAVESADO` durante intangibilidad no cuenta como evadida ni como destruida.

**Fórmula.** Sea `T` el tiempo de juego en segundos (sin pausas), `E` las evadidas, `D` las destruidas, `C` los componentes instalados e `I` la integridad restante.

```text
Victoria:  score = 50·E + 150·D + 1000·C + 500·I + TimeBonus
           TimeBonus = max(0, 300 − T) · 10
Derrota:   score = 50·E + 150·D + 1000·C
```

Con la regla de presupuesto de §3.5, el mejor tiempo posible ronda los 185 s (TimeBonus máximo ≈ 1 150). Una victoria sin destruidas en el tiempo mínimo, con 40 evadidas, 5 destruidas e integridad 3 daría 10 400 puntos.

**Récord.** Por modelo se guardan: el último resultado (de cualquier tipo), `best_score` (máxima puntuación) y `best_time_s` (menor tiempo). **Solo las victorias** compiten por el récord; una derrota nunca lo modifica. El valor de `T_ref = 300 s`, `k = 10` y los pesos son **[PLAYTEST]**.

## 4. Arquitectura técnica en Python

### 4.1 Stack

| Componente | Estado |
|---|---|
| Python | Acordado; **[PROPUESTA v1.1]** mínimo 3.11, probado en 3.11–3.13 (OPEN-15) |
| Pygame | Acordado; **[PROPUESTA v1.1]** `pygame` 2.6.x, fijado en `requirements.txt`; se requiere ≥ 2.0 para `pygame.mask.Mask.to_surface` y `WINDOWFOCUSLOST`. Verificar la instalación en la plataforma objetivo. |
| JSON local | Acordado para persistencia |
| `math`, `dataclasses`, `enum`, `pathlib`, `json`, `os`, `sys` | Biblioteca estándar; propuesta técnica de implementación |
| `pytest` | **[PROPUESTA v1.1]** opcional, solo desarrollo (`requirements-dev.txt`) |
| `PyInstaller` | **[PROPUESTA v1.1]** futuro; solo empaquetado, no dependencia de ejecución |
| Mermaid | Notación documental, no dependencia del juego |
| Dependencias adicionales | **[DECISIÓN ABIERTA]** (se evita `platformdirs`; la ruta de datos se resuelve con la biblioteca estándar, §7.6) |

### 4.2 Estilo arquitectónico propuesto — [PROPUESTA v1.1] (OPEN-14)

Arquitectura modular orientada a objetos con separación de dominio, coordinación de aplicación e infraestructura Pygame. No se impone un ECS ni un motor adicional: no se acordaron y la cantidad prevista de entidades activas (≤ 8 + proyectiles) permite una solución simple.

```mermaid
flowchart LR
    U[Jugador] --> IN[Adaptador de entrada Pygame]
    IN --> APP[GameApp / máquina de estados]
    APP --> SIM[Simulación de partida]
    APP --> PRESENT[Presentación y escenas]
    SIM --> ORB[Navegación y trayectorias]
    SIM --> SPAWN[Director de aparición]
    SIM --> COL[Colisiones y daño]
    SIM --> PWR[Power-ups y minijuegos]
    SIM --> SCORE[Reparación y estadísticas]
    PRESENT --> HUD[HUD y paneles]
    PRESENT --> REN[Renderizador Pygame]
    REN --> ASSETS[Recursos gráficos]
    APP --> AUDIO[Control de audio]
    APP --> STORE[Repositorio JSON]
    CONFIG[Configuración] --> APP
    CONFIG --> SIM
```

| Componente propuesto | Responsabilidad |
|---|---|
| `GameApp` | Inicializar servicios, coordinar escenas, dirigir el bucle y cerrar la aplicación. |
| `GameSession` | Mantener el estado de una partida y sus invariantes; orquestar el orden de resolución de §3.6. |
| `SpawnDirector` | Planificar y habilitar apariciones según concurrencia, tiempo, presupuesto de piezas y validador de patrones. |
| `OrbitSystem` / `TrajectorySystem` | Actualizar posiciones, estados cinemáticos y la transición de radio. |
| `CollisionSystem` | Detectar contactos y devolver resultados ordenados sin renderizar. |
| `PowerUpController` | Mantener modo activo, temporizador y validez de acciones. |
| `WirePuzzle` / `TargetSelector` | Gestionar reglas de sus actividades respectivas. |
| `Statistics` | Contadores, puntuación y datos de resultado. |
| `InputAdapter` | Traducir eventos físicos a acciones de la aplicación. |
| `SceneRenderer` / `HUDRenderer` | Dibujar el escenario y panel de control a partir del estado. |
| `AssetManager` | Cargar, recolorear y reutilizar recursos gráficos. |
| `AudioController` | Gestionar volumen y silencio, con modo nulo. |
| `SaveRepository` | Leer y escribir datos JSON. |

La lógica de dominio no accede a la ventana, al ratón físico ni a superficies Pygame. La entrada se traduce en acciones; la UI visualiza el estado y no modifica por sí misma integridad o progreso. La resolución de eventos pertenece al coordinador de la simulación.

### 4.3 Estructura de carpetas propuesta — [PROPUESTA v1.1] (OPEN-14, OPEN-19, OPEN-23)

```text
ORIVEX/
├── SDD.md
├── README.md
├── requirements.txt
├── requirements-dev.txt
├── run_orivex.py              # lanzador de la raíz (también para PyInstaller)
├── src/
│   └── orivex/
│       ├── __init__.py
│       ├── __main__.py        # python -m orivex
│       ├── app.py
│       ├── config.py
│       ├── paths.py           # resource_path() y user_data_dir()
│       ├── domain/
│       │   ├── entities.py
│       │   ├── session.py
│       │   ├── orbit.py
│       │   ├── trajectories.py
│       │   ├── spawning.py
│       │   ├── collisions.py
│       │   ├── powerups.py
│       │   ├── puzzles.py
│       │   └── statistics.py
│       ├── scenes/
│       │   ├── menu.py
│       │   ├── intro.py
│       │   ├── tutorial.py
│       │   ├── gameplay.py
│       │   └── result.py
│       ├── presentation/
│       │   ├── layout.py
│       │   ├── palette.py
│       │   ├── renderer.py
│       │   ├── hud.py
│       │   └── widgets.py
│       └── infrastructure/
│           ├── input.py
│           ├── assets.py
│           ├── audio.py
│           └── persistence.py
├── assets/
│   ├── manifest.json          # rectángulos de recorte de las hojas de sprites
│   ├── ships/
│   ├── intro/
│   ├── objects/
│   ├── planet/
│   ├── ui/
│   ├── fonts/
│   └── audio/
├── tools/
│   └── validate_director.py   # verificación offline del director (§3.5)
└── tests/
    └── manual_checks.md
```

Los nombres no representan archivos ya existentes. Si el repositorio actual usa `resources/` (el documento de propuestas lo mencionaba), se renombra una sola vez a `assets/` y toda ruta se centraliza en la constante `ASSETS_DIR`. Los datos de usuario nunca se escriben dentro de `assets/`.

**Empaquetado (OPEN-23):** PyInstaller **no** debe apuntar a `src/orivex/__main__.py` (rompe los imports relativos). Se usa `run_orivex.py` en la raíz, que importa `from orivex.app import main` con importación absoluta. `paths.resource_path()` resuelve `assets/` con `sys._MEIPASS` cuando `getattr(sys, "frozen", False)` es verdadero.

### 4.4 Configuración

Concentrar la configuración física, temporal, visual y de dificultad en estructuras explícitas (el Anexo A reúne los valores). Los valores acordados deben distinguirse de los pendientes; no rellenar estos últimos con constantes silenciosas: toda constante lleva su estado (`APROBADO`, `PROPUESTA`, `PLAYTEST`) en un comentario. Las escenas consultan la configuración de layout y paleta, no duplican valores RGB ni reglas de dominio.

## 5. Bucle principal y máquina de estados

### 5.1 Estados de aplicación

```mermaid
stateDiagram-v2
    [*] --> Menu
    Menu --> Intro: Personalización completada
    Intro --> Tutorial: Fin o salto de introducción
    Tutorial --> Playing: Iniciar o saltar tutorial
    Playing --> Paused: Botón, P, Esc o pérdida de foco
    Paused --> Playing: Reanudar (P o botón)
    Paused --> Menu: Esc y confirmar salida
    Playing --> Victory: 5 componentes instalados
    Playing --> Defeat: Impacto letal o integridad cero
    Victory --> Playing: Reintentar
    Defeat --> Playing: Reintentar
    Victory --> Menu: Menú principal
    Defeat --> Menu: Menú principal
```

**[PROPUESTA v1.1]** (OPEN-16):

- **Pausa:** el tiempo de simulación `T`, los temporizadores de power-up y los del puzzle se congelan. Durante la pausa solo se aceptan reanudar (P o botón) y salir al menú (Esc, con confirmación Sí/No que advierte que la partida se perderá). El módulo central muestra "PAUSA" y **oculta** el puzzle o la retícula para impedir ventaja durante la pausa. El escenario permanece visible y congelado.
- **Pérdida de foco:** `pygame.WINDOWFOCUSLOST` pausa automáticamente la partida.
- **Esc** durante `PLAYING` equivale a pausar.
- **Al perder o ganar:** botones "Reintentar" (nueva partida con la misma nave, color y nombres, semilla nueva) y "Menú principal".
- **Saltar:** botón "Saltar" disponible en cualquier escena de la introducción (lleva al tutorial) y "Omitir" en el tutorial (lleva a la partida). No se guarda ninguna preferencia de omisión en el MVP.

| Estado | Responsabilidad |
|---|---|
| `MENU` | Bienvenida y selección de perfil de partida. |
| `INTRO` | Tres escenas de bitácora y composición personalizada. |
| `TUTORIAL` | Explicación de navegación, riesgos, reparación y armamento. |
| `PLAYING` | Ejecutar simulación y panel contextual. |
| `PAUSED` | Congelar simulación; gestionar reanudación y salida. |
| `VICTORY` | Presentar resultado de éxito. |
| `DEFEAT` | Presentar resultado de derrota. |

### 5.2 Estado operativo durante una partida

```mermaid
stateDiagram-v2
    [*] --> Normal
    Normal --> Intangible: Recoger pieza A
    Normal --> Armed: Recoger pieza B
    Intangible --> Normal: Fin de los 15 s
    Armed --> Normal: Fin de los 10 s
```

El modo operativo no sustituye a `PLAYING`: el escenario continúa simulándose durante los minijuegos. No hay transición directa entre power-ups; mientras hay uno activo, las piezas útiles no se recogen (§3.8).

### 5.3 Bucle de ejecución — [PROPUESTA v1.1] (OPEN-15)

1. Leer eventos Pygame y traducirlos a acciones según la escena y el modo operativo.
2. Resolver cambios de estado y acciones de entrada.
3. Acumular el tiempo de frame y ejecutar `n` pasos de simulación de `dt = 1/60 s` mientras el acumulador lo permita.
4. En cada paso, aplicar el orden de resolución de §3.6.
5. Resolver resultados terminales; impedir actualizaciones adicionales de una sesión finalizada.
6. Renderizar ambos paneles desde el estado actualizado (una vez por frame, desacoplado de la simulación).
7. Presentar el frame y aplicar `pygame.time.Clock.tick(60)`.

```mermaid
flowchart TD
    A[Eventos Pygame] --> B[Acciones y estado]
    B --> C{Actualizar simulación?}
    C -->|Sí| D[Paso fijo de 1/60 s]
    C -->|No| E[Renderizar estado actual]
    D --> F[Resolver eventos y resultado]
    F --> E
    E --> G[Presentar frame]
    G --> A
```

- **Paso fijo** de simulación a 60 Hz. El tiempo de simulación `T` es un **contador entero de ticks** dividido entre 60 (no una suma de flotantes): 15 s de intangibilidad = 900 ticks y 180 s = 10 800 ticks. Esto da determinismo y facilita las pruebas.
- **Acumulador** con corte de 0.25 s por frame para evitar la "espiral de la muerte" tras una caída de FPS o un arrastre de ventana.
- Al reanudar tras una pausa o pérdida de foco, se reinicia la medición del reloj para no acumular el tiempo detenido.
- El tiempo de pausa no cuenta para `T`, para los temporizadores ni para el director.
- La entrada se lee una vez por frame y se aplica al primer paso de simulación siguiente.
- 60 FPS es el objetivo de render del MVP; no hay mediciones de rendimiento que lo garanticen **[PLAYTEST]**.

## 6. Modelo de datos y entidades

### 6.1 Estructuras propuestas — [PROPUESTA v1.1]

Los nombres y tipos son ilustrativos. No se prescriben implementaciones completas.

| Estructura | Datos mínimos conceptuales |
|---|---|
| `PlayerProfile` | Modelo, color, nombre del tripulante, nombre de la nave, rango fijo. |
| `DifficultyConfig` | Factor `f`, velocidad angular de nave, velocidad radial y angular de objetos. |
| `PlayerState` | Ángulo, radio actual, radio destino, sentido, integridad, componentes instalados. |
| `SpaceObject` | Identificador, tipo, variante visual (y tipo de pieza A/B), `r`, `theta`, velocidades, estado, hitbox. |
| `ProjectileState` | Identificador, objetivo, posición, rumbo y estado. |
| `PowerUpState` | Tipo activo, ticks restantes, estado de la actividad contextual. |
| `WirePuzzleState` | Terminales, orden barajado, conexiones realizadas, estado de resolución. |
| `TargetSelectionState` | Identificador del objetivo seleccionado, candidatos elegibles, cargas restantes. |
| `SpawnDirectorState` | Tick actual, semilla, límite de concurrencia, contador de piezas generadas, próximas oleadas. |
| `ScenarioConfig` | Centro, área de juego, radios orbitales, límite de retirada, parámetros de aparición. |
| `RunStatistics` | Ticks de partida, evadidas, destruidas, resultado, puntuación. |
| `Settings` | Personalización y configuración de audio. |
| `ModelRecord` | Último resultado, mejor puntuación y mejor tiempo del modelo. |

No existen niveles o mapas múltiples acordados; el escenario es el entorno orbital alrededor del planeta. `ScenarioConfig` representa su geometría y configuración, no un sistema de niveles adicional.

### 6.2 Fragmento ilustrativo

```python
from dataclasses import dataclass
from enum import Enum

class ShipModel(Enum):
    LICEN_L1 = "Licen-L1"
    MAES_M2 = "Maes-M2"
    DOCTO_D3 = "Docto-D3"

class PowerUpKind(Enum):
    INTANGIBILITY = "intangibility"   # pieza A
    ARMAMENT = "armament"             # pieza B

class ObjectState(Enum):
    ACTIVE = "active"
    EVADED = "evaded"
    DESTROYED = "destroyed"
    IMPACT = "impact"
    PHASED = "phased"          # atravesado durante intangibilidad
    COLLECTED = "collected"
    LOST = "lost"

SPEED_FACTOR = {ShipModel.LICEN_L1: 1.00, ShipModel.MAES_M2: 1.20, ShipModel.DOCTO_D3: 1.40}

@dataclass
class PlayerState:
    theta: float
    orbit_radius: float
    direction: int
    integrity: int = 3
    installed_components: int = 0

@dataclass
class PowerUpState:
    kind: PowerUpKind
    remaining_ticks: int            # 900 (intangibilidad) o 600 (armamento) al activarse
```

Constantes con acuerdo previo **[APROBADO]**: `3` (integridad), `5` (componentes), `15 s` (intangibilidad), `180 s` (mínimo), `4` y `8` (concurrencia). Constantes de v1.1: 600 ticks (10 s de armamento), 170 px, 240 px, 110 px, 570 px, hitboxes y factores `f`. La representación de ausencia de power-up (`None`), las validaciones y los eventos concretos son decisiones de implementación.

### 6.3 Relaciones e invariantes

```mermaid
classDiagram
    GameSession *-- PlayerState
    GameSession *-- RunStatistics
    GameSession *-- SpawnDirectorState
    GameSession *-- SpaceObject
    GameSession o-- PowerUpState
    GameSession --> PlayerProfile
    GameSession --> DifficultyConfig
    PowerUpState o-- WirePuzzleState
    PowerUpState o-- TargetSelectionState
    PlayerProfile --> ShipModel
```

Invariantes a preservar: integridad entre 0 y 3; progreso entre 0 y 5; sentido orbital válido; daño permanente; protección activa impide daño; a lo sumo un power-up activo; piezas útiles nunca son objetivos de armamento ni evasiones; cada objeto tiene exactamente un estado y los terminales se resuelven una vez; amenazas que superan el umbral no pueden ser seleccionadas; no hay más de 4 apariciones de pieza antes de `T = 180 s`; una partida exitosa respeta el umbral temporal; los resultados terminales no se contabilizan varias veces.

## 7. Sistemas clave

### 7.1 Entrada y HUD (REQ-UI)

**[PROPUESTA v1.1]** (OPEN-01, OPEN-24)

| Parámetro | Valor |
|---|---|
| Resolución lógica | 1280 × 720 px (16:9) |
| Panel izquierdo (escenario) | 853 × 720 px (≈ 2/3) |
| Panel derecho (control) | 427 × 720 px (≈ 1/3) |
| Ventana | Tamaño fijo en el MVP, no redimensionable |
| Pantalla completa | Opcional: escala **entera** de la superficie lógica con bandas negras (letterbox); no se admite escala no entera en el MVP |

La interfaz contextual no se superpone al escenario, no lo redimensiona ni desplaza el planeta **[APROBADO]**. La órbita completa (x = 186–666, y = 120–600) y la nave caben en el panel izquierdo sin recortes.

El panel derecho se divide en **tres tarjetas procedurales** con 12 px de margen exterior y entre tarjetas (ancho útil 403 px):

| Tarjeta | Posición (y) | Alto | Contenido |
|---|---|---|---|
| Cabecera | 12 – 252 | 240 px | Rango y tripulante; nombre y modelo de la nave; integridad (3 segmentos); componentes (5 segmentos, "n/5"); contadores **Evadidas** y **Destruidas**. |
| Centro contextual | 264 – 552 | 288 px | **Modo normal:** tiempo de misión (mm:ss), flecha de sentido de giro y estado de la órbita ("NOMINAL" / "ÓRBITA REDUCIDA"). **Con power-up:** el minijuego activo y la barra de duración. |
| Pie de controles | 564 – 708 | 144 px | Pausa, silencio y control de volumen. |

Debe comprobarse que cada texto cabe en su tarjeta con la tipografía elegida.

Los marcos se dibujan proceduralmente en Python con primitivas Pygame (`pygame.draw.line`, `rect`, `polygon`), con geometría retrofuturista **[APROBADO]**. Los botones utilizan los sprites/iconos previstos y heredan el color del jugador. Los títulos, marcos, botones, barra de piezas y barra de duración del power-up utilizan el mismo color de la nave **[APROBADO]**; la barra de integridad también.

**Menú principal (propuesta):** panel izquierdo con título ORIVEX, insignia UAdeO y vista previa de la nave seleccionada; panel derecho con selector de modelo (tres siluetas), selector de color (tres muestras), dos campos de texto (tripulante, nave), mejores marcas del modelo seleccionado y botón "Iniciar".

**Pantalla de resultados (propuesta, victoria y derrota):** panel izquierdo con el planeta y un titular "COMUNICACIÓN RESTABLECIDA" o "CONTACTO PERDIDO"; panel derecho con una tarjeta de estadísticas (tiempo, puntuación, evadidas, destruidas, componentes, integridad), una tarjeta de récords del modelo (con la indicación "NUEVO RÉCORD" si procede) y los botones "Reintentar" y "Menú principal".

### 7.2 Identidad visual y paleta (REQ-VIS)

#### Paleta general

| Nombre | HEX | Función |
|---|---|---|
| Negro azulado | `#101820` | Fondo |
| Blanco técnico | `#FFFFFF` | Información neutral, estrellas, sprites base monocromáticos |
| Naranja aeroespacial | `#FF5A1F` | Color seleccionable y roles dinámicos |
| Basura espacial | `#FF6E1F` | Basura espacial, siempre |
| Rojo intenso | `#AF001E` | Misiles enemigos, siempre |
| Azul orbital | `#1678C8` | Color seleccionable y roles dinámicos |
| Verde radar | `#A7FF00` | Color seleccionable y roles dinámicos |
| Gris mineral | `#465A69` | Órbita, siempre; planeta y fondos narrativos |
| Rojo oxidado | `#843E4B` | Planeta y fondos narrativos |

La paleta original de seis colores se amplió con gris mineral y rojo oxidado. El planeta usa exclusivamente esos dos últimos colores. No se admiten degradados, suavizado de bordes, interpolación que genere colores nuevos ni sombras fuera de paleta **[APROBADO]**. Las transparencias de sprites mantienen espacios negativos y no introducen tonos intermedios visibles. Cada elemento es preferentemente monocromático; se admite un segundo color cuando su complejidad lo justifique, dentro de los límites acordados.

#### Roles dinámicos del escenario

La nave, marcos y botones comparten el color primario elegido. La basura y las piezas útiles utilizan colores distintos al del jugador y deben distinguirse visualmente entre sí. Los power-ups utilizan colores diferentes al del jugador. Los misiles enemigos permanecen rojo intenso; la órbita permanece gris mineral **[APROBADO]**.

**[PROPUESTA v1.1] [RATIFICAR]** (OPEN-17): se ratifica la tabla del último boceto interactivo (rotación de índices), por encima de la propuesta anterior que invertía intangibilidad y armamento.

| Nave / primario | Piezas útiles | Basura | Intangibilidad | Armamento |
|---|---|---|---|---|
| Azul | Verde | Naranja | Naranja | Verde |
| Naranja | Azul | Verde | Verde | Azul |
| Verde | Naranja | Azul | Azul | Naranja |

Consecuencias que deben respetarse en el arte:

- Las dos variantes de pieza útil comparten color: **la silueta indica el tipo (A o B)**, no el color.
- La basura y la intangibilidad comparten color dentro de cada fila; la basura se distingue por su silueta y por vivir en el escenario, mientras que el color de intangibilidad solo aparece en el panel y en el escudo de la nave.
- Una amenaza verde no implica que sea beneficiosa; la geometría debe evitar la dependencia exclusiva del color.

#### Límite del panel derecho

**Máximo tres colores de primer plano, más el fondo `#101820`: cuatro colores visibles en total** **[APROBADO]**.

| Rol | Aplicación |
|---|---|
| Primario | Marco, títulos, encabezados, botones, barras de piezas, duración e integridad. |
| Informativo | Textos generales y valores numéricos: blanco técnico `#FFFFFF` **[PROPUESTA v1.1]**. |
| Contextual | Minijuego activo, exactamente del mismo color que su power-up. |
| Fondo | Negro azulado. |

En modo normal, el color contextual no aparece. Durante un power-up solo puede aparecer uno de los dos colores contextuales. Los segmentos vacíos se representan con contornos del color primario y los cables se distinguen por glifos, sin introducir un cuarto color de primer plano. **[PROPUESTA v1.1]** (OPEN-17):

- **Alertas** (p. ej. "SISTEMA OCUPADO", "ÓRBITA REDUCIDA"): parpadeo o inversión de colores (texto informativo sobre un bloque primario), nunca rojo, gris ni otro tono.
- **Controles desactivados:** solo contorno, con trazo discontinuo, en el color primario.

### 7.3 Narrativa y recursos gráficos (REQ-ASSET)

La introducción presenta tres escenas estáticas con texto en primera persona en el panel derecho **[APROBADO]**.

| Escena | Ilustración | Contenido |
|---|---|---|
| 1 | Nave escapando a alta velocidad de asteroides y restos de la expedición | Supervivencia y regreso |
| 2 | Aproximación al planeta natal y rechazo de identificación | Comunicador averiado y defensa planetaria |
| 3 | Misiles, basura y pieza útil aproximándose a la nave | Situación inicial de juego |

Los fondos son independientes de los sprites de nave; se componen en ejecución según modelo y color. Para las escenas 1 y 2 se utilizará el mismo sprite de cada modelo cambiando su ubicación y tamaño. La perspectiva narrativa es cinematográfica exterior, en tres cuartos posterior y ligeramente elevada, distinta de la vista cenital de juego. En la escena 1, el eje longitudinal se alinea con las estrellas alargadas del fondo; no se impone un ángulo de 45° **[APROBADO]**.

Los fondos narrativos excluyen los colores seleccionables de nave y emplean la gama negro, blanco, rojo intenso, gris mineral y rojo oxidado **[APROBADO]**. Los fondos aprobados se diseñaron en 1648 × 928 px.

**[PROPUESTA v1.1] [RATIFICAR]** (OPEN-01, OPEN-19): los fondos se **reencuadran** al panel de 853 × 720 px: se escalan a 720 px de alto (1 279 px de ancho) y se recorta una ventana de 853 px por escena con su región de interés, con escalado sin filtrado (`pygame.transform.scale`, no `smoothscale`). La alternativa recomendada si es posible es **re-exportar los fondos a 853 × 720** y evitar el escalado.

**Composición de la escena 3 (propuesta):** panel izquierdo con el planeta en la parte inferior derecha, la nave del jugador (tres cuartos posterior) a la izquierda, y misiles, basura y una pieza útil acercándose desde el planeta. Los sprites superpuestos usan los **mismos roles cromáticos que en el juego** (misiles rojos, basura y pieza con los colores de la tabla de §7.2). Esta es una excepción consciente a la regla de los fondos, porque los sprites no forman parte del fondo; debe validarse visualmente.

| Recurso | Especificación |
|---|---|
| Naves de juego | Tres siluetas de referencia; recoloreables en tres colores. |
| Naves narrativas | Tres modelos monocromáticos con fondo transparente; reutilización en intro 1 y 2. |
| Misiles | Sprite de misil enemigo, siempre rojo intenso en juego. |
| Basura espacial | Cinco variaciones visuales recoloreables. |
| Piezas útiles | Dos variaciones recoloreables, con siluetas inconfundibles entre sí (A y B). |
| Planeta | Sprite exclusivamente `#843E4B` y `#465A69`. |
| Insignia UAdeO | Lince monocromático y geometría orbital. |
| Botones | Iconos/sprites del panel de control, recoloreados al primario. |
| Marcos | Dibujo procedural, sin sprites de borde obligatorios. |

**[PROPUESTA v1.1]** (OPEN-19):

- **Carga:** las hojas de sprites (`assets/objects/`, `assets/ships/`, …) se recortan con los rectángulos de `assets/manifest.json` al iniciar `AssetManager`; no se hardcodean coordenadas en el código. Nombres de archivo e inventario definitivos: **[POR DEFINIR]** hasta que existan los recursos.
- **Recoloreo:** `pygame.mask.from_surface(sprite).to_surface(setcolor=color, unsetcolor=(0, 0, 0, 0))` para sprites monocromáticos; para sprites de dos tonos, sustitución exacta de color con `pygame.PixelArray.replace` (distancia 0). **No** se usa `set_at` píxel a píxel. El resultado se guarda en una caché por `(sprite, color)` y por orientación.
- **Fuente:** tipografía pixelada, de renderizado sin suavizado (`font.render(text, False, color)`). Candidatas con licencia SIL OFL: *Press Start 2P* y *Silkscreen*; verificar cobertura de acentos y ñ. La licencia de cada recurso se anota en `assets/LICENSES.md`.

#### Textos — [PROPUESTA v1.1] (OPEN-20)

Los textos usan `{rango}` (Teniente), `{tripulante}` y `{nave}`. Paginación en el panel derecho (tarjeta de 403 px de ancho).

**Bitácora (introducción):**

| Escena | Texto |
|---|---|
| 1 | "Bitácora de {rango} {tripulante}. Soy el único que queda. Dejé atrás los restos de la expedición y llevé a {nave} al límite. Solo quiero volver a casa." |
| 2 | "Orivex al fin. Envié mi identificación y el comunicador no respondió: está averiado. El sistema de defensa no reconoce a {nave} y nos tiene en la mira." |
| 3 | "Vienen misiles, basura y una pieza útil. Necesito cinco componentes para reparar el comunicador. Resistiré en órbita, {nave}." |

**Tutorial (cuatro páginas):**

1. "NAVEGACIÓN. {nave} orbita sola. Pulsa ESPACIO para invertir el sentido."
2. "RIESGOS. La basura te quita 1 de 3 de integridad y la órbita se reduce en el segundo impacto. Un misil te destruye al instante."
3. "REPARACIÓN. Recoge las piezas con forma de módulo para activar la intangibilidad y conecta los terminales iguales con el ratón antes de que acaben los 15 s."
4. "ARMAMENTO. Las piezas con forma de batería activan el armamento. Flechas para elegir objetivo y ENTER para disparar. Destruye una amenaza para instalar el componente."

**Resultados:**

- Victoria: "Comunicación restablecida. Orivex reconoce a {nave}. Regresé a casa, {rango} {tripulante}."
- Derrota: "Perdimos contacto con {nave}. La bitácora de {rango} {tripulante} termina aquí."

Los textos son pruebas de redacción que pueden ajustarse sin alterar las reglas del juego.

### 7.4 Renderizado, animaciones y efectos — [PROPUESTA v1.1] (OPEN-18)

Cargar recursos al inicio o al entrar en la escena correspondiente y mantenerlos en memoria. Usar `pygame.transform.rotate` y `scale` (sin interpolación), **nunca** `rotozoom` ni `smoothscale`, y verificar con una captura que no aparecen colores fuera de paleta. Alfa binario (0 o 255); no se usa `set_alpha` en superficies visibles.

| Efecto | Especificación |
|---|---|
| Proyectil | Destello rectangular de 8 × 3 px en el color de armamento activo, orientado al rumbo, con estela de las 4 posiciones anteriores (muestreo cada 2 frames) como puntos de 2 × 2 px. |
| Retícula | Corchetes cuadrados parpadeantes a 3 Hz en el color de armamento. |
| Escudo de intangibilidad | Anillo punteado concéntrico (radio 22 px) en el color de intangibilidad; rotación del patrón a 2 Hz. Durante el último 1.5 s, parpadeo a 4 Hz como aviso. Sin alfa. |
| Explosión / destrucción | 6 partículas que se dispersan radialmente, de 2 × 2 px que pasan a 1 × 1 px a media vida, duración 0.4 s, del color del objeto destruido. |
| Impacto de basura | Parpadeo de la nave durante 0.5 s (visible/oculta cada 5 frames) y desaparición de la basura; solo visual, sin periodo de invulnerabilidad. |
| Reducción de órbita | Interpolación del radio (§3.6); la línea orbital ya está oculta. |

El movimiento orbital, las espirales y la reducción de radio derivan del estado de simulación. La caché de variantes por modelo, color y orientación es una optimización posible; medir antes de optimizar.

### 7.5 Audio (REQ-AUDIO)

Se acordó disponer de silencio y volumen en el panel inferior **[APROBADO]**.

**[PROPUESTA v1.1]** (OPEN-21):

- `pygame.mixer` a 44 100 Hz, 16 bits, estéreo; inicialización dentro de `try/except pygame.error`.
- **Modo nulo:** si no hay dispositivo de audio o faltan los archivos de `assets/audio/`, `AudioController` pasa a un modo silencioso que acepta las mismas llamadas sin hacer nada; el juego nunca se detiene por audio.
- Volumen inicial: 0.7. El botón de silencio conmuta el mute **sin perder** el valor de volumen previo.
- **Pausa:** la música se pausa y se reanuda al volver a `PLAYING`.
- Inventario mínimo propuesto de sonidos (los archivos son **[POR DEFINIR]**): clic de UI, impacto, destrucción, pieza recogida, power-up, victoria y derrota. No se incorporan pistas ni efectos como requisitos.

### 7.6 Persistencia (REQ-SAVE)

Almacenamiento local JSON de configuración y del último resultado/récord independiente por modelo **[APROBADO]**. No se ha acordado guardar y reanudar una partida en curso.

**[PROPUESTA v1.1]** (OPEN-22):

- **Ubicación:** carpeta de datos de usuario según plataforma, resuelta con la biblioteca estándar en `paths.user_data_dir()`: Windows `%APPDATA%\ORIVEX`, macOS `~/Library/Application Support/ORIVEX`, Linux `$XDG_DATA_HOME/orivex` o `~/.local/share/orivex`. Nunca se usa una ruta relativa a la carpeta de ejecución ni se escribe en `assets/`.
- **Archivo:** `save.json`.
- **Escritura atómica:** escribir `save.json.tmp`, vaciar el búfer (`flush` + `os.fsync`) y reemplazar con `os.replace`.
- **Momento de escritura:** al iniciar una partida (perfil), al cambiar volumen o mute (al soltar el control o al salir), y al terminar una partida (resultado).
- **Carga tolerante:** se valida el esquema al cargar. Un campo con tipo o valor inválido recupera su valor por defecto de forma individual. Si el archivo no existe, se crea con los valores por defecto. Si el archivo no se puede interpretar, se **conserva una copia** renombrándolo a `save.corrupt-AAAAMMDD-HHMMSS.json` y se inicializan valores por defecto sin detener el juego.

Esquema propuesto (con los valores por defecto):

```json
{
  "schema_version": 1,
  "settings": {
    "ship_model": "Licen-L1",
    "ship_color": "blue",
    "crew_name": "Tripulante",
    "ship_name": "Nave",
    "volume": 0.7,
    "muted": false
  },
  "records": {
    "Licen-L1": {"last": null, "best_score": null, "best_time_s": null},
    "Maes-M2":  {"last": null, "best_score": null, "best_time_s": null},
    "Docto-D3": {"last": null, "best_score": null, "best_time_s": null}
  }
}
```

Un `last` completo tiene la forma `{"result": "victory" | "defeat", "score": int, "time_s": float, "evaded": int, "destroyed": int, "components": int, "integrity": int, "seed": int, "timestamp": "AAAA-MM-DDTHH:MM:SS"}`. Los valores por defecto de modelo y color (`Licen-L1`, `blue`) son una propuesta **[RATIFICAR]**. Cuando `schema_version` cambie en el futuro, se aplicará una migración explícita.

## 8. Trade-offs, riesgos técnicos y preguntas abiertas

### 8.1 Decisiones y justificación

| Decisión | Beneficio | Coste o riesgo |
|---|---|---|
| Control orbital de un solo eje | Entrada simple y foco en anticipación | Patrones mal diseñados pueden volver la evasión imposible; mitigado con el validador de alcanzabilidad. |
| Director premeditado con presupuesto de piezas | Control sobre dificultad y duración mínima exacta | Exige calibrar ventanas y trayectorias; el jugador que falla pierde tiempo hasta 180 s sin reposición. |
| Factor único de velocidad por modelo | Dificultad coherente y fácil de calibrar | A mayor `f`, menos tiempo de reacción, sobre todo con órbita dañada (0.95 s en Docto-D3). |
| Daño modifica la órbita | Consecuencia mecánica y visual persistente | Cambia umbrales de selección y colisión; las evasiones masivas al encoger el radio son aceptadas. |
| Umbral único de paso | Un solo estado por objeto, sin doble conteo | Hay que mantener el estado `ATRAVESADO` y la regla de recalcular el umbral. |
| Paneles fijos 853 + 427 | Legibilidad y separación entre navegación y tareas | Área útil limitada; los fondos de 1648 × 928 requieren reencuadre. |
| Minijuego sin detener escenario | Atención dividida y continuidad | Deben coordinarse entrada, tiempos y protección; se mitiga ocultando el puzzle en pausa. |
| Paleta dinámica limitada | Personalización coherente y estética controlada | El significado de colores secundarios cambia; piezas A y B comparten color y dependen de la silueta. |
| Marcos procedurales | Reutilización y ajuste sencillo | Requiere centralizar layout y primitivas. |
| Sprites narrativos separados | Evita producir una ilustración completa por cada combinación | Exige alineación, escala y composición consistentes. |
| JSON local con escritura atómica | Persistencia simple sin infraestructura externa | Necesita validación, versión de esquema y manejo de archivos corruptos. |
| Paso fijo de 60 Hz con ticks enteros | Determinismo, pruebas reproducibles | Requiere separar simulación y render. |

### 8.2 Riesgos de implementación y verificaciones propuestas

Los siguientes son riesgos derivados del diseño, no resultados de pruebas ejecutadas:

| Riesgo | Mitigación técnica propuesta |
|---|---|
| Tunneling de objetos a altas velocidades | Paso fijo a 60 Hz: desplazamiento relativo máximo 11.5 px < 20 px; aserción en configuración y proyectil teledirigido. |
| Eventos de colisión repetidos | Estados terminales únicos por objeto; resolución una sola vez. |
| Objetivos obsoletos al cruzar la órbita o reducir su radio | Revalidar el objetivo (`ACTIVO`) antes de seleccionar y disparar; cancelar fijaciones. |
| Victoria antes de 180 s | Presupuesto de piezas (§3.5); `tools/validate_director.py` simula los tres modelos y la recuperación óptima. |
| Patrones inevitablemente letales | Validador de alcanzabilidad en generación y verificación offline en los tres estados de daño. |
| Armamento sin objetivos | Garantía de 2 amenazas elegibles (§3.8). |
| Piezas inalcanzables con órbita dañada | Ángulo de cruce dentro del arco alcanzable. |
| Caída de FPS por escalado, rotaciones o recoloración repetidos | Precargar y reutilizar superficies; recoloreo por máscara con caché; medir antes de optimizar. |
| Colores extra por filtrado, alfa o texto suavizado | `font.render(..., False, ...)`, `rotate`/`scale` sin interpolación, alfa binario; verificar píxeles de una captura. |
| Ambigüedad de basura/piezas por la paleta dinámica | Distinguir siluetas, símbolos y funciones, no solo color. |
| Conflictos entre acciones de UI y de navegación | Enrutar acciones por escena, modo y región de interfaz; ESPACIO siempre navega en `PLAYING`. |
| Recursos no encontrados tras empaquetar | `resource_path()` con `sys._MEIPASS`, validación de recursos al iniciar, lanzador en la raíz. |
| Pérdida de foco de ventana durante una partida | Pausa automática con `WINDOWFOCUSLOST`. |
| Audio no disponible | Modo nulo en `AudioController`. |

Con un límite de hasta ocho objetos activos (más hasta +2 de la garantía y los proyectiles), no se justifica de entrada una infraestructura compleja de optimización espacial. No existen mediciones de rendimiento ni pruebas ejecutadas que permitan garantizar un FPS concreto.

### 8.3 Criterios de aceptación manual

| Caso | Resultado esperado |
|---|---|
| AC-01: personalización | Tres modelos y tres colores; nombres visibles; validación de nombres (1–12 caracteres, letras, dígitos, espacio y guion). |
| AC-02: movimiento | Nave orbita automáticamente en sentido horario desde las 12; ESPACIO invierte sentido sin salto de posición y el sprite gira 180°. |
| AC-03: trayectoria | Objetos nacen en `r = 110`, se alejan en espiral, sin aceleración temporal dentro de la dificultad. |
| AC-04: primer daño | Integridad 2/3; línea orbital oculta; radio 240 px. |
| AC-05: segundo y tercer daño | Radio reducido a 170 px con SmoothStep en 0.6 s en 1/3; tercer impacto produce derrota. |
| AC-06: misil | Impacto sin protección produce derrota inmediata, incluso con integridad 3/3. |
| AC-07: intangibilidad | Protección de seis segundos completos aunque el puzzle termine antes; minijuego en panel derecho y escenario en movimiento; fallo no instala pieza. |
| AC-08: selección | No se puede seleccionar una pieza útil ni una amenaza que ha rebasado el umbral; flechas recorren los objetivos por ángulo. |
| AC-09: recuperación | Máximo 4 piezas antes de 180 s; a partir de 182 s aparecen piezas mientras `instaladas + en_vuelo < 5`. |
| AC-10: victoria | Quinta instalación termina la partida; ninguna victoria antes de 180 s (en los tres modelos). |
| AC-11: dificultad | Licen-L1, Maes-M2 y Docto-D3 tienen velocidades crecientes (f = 1.0 / 1.2 / 1.4) y récords independientes. |
| AC-12: UI | Ambos paneles mantienen su geometría (853 + 427); tarjetas de la cabecera, el centro y el pie en sus posiciones; marcos, botones, títulos y barras coinciden con el color del jugador. |
| AC-13: paleta | Misiles rojos, órbita gris, planeta bicolor; basura/piezas no coinciden con el jugador; panel derecho no supera cuatro colores totales, incluso con alertas. |
| AC-14: minijuegos | Minijuego usa el color de su power-up, con glifos dibujados con primitivas, sin colores adicionales. |
| AC-15: persistencia | Configuración y resultados sobreviven al cierre; récords no se mezclan entre modelos; un `save.json` corrupto se conserva como copia y el juego arranca con valores por defecto. |
| AC-16: concurrencia | Límite de 4 objetos activos antes de 60 s, 6 hasta 120 s y 8 después. |
| AC-17: armamento | Hay al menos 2 amenazas elegibles durante el power-up; Enter dispara; 3 cargas; la primera destrucción instala el componente. |
| AC-18: exclusión mutua | Con un power-up activo, una pieza útil no se recoge y puede recogerse después. |
| AC-19: pausa | `T`, temporizadores y puzzle se congelan; el puzzle no es visible; se puede reanudar con P y salir con Esc + confirmación; pérdida de foco pausa. |
| AC-20: puntuación | La puntuación de victoria y derrota se calcula con la fórmula de §3.9; una derrota no actualiza el récord. |
| AC-21: audio | El juego arranca sin dispositivo de audio; el mute conserva el volumen previo. |
| AC-22: intangibilidad y puntuación | Una amenaza que toca la nave con intangibilidad activa no cuenta como evadida. |

Estos casos documentan comprobaciones manuales futuras. No certifican que haya una implementación ni pruebas superadas.

### 8.4 Registro consolidado de asuntos pendientes

Estado: **P1.1** = propuesta v1.1 (pendiente de aprobar); **P1.1·R** = propuesta v1.1 que requiere ratificación explícita; **P1.1·PT** = propuesta con parámetros a calibrar por playtest.

| ID | Estado | Asunto | Resolución propuesta en v1.1 | Sección |
|---|---|---|---|---|
| OPEN-01 | P1.1·R | Resolución, escala, márgenes y paneles. | 1280×720; 853+427; escala entera con letterbox; fondos reencuadrados. | 7.1, 7.3 |
| OPEN-02 | P1.1 | Radios, centro, ángulo y sentido iniciales, orientación. | Centro (426,360); R0 240; planeta 100; θ0 −π/2; horario; heading = θ + d·π/2. | 3.3 |
| OPEN-03 | P1.1·R·PT | Velocidades y multiplicadores. | Factor único f 1.0/1.2/1.4; ω_nave 1.60·f; v_r 45·f; ω_obj 0.40·f. | 3.1 |
| OPEN-04 | P1.1·R·PT | Calendario de spawn, concurrencia 4→8, composición, alcance. | Fases 0–60/60–120/≥120; oleadas 1–4; contador de `ACTIVO`; validador. | 3.5 |
| OPEN-05 | P1.1·R | Ventanas de recuperación y garantía de 180 s. | Presupuesto: ≤4 piezas antes de 180 s; reposición desde 182 s. | 3.5 |
| OPEN-06 | P1.1·R | Hitboxes, colisiones simultáneas, umbral, retirada, detección. | Hitboxes circulares; umbral único; estados únicos; prioridad misil>pieza>basura; descarte 570 px. | 3.4, 3.6 |
| OPEN-07 | P1.1·PT | Transición de radio tras segundo daño. | 170 px; SmoothStep 0.6 s; vulnerable. | 3.6 |
| OPEN-08 | P1.1·R | Piezas, power-ups e instalación. | Pieza A→intangibilidad; pieza B→armamento; ambas instalan con su condición. | 3.7 |
| OPEN-09 | P1.1·R | Concurrencia de power-ups y protección anticipada. | Exclusión mutua; pieza no recogible; protección de 15 s completos. | 3.8 |
| OPEN-10 | P1.1·PT | Puzzle de conexiones. | 4 pares (3 alternativa); glifos con primitivas; arrastre; rebote sin penalización. | 3.8 |
| OPEN-11 | P1.1·R·PT | Armamento: duración, disparo, proyectil, éxito. | 10 s; Enter; 3 cargas; teledirigido 520 px/s; garantía de 2 objetivos. | 3.8 |
| OPEN-12 | P1.1 | ESPACIO durante minijuegos, teclas mantenidas. | ESPACIO siempre invierte; solo KEYDOWN. | 3.2 |
| OPEN-13 | P1.1·R·PT | Puntuación, evasiones, récord. | Fórmula de §3.9; récord solo de victorias. | 3.9 |
| OPEN-14 | P1.1 | Arquitectura y módulos. | §4.2–4.3 completos con `tools/` y `paths.py`. | 4 |
| OPEN-15 | P1.1 | FPS, timestep, frames largos, versiones. | 60 Hz fijo; ticks enteros; corte de 0.25 s; Python ≥ 3.11; pygame 2.6.x. | 4.1, 5.3 |
| OPEN-16 | P1.1 | Pausa, salida, reinicio, narrativa. | Pausa que congela y oculta el puzzle; Esc con confirmación; Reintentar; Saltar/Omitir. | 5.1 |
| OPEN-17 | P1.1·R | Permutación cromática, color informativo, alertas. | Tabla ratificada; informativo #FFFFFF; alertas por parpadeo/inversión. | 7.2 |
| OPEN-18 | P1.1·PT | Proyectil, escudo, impactos, animaciones. | §7.4. | 7.4 |
| OPEN-19 | P1.1 | Archivos, sprites, fuente, licencias. | `assets/`, manifiesto, máscara+caché, fuentes OFL. Inventario de archivos: **[POR DEFINIR]**. | 7.3 |
| OPEN-20 | P1.1 | Textos, rango, validación de nombres. | Teniente; textos redactados; 1–12 caracteres con espacio y guion. | 7.3, 3.1 |
| OPEN-21 | P1.1 | Audio. | mixer 44.1 kHz; volumen 0.7; modo nulo. Archivos de audio: **[POR DEFINIR]**. | 7.5 |
| OPEN-22 | P1.1 | JSON, ubicación, valores por defecto, corrupción. | Ruta por plataforma; `schema_version`; escritura atómica; copia corrupta. | 7.6 |
| OPEN-23 | P1.1 | Empaquetado y pruebas. | Lanzador en la raíz; `resource_path()`; pytest opcional en desarrollo. | 4.1, 4.3 |
| OPEN-24 | P1.1 | HUD, menú, resultados, intro 3. | Tarjetas con coordenadas; menú; resultados; escena 3. | 7.1, 7.3 |

### 8.5 Prioridades para cerrar la especificación

1. Ratificar o ajustar las decisiones de §8.6.
2. Escribir `tools/validate_director.py` y comprobar que ningún modelo permite victoria antes de 180 s, que cada oleada deja una ruta de escape y que armamento siempre tiene dos objetivos.
3. Implementar el dominio puro y su verificación, luego presentación e infraestructura.
4. Calibrar con playtest los parámetros marcados **[PLAYTEST]**.

### 8.6 Decisiones que requieren aprobación explícita

1. **Armamento instala un componente** al destruir al menos una amenaza (OPEN-08).
2. **Exclusión mutua de power-ups** y pieza no recogible mientras hay uno activo (OPEN-09).
3. **Presupuesto de piezas**: máximo 4 antes de 180 s; reposición solo desde 182 s (OPEN-05).
4. **Fórmula de puntuación** y récord solo de victorias (OPEN-13).
5. **Garantía de 2 objetivos** de armamento, con apariciones exentas del límite (hasta +2) (OPEN-11).
6. **Factor único de velocidad** 1.0 / 1.2 / 1.4 para nave y objetos (OPEN-03).
7. **Evasiones al encoger la órbita** contadas como evadidas (OPEN-06).
8. **Contador de concurrencia** solo con objetos `ACTIVO` (OPEN-04).
9. **Reencuadre de fondos** en lugar de re-exportarlos a 853 × 720 (OPEN-01).
10. **Tabla cromática** de §7.2 (OPEN-17) y valores por defecto de modelo y color en el guardado (OPEN-22).

---

## Anexo A — Parámetros de referencia (v1.1)

| Parámetro | Valor | Estado |
|---|---|---|
| Resolución lógica | 1280 × 720 | Propuesta |
| Panel izquierdo / derecho | 853 / 427 px | Propuesta |
| Centro del planeta | (426, 360) | Propuesta |
| Radio del planeta | 100 px | Propuesta |
| Radio orbital normal / dañado | 240 / 170 px | Propuesta; el dañado es playtest (170–190) |
| Ángulo / sentido iniciales | −π/2 / +1 | Propuesta |
| Integridad inicial | 3 | Aprobado |
| Componentes para victoria | 5 | Aprobado |
| Intangibilidad | 15 s (900 ticks) | Aprobado |
| Armamento | 10 s (600 ticks), 3 cargas, cadencia 0.35 s | Propuesta |
| Mínimo de partida exitosa | 180 s (10 800 ticks) | Aprobado |
| Concurrencia | 4 → 6 → 8 (60 s / 120 s) | 4 y 8 aprobados; resto propuesta |
| Factor de velocidad f | 1.00 / 1.20 / 1.40 | Propuesta |
| ω_nave base / v_radial base / \|ω_obj\| base | 1.60 rad/s / 45 px/s / 0.40 rad/s | Propuesta, playtest |
| `r0` de aparición | 110 px | Propuesta |
| Hitboxes (nave / basura / misil / pieza / proyectil) | 12 / 8 / 8 / 10 / 4 px | Propuesta |
| Margen del umbral de paso | 6 px | Propuesta |
| Retirada de objetos | `r > 570 px` | Propuesta |
| Transición de radio | SmoothStep, 0.6 s | Propuesta |
| Proyectil | 520 px/s, teledirigido | Propuesta |
| Ventanas de piezas S1–S4 | 20–30, 55–65, 95–105, 135–145 s | Propuesta |
| Primera pieza posterior a 180 s | ≥ 182 s, separación ≥ 20 s | Propuesta |
| Intervalo entre oleadas | 2.5 – 4.0 s ÷ f | Propuesta, playtest |
| Puntuación | 50·E + 150·D + 1000·C + 500·I + max(0, 300 − T)·10 | Propuesta |
| Paso de simulación | 1/60 s, corte de acumulador 0.25 s | Propuesta |
| Volumen inicial | 0.7 | Propuesta |
| Nombres | 1–12 caracteres | Propuesta |

---

**Fin del SDD v1.1.** Las decisiones abiertas deben actualizarse explícitamente al ser aprobadas; ningún ejemplo de este documento debe interpretarse como autorización para inventar reglas de juego.
