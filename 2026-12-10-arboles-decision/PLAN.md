# PLAN — arboles-decision

## Descripción

Proyecto de inteligencia artificial: **árboles de decisión y bosques desde cero**. Un árbol
de decisión aprende una serie de preguntas sencillas ("¿la longitud del pétalo es menor que
2.45?") que, encadenadas, clasifican un ejemplo. Es uno de los modelos más fáciles de
entender y la base de algunos de los más potentes en datos tabulares (random forest,
gradient boosting). Aquí se implementan a mano con numpy, se miden con train/test y se
comparan con scikit-learn.

Subida de nivel respecto a los proyectos anteriores (k-NN, red neuronal, spam, Q-learning):
algoritmos recursivos, sobreajuste y su control (poda), y **ensembles** (muchos modelos
débiles que juntos son fuertes).

Datos: iris, vino y cáncer de mama (incluidos en scikit-learn), lunas y círculos generados
por código, y un conjunto de regresión. Nada de descargas. Semillas fijas.

Bloque B (jueves-domingo): 4 días, 4 hitos.

## Tecnologías

- Python 3
- numpy (el árbol, la búsqueda de cortes vectorizada, las métricas)
- scikit-learn (solo para cargar datos y como referencia de comparación)
- matplotlib (fronteras de decisión y curvas en PNG)
- pytest (tests)
- `http.server` de la librería estándar (demo web del último día)

## Hitos

- [x] **Día 1 (jue 2026-12-10)** — Estructura base y primer árbol: criterios de impureza
  (Gini, entropía, error de clasificación) y ganancia; búsqueda del mejor corte
  vectorizada con `cumsum`; árbol de clasificación CART recursivo con profundidad máxima,
  mínimo de muestras por división y por hoja y ganancia mínima; `predecir`,
  `predecir_proba`, camino de decisión explicado y árbol dibujado en texto; 5 conjuntos de
  datos y partición train/test estratificada propia; métricas (exactitud, matriz de
  confusión, precisión, recall, F1); CLI `datos` / `entrenar` / `mostrar` / `predecir` /
  `curva` / `frontera`; comparación con scikit-learn; gráficas de sobreajuste y fronteras;
  21 tests y README inicial.
- [x] **Día 2 (vie 2026-12-11)** — Regresión y control del sobreajuste: árbol de
  **regresión** (error cuadrático, predicción = media de la hoja; idéntico a scikit-learn)
  con dos conjuntos nuevos (diabetes de scikit-learn y una curva seno con ruido) y métricas
  MSE/MAE/R²; código común en una clase base; **validación cruzada k-fold** propia
  (estratificada) y búsqueda de hiperparámetros en rejilla; **poda por coste-complejidad**
  (alfa efectivo, eslabón más débil, ruta idéntica a `cost_complexity_pruning_path`, alfa
  elegido por validación y regla de 1 error estándar); **importancia de variables** por
  reducción de impureza; guardar/cargar el árbol en JSON; CLI `importancia` / `validar` /
  `podar`, `--guardar` y `--modelo`; gráficas de escalones, poda e importancias; 21 tests
  nuevos (42 en total).
- [x] **Día 3 (sáb 2026-12-12)** — Ensembles por bagging: **bootstrap**, árboles con
  subconjunto aleatorio de características (`max_caracteristicas`: sqrt, log2, entero o
  fracción; sigue buscando si las elegidas son constantes), **random forest** de
  clasificación y regresión con voto suave/media (y votos y dispersión por ejemplo), error
  **out-of-bag** (OOB) sin conjunto de validación, importancia por permutación, curva de
  test y OOB según el número de árboles y comparación árbol solo vs bagging vs bosque con 10
  semillas; extra: **predicción vectorizada** (todos los ejemplos bajan un nivel a la vez);
  CLI `bosque` / `arboles` / `comparar` / `permutacion`; 38 tests nuevos (80 en total).
- [x] **Día 4 (dom 2026-12-13)** — Boosting, demo y cierre: **gradient boosting** para
  regresión y clasificación binaria (árboles pequeños que corrigen los residuos, paso de
  Newton en las hojas, tasa de aprendizaje; idéntico a scikit-learn en seno y círculos),
  **AdaBoost** (SAMME, multiclase) con tocones que minimizan el error ponderado, curva de
  error según iteraciones; extras: **parada temprana** con validación y paciencia,
  **boosting estocástico** (`submuestra`), comando `tasas` y boosting en `comparar`; demo
  web con `http.server` para entrenar sobre puntos que se dibujan con el ratón y ver la
  frontera de cada modelo; 31 tests nuevos (111 en total) y README completo.
