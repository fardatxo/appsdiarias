# PLAN — recomendador-peliculas

## Descripción

Proyecto de inteligencia artificial: un **sistema de recomendación de películas desde cero**
con numpy. A partir de las notas que los usuarios han puesto a algunas películas, predice la
nota que pondrían a las que no han visto y recomienda las mejores. Es la idea que hay detrás
de las recomendaciones de plataformas de vídeo, música o tiendas.

Subida de nivel respecto a los proyectos anteriores: aquí no hay una tabla de
características, sino una matriz casi vacía que hay que completar; los modelos **aprenden
ellos solos** los rasgos de usuarios y películas (factores latentes), y no basta con medir
el error: hay que evaluar si la *lista* recomendada es buena.

Datos: 600 usuarios y 200 películas inventados, generados por código con semilla fija. Como
los generamos nosotros, conocemos también el mejor error posible.

Bloque B (jueves-domingo): 4 días, 4 hitos.

## Tecnologías

- Python 3
- numpy (todos los modelos y métricas)
- matplotlib (gráficas en PNG)
- pytest (tests)
- `http.server` de la librería estándar (demo web del último día)

## Hitos

- [x] **Día 1 (jue 2026-12-17)** — Estructura base y filtrado colaborativo por vecinos:
  generador de datos (gustos ocultos, sesgos, cola larga) con error mínimo conocido;
  partición train/test por usuario; RMSE y MAE; modelos de referencia (media global, media
  de la película, sesgos regularizados); k-NN entre usuarios y entre películas con
  similitud coseno, Pearson y sobre residuos, encogimiento y freno; recomendaciones
  explicadas ("porque viste..."), películas similares y recomendación a un usuario nuevo
  sin reentrenar; CLI `datos` / `peliculas` / `evaluar` / `curva` / `recomendar` /
  `similares` / `nuevo`; 3 gráficas; 32 tests y README inicial.
- [x] **Día 2 (vie 2026-12-18)** — Factorización de matrices: rasgos latentes aprendidos
  con descenso de gradiente estocástico (SGD) y con mínimos cuadrados alternos (ALS),
  regularización, parada temprana y reentreno con todo el train, elección del número de
  factores con validación, curvas de aprendizaje, guardar/cargar el modelo en `.npz`,
  usuario nuevo sin reentrenar (*fold-in*) y explicación exacta de cada nota con ALS; mapa
  2D de películas con t-SNE propio (el PCA no separaba los géneros); comandos `factores` /
  `aprendizaje` / `entrenar` / `mapa` y opciones `--modelo` y `--cargar`; 34 tests nuevos.
  RMSE en test: 0,973 (vecinos) → 0,939 (ALS).
- [x] **Día 3 (sáb 2026-12-19)** — Evaluar la lista, no solo la nota: precisión@k,
  recall@k, NDCG@k, AUC, cobertura, diversidad, popularidad y nota real (la conocemos por ser
  datos inventados); más populares y azar como referencia; BPR (ordenar con datos implícitos:
  visto / no visto) con parada temprana; comparación de 10 modelos con 5 particiones y dos
  máximos posibles; comandos `ranking`, `gusto` y `mezcla`; 3 gráficas y 20 tests nuevos.
  Extra: modelo mezcla de popularidad y ALS, el que más acierta en lo que gusta
  (NDCG 0,193 → 0,228), y experimento de cuándo BPR gana a los más populares.
- [x] **Día 4 (dom 2026-12-20)** — Arranque en frío y cierre: modelo por contenido (géneros)
  e híbrido (ALS cuya regularización tira hacia lo que sugieren los géneros); experimento
  `frio` con películas y usuarios de 0 a 20 notas; comando `estreno` para películas sin notas;
  demo web (`web`) para puntuar y ver cómo cambian las recomendaciones, con motivos y perfil
  de gustos; 32 tests nuevos (118 en total) y README completo. RMSE en test: 0,939 (ALS) →
  0,887 (híbrido).
