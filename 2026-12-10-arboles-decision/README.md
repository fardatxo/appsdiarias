# arboles-decision 🌳

> ✅ Proyecto terminado en 4 días. Plan e hitos en [PLAN.md](PLAN.md).

Árboles de decisión **desde cero** con numpy (algoritmo CART) para **clasificación y
regresión**, evaluados con train/test y validación cruzada, con **poda** por
coste-complejidad e importancia de variables, y comparados con scikit-learn (la regresión,
la ruta de poda y las importancias salen idénticas). Encima de ellos, los dos grandes
tipos de **ensembles**: **bagging / random forest** (muchos árboles grandes en paralelo,
con error out-of-bag e importancia por permutación) y **boosting** (gradient boosting y
AdaBoost: muchos árboles pequeños en serie, cada uno corrigiendo al anterior). Incluye una
**demo web** para dibujar puntos con el ratón y ver la frontera de cada modelo.

Tecnologías: Python 3, numpy, scikit-learn (solo datos y comparación), matplotlib, pytest y
`http.server` de la librería estándar para la demo.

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
# día 3: bagging y random forest
python main.py bosque --datos cancer --sklearn               # train / test / OOB
python main.py bosque --datos iris --valores 6.3,2.8,5.0,1.6 # votos de cada árbol
python main.py bosque --datos lunas                          # frontera del bosque
python main.py arboles --datos cancer --max 300              # curva según nº de árboles
python main.py comparar --datos diabetes --semillas 10       # árbol vs bagging vs bosque
python main.py permutacion --datos diabetes                  # importancia por permutación
# día 4: boosting y demo web
python main.py boosting --datos cancer --sklearn             # gradient boosting
python main.py boosting --datos seno --valores 1.5           # cómo se suma árbol a árbol
python main.py boosting --datos diabetes --parada 0.2        # parada temprana con validación
python main.py tasas --datos diabetes                        # efecto de la tasa de aprendizaje
python main.py adaboost --datos lunas --sklearn              # AdaBoost con tocones
python main.py comparar --datos cancer                       # árbol, bagging, RF, GB y AdaBoost
python web/servidor.py                                       # demo en http://localhost:8000
python -m pytest -q                                          # 111 tests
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
los datos de entrenamiento y favorece a variables con muchos valores distintos; más abajo
está la importancia por permutación, que no tiene ese sesgo.

## Guardar y cargar

`entrenar --guardar arbol.json` (o `podar --guardar`) escribe el árbol en JSON legible:
parámetros, clases y cada nodo con su característica, umbral e hijos. `predecir --modelo
arbol.json` lo usa sin volver a entrenar.

## Bagging y random forest

Un árbol profundo es **inestable**: cambia unos pocos datos y sale otro árbol muy distinto
(mucha *varianza*). La idea de los ensembles es entrenar **muchos árboles distintos y
promediarlos**: los errores "al azar" de cada uno se compensan y el promedio es mucho más
estable. Para que los árboles salgan distintos con los mismos datos se usan dos trucos:

1. **Bootstrap** (*bagging* = *bootstrap aggregating*): cada árbol se entrena con una
   muestra **con reemplazo** del mismo tamaño que los datos. Unos ejemplos salen repetidos y
   otros no salen: la probabilidad de que un ejemplo no salga nunca es (1 − 1/n)ⁿ ≈ 1/e ≈
   **36.8 %** (un test lo comprueba con 20 000 ejemplos).
2. **Subconjunto aleatorio de características** (lo que añade el *random forest*): en cada
   nodo el árbol solo puede elegir entre `m` características al azar (por defecto √d en
   clasificación y d/3 en regresión). Así no todos los árboles empiezan preguntando por la
   misma variable dominante, se parecen menos entre sí y **promediar árboles poco
   correlacionados reduce más la varianza**. En `arbol.py` es el parámetro
   `max_caracteristicas`; si las `m` elegidas son constantes en ese nodo se sigue buscando
   entre las demás, como hace scikit-learn.

La predicción del bosque es la **media**: de los valores en regresión y de las
probabilidades en clasificación ("voto suave"). Con `--valores` se ven los votos:

```
Predicción del ejemplo:            (iris, 100 árboles)
  versicolor
  setosa          0 votos  prob. media   0.0%
  versicolor     59 votos  prob. media  59.0%
  virginica      41 votos  prob. media  41.0%
```

