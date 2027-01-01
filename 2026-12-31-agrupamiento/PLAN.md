# PLAN — agrupamiento

## Descripción

Proyecto de inteligencia artificial: **aprendizaje no supervisado desde cero** en Python.
Hasta ahora todos los proyectos de IA del repo eran *supervisados*: el modelo aprendía de
ejemplos con la respuesta correcta (este SMS es spam, este dígito es un 7). Aquí no hay
respuesta: el algoritmo recibe solo los datos y tiene que **descubrir estructura** por sí
mismo, ya sea agrupando puntos parecidos (agrupamiento o *clustering*) o encontrando unas
pocas direcciones que resumen muchos rasgos (reducción de dimensionalidad).

Se implementa todo a mano con numpy y se comprueba contra scikit-learn:

- k-means (Lloyd, k-means++, varios inicios) y cómo elegir k (codo, silueta).
- PCA con la SVD: varianza explicada, compresión y reconstrucción de dígitos.
- Mezclas gaussianas con el algoritmo EM, DBSCAN y agrupamiento jerárquico.
- Aplicaciones: cuantización de color de una imagen, detección de anomalías y una demo web.

Como los conjuntos de prueba sí traen etiquetas (iris, vino, dígitos, datos sintéticos), se
pueden usar *solo para evaluar* (ARI, NMI, pureza) y ver cuándo cada método acierta y cuándo no.

Subida de nivel respecto a proyectos anteriores: optimización sin respuesta correcta,
mínimos locales, álgebra lineal (SVD, covarianzas) y el algoritmo EM.

Bloque B (jueves-domingo): 4 días, 4 hitos.

## Tecnologías

- Python 3
- numpy (algoritmos y métricas)
- scikit-learn (solo para cargar iris, vino y dígitos y para comprobar resultados)
- matplotlib (gráficas en PNG)
- pytest (tests)
- `http.server` de la librería estándar (demo web del último día)

## Hitos

- [x] **Día 1 (jue 2026-12-31)** — Estructura base y k-means: conjuntos de datos sintéticos
  (manchas, rejilla de 15 manchas, nubes alargadas, lunas, círculos) y reales (iris, vino,
  dígitos), estandarizador, k-means con Lloyd, inicio aleatorio y k-means++, varios inicios,
  grupos vacíos; métricas internas (inercia, silueta) y externas (ARI, NMI, pureza) hechas a
  mano e iguales a scikit-learn; barrido de k con codo automático y silueta; comparación
  aleatorio vs k-means++; CLI con 6 subcomandos, 7 gráficas y 44 tests.
- [x] **Día 2 (vie 2027-01-01)** — PCA desde cero con la SVD: varianza explicada y
  acumulada, proyección a 2D de vino y dígitos, compresión y reconstrucción de dígitos con
  pocas componentes (error frente a nº de componentes), blanqueo, comparación con
  scikit-learn; k-means después de PCA (¿mejora o empeora?) y k-means mini-batch.
  Hecho: PCA idéntica a scikit-learn (también el signo y el blanqueo), elegir componentes
  por número o por fracción de varianza, pesos de los rasgos, compresión de dígitos con
  tamaño y error, componentes como imágenes, k-means tras PCA (dígitos 0,663 → 0,672 con
  20 componentes; vino 0,897 → 0,935 con blanqueo), mini-batch con inicio sobre una
  muestra (90× más rápido con 300 000 puntos, +0,07 % de inercia), 5 subcomandos, 7
  gráficas y 32 tests nuevos (76 en total).
- [ ] **Día 3 (sáb 2027-01-02)** — Más allá de k-means: mezclas gaussianas con EM
  (covarianzas completas y diagonales, log-verosimilitud, BIC para elegir k, asignación
  suave), DBSCAN (núcleo, frontera y ruido) y agrupamiento jerárquico aglomerativo (enlace
  simple, completo, medio y Ward) con dendrograma; comparación de todos en manchas,
  alargadas, lunas y círculos.
- [ ] **Día 4 (dom 2027-01-03)** — Aplicaciones y pulido: cuantización de color de una
  imagen generada por código con k-means, detección de anomalías con GMM, demo web con
  `http.server` (dibujar puntos y ver k-means paso a paso, GMM y DBSCAN), más tests,
  README final con métricas reales y "qué se aprende".
