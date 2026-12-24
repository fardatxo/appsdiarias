# modelo-lenguaje 🗣️

> 🚧 Proyecto en curso (día 1 de 4). Plan e hitos en [PLAN.md](PLAN.md).

Un **mini modelo de lenguaje desde cero** en Python: aprende de un montón de frases qué
palabra (o qué letra) suele venir después de otras, y con eso puntúa frases, autocompleta e
inventa texto nuevo. Es la misma pregunta que se hacen los grandes modelos de lenguaje
—*¿qué viene después?*— pero a escala de juguete, para entender cada pieza.

Tecnologías: Python 3, numpy, matplotlib y pytest.

## La idea: predecir lo siguiente

Un modelo de lenguaje da una probabilidad a cada continuación posible:

```
"los gatos que duermen ___"   →   hacia 19 %, en 18 %, por 12 %, llevan 8 %, comen 6 %...
```

La probabilidad de una frase entera es el producto de esas probabilidades, palabra a palabra:

```
P(los gatos comen) = P(los) · P(gatos | los) · P(comen | los gatos) · P(fin | ... comen)
```

### n-gramas: solo importan las últimas n-1 palabras

El modelo más sencillo supone que para adivinar la siguiente palabra basta con mirar las
**n-1 anteriores** (es una cadena de Markov). Con n=3 (trigramas):

```
P(comen | los gatos)  =  veces que aparece "los gatos comen" / veces que aparece "los gatos"
```

Entrenar es **contar**. Se añaden marcas de inicio `<s>` y de fin `</s>` para que el modelo
aprenda también cómo empiezan y cómo acaban las frases.

### El problema de los ceros y el suavizado

Si un trigrama no salió nunca en el entrenamiento, su probabilidad es 0, y basta un 0 para
que la frase entera valga 0. Con n grande casi todo está sin ver: con 5-gramas, el 32 % de
las palabras de test son "imposibles" para el modelo sin suavizar (MLE). Soluciones de hoy:

- **Laplace**: sumar 1 a todas las cuentas. Funciona, pero regala demasiado a lo no visto.
- **add-k**: sumar un k pequeño (0,01). El k se elige con la parte de *validación*.

Mañana: interpolación, *backoff* y Kneser-Ney, que lo hacen mucho mejor.

### La métrica: perplejidad

```
perplejidad = exp( − media de log P(cada palabra de test) )
```

Se lee como **"entre cuántas palabras duda el modelo"** en cada paso. Uno que acierta siempre
con seguridad tiene perplejidad 1; uno que reparte a partes iguales entre 100 palabras, 100.
Cuanto más baja, mejor. Se mide siempre en frases que el modelo no ha visto.

## Los dos corpus

**Gramática de juguete** (`lenguaje/gramatica.py`). Frases generadas por código con
concordancia de género y número, adjetivos, complementos y oraciones de relativo:

```
una cocinera que salta hacia la cocina busca los panes.
un profesor que canta por la escuela come unas manzanas hacia el parque.
```

Como la fuente es nuestra, sabemos la probabilidad **exacta** de cada frase. Eso da dos
cosas que con texto real no se tienen: la **perplejidad mínima posible** (la del modelo
perfecto) y un **reconocedor** que dice si una frase inventada es gramatical.

**Los README del propio repo** (`datos/readmes.txt`, 95 KB): la prosa de los 15 proyectos
anteriores, limpia de código y tablas con `herramientas/preparar_corpus.py`. Texto real, a
nivel de palabras o de **caracteres**.

## Resultados del día 1

Gramática: 5000 frases de train, 1000 de validación y 1000 de test.

| n | MLE | ceros MLE | Laplace | add-k | k elegido |
|---|---|---|---|---|---|
| 1 | 48,00 | 0 % | 48,00 | 48,00 | 0,0003 |
| 2 | ∞ | 0,1 % | 7,31 | 6,28 | 0,003 |
| **3** | ∞ | 4,8 % | 9,95 | **5,75** | 0,01 |
| 4 | ∞ | 17,7 % | 17,74 | 9,15 | 0,03 |
| 5 | ∞ | 31,6 % | 26,68 | 14,11 | 0,01 |
| *Fuente real* | | | | *4,38* | |