En regresión, la desviación típica entre árboles da una idea de la **duda** del bosque.

### Error out-of-bag (OOB): validación gratis

Cada ejemplo de entrenamiento queda fuera de ~37 % de los árboles. Si lo predices **solo con
esos árboles** (que nunca lo vieron), obtienes una estimación honesta del error sin apartar
datos para validar. Resultados reales (semilla 0, 100 árboles, sin límite de profundidad):

| Conjunto | Un árbol (test) | Bosque: train | Bosque: test | Bosque: OOB | scikit-learn (test / OOB) |
|----------|-----------------|---------------|--------------|-------------|---------------------------|
| cáncer (exactitud) | 0.937 | 1.000 | **0.979** | 0.946 | 0.986 / 0.960 |
| lunas (exactitud)  | 0.830 | 1.000 | **0.930** | 0.893 | 0.920 / 0.897 |
| diabetes (R²)      | −0.223 | 0.923 | **0.442** | 0.430 | 0.467 / 0.432 |
| seno (R²)          | 0.656 | 0.973 | **0.750** | 0.803 | 0.747 / 0.813 |

El bosque acierta el 100 % del entrenamiento (cada árbol se lo ha memorizado), por eso la
puntuación de *train* no sirve para nada; la **OOB** sí se parece a la de test. Con
scikit-learn no sale idéntico porque el azar de las muestras es distinto, pero los números
están en el mismo rango. En diabetes, donde un árbol solo era **peor que predecir la media**,
el bosque llega a R² 0.44 sin tocar ningún hiperparámetro.

### ¿Cuántos árboles?

![n árboles](graficas/n_arboles_cancer.png)

| árboles | 1 | 3 | 10 | 30 | 100 | 300 |
|---------|---|---|----|----|-----|-----|
| exactitud test (cáncer) | 0.908 | 0.951 | 0.979 | 0.979 | 0.979 | 0.986 |
| exactitud OOB  (cáncer) | 0.895 | 0.916 | 0.919 | 0.944 | 0.946 | 0.951 |

Un bosque de un solo árbol es *peor* que un árbol normal (ve menos datos y menos
características), pero con ~10-30 árboles ya supera claramente al árbol solo (0.937). A
partir de ahí la curva se aplana: **añadir árboles no produce sobreajuste**, solo cuesta más
tiempo. (Para la curva se entrena un único bosque de 300 árboles y se evalúan sus primeros k
árboles.)

### Árbol vs bagging vs random forest con 10 particiones

Un solo train/test puede tener suerte. `comparar` repite todo con 10 particiones distintas
(50 árboles por bosque; el día 4 se añadieron también los modelos de boosting, ver más
abajo):

| Conjunto | Un árbol | Bagging | Random forest |
|----------|----------|---------|---------------|
| cáncer (exactitud) | 0.920 ± 0.023 | 0.949 ± 0.025 | **0.957 ± 0.019** |
| lunas (exactitud)  | 0.887 ± 0.041 | 0.905 ± 0.027 | **0.911 ± 0.027** |
| diabetes (R²)      | −0.172 ± 0.120 | 0.427 ± 0.080 | **0.443 ± 0.065** |

![comparación](graficas/comparar_diabetes.png)

El bosque gana al árbol solo en el 100 % de las particiones en cáncer y diabetes (80 % en
lunas, que solo tiene 2 características y deja poco margen al truco de `m`). Fíjate también
en la **desviación**: los ensembles no solo aciertan más, sino que dependen menos de la
partición. El salto grande lo da el bagging; el subconjunto de características añade un
poco más.

La frontera del bosque en las lunas es mucho más suave que la de un árbol sin límite (test
0.93 frente a 0.83):

![frontera bosque](graficas/frontera_lunas_bosque.png)

### Importancia por permutación

La importancia por reducción de impureza se mide en entrenamiento. La **importancia por
permutación** se mide en **test**: se desordena una columna (se rompe su relación con `y`
sin cambiar su distribución) y se mira cuánto empeora la puntuación. Si no empeora, el
modelo no la necesita. Sirve para cualquier modelo que tenga `puntuar`.

![permutación diabetes](graficas/permutacion_diabetes.png)

