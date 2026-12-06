# PLAN — agente-qlearning

## Descripción

Proyecto de inteligencia artificial: **aprendizaje por refuerzo (reinforcement learning)
tabular desde cero**. En vez de aprender de ejemplos etiquetados (como en los proyectos
anteriores de dígitos o spam), aquí un agente aprende **probando y equivocándose**: se
mueve por un mundo de casillas, recibe recompensas y castigos, y poco a poco descubre qué
hacer en cada sitio. Se implementan a mano el entorno, Q-learning, SARSA, programación
dinámica y Double Q-learning, y se comparan con gráficas y métricas reales.

Sin descargas ni datos externos: el "dataset" es la experiencia que el propio agente
genera jugando. Todo con semillas fijas para que sea reproducible.

Bloque B (jueves-domingo): 4 días, 4 hitos.

## Tecnologías

- Python 3
- numpy (tabla Q, entornos, métricas)
- matplotlib (curvas de aprendizaje y mapas de valores en PNG)
- pytest (tests)
- `http.server` de la librería estándar (demo web del último día)

## Hitos

- [x] **Día 1 (jue 2026-12-03)** — Estructura base y primer agente: entorno de cuadrícula
  con interfaz tipo Gym (`reiniciar` / `paso`), muros, trampas, meta, límite de pasos
  (truncado) y suelo resbaladizo opcional; 3 mapas (pequeño, laberinto, trampas); agente
  aleatorio como línea base; **Q-learning tabular** con epsilon-greedy, desempates
  aleatorios y epsilon decreciente; bucles de entrenamiento y evaluación; BFS para saber
  el camino óptimo; CLI `mapas` / `entrenar` / `jugar` (animación en la terminal);
  gráficas de curva de aprendizaje y mapa de valores con la política; 24 tests y README
  inicial.
- [x] **Día 2 (vie 2026-12-04)** — On-policy contra off-policy: **SARSA** y **Expected
  SARSA**; mapa clásico del **acantilado** (cliff walking) donde se ve que SARSA aprende
  un camino más seguro que Q-learning mientras explora; comando `comparar` que entrena
  varios agentes con varias semillas y muestra media ± desviación; estrategias de
  exploración (epsilon constante, lineal, exponencial y softmax/Boltzmann).
  ✅ Hecho el 2026-12-04: `rl/exploracion.py` (4 estrategias con interfaz común
  `elegir` / `probabilidades` / `fin_episodio`), clase base `AgenteTabular` con
  Q-learning, SARSA (con la acción siguiente reservada) y Expected SARSA, mapa
  `acantilado` con recompensa −100, `rl/experimentos.py` y comando `comparar`
  (tabla media ± desviación, camino greedy dibujado y gráfica con banda), `--agente`
  y `--exploracion` en `entrenar`/`jugar`; 23 tests nuevos (47 en total).
- [x] **Día 3 (sáb 2026-12-05)** — La solución "de libro": **iteración de valores** e
  **iteración de política** (programación dinámica con el modelo del entorno, también con
  suelo resbaladizo); comparar la Q aprendida con la óptima (error y % de acciones
  iguales); efecto de gamma y alfa (barrido de hiperparámetros con gráfica); guardar y
  cargar la tabla Q en JSON (`--guardar` / `--cargar`).
  ✅ Hecho el 2026-12-05: `rl/planificacion.py` (modelo P(s'|s,a) del entorno con
  resbalones, iteración de valores, iteración de política con evaluación exacta por
  sistema lineal, % de acciones óptimas con empates y error |Q − Q*|), comando
  `optimo` (las dos soluciones, su convergencia y comparación con un agente),
  comando `barrido` de alfa o gamma con 10 semillas y gráfica, `rl/persistencia.py`
  con `--guardar` / `--cargar` (valida que la tabla sea del mismo mapa), `entrenar`
  compara con el óptimo; 26 tests nuevos (73 en total). Se observa ya el sesgo de
  sobreestimación de Q-learning con resbalones (V aprendido 6.66 frente a 5.01).
- [x] **Día 4 (dom 2026-12-06)** — Un problema más rico y cierre: entorno con **llave y
  puerta** (el estado incluye si llevas la llave, así se ve que el estado no es solo la
  posición); **Double Q-learning** contra el sesgo de sobreestimación; demo web con
  `http.server` para ver al agente moverse paso a paso y editar el mapa; pulido, tests
  y README final con métricas reales y "qué se aprende".
  ✅ Hecho el 2026-12-06: `rl/llave.py` (`CuadriculaLlave` con estado = posición +
  llave, envoltorio `SoloPosicion` y `crear_entorno`), mapa `llave` (camino óptimo de
  30 pasos), método `transicion()` en el entorno que ahora usan `paso()`, el modelo de
  la programación dinámica y un BFS sobre estados; `AgenteDobleQ`; `rl/maximizacion.py`
  con el ejemplo A/B de Sutton y Barto y comando `sesgo` (Q-learning pico 77 % a la
  izquierda frente a 21 % de Double Q; en `pequeño` resbaladizo +1.04 frente a −1.14);
  `--solo-posicion` (0 % de éxito sin ver la llave frente a 100 %); gráficas por capas
  con los estados inalcanzables en gris; demo web `web/servidor.py` + `web/index.html`
  (editor de mapas, entrenamiento por API JSON validada, reproducción paso a paso y
  curva); 35 tests nuevos (108 en total) y README final con "qué se aprende".