![Perplejidad según n](graficas/perplejidad_gramatica.png)

- Pasar de unigramas a bigramas lo cambia todo (48 → 6,3): saber la palabra anterior ya
  dice mucho.
- El mejor es n=3 (5,75), aún lejos del 4,38 de la fuente.
- Con n mayor **empeora**: hay muy pocos ejemplos de cada contexto largo, y add-k reparte la
  probabilidad casi al azar entre las palabras no vistas. Con más datos los n grandes sí
  compensan:

![Curva de datos](graficas/curva_datos.png)

README del repo, a nivel de caracteres (1336 frases de train): el mejor es n=4 con
perplejidad **6,40** (frente a 23,96 sin contexto). A nivel de palabras el corpus es
demasiado pequeño: hay 2554 palabras distintas para 16 668 de entrenamiento.

![Perplejidad README](graficas/perplejidad_readmes.png)

### ¿Inventa frases correctas?

500 frases generadas por cada modelo add-k, comprobadas con el reconocedor:

| n | gramaticales | copiadas del train | nuevas y gramaticales |
|---|---|---|---|
| 1 | 0 % | 0 % | 0 % |
| 2 | 8,6 % | 3,4 % | 5,2 % |
| **3** | **63,2 %** | 16,2 % | **47,0 %** |
| 4 | 19,0 % | 10,6 % | 8,4 % |
| 5 | 25,0 % | 20,2 % | 4,8 % |

![Calidad de la generación](graficas/calidad_generacion.png)

Los trigramas inventan casi la mitad de las veces frases correctas **que no estaban en el
entrenamiento**: han aprendido algo de las reglas. Con n=4-5, en cuanto el modelo se sale de
lo visto, add-k le da a todas las palabras la misma probabilidad y sale una ensalada:

```
✗ un perro feliz que espera mira un pan perro un cocina sopas los negra comen ...
```

### Lo que un trigrama no puede saber

```
$ python main.py siguiente "los gatos que duermen por el parque"
contexto ['el', 'parque'] (visto 399 veces en train)
      '.'   76,0 %
   'come'    2,0 %    ← singular, aunque el sujeto es "los gatos"
  'comen'    1,5 %
```

El trigrama solo ve "el parque", así que no sabe que el sujeto era plural. Esa dependencia a
larga distancia es lo que intentará aprender la red neuronal del día 3.

## Cómo ejecutarlo

```bash
pip install -r requirements.txt
python main.py corpus                                   # resumen y ejemplos
python main.py evaluar                                  # tabla de perplejidades
python main.py evaluar --corpus readmes --nivel caracteres --n-max 8
python main.py generar -n 3 --cuantas 5                 # ✓/✗ = gramatical o no
python main.py generar --corpus readmes --nivel caracteres -n 4 --temperatura 0.6
python main.py siguiente "los gatos que duermen"        # autocompletar
python main.py calidad                                  # ¿cuántas frases inventadas son correctas?
python main.py graficas                                 # regenera graficas/
python -m pytest -q                                     # 43 tests
```

Opciones de los modelos: `-n` (tamaño del n-grama), `--suavizado mle|laplace|addk`, `--k`
(si no se da, se elige en validación), `--temperatura` (más baja = más conservador),
`--top-k` y `--semilla`. `--corpus` admite también la ruta de cualquier `.txt`.

## Estructura

```
main.py                  CLI
lenguaje/gramatica.py    gramática de juguete: generador con probabilidad exacta y reconocedor
lenguaje/corpus.py       tokenizar, partir en frases, train/val/test, cargar corpus
lenguaje/ngramas.py      vocabulario y modelo de n-gramas (MLE, Laplace, add-k), perplejidad
lenguaje/generar.py      muestreo con temperatura y top-k
lenguaje/evaluar.py      elegir k, tablas de perplejidad, curva de datos, calidad
lenguaje/graficas.py     gráficas PNG
herramientas/preparar_corpus.py   crea datos/readmes.txt a partir de los README del repo
tests/                   pytest
```

Todo es reproducible: las frases, las particiones y la generación usan semillas fijas.