En diabetes, permutar `s5` hace caer el R² en 0.156 y `bmi` en 0.101, mientras que `age` y
`s1` no empeoran nada (incluso mejoran un pelo por azar), aunque la impureza les daba un
6 % a cada una: el bosque las usaba para memorizar el entrenamiento. En cáncer
(`graficas/permutacion_cancer.png`) casi todas las caídas son pequeñas porque muchas medidas
están **correlacionadas** (radio, perímetro y área miden casi lo mismo): si desordenas una,
el bosque tira de su "gemela". Es la gran limitación de este método.

### Predicción vectorizada

Con 100 árboles y una malla de 22 500 puntos para dibujar una frontera, bajar ejemplo a
ejemplo con un bucle de Python sería lentísimo. Ahora el árbol se "aplana" en arrays
(característica, umbral, hijo izquierdo, hijo derecho, valor) y **todos los ejemplos bajan
un nivel a la vez**: el bucle da tantas vueltas como profundidad tiene el árbol, no tantas
como ejemplos. Un test comprueba que da exactamente lo mismo que el recorrido de uno en uno.

## Boosting: árboles pequeños en serie

Bagging entrena árboles **grandes** (poco sesgo, mucha varianza) en paralelo y los
promedia para bajar la varianza. Boosting hace lo contrario: entrena árboles **pequeños**
(mucho sesgo, poca varianza) **uno detrás de otro**, y cada uno se fija en lo que los
anteriores hacen mal, para bajar el sesgo.

### Gradient boosting

Para regresión con error cuadrático la idea cabe en cuatro líneas:

```
F0(x) = media de y
repetir M veces:
    r = y - F(x)                  # residuos: lo que todavía falta por explicar
    h = árbol de profundidad 3 ajustado a r
    F(x) = F(x) + tasa · h(x)     # un pasito en esa dirección
```

Los residuos son el gradiente (cambiado de signo) del error cuadrático, así que esto es
**descenso por gradiente, pero en vez de mover pesos se van sumando funciones**. Para
clasificación binaria `F(x)` es una puntuación (log-odds), `p = sigmoide(F)`, cada árbol se
ajusta a `y − p` (el gradiente de la log-loss) y el valor de cada hoja se recalcula con un
paso de Newton: `Σ(y − p) / Σ p(1 − p)`.

**Comprobación:** con los mismos cortes, el resultado es **idéntico a scikit-learn**: en
`seno` la diferencia máxima de predicción es 8.9·10⁻¹⁶ y en `circulos` las probabilidades
coinciden hasta 4·10⁻¹⁶ (hay un test para cada uno). En conjuntos con muchas variables
(cáncer, diabetes) algún empate entre cortes se rompe distinto y los números se separan un
poco.

Así se va formando la predicción en `seno` (`boosting --datos seno`): el primer árbol
apenas hace nada (tasa 0.1), con 20 ya tiene la forma del seno, y con 200 empieza a
perseguir el ruido.

![etapas](graficas/boosting_etapas_seno.png)

En cáncer (200 árboles de profundidad 3, tasa 0.1):

| iteración | 1 | 10 | 50 | 100 | 200 |
|-----------|---|----|----|-----|-----|
| log-loss train | 0.578 | 0.222 | 0.018 | 0.003 | 0.0001 |
| exactitud test | 0.627 | 0.944 | 0.958 | 0.979 | 0.979 |

| Modelo (cáncer) | train | test |
|-----------------|-------|------|
| un árbol sin límite | 1.000 | 0.937 |
| random forest (100) | 1.000 | 0.979 |
| **gradient boosting (200)** | 1.000 | **0.979** |
| scikit-learn GradientBoosting | 1.000 | 0.986 |

![boosting cáncer](graficas/boosting_cancer.png)

### ¿Cuántos árboles? Tasa de aprendizaje y parada temprana

A diferencia del random forest, **el boosting sí sobreajusta si se añaden demasiados
árboles**: cada uno ajusta lo que queda, y al final lo que queda es ruido. En `seno` el R²
de test sube hasta 0.808 en la iteración 23 y baja a 0.737 en la 200; en diabetes, de
0.463 (iteración 27) a 0.386.

La **tasa de aprendizaje** controla el tamaño de cada paso (`tasas --datos diabetes`, R²
en test):

