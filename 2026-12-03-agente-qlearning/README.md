# agente-qlearning ✅

Aprendizaje por refuerzo desde cero en Python: un agente aprende a salir de laberintos
**probando y equivocándose**, sin que nadie le diga el camino. Todo implementado a mano
con numpy: entorno tipo Gym, Q-learning, SARSA, Expected SARSA y **Double Q-learning**,
cuatro estrategias de exploración, experimentos con varias semillas, la solución exacta
por **programación dinámica** (iteración de valores y de política) para medir cuánto se
acercan los agentes al óptimo, un mundo con **llave y puerta** donde el estado no es
solo la posición, y una **demo web** para dibujar mapas y ver al agente moverse.

> Proyecto de 4 días (bloque de IA). Plan y avance diario en [PLAN.md](PLAN.md).

## Qué hace

- `python main.py ...` — CLI con 7 subcomandos: ver mapas, entrenar, jugar (animación
  en la terminal), comparar agentes, solución óptima, barridos de hiperparámetros y el
  experimento del sesgo de sobreestimación. Guarda gráficas PNG en `graficas/`.
- `python web/servidor.py` — demo en el navegador: editas el mapa con el ratón,
  eliges algoritmo e hiperparámetros, entrenas y reproduces el episodio paso a paso con
  el valor de cada casilla y la mejor acción dibujados encima.
- 108 tests con pytest.

## La idea en 1 minuto

En los proyectos anteriores (dígitos, spam) el modelo aprendía de **ejemplos con la
respuesta correcta**. Aquí no hay respuestas: hay un **agente** dentro de un **entorno**.

1. El agente ve su **estado** (en qué casilla está) y elige una **acción** (↑ → ↓ ←).
2. El entorno le devuelve el nuevo estado y una **recompensa**:
   −1 por cada paso (para que tenga prisa), +20 al llegar a la meta `G`, −20 si cae en
   una trampa `T`. Los muros `#` no se atraviesan.
3. El objetivo es maximizar la recompensa **total** del episodio, no la del siguiente paso.

### Q-learning

El agente guarda una tabla `Q[estado, acción]` = "cuánta recompensa futura espero si
hago esta acción aquí y luego juego bien". Empieza toda a 0 y, tras cada paso
`(s, a, r, s')`, se corrige con la **ecuación de Bellman**:

```
objetivo  = r + γ · max_a' Q[s', a']        (solo r si s' es la meta o una trampa)
Q[s, a]  += α · (objetivo − Q[s, a])
```

- **α (alfa)**, tasa de aprendizaje: cuánto se corrige cada vez (0.5 por defecto).
- **γ (gamma)**, descuento: cuánto valen las recompensas lejanas (0.95).
- **ε (epsilon)**, exploración: con probabilidad ε hace algo al azar para descubrir
  caminos nuevos; si no, hace la mejor acción según Q. Empieza en 1 (todo al azar) y
  se multiplica por 0.99 en cada episodio hasta un mínimo de 0.05. Es el equilibrio
  **exploración / explotación**.

La recompensa de la meta se va "propagando hacia atrás" episodio a episodio: primero
aprende que la casilla de al lado de la meta es buena, luego la de al lado de esa…
Eso es lo que se ve en el mapa de valores.

### SARSA y Expected SARSA (día 2)

Los tres agentes usan la misma corrección `Q[s,a] += α · (objetivo − Q[s,a])`; solo
cambia **qué futuro** ponen en el objetivo:

| Agente | objetivo | Tipo |
|--------|----------|------|
| Q-learning | `r + γ · max_a' Q[s', a']` — la **mejor** acción en s' | off-policy |
| SARSA | `r + γ · Q[s', a']` — la acción a' que **de verdad hará** (puede ser exploratoria) | on-policy |
| Expected SARSA | `r + γ · Σ π(a'∣s') · Q[s', a']` — la **media** según su política | on-policy |

- **Off-policy** (Q-learning): aprende el valor de jugar perfecto aunque él mismo
  explore. Su política final es la óptima… pero mientras aprende no tiene en cuenta
  que a veces dará un paso al azar.
