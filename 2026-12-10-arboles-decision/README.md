# arboles-decision 🌳

> 🚧 Proyecto en curso (día 2 de 4). Plan completo en [PLAN.md](PLAN.md).

Árboles de decisión **desde cero** con numpy (algoritmo CART) para **clasificación y
regresión**, evaluados con train/test y validación cruzada, con **poda** por
coste-complejidad e importancia de variables, y comparados con scikit-learn (la regresión,
la ruta de poda y las importancias salen idénticas). En los próximos días: random forest y
gradient boosting.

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
# día 2: regresión, validación cruzada, poda, importancias, JSON
python main.py entrenar --datos diabetes --sklearn --guardar diabetes.json
python main.py predecir --datos diabetes --modelo diabetes.json --valores 0.03,0.05,0.06,0.02,-0.04,-0.03,-0.04,0,0.02,-0.01
python main.py frontera --datos seno --profundidades 1,3,0   # escalones de la regresión
python main.py importancia --datos cancer
python main.py validar --datos cancer --k 5                  # rejilla profundidad × min_hoja
python main.py podar --datos diabetes --sklearn              # poda con alfa por validación
python -m pytest -q                                          # 42 tests
```

`--profundidad 0` significa sin límite. Todos los comandos aceptan `--criterio`
(`gini`, `entropia`, `error`; en regresión siempre `mse`), `--min-hoja`, `--semilla` y
`--test`. Los conjuntos `seno` y `diabetes` son de regresión: el programa elige solo el
tipo de árbol.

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

## Árboles de regresión

Si lo que hay que predecir es un **número** (la progresión de la diabetes, un precio...) el
árbol es el mismo, cambian dos cosas:

- La **impureza** de un nodo es la varianza de sus valores (error cuadrático medio respecto
  a la media). Un buen corte deja a cada lado valores parecidos entre sí.
- La **hoja predice la media** de los ejemplos que llegan a ella.

El truco del `cumsum` sigue funcionando: con las sumas acumuladas de `y` y de `y²` se saca
la suma de errores de cada lado como `Σy² − (Σy)²/n`, sin bucles. Resultado: el modelo es
una **función en escalones**:

![escalones](graficas/escalones_seno.png)

Con profundidad 1 hay solo dos escalones (R² test 0.61); con 3, ocho escalones siguen bien
la curva (0.72); sin límite el árbol pasa por todos los puntos, ruido incluido (0.66).

Métricas de regresión: **MSE** (error cuadrático medio), **MAE** (error absoluto medio, en
las unidades de `y`) y **R²** = 1 − SSE/SST: 1 es perfecto, 0 es lo mismo que predecir
siempre la media y puede ser negativo si el modelo es peor que eso. En diabetes, con
profundidad 3, el árbol da R² test 0.368 (MAE 49 sobre una `y` con desviación típica 75):
un árbol solo es un modelo modesto para estos datos, y las predicciones coinciden al 100 %
con `DecisionTreeRegressor`.

## Validación cruzada y búsqueda en rejilla

Si eliges la profundidad mirando el test, el test deja de ser "datos nuevos". La
**validación cruzada k-fold** decide usando solo el entrenamiento: se parte en k trozos, se
entrena k veces dejando uno fuera para validar y se promedia. `validar` prueba todas las
combinaciones de profundidad × mínimo por hoja (rejilla):

| Conjunto | Por defecto (sin límites), validación | Mejor de la rejilla (validación) | Test del elegido |
|----------|------------------------|----------------------------|------------------|
| cáncer   | 0.907 ± 0.038 (exactitud) | prof. 2, min_hoja 10: 0.937 | 0.930 |
| diabetes | −0.110 ± 0.221 (R²)       | prof. 5, min_hoja 20: 0.315 | 0.388 |

En diabetes el árbol sin límites es **peor que predecir la media** (R² negativo): se aprende
el ruido de cada paciente. Exigir 20 pacientes por hoja lo arregla.

## Poda por coste-complejidad

Otra forma de controlar el tamaño: dejar crecer el árbol entero y luego **podarlo**. Para
cada nodo interno `t` se calcula cuánto empeora el árbol por cada hoja que se ahorra si se
convierte `t` en hoja:

```
alfa_efectivo(t) = (R(t) − R(subárbol de t)) / (hojas del subárbol − 1)
```

donde `R` es la impureza ponderada por la fracción de ejemplos. Se poda siempre el
**eslabón más débil** (el de menor alfa) y se repite hasta quedarse con la raíz: así sale
una secuencia de árboles cada vez más pequeños. El alfa final se elige con validación
cruzada, y la **regla de 1 error estándar** prefiere el árbol más pequeño cuya puntuación no
está más de 1 EE por debajo del mejor. La ruta de alfas es **idéntica** a
`cost_complexity_pruning_path` de scikit-learn (lo comprueba un test).

![poda diabetes](graficas/poda_diabetes.png)

| Conjunto | Sin podar | Alfa por validación | Regla de 1 EE |
|----------|-----------|---------------------|---------------|
| cáncer (exactitud test) | 22 hojas, 0.937 | 3 hojas, 0.930 | 3 hojas, 0.930 |
| diabetes (R² test)      | 325 hojas, −0.223 | 4 hojas, 0.369 | 4 hojas, 0.369 |
| seno (R² test)          | 180 hojas, 0.656 | 10 hojas, 0.771 | 9 hojas, 0.780 |

En cáncer la poda deja un árbol **7 veces más pequeño** casi con la misma exactitud; en
diabetes y seno, además, mejora mucho en test.

## Importancia de variables

Cada corte reduce la impureza en `(n_nodo / n_total) · ganancia`. Sumando por variable y
normalizando a 1 se obtiene qué variables usa de verdad el árbol (igual que
`feature_importances_` de scikit-learn):

![importancia](graficas/importancia_cancer.png)

En cáncer (profundidad 4) `worst_concave_points` aporta el 75 % de la reducción de
impureza; solo 9 de las 30 medidas llegan a usarse. Ojo: esta importancia se calcula con
los datos de entrenamiento y favorece a variables con muchos valores distintos; mañana se
añade la importancia por permutación, que no tiene ese sesgo.

## Guardar y cargar

`entrenar --guardar arbol.json` (o `podar --guardar`) escribe el árbol en JSON legible:
parámetros, clases y cada nodo con su característica, umbral e hijos. `predecir --modelo
arbol.json` lo usa sin volver a entrenar.

## Estructura

```
arboles/
  criterios.py   Gini, entropía, error y ganancia (vectorizados)
  arbol.py       Nodo, mejor corte (clasificación y regresión), clase base con poda,
                 importancias y JSON; ArbolClasificacion, ArbolRegresion, cargar_arbol
  validacion.py  k-fold, validación cruzada, búsqueda en rejilla y elección de alfa
  datos.py       conjuntos de datos y partición train/test estratificada
  metricas.py    exactitud, matriz de confusión, precisión/recall/F1, MSE/MAE/R²
  graficas.py    fronteras, escalones, curvas de profundidad y poda, importancias
main.py          CLI
tests/           pytest
graficas/        PNG generados por la CLI
```