| tasa | iter. 10 | iter. 100 | final (300) | mejor | en la iteración |
|------|----------|-----------|-------------|-------|-----------------|
| 1.0  | 0.144 | −0.017 | −0.021 | 0.368 | 1 |
| 0.3  | 0.450 | 0.363 | 0.328 | 0.459 | 6 |
| 0.1  | 0.416 | 0.428 | 0.354 | 0.463 | 27 |
| 0.03 | 0.211 | 0.474 | 0.451 | **0.478** | 118 |

![tasas](graficas/tasas_diabetes.png)

Tasa alta: aprende muy rápido y se pasa enseguida. Tasa baja: necesita muchos más árboles
pero llega más lejos y la curva es más plana (es menos grave pasarse). Es el clásico
compromiso tiempo ↔ calidad.

Elegir la iteración mirando el test es hacer trampa. Lo correcto es la **parada temprana**
(`--parada 0.2`): se aparta un 20 % del entrenamiento como validación, se vigila la
**pérdida** en validación (la exactitud va a saltos y empata mucho) y se para cuando lleva
`--paciencia` iteraciones sin mejorar, quedándose con los árboles hasta la mejor:

| Conjunto | sin parada (200 árboles) | con parada temprana |
|----------|--------------------------|---------------------|
| seno (R² test) | 0.737 | **0.791** (61 árboles) |
| diabetes (R² test, paciencia 20) | 0.386 | **0.429** (18 árboles) |

También está `--submuestra 0.5` (**boosting estocástico**): cada árbol ve solo la mitad de
los datos, lo que añade algo de azar y suele generalizar mejor (lunas: 0.890 → 0.920).

### AdaBoost con tocones

AdaBoost (variante SAMME, multiclase) usa **tocones**: árboles de una sola pregunta. Todos
los ejemplos empiezan con el mismo peso; después de cada tocón, **los que ha fallado pesan
más**, así el siguiente se concentra en ellos. Cada tocón vota con fuerza
`alfa = log((1 − err) / err) + log(K − 1)`: cuanto menos se equivoca, más pesa su voto.
El tocón está hecho a mano para minimizar el **error ponderado** (con `cumsum` de los pesos
de cada clase, igual que el árbol grande).

Los primeros tocones en cáncer (`adaboost --datos cancer`):

```
1. ¿worst_concave_points <= 0.142? sí → benigno, no → maligno   error pond. 0.080  alfa 2.447
2. ¿worst_radius <= 16.3? sí → benigno, no → maligno            error pond. 0.135  alfa 1.855
3. ¿worst_texture <= 23.4? sí → benigno, no → maligno           error pond. 0.177  alfa 1.533
```

| Exactitud test | un tocón | árbol de profundidad 3 | AdaBoost (200 tocones) | scikit-learn |
|----------------|----------|------------------------|------------------------|--------------|
| lunas  | 0.850 | 0.840 | **0.900** | 0.890 |
| cáncer | 0.901 | 0.930 | **0.986** | 0.972 |

Doscientas preguntas sueltas, cada una casi inútil, acaban ganando a un árbol de 8 hojas.
En el gráfico, el tamaño de cada punto es su **peso final**: AdaBoost se obsesiona con los
puntos de la zona donde las lunas se mezclan (los 5 más difíciles acumulan el 15 % del
peso; empezaron con el 1.7 %). Eso también es su debilidad: con etiquetas erróneas
(ruido) les dedica demasiado esfuerzo.

![pesos AdaBoost](graficas/pesos_adaboost_lunas.png)

Una limitación curiosa que se ve en la demo web: con el ejemplo **XOR** AdaBoost con
tocones se queda en ~0.74 de exactitud en entrenamiento. Una suma de tocones es una suma de
funciones de **una sola variable**, y el XOR depende de la *combinación* de x e y. Los
árboles de profundidad ≥ 2 (bosque, gradient boosting) sí capturan esa interacción.

### Los cinco modelos con 10 particiones

`comparar` con 10 particiones (bosques de 50 árboles; boosting con 100 iteraciones):

