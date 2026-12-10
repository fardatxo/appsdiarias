# arboles-decision 🌳

> 🚧 Proyecto en curso (día 1 de 4). Plan completo en [PLAN.md](PLAN.md).

Árboles de decisión **desde cero** con numpy (algoritmo CART), evaluados con train/test y
comparados con scikit-learn. En los próximos días: árboles de regresión, poda, random forest
y gradient boosting.

## ¿Qué es un árbol de decisión?

Es un modelo que clasifica haciendo preguntas de sí/no sobre las características, una detrás
de otra, como el juego de "¿Quién es quién?". Este es el árbol que aprende el programa con
las flores iris (profundidad 3):

```
¿petal_length <= 2.45?  [gini=0.667 n=114]
├─ sí: → setosa (38/38)  [gini=0.000 n=38]
└─ no: ¿petal_width <= 1.7?  [gini=0.500 n=76]
   ├─ sí: ¿petal_length <= 4.95?  [gini=0.136 n=41]
   │  ├─ sí: → versicolor (37/37)  [gini=0.000 n=37]
   │  └─ no: → virginica (3/4)  [gini=0.375 n=4]
   └─ no: → virginica (35/35)  [gini=0.000 n=35]
```

**¿Cómo elige las preguntas?** En cada nodo prueba *todas* las preguntas posibles (cada
característica y cada umbral a mitad de camino entre dos valores distintos) y se queda con
la que deja los dos grupos más "puros". La pureza se mide con:

- **Gini**: `1 - Σ p²`, la probabilidad de equivocarse si etiquetas al azar según las
  proporciones del grupo. 0 = puro; 0.5 = mitad y mitad (con 2 clases).
- **Entropía**: `-Σ p·log2(p)`, la "sorpresa" media en bits. 0 = puro; 1 bit = mitad y mitad.
- **Error de clasificación**: `1 - max(p)`. Más tosco; está para comparar.

La **ganancia** de un corte es la impureza del padre menos la media ponderada de la de los
hijos. Después se repite lo mismo en cada mitad (recursión) hasta que el grupo es puro o se
llega a un límite.

**Truco de rendimiento:** en vez de recorrer cada umbral con un bucle, se ordena la columna
y se acumulan los conteos de clase con `np.cumsum`: así se calculan las impurezas de todos
los cortes de una característica en una sola operación de numpy.

## Cómo ejecutarlo

```bash
pip install -r requirements.txt
python main.py datos                                    # conjuntos disponibles
python main.py entrenar --datos iris --profundidad 3 --sklearn
python main.py mostrar --datos vino --criterio entropia
python main.py predecir --datos iris --valores 6.3,2.8,5.0,1.6
python main.py curva --datos cancer --max 12            # gráfica de sobreajuste
python main.py frontera --datos lunas --profundidades 1,3,6,0
python -m pytest -q                                     # 21 tests
```

`--profundidad 0` significa sin límite. Todos los comandos aceptan `--criterio`
(`gini`, `entropia`, `error`), `--min-hoja`, `--semilla` y `--test`.

`predecir` explica el camino que sigue el ejemplo:

```
Camino por el árbol:
  petal_length = 5 > 2.45
  petal_width = 1.6 <= 1.7
  petal_length = 5 > 4.95

Predicción: virginica
  versicolor    25.0%
  virginica     75.0%
```

## Resultados reales (semilla 0, 25 % para test, Gini)

| Conjunto | Profundidad | Exactitud train | Exactitud test | scikit-learn (test) |
|----------|-------------|-----------------|----------------|---------------------|
| iris     | 3           | 0.991           | 0.917          | 0.944               |
| vino     | 3 (entropía)| —               | 0.933          | 0.933 (100 % mismas predicciones) |
| cáncer   | 4           | 0.977           | 0.944          | 0.937               |
| cáncer   | sin límite  | 1.000           | 0.937          | —                   |
| lunas    | 6           | 0.953           | 0.860          | —                   |

Las pequeñas diferencias con scikit-learn vienen de los **empates**: en iris, "longitud del
pétalo ≤ 2.45" y "anchura del pétalo ≤ 0.8" separan igual de bien a las setosas; nuestro
árbol se queda con la primera característica y scikit-learn las recorre en orden aleatorio.
Un test comprueba que en el conjunto de cáncer la raíz (característica, umbral e impureza)
es idéntica a la de scikit-learn.

### Sobreajuste: exactitud según la profundidad

![curva de profundidad](graficas/curva_profundidad_cancer.png)

Con más profundidad el árbol acierta cada vez más en entrenamiento (llega al 100 %: se
*memoriza* los datos), pero en test el mejor resultado se da con profundidad 4 (0.944) y
luego empeora. Eso es el **sobreajuste**: el árbol aprende ruido que no se repite en datos
nuevos.

### Fronteras de decisión

| Profundidad 1 | Profundidad 6 | Sin límite |
|---|---|---|
| ![p1](graficas/frontera_lunas_p1.png) | ![p6](graficas/frontera_lunas_p6.png) | ![sin límite](graficas/frontera_lunas_sin_limite.png) |

Los cortes de un árbol son siempre paralelos a los ejes, por eso las fronteras son
"escalones". Sin límite aparecen islas diminutas alrededor de puntos sueltos (train 1.00,
test 0.83).

## Estructura

```
arboles/
  criterios.py   Gini, entropía, error y ganancia (vectorizados)
  arbol.py       Nodo, búsqueda del mejor corte y ArbolClasificacion
  datos.py       conjuntos de datos y partición train/test estratificada
  metricas.py    exactitud, matriz de confusión, precisión/recall/F1
  graficas.py    fronteras de decisión y curva de profundidad
main.py          CLI
tests/           pytest
graficas/        PNG generados por la CLI
```