- **On-policy** (SARSA): aprende el valor de *su propia forma de jugar*, despistes
  incluidos. Si cerca del borde un despiste sale caro, esas casillas valen menos y
  se aleja. El nombre viene de la tupla que usa: (S, A, R, S', A').
- **Expected SARSA**: igual que SARSA pero en vez de una a' al azar promedia sobre
  todas con sus probabilidades. Mismo resultado con **menos ruido** (varianza).

Truco de implementación: SARSA elige a' dentro de `aprender()` y la deja reservada,
así la siguiente llamada a `elegir_accion(s')` ejecuta justo esa acción.

### Estrategias de exploración

| Estrategia | Cómo decide | Parámetro |
|------------|-------------|-----------|
| `exponencial` (por defecto) | epsilon-greedy; ε ← ε · 0.99 cada episodio hasta 0.05 | `--decaimiento` |
| `constante` | epsilon-greedy con ε fijo (0.1 como en los libros) | `--epsilon` |
| `lineal` | ε baja en recta de 1 a 0.05 en la primera mitad del entrenamiento | — |
| `softmax` (Boltzmann) | P(a) ∝ exp(Q[s,a] / T): prueba más las acciones "casi buenas" y casi nunca las claramente malas; T baja de 5 a 0.1 | `--temperatura` |

### Programación dinámica: la solución "de libro" (día 3)

Q-learning y SARSA son **model-free**: no saben cómo funciona el mundo, solo ven
`(s, a, r, s')` al jugar. Pero nuestra cuadrícula la hemos escrito nosotros, así que
podemos dar el **modelo** completo: `P(s' | s, a)` y la recompensa de cada transición
(con suelo resbaladizo `p`: la acción elegida con `1 − p` y cada perpendicular con
`p/2`). Con el modelo se calcula la solución **óptima exacta sin jugar ni un episodio**:

- **Iteración de valores**: repetir la *ecuación de optimalidad de Bellman* en todas las
  casillas hasta que V deje de cambiar (menos de 1e-8):
  ```
  V(s) ← max_a Σ_s' P(s'|s,a) · [ r + γ · V(s') ]
  ```
  Cada barrido es una contracción (el error se multiplica como mucho por γ), por eso
  en la gráfica el error baja en línea recta en escala logarítmica.
- **Iteración de política**: empezar con una política cualquiera (todo "arriba") y
  alternar **evaluar** (calcular su V exacta resolviendo el sistema lineal
  `(I − γ·P_π) V = R_π` con `np.linalg.solve`) y **mejorar** (en cada casilla elegir
  la acción con mejor Q según esa V). Cuando ninguna casilla cambia, es óptima.

Las dos llegan a la **misma Q*** (diferencia < 1e-7, comprobado en los tests). Con Q*
como "regla" se mide lo bien que ha aprendido un agente:

- **acierto**: % de casillas donde su mejor acción es una de las óptimas (puede haber
  empates: varios caminos igual de cortos).
- **acierto en su camino**: lo mismo solo en las casillas por las que pasa de verdad.
- **error |Q − Q*|**: error absoluto medio de toda la tabla.

> Aquí no hay límite de pasos (horizonte infinito con descuento), por eso la
> programación dinámica exige γ < 1.

### Llave y puerta: qué es un "estado" (día 4)

Mapa `llave`: la meta está encerrada tras una puerta `D` que solo se abre si antes has
pisado la llave `K`, que está en un rincón apartado.

```
S . . . . # . . .
. # # # . # . G .
. # K # . # . . .
. # . # . # # D #
. . . # . . . . .
```

En la casilla de debajo de la llave hay que ir **hacia arriba** si no la llevas y
**hacia abajo** si ya la llevas. Si el estado fuera solo la posición, esas dos
situaciones serían el mismo estado y la tabla Q no podría guardar dos respuestas
distintas. Por eso en `CuadriculaLlave` el estado es

```
estado = fila · ancho + columna + n_casillas · tiene_llave
```

y la tabla Q tiene **dos capas** (90 filas en vez de 45). Es la **propiedad de Markov**:
el estado tiene que contener todo lo que importa para decidir. El envoltorio
`SoloPosicion` le esconde la llave al agente para comprobarlo (`--solo-posicion`).

