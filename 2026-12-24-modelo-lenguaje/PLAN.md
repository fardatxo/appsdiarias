# PLAN — modelo-lenguaje

## Descripción

Proyecto de inteligencia artificial: un **mini modelo de lenguaje desde cero** en Python.
Un modelo de lenguaje responde a una sola pregunta: *dado un trozo de texto, ¿qué viene
después?* Con eso se puede autocompletar, puntuar frases y generar texto. Es la misma idea
que hay debajo de los grandes modelos de lenguaje, pero a escala de juguete para poder
entender cada pieza.

Se empieza por lo más sencillo (contar n-gramas) y se sube de nivel hasta una pequeña red
neuronal con *embeddings* hecha con numpy.

Dos corpus:

- **Gramática de juguete**: frases generadas por código con concordancia de género y número
  y oraciones de relativo ("los gatos negros que duermen en el parque comen pan"). Como la
  fuente es nuestra, sabemos la probabilidad exacta de cada frase: tenemos la **perplejidad
  mínima posible** y podemos comprobar si una frase inventada es **gramatical**.
- **Los README del propio repo** (~95 KB de prosa en español), a nivel de palabras o de
  caracteres: texto real, sin respuesta conocida.

Subida de nivel respecto a proyectos anteriores: modelos de secuencias (cadenas de Markov),
probabilidades condicionadas, suavizado, perplejidad como métrica y, al final, una red que
aprende representaciones de las palabras.

Bloque B (jueves-domingo): 4 días, 4 hitos.

## Tecnologías

- Python 3
- numpy (modelos, red neuronal y métricas)
- matplotlib (gráficas en PNG)
- pytest (tests)
- `http.server` de la librería estándar (demo web del último día)

## Hitos

- [x] **Día 1 (jue 2026-12-24)** — Estructura base y n-gramas con suavizado sencillo:
  gramática de juguete con probabilidad exacta de cada frase y reconocedor (¿es gramatical?
  ¿con qué probabilidad?); corpus de los README del repo; tokenización a palabras y
  caracteres; partición train/val/test; vocabulario con `<unk>`; n-gramas con MLE, Laplace y
  add-k (k elegido en validación); perplejidad y proporción de ceros; generación con
  temperatura y top-k; calidad del texto generado (gramatical, copiado, nuevo); CLI
  `corpus` / `evaluar` / `generar` / `siguiente` / `calidad` / `graficas`; 4 gráficas;
  43 tests y README inicial.
- [x] **Día 2 (vie 2026-12-25)** — Suavizado de verdad: interpolación lineal con pesos λ
  aprendidos por EM en validación, *backoff* con descuento absoluto (estilo Katz),
  descuento absoluto interpolado y Kneser-Ney interpolado (cuentas de continuación, D de
  Ney); comparación en los dos corpus y frente a la fuente real (gramática: add-k 5,75 →
  KN 4,98; caracteres: 6,40 → 4,51); con n=5 KN genera 79,6 % de frases gramaticales
  frente al 25 % de add-k; la trampa de `<unk>` y la opción `--minimo`; guardar y cargar
  modelos en JSON (`guardar`, `--cargar`); CLI `comparar`; 3 gráficas nuevas; 52 tests nuevos.
- [ ] **Día 3 (sáb 2026-12-26)** — Modelo neuronal (estilo Bengio 2003) con numpy:
  *embeddings* + capa oculta + softmax, entrenado con backpropagation y Adam en
  mini-lotes, parada temprana con validación; comparación de perplejidad con Kneser-Ney;
  mapa 2D de los embeddings (las palabras parecidas quedan cerca); prueba de concordancia
  a larga distancia (pares mínimos "comen"/"come" tras una relativa); tests.
- [ ] **Día 4 (dom 2026-12-27)** — Demo web con `http.server` (autocompletar mientras se
  escribe, generar con temperatura y ver la probabilidad de cada palabra), búsqueda en haz
  (*beam search*) para la frase más probable, pulido, más tests y README final.