| Conjunto | Un árbol | Bagging | Random forest | Gradient boosting | AdaBoost |
|----------|----------|---------|---------------|-------------------|----------|
| cáncer (exactitud) | 0.920 ± 0.023 | 0.949 ± 0.025 | 0.957 ± 0.019 | 0.956 ± 0.022 | **0.970 ± 0.015** |
| lunas (exactitud)  | 0.887 ± 0.041 | 0.905 ± 0.027 | **0.911 ± 0.027** | 0.908 ± 0.032 | 0.907 ± 0.029 |
| diabetes (R²)      | −0.172 ± 0.120 | 0.427 ± 0.080 | **0.443 ± 0.065** | 0.406 ± 0.088 | — |

![comparación cáncer](graficas/comparar_cancer.png)

No hay un ganador universal: en cáncer gana AdaBoost, en lunas y diabetes el random forest
(el gradient boosting sin ajustar, con 100 iteraciones fijas, sobreajusta un poco en
diabetes). Todos los ensembles ganan con claridad al árbol solo. En la práctica el random
forest es el que menos ajuste necesita y el gradient boosting bien ajustado (tasa,
profundidad, parada temprana) suele ser el más preciso en datos tabulares.

## Demo web

```bash
python web/servidor.py            # y abre http://localhost:8000
```

Haz clic para poner puntos de la clase elegida (A, B o C), clic derecho para borrar, o
carga un ejemplo (lunas, círculos, XOR, espiral). Elige el modelo (un árbol, random
forest, gradient boosting o AdaBoost) y sus parámetros: el servidor entrena con el código
del proyecto y devuelve la clase predicha en una rejilla de 70×70; el fondo se pinta más
intenso cuanto más seguro está el modelo. Debajo se muestra el árbol en texto, el error OOB
del bosque, la log-loss del boosting o los primeros tocones de AdaBoost. Solo usa
`http.server` de la librería estándar, y valida todo lo que recibe (número de puntos,
coordenadas, clases, límites de los parámetros).

## Estructura

```
arboles/
  criterios.py   Gini, entropía, error y ganancia (vectorizados)
  arbol.py       Nodo, mejor corte (clasificación y regresión), clase base con poda,
                 importancias, JSON, subconjunto aleatorio de características y
                 predicción vectorizada; ArbolClasificacion, ArbolRegresion, cargar_arbol
  bosque.py      bootstrap, bagging y random forest (clasificación y regresión),
                 error OOB, curva por nº de árboles, importancia por permutación
  boosting.py    gradient boosting (regresión y clasificación binaria, paso de Newton,
                 submuestra, parada temprana), tocón ponderado y AdaBoost (SAMME)
  validacion.py  k-fold, validación cruzada, búsqueda en rejilla y elección de alfa
  datos.py       conjuntos de datos y partición train/test estratificada
  metricas.py    exactitud, matriz de confusión, precisión/recall/F1, MSE/MAE/R²
  graficas.py    fronteras, escalones, curvas de profundidad, poda y nº de árboles,
                 importancias, comparación por semillas, curvas de boosting y pesos
main.py          CLI (16 subcomandos)
web/
  servidor.py    demo web con http.server (API /api/entrenar y /api/ejemplo)
  index.html     canvas para dibujar puntos y ver la frontera
tests/           pytest
graficas/        PNG generados por la CLI
```

## Qué se aprende

1. **Cómo aprende un árbol**: buscar en cada nodo la pregunta que más reduce la impureza
   (Gini, entropía o varianza) y repetir de forma recursiva; y cómo hacerlo rápido con
   `cumsum` en vez de bucles.
2. **Sobreajuste y su control**: un árbol sin límites memoriza el entrenamiento. Se frena
   con profundidad máxima, mínimo de muestras por hoja o poda por coste-complejidad, y los
   hiperparámetros se eligen con **validación cruzada**, nunca mirando el test.
3. **Bagging y random forest reducen la varianza**: promediar muchos árboles distintos
   (bootstrap + subconjunto de características) estabiliza el modelo, no sobreajusta al
   añadir árboles y regala una estimación del error (OOB).
4. **Boosting reduce el sesgo**: sumar árboles pequeños que corrigen los errores de los
   anteriores es descenso por gradiente en el espacio de funciones. Aquí sí hay que vigilar
   cuántos árboles usar: tasa de aprendizaje y parada temprana con validación.
5. **Interpretar un modelo**: el camino de una predicción, la importancia por impureza
   (sesgada hacia lo que sirve para memorizar) frente a la importancia por permutación en
   test, y los límites de cada modelo (correlación entre variables, XOR con tocones).