Para que todo lo anterior (programación dinámica, BFS, demo) funcione igual con este
mundo, el entorno tiene un método `transicion(estado, acción)` con la dinámica sin
azar; `paso()`, el modelo `P(s'|s,a)` y la búsqueda en anchura usan ese método, y el
BFS busca sobre **estados** (pasar dos veces por la misma casilla, antes y después de
coger la llave, no es repetir).

### Double Q-learning y el sesgo de sobreestimación (día 4)

El `max` de Q-learning tiene trampa: si las estimaciones `Q[s', ·]` tienen ruido, el
máximo de varias estimaciones ruidosas sale **más alto** que el verdadero máximo (si
tiras 8 dados y te quedas con el mayor, sale de media 5.4, no 3.5). Ese exceso se
propaga hacia atrás y el agente cree que las cosas valen más de lo que valen.

**Double Q-learning** (van Hasselt, 2010) usa dos tablas, QA y QB. En cada paso se
actualiza una de las dos al azar: esa tabla **elige** la mejor acción y la otra la
**evalúa**:

```
a* = argmax_a' QA[s', a']
QA[s, a] += α · (r + γ · QB[s', a*] − QA[s, a])        (y al revés con QB)
```

Como el ruido de una tabla no coincide con el de la otra, el valor deja de estar
inflado. Para actuar se usa la media de las dos.

El ejemplo clásico (Sutton y Barto, ej. 6.7) está en `rl/maximizacion.py`: desde A se
puede terminar con 0 (derecha) o ir a B (izquierda), donde cualquiera de sus 8 acciones
da una recompensa aleatoria de **media −0.1**. Lo correcto es no ir nunca a B.

## Demo web

```bash
python web/servidor.py            # y abre http://localhost:8000
```

- Elige un mapa de ejemplo o dibuja el tuyo con la paleta (hasta 15×15), con muros,
  trampas, llave y puerta.
- Elige algoritmo, episodios, α, γ, probabilidad de resbalar y semilla, y pulsa
  **Entrenar** (el entrenamiento lo hace Python en el servidor; la página solo dibuja).
- Cada casilla se colorea con su valor V(s) y lleva la flecha de su mejor acción. En el
  mapa de la llave se ve la capa que corresponde en cada momento: al coger la llave,
  todas las flechas cambian de sentido.
- Reproduce el episodio con ▶ o paso a paso, con la acción y la recompensa de cada
  paso, y la curva de aprendizaje debajo.

Usa solo `http.server` de la librería estándar. API: `GET /api/mapas` y
`POST /api/entrenar` (JSON con `filas`, `agente`, `episodios`, `alfa`, `gamma`,
`resbalar`, `semilla`, `solo_posicion`); los mapas y parámetros se validan y los
errores vuelven como 400 con un mensaje en español.

## Cómo ejecutarlo

```bash
pip install -r requirements.txt
python main.py mapas                                   # ver los mapas y su camino más corto
python main.py entrenar --mapa laberinto --grafica     # entrena, evalúa y guarda gráficas
python main.py jugar --mapa trampas                    # anima en la terminal al agente entrenado
python main.py entrenar --mapa pequeno --resbalar 0.2  # suelo resbaladizo (estocástico)
python main.py entrenar --mapa acantilado --agente sarsa --exploracion constante --alfa 0.1
python main.py comparar --alfa 0.1 --grafica           # Q-learning vs SARSA vs Expected SARSA en el acantilado
python main.py comparar --mapa trampas --agentes q-learning \
       --exploraciones exponencial,constante,lineal,softmax --grafica
python main.py optimo --mapa acantilado --resbalar 0.2 --grafica   # solución exacta vs Q-learning
python main.py barrido --parametro alfa --mapa pequeno --resbalar 0.2 --episodios 1000 --grafica
python main.py barrido --parametro gamma --mapa laberinto --grafica
python main.py entrenar --mapa trampas --guardar modelos/trampas.json   # guarda la tabla Q
python main.py jugar --mapa trampas --cargar modelos/trampas.json      # juega sin reentrenar
python main.py entrenar --mapa trampas --cargar modelos/trampas.json --episodios 0  # solo evalúa
python main.py entrenar --mapa llave --grafica         # llave y puerta (tabla Q con dos capas)
python main.py entrenar --mapa llave --solo-posicion   # el agente no ve la llave: fracasa
python main.py jugar --mapa llave --agente doble-q     # Double Q-learning
python main.py sesgo --grafica                         # Q-learning vs Double Q: sesgo de maximización
python web/servidor.py                                 # demo web en http://localhost:8000
python -m pytest -q                                    # 108 tests
```

