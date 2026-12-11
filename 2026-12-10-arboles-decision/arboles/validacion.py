"""Validación cruzada k-fold, búsqueda en rejilla y elección del alfa de poda.

¿Por qué? Si eliges los hiperparámetros (profundidad, alfa...) mirando el
conjunto de test, ese test deja de ser "datos nuevos" y el resultado sale
optimista. La validación cruzada elige con los datos de ENTRENAMIENTO:

    1. Se parten en k trozos (folds).
    2. Se entrena k veces, cada vez dejando fuera un trozo para validar.
    3. Se promedia la puntuación de los k trozos.

El test se queda guardado para la medida final.
"""

import itertools

import numpy as np


def indices_kfold(y, k=5, semilla=0, estratificar=True):
    """Devuelve una lista de k pares (índices_entreno, índices_validación).

    Con `estratificar` (solo clasificación) cada clase se reparte entre los
    folds de forma equilibrada.
    """
    y = np.asarray(y)
    n = len(y)
    if not 2 <= k <= n:
        raise ValueError(f"k debe estar entre 2 y el número de ejemplos ({n})")
    rng = np.random.default_rng(semilla)
    fold_de = np.empty(n, dtype=int)
    if estratificar and y.dtype.kind != "f":
        # se baraja cada clase y se reparte en rueda: 0, 1, ..., k-1, 0, 1...
        desplazamiento = 0
        for c in np.unique(y):
            idx = rng.permutation(np.flatnonzero(y == c))
            fold_de[idx] = (np.arange(len(idx)) + desplazamiento) % k
            desplazamiento += len(idx)
    else:
        fold_de[rng.permutation(n)] = np.arange(n) % k
    todos = np.arange(n)
    return [(todos[fold_de != f], todos[fold_de == f]) for f in range(k)]


def validacion_cruzada(fabrica, X, y, k=5, semilla=0):
    """Entrena `fabrica()` en k particiones y devuelve las k puntuaciones de validación.

    `fabrica` es una función sin argumentos que crea un modelo nuevo (con
    `entrenar` y `puntuar`), p. ej. `lambda: ArbolClasificacion(profundidad_max=3)`.
    """
    X, y = np.asarray(X, dtype=float), np.asarray(y)
    puntuaciones = []
    for entreno, valid in indices_kfold(y, k, semilla):
        modelo = fabrica().entrenar(X[entreno], y[entreno])
        puntuaciones.append(modelo.puntuar(X[valid], y[valid]))
    return np.array(puntuaciones)


def busqueda_rejilla(clase, rejilla, X, y, k=5, semilla=0, fijos=None):
    """Prueba todas las combinaciones de `rejilla` con validación cruzada.

    rejilla: dict parámetro → lista de valores, p. ej.
             {"profundidad_max": [2, 4, None], "min_muestras_hoja": [1, 5]}
    Devuelve la lista de resultados ordenada de mejor a peor; cada resultado es
    {"parametros", "media", "desviacion", "puntuaciones"}.
    """
    if not rejilla:
        raise ValueError("la rejilla está vacía")
    fijos = fijos or {}
    nombres = list(rejilla)
    resultados = []
    for valores in itertools.product(*(rejilla[n] for n in nombres)):
        params = dict(zip(nombres, valores))
        p = validacion_cruzada(lambda: clase(**fijos, **params), X, y, k, semilla)
        resultados.append({"parametros": params, "media": float(p.mean()),
                           "desviacion": float(p.std()), "puntuaciones": p})
    # orden estable: en empate gana la combinación que aparece antes en la rejilla
    return sorted(resultados, key=lambda r: -r["media"])


def elegir_alfa(clase, X, y, k=5, semilla=0, parametros=None):
    """Elige el alfa de poda por validación cruzada.

    1. Con TODOS los datos de entrenamiento se calcula la ruta de poda: los alfas
       en los que el árbol cambia de tamaño.
    2. Como candidatos se usa la media geométrica de cada par de alfas
       consecutivos (un valor "en medio" de cada tramo, idea de Breiman), más
       el 0 (árbol completo) y el último alfa (solo la raíz).
    3. Para cada fold se entrena un árbol completo, se poda con cada candidato y
       se puntúa en la parte de validación.

    Devuelve un dict con los candidatos, la media y desviación de cada uno, el
    mejor alfa y el alfa con la "regla de 1 error estándar" (el árbol más
    pequeño cuya puntuación no está más de 1 EE por debajo del mejor).
    """
    X, y = np.asarray(X, dtype=float), np.asarray(y)
    parametros = parametros or {}
    ruta = clase(**parametros).entrenar(X, y).ruta_poda()
    alfas = np.unique([r["alfa"] for r in ruta])
    candidatos = np.sqrt(alfas[:-1] * alfas[1:]) if len(alfas) > 1 else alfas
    # se añaden el 0 (árbol completo) y el último alfa (solo la raíz)
    candidatos = np.concatenate([[0.0], candidatos[candidatos > 0], alfas[-1:]])
    candidatos = np.unique(candidatos)

    puntos = np.zeros((k, len(candidatos)))
    for f, (entreno, valid) in enumerate(indices_kfold(y, k, semilla)):
        completo = clase(**parametros).entrenar(X[entreno], y[entreno])
        for c, alfa in enumerate(candidatos):
            puntos[f, c] = completo.podar(alfa).puntuar(X[valid], y[valid])

    medias, desv = puntos.mean(axis=0), puntos.std(axis=0)
    i_mejor = int(np.argmax(medias))
    error_estandar = desv[i_mejor] / np.sqrt(k)
    # el alfa más grande (árbol más simple) que sigue dentro de 1 EE del mejor
    dentro = np.flatnonzero(medias >= medias[i_mejor] - error_estandar)
    i_1ee = int(dentro.max())
    return {"candidatos": candidatos, "medias": medias, "desviaciones": desv,
            "mejor_alfa": float(candidatos[i_mejor]), "mejor_media": float(medias[i_mejor]),
            "alfa_1ee": float(candidatos[i_1ee]), "media_1ee": float(medias[i_1ee])}
