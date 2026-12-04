# agente-qlearning 🚧

Aprendizaje por refuerzo desde cero en Python: un agente aprende a salir de laberintos
**probando y equivocándose**, sin que nadie le diga el camino. Todo implementado a mano
con numpy: entorno, Q-learning, SARSA, Expected SARSA, cuatro estrategias de
exploración, entrenamiento, evaluación y experimentos con varias semillas.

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
python -m pytest -q                                    # 47 tests
```

Opciones de `entrenar` / `jugar`: `--agente {q-learning,sarsa,expected-sarsa}`,
`--exploracion {exponencial,constante,lineal,softmax}`, `--episodios`, `--semilla`,
`--alfa`, `--gamma`, `--decaimiento`, `--epsilon`, `--temperatura`, `--resbalar`.
`comparar` acepta las mismas más `--agentes`, `--exploraciones` (listas separadas por
comas) y `--semillas N` (cuántas repeticiones; por defecto 10, empezando en `--semilla`).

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

### Gráficas

Curva de aprendizaje en el laberinto (media móvil de 50 episodios) comparada con el
agente aleatorio:

![Curva de aprendizaje](graficas/curva_laberinto.png)

Valor de cada casilla `V(s) = max_a Q(s, a)` y la flecha de la mejor acción. Cuanto
más amarillo, más cerca de la meta:

![Mapa de valores](graficas/valores_laberinto.png)

## Estructura

```
main.py              CLI: mapas, entrenar, jugar, comparar
rl/mapas.py          mapas de ejemplo en texto (+ recompensas propias del acantilado)
rl/entorno.py        Cuadricula: interfaz tipo Gym, muros, trampas, resbalones, dibujo
rl/exploracion.py    epsilon constante / lineal / exponencial y softmax
rl/agentes.py        AgenteAleatorio, AgenteTabular y Q-learning, SARSA, Expected SARSA
rl/entrenamiento.py  entrenar, evaluar, media móvil y BFS del camino óptimo
rl/experimentos.py   comparar configuraciones con varias semillas (media ± desviación)
rl/graficas.py       curvas de aprendizaje, mapa de valores y curvas comparadas
tests/test_dia1.py   24 tests (entorno, actualización de Q a mano, CLI…)
tests/test_dia2.py   23 tests (SARSA y Expected SARSA a mano, exploraciones, acantilado…)
```