Opciones de `entrenar` / `jugar`: `--agente {q-learning,sarsa,expected-sarsa,doble-q}`,
`--exploracion {exponencial,constante,lineal,softmax}`, `--episodios`, `--semilla`,
`--alfa`, `--gamma`, `--decaimiento`, `--epsilon`, `--temperatura`, `--resbalar`.
`comparar` acepta las mismas más `--agentes`, `--exploraciones` (listas separadas por
comas) y `--semillas N` (cuántas repeticiones; por defecto 10, empezando en `--semilla`).
`barrido` acepta `--parametro {alfa,gamma}`, `--valores 0.1,0.5,0.9`, `--agente`,
`--exploracion` y `--semillas`. `entrenar` admite `--guardar FICHERO.json` y
`--cargar FICHERO.json` (sigue entrenando desde esa tabla); `jugar --cargar` anima sin
entrenar. El JSON lleva la tabla Q, el mapa y los hiperparámetros; si se intenta cargar
en otro mapa da un error claro. `entrenar` muestra además la comparación con el óptimo.
`sesgo` acepta `--agentes`, `--repeticiones` y `--episodios-ab` (ejemplo A/B) y
`--mapa`, `--resbalar` (0.2 por defecto), `--semillas` y `--episodios` (parte del mapa).

## Resultados reales (día 1)

500 episodios de entrenamiento, semilla 42, evaluación con 200 episodios **sin
explorar** (el agente hace siempre su mejor acción):

| Mapa | Agente | Éxito | Recompensa media | Pasos medios | Camino más corto (BFS) |
|------|--------|------:|-----------------:|-------------:|-----------------------:|
| pequeño (5×5) | aleatorio | 44 % | −71.5 | 80.8 | 8 |
| pequeño (5×5) | Q-learning | **100 %** | **13.0** | **8.0** | 8 |
| laberinto (8×10) | aleatorio | 0 % | −100.0 | 100.0 | 18 |
| laberinto (8×10) | Q-learning | **100 %** | **3.0** | **18.0** | 18 |
| trampas (5×10) | aleatorio | 0 % | −26.5 | 7.5 | 13 |
| trampas (5×10) | Q-learning | **100 %** | **8.0** | **13.0** | 13 |

En los tres mapas el agente encuentra el **camino óptimo** (igual de largo que el que
calcula una búsqueda en anchura conociendo el mapa), y entrena en menos de 0.2 s.

Detalle curioso: en el mapa de trampas, durante los últimos 100 episodios de
entrenamiento solo llega a la meta el **77 %** de las veces. La política aprendida va
pegada a las trampas (es la más corta), pero mientras explora con ε = 0.05 a veces da un
paso al azar y se cae. Es justo lo que se estudia el día 2.

## Resultados reales (día 2)

### El acantilado: Q-learning contra SARSA

`python main.py comparar --alfa 0.1` — 10 semillas (42…51), 500 episodios, ε = 0.1
constante, γ = 0.95. Media ± desviación típica entre semillas:

| Agente | Recompensa online (todo el entrenamiento) | Últimos 100 episodios | Éxito últimos 100 | Pasos sin explorar |
|--------|------:|------:|------:|------:|
| Q-learning | −32.6 ± 2.2 | −24.1 ± 4.7 | 73 % ± 4 % | **13.0** ± 0.0 |
| SARSA | −17.4 ± 1.6 | −1.8 ± 2.7 | 95 % ± 2 % | 15.0 ± 0.0 |
| Expected SARSA | **−16.3** ± 2.0 | **−1.2** ± 1.8 | **95 %** ± 1 % | 15.0 ± 0.0 |

