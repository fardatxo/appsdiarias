# agente-qlearning 🚧

Aprendizaje por refuerzo desde cero en Python: un agente aprende a salir de laberintos
**probando y equivocándose**, sin que nadie le diga el camino. Todo implementado a mano
con numpy (entorno, Q-learning, entrenamiento y evaluación).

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

## Cómo ejecutarlo

```bash
pip install -r requirements.txt
python main.py mapas                                   # ver los mapas y su camino más corto
python main.py entrenar --mapa laberinto --grafica     # entrena, evalúa y guarda gráficas
python main.py jugar --mapa trampas                    # anima en la terminal al agente entrenado
python main.py entrenar --mapa pequeno --resbalar 0.2  # suelo resbaladizo (estocástico)
python -m pytest -q                                    # 24 tests
```

Opciones de `entrenar` / `jugar`: `--episodios`, `--semilla`, `--alfa`, `--gamma`,
`--decaimiento`, `--resbalar`.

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

Detalle curioso para mañana: en el mapa de trampas, durante los últimos 100 episodios
de entrenamiento solo llega a la meta el **77 %** de las veces. La política aprendida
va pegada a las trampas (es la más corta), pero mientras explora con ε = 0.05 a veces
da un paso al azar y se cae. Ese es justo el problema que resuelve SARSA.

### Gráficas

Curva de aprendizaje en el laberinto (media móvil de 50 episodios) comparada con el
agente aleatorio:

![Curva de aprendizaje](graficas/curva_laberinto.png)

Valor de cada casilla `V(s) = max_a Q(s, a)` y la flecha de la mejor acción. Cuanto
más amarillo, más cerca de la meta:

![Mapa de valores](graficas/valores_laberinto.png)

## Estructura

```
main.py              CLI: mapas, entrenar, jugar
rl/mapas.py          mapas de ejemplo en texto
rl/entorno.py        Cuadricula: interfaz tipo Gym, muros, trampas, resbalones, dibujo
rl/agentes.py        AgenteAleatorio y AgenteQLearning (epsilon-greedy)
rl/entrenamiento.py  entrenar, evaluar, media móvil y BFS del camino óptimo
rl/graficas.py       curva de aprendizaje y mapa de valores en PNG
tests/test_dia1.py   24 tests (entorno, actualización de Q a mano, CLI…)
```
