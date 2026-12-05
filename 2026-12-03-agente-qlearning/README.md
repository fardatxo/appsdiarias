# agente-qlearning 🚧

Aprendizaje por refuerzo desde cero en Python: un agente aprende a salir de laberintos
**probando y equivocándose**, sin que nadie le diga el camino. Todo implementado a mano
con numpy: entorno, Q-learning, SARSA, Expected SARSA, cuatro estrategias de
exploración, entrenamiento, evaluación y experimentos con varias semillas, y la
solución exacta por **programación dinámica** (iteración de valores y de política)
para medir cuánto se acercan los agentes al óptimo.

> Proyecto en curso (bloque de IA, 4 días). Plan y avance diario en [PLAN.md](PLAN.md).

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
python -m pytest -q                                    # 73 tests
```

Opciones de `entrenar` / `jugar`: `--agente {q-learning,sarsa,expected-sarsa}`,
`--exploracion {exponencial,constante,lineal,softmax}`, `--episodios`, `--semilla`,
`--alfa`, `--gamma`, `--decaimiento`, `--epsilon`, `--temperatura`, `--resbalar`.
`comparar` acepta las mismas más `--agentes`, `--exploraciones` (listas separadas por
comas) y `--semillas N` (cuántas repeticiones; por defecto 10, empezando en `--semilla`).
`barrido` acepta `--parametro {alfa,gamma}`, `--valores 0.1,0.5,0.9`, `--agente`,
`--exploracion` y `--semillas`. `entrenar` admite `--guardar FICHERO.json` y
`--cargar FICHERO.json` (sigue entrenando desde esa tabla); `jugar --cargar` anima sin
entrenar. El JSON lleva la tabla Q, el mapa y los hiperparámetros; si se intenta cargar
en otro mapa da un error claro. `entrenar` muestra además la comparación con el óptimo.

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

## Estructura

```
main.py              CLI: mapas, entrenar, jugar, comparar, optimo, barrido
rl/mapas.py          mapas de ejemplo en texto (+ recompensas propias del acantilado)
rl/entorno.py        Cuadricula: interfaz tipo Gym, muros, trampas, resbalones, dibujo
rl/exploracion.py    epsilon constante / lineal / exponencial y softmax
rl/agentes.py        AgenteAleatorio, AgenteTabular y Q-learning, SARSA, Expected SARSA
rl/entrenamiento.py  entrenar, evaluar, media móvil y BFS del camino óptimo
rl/experimentos.py   comparar configuraciones con varias semillas (media ± desviación)
rl/planificacion.py  modelo del entorno, iteración de valores y de política, comparación con Q*
rl/persistencia.py   guardar y cargar la tabla Q en JSON con sus metadatos
rl/graficas.py       curvas, mapa de valores, convergencia de la PD y barridos
tests/test_dia1.py   24 tests (entorno, actualización de Q a mano, CLI…)
tests/test_dia2.py   23 tests (SARSA y Expected SARSA a mano, exploraciones, acantilado…)
tests/test_dia3.py   26 tests (Bellman a mano, VI = PI, modelo vs simulación, JSON, CLI…)
```