```
q-learning                     sarsa / expected-sarsa
. . . . . . . . . . . .        . . . . . . . . . . . .
. . . . . . . . . . . .        * * * * * * * * * * . .
* * * * * * * * * * * *        * . . . . . . . . * * *
S T T T T T T T T T T G        S T T T T T T T T T T G
```

- **Q-learning** aprende el camino **óptimo** (13 pasos, pegado al borde), pero mientras
  entrena se cae 1 de cada 4 veces, porque el 10 % de pasos al azar le tiran al vacío.
- **SARSA** sabe que va a explorar y elige un rodeo de **15 pasos** una fila más arriba:
  peor camino "en teoría", pero gana mucho más **mientras aprende**.
- Si ε bajara a 0, los dos acabarían en el camino óptimo: la diferencia viene de
  aprender *con* exploración. Comprobado: con `--exploracion softmax` (la temperatura
  baja a 0.1) SARSA también acaba yendo por el borde en 13 pasos.

![Q-learning vs SARSA en el acantilado](graficas/comparar_agentes_acantilado.png)

Con α = 0.5 (por defecto) se ve otra lección: SARSA tiene **mucha varianza** y en 1 de
las 10 semillas su política sin explorar se queda dando vueltas (éxito greedy
90 % ± 30 %), mientras que Expected SARSA, que promedia en vez de sortear a', saca 100 %
en las 10 con el mismo α.

### Estrategias de exploración (Q-learning, 10 semillas, 500 episodios)

| Exploración | trampas: online | trampas: éxito últimos 100 | laberinto: online | laberinto: últimos 100 |
|-------------|------:|------:|------:|------:|
| exponencial | −10.5 ± 0.7 | 81 % ± 4 % | −9.8 ± 0.6 | 2.0 ± 0.1 |
| constante (ε = 0.1) | −8.6 ± 1.4 | 63 % ± 5 % | **−3.8** ± 0.4 | 0.9 ± 0.2 |
| lineal | −11.5 ± 0.7 | 83 % ± 5 % | −17.1 ± 0.6 | 2.0 ± 0.1 |
| softmax | **−2.3** ± 0.5 | **100 %** ± 0 % | −17.2 ± 1.7 | **3.0** ± 0.0 |

Todas terminan con la política óptima (13 y 18 pasos sin explorar). Lo que cambia es
el **coste de aprender**:
- En **trampas**, softmax gana de calle: caer en una trampa tiene una Q muy negativa,
  así que exp(Q/T) le da probabilidad casi cero. Epsilon-greedy explora "a ciegas" y
  sigue cayéndose.
- En el **laberinto** no hay peligros, solo hay que encontrar el camino: ahí ε = 0.1
  desde el principio es lo más barato, y explorar mucho al principio (lineal, softmax
  con T = 5) cuesta caro. Al final, con ε = 0.1 fijo nunca deja de perder algún paso
  (0.9 frente al 3.0 perfecto).

![Exploraciones en trampas](graficas/comparar_exploracion_trampas.png)

## Resultados reales (día 3)

### Solución exacta frente a Q-learning

`python main.py optimo --mapa M [--resbalar 0.2]` — γ = 0.95; Q-learning con 500
episodios, semilla 42, exploración exponencial:

| Mapa | resbalar | Iter. valores | Iter. política | V*(salida) | Q-learning: acierto | en su camino | V(salida) aprendido |
|------|---:|---:|---:|---:|---:|---:|---:|
| pequeño | 0 | 9 | 9 | 7.93 | 100 % | 100 % | 7.93 |
| pequeño | 0.2 | 44 | 8 | 5.01 | 100 % | 100 % | 6.66 |
| laberinto | 0 | 19 | 18 | −3.28 | 73 % | 100 % | −3.28 |
| laberinto | 0.2 | 60 | 13 | −7.32 | 76 % | 94 % | −6.22 |
| trampas | 0 | 14 | 14 | 1.61 | 97 % | 100 % | 1.61 |
| trampas | 0.2 | 40 | 9 | −14.17 | 30 % | 57 % | −17.60 |
| acantilado | 0 | 15 | 15 | 1.61 | 89 % | 100 % | 1.61 |
| acantilado | 0.2 | 133 | 5 | −9.81 | 81 % | 89 % | −9.58 |

Lo que se aprende de la tabla:
- La programación dinámica tarda **milisegundos** (unos 20 ms el caso más lento).
  Iteración de política necesita muchas menos vueltas con suelo resbaladizo (5 contra
  133 en el acantilado), aunque cada vuelta es más cara (resolver un sistema lineal).
- En suelo firme Q-learning acierta el **100 % del camino que usa** y su V(salida)
  coincide con la óptima hasta el segundo decimal. En el resto de casillas (73 % en el
  laberinto) falla porque **casi nunca pasa por ellas**: no las necesita.
- Con resbalones es más difícil: en `trampas` solo acierta el 30 %. La política
  óptima con resbalones **baja por el borde izquierdo** en vez de ir pegada a las
  trampas, y Q-learning con 500 episodios no lo descubre.
- En varios mapas resbaladizos el V(salida) aprendido es **mayor** que el óptimo (6.66
  frente a 5.01 en `pequeño`): es el **sesgo de sobreestimación** de Q-learning, que
  usa `max` sobre estimaciones con ruido. Se ataca mañana con Double Q-learning.
- Curiosidad del acantilado resbaladizo: en la salida la acción óptima es `←` (chocar
  contra el borde). Con `↑` hay un 10 % de resbalar a la derecha… y caer. Con `←` lo
  único que puede pasar es quedarse o resbalar hacia arriba, que es justo lo que quiere.

![Programación dinámica en el acantilado resbaladizo](graficas/optimo_acantilado_resbalar0.2.png)

### Barrido de α (tasa de aprendizaje)

`python main.py barrido --parametro alfa --mapa pequeno --resbalar 0.2 --episodios 1000`
— 10 semillas, media ± desviación:

| α | recompensa online | acierto | error \|Q − Q*\| |
|---:|---:|---:|---:|
| 0.05 | 6.32 ± 0.29 | 89 % ± 3 % | 5.84 ± 0.15 |
| 0.1 | 6.46 ± 0.47 | 88 % ± 5 % | 4.15 ± 0.52 |
| **0.3** | **6.81** ± 0.43 | **95 %** ± 6 % | **1.64** ± 0.73 |
| 0.5 | 6.47 ± 0.29 | 93 % ± 5 % | 1.79 ± 0.74 |
| 0.7 | 5.16 ± 0.28 | 90 % ± 8 % | 2.99 ± 0.78 |
| 0.9 | 3.64 ± 0.48 | 86 % ± 11 % | 4.97 ± 1.35 |
| 1.0 | 0.70 ± 1.00 | 87 % ± 8 % | 7.28 ± 1.97 |

Forma de **U**: con α pequeño aprende demasiado despacio (no le da tiempo); con α
grande cada resbalón **sobrescribe** lo aprendido (con α = 1, Q es solo "lo que pasó la
última vez"). En suelo **firme** no hay ruido y α alto es lo mejor: en el laberinto el
error baja de 6.70 (α = 0.05) a 3.38 (α = 1) y la recompensa online de −33.5 a −9.4.

![Barrido de alfa](graficas/barrido_alfa_pequeno_resbalar0.2.png)

### Barrido de γ (descuento)

`python main.py barrido --parametro gamma --mapa laberinto` — 10 semillas:

| γ | recompensa online | éxito greedy | acierto | error \|Q − Q*\| |
|---:|---:|---:|---:|---:|
| 0.5 | −10.39 ± 0.44 | 100 % | 72 % ± 3 % | 0.13 ± 0.04 |
| 0.7 | −10.00 ± 0.53 | 100 % | 74 % ± 3 % | 0.42 ± 0.09 |
| 0.8 | −10.23 ± 0.37 | 100 % | 76 % ± 2 % | 0.72 ± 0.07 |
| 0.9 | −10.20 ± 0.59 | 100 % | 76 % ± 6 % | 2.02 ± 0.21 |
| 0.95 | −9.78 ± 0.64 | 100 % | 72 % ± 2 % | 3.80 ± 0.40 |
| 0.99 | −9.97 ± 0.79 | 100 % | 74 % ± 3 % | 6.35 ± 0.47 |

Cambiar γ **cambia el problema**: cada γ tiene su propia Q* (se calcula una por valor).
En este laberinto determinista todas encuentran el camino de 18 pasos, porque la
única forma de dejar de perder −1 por paso es llegar a la meta. El error de Q crece
con γ porque los valores son más grandes (con γ = 0.5, V ronda −2 en todas partes;
con 0.99 las diferencias llegan a decenas): **el error absoluto no se puede comparar
entre γ distintos**, solo dentro del mismo γ. Lección de métricas.

![Barrido de gamma](graficas/barrido_gamma_laberinto.png)

### Gráficas

Curva de aprendizaje en el laberinto (media móvil de 50 episodios) comparada con el
agente aleatorio:

![Curva de aprendizaje](graficas/curva_laberinto.png)

Valor de cada casilla `V(s) = max_a Q(s, a)` y la flecha de la mejor acción. Cuanto
más amarillo, más cerca de la meta:

![Mapa de valores](graficas/valores_laberinto.png)

## Resultados reales (día 4)

### Llave y puerta

`python main.py entrenar --mapa llave` (500 episodios, semilla 42) y
`python main.py comparar --mapa llave --agentes q-learning,sarsa,expected-sarsa,doble-q --exploraciones exponencial`
(10 semillas, 500 episodios):

| Agente | Ve la llave | Recompensa online | Éxito últimos 100 | Éxito sin explorar | Pasos sin explorar |
|--------|:---:|---:|---:|---:|---:|
| aleatorio | — | — | — | 0 % | 100 (se acaba el tiempo) |
| Q-learning | no (`--solo-posicion`) | — | 0 % | 0 % | 100 |
| Q-learning | sí | −28.2 ± 0.4 | 100 % | **100 %** | **30.0** |
| SARSA | sí | −30.8 ± 0.2 | 100 % | 70 % ± 46 % | 51.0 ± 32.1 |
| Expected SARSA | sí | −28.2 ± 0.4 | 100 % | **100 %** | **30.0** |
| Double Q | sí | −37.0 ± 1.6 | 100 % | **100 %** | **30.0** |

- Viendo la llave, Q-learning encuentra el camino **óptimo de 30 pasos** (el mismo que
  el BFS sobre estados) en 0.36 s, y su V(salida) = −10.96 coincide con el de la
  programación dinámica.
- **Sin ver la llave no aprende nada**: 0 % de éxito con las mismas 500 partidas (y
  con 800 tampoco, probado con 3 semillas). La casilla bajo la llave necesita dos
  acciones distintas y solo tiene una fila en la tabla.
- SARSA, con ε = 0.05 al final, aún no ha "limpiado" su política greedy en 3 de las
  10 semillas (se queda dando vueltas); Expected SARSA, que promedia, sí.
- Double Q aprende más despacio al principio (−37.0 online frente a −28.2): cada tabla
  solo recibe la mitad de las actualizaciones. Es el precio de quitar el sesgo.

![Las dos capas de la tabla Q en el mapa de la llave](graficas/valores_llave.png)

En gris, los estados a los que **no se puede llegar** (sin llave, detrás de la puerta).
Se ve cómo la misma casilla tiene flechas opuestas en cada capa.

### Sesgo de sobreestimación

`python main.py sesgo --grafica` — ejemplo A/B con 200 repeticiones × 300 episodios,
α = 0.1, ε = 0.1 constante, γ = 1, 8 acciones en B:

| Agente | % a la izquierda (pico) | episodios 1-50 | últimos 100 |
|--------|---:|---:|---:|
| Q-learning | **77 %** | 52 % | 4.8 % |
| Double Q | 21 % | 16 % | 2.3 % |
| óptimo (solo por explorar, ε/8) | — | — | 1.2 % |

![Sesgo de maximización](graficas/sesgo_maximizacion.png)

Q-learning llega a ir a la izquierda 3 de cada 4 veces, aunque en promedio pierde: el
máximo de 8 estimaciones ruidosas de −0.1 sale positivo. Double Q apenas pica (21 %) y
en los últimos 100 episodios ya está en 2.3 %, frente al 4.8 % de Q-learning.

En el mapa `pequeño` con resbalar = 0.2 (10 semillas × 500 episodios), comparando lo
que el agente cree que vale la salida con lo que vale de verdad (V* = 5.01):

| Agente | V(salida) aprendido | sesgo (aprendido − V*) | error \|Q − Q*\| | acierto |
|--------|---:|---:|---:|---:|
| Q-learning | 6.05 ± 0.61 | **+1.04** ± 0.61 | 1.69 ± 0.68 | 95 % ± 4 % |
| Double Q | 3.87 ± 1.34 | **−1.14** ± 1.34 | 5.63 ± 1.27 | 87 % ± 5 % |

Resultado honesto: Q-learning **sobreestima** (+1.04, el sesgo que ya se vio el día 3) y
Double Q lo elimina… pero se pasa al otro lado y **subestima** (−1.14), con más error
porque con 500 episodios cada tabla ha visto la mitad de datos. Es lo que dice la
teoría: Double Q tiene un sesgo pequeño **hacia abajo**. Ningún algoritmo es gratis.

## Estructura

```
main.py              CLI: mapas, entrenar, jugar, comparar, optimo, barrido, sesgo
rl/mapas.py          mapas de ejemplo en texto (+ recompensas propias del acantilado)
rl/entorno.py        Cuadricula: interfaz tipo Gym, transicion(), muros, trampas, resbalones
rl/llave.py          CuadriculaLlave (estado = posición + llave), SoloPosicion, crear_entorno
rl/exploracion.py    epsilon constante / lineal / exponencial y softmax
rl/agentes.py        aleatorio, Q-learning, SARSA, Expected SARSA y Double Q-learning
rl/entrenamiento.py  entrenar, evaluar, media móvil, BFS sobre estados y estados alcanzables
rl/experimentos.py   comparar con varias semillas, barridos y medida del sesgo frente a Q*
rl/planificacion.py  modelo del entorno, iteración de valores y de política, comparación con Q*
rl/maximizacion.py   ejemplo A/B del sesgo de maximización (Sutton y Barto 6.7)
rl/persistencia.py   guardar y cargar la tabla Q en JSON con sus metadatos
rl/graficas.py       curvas, mapas de valores (también por capas), PD, barridos y sesgo
web/servidor.py      demo web con http.server: valida el mapa, entrena y devuelve JSON
web/index.html       editor de mapas en canvas y reproductor paso a paso (JS sin librerías)
tests/test_dia1.py   24 tests (entorno, actualización de Q a mano, CLI…)
tests/test_dia2.py   23 tests (SARSA y Expected SARSA a mano, exploraciones, acantilado…)
tests/test_dia3.py   26 tests (Bellman a mano, VI = PI, modelo vs simulación, JSON, CLI…)
tests/test_dia4.py   35 tests (llave y puerta, Double Q a mano, sesgo, API y servidor HTTP…)
```

## Qué se aprende

1. **Aprendizaje por refuerzo vs. supervisado**: no hay respuestas correctas, solo
   recompensas (a menudo retrasadas). La ecuación de Bellman propaga el premio de la
   meta hacia atrás, casilla a casilla, y la tabla Q resume "cuánto vale hacer esto aquí".
2. **Exploración y explotación, on-policy y off-policy**: Q-learning aprende la política
   óptima aunque explore; SARSA aprende la de su propia forma de jugar, y por eso es más
   prudente cerca del acantilado. Cómo se explora (ε, softmax) cambia lo que cuesta aprender.
3. **Con modelo o sin modelo**: si conoces `P(s'|s,a)`, la programación dinámica da la
   solución exacta en milisegundos; si no, hay que jugar. Tener la solución exacta
   permite **medir** de verdad a los agentes (acierto, error |Q − Q*|).
4. **El estado tiene que ser de Markov**: en el mapa de la llave, si el agente no sabe
   si la lleva, el mismo algoritmo pasa del 100 % al 0 %. Diseñar bien el estado es
   tan importante como el algoritmo.
5. **Los estimadores tienen sesgo**: el `max` sobre estimaciones ruidosas sobreestima;
   Double Q-learning lo corrige separando quién elige de quién evalúa, a cambio de un
   ligero sesgo hacia abajo y de aprender más despacio. Y siempre: **varias semillas**,
   media ± desviación, antes de sacar conclusiones.

