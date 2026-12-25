"""Experimentos: comparar modelos por perplejidad y medir la calidad del texto generado."""

import numpy as np

from .corpus import corpus_gramatica
from .generar import generar
from .gramatica import es_gramatical
from .ngramas import NGramas
from .suavizado import MODELOS

# Todos los suavizados que se pueden pedir por nombre
TODOS = ("mle", "laplace", "addk") + tuple(MODELOS)
COMPARADOS = ("addk",) + tuple(MODELOS)

K_CANDIDATOS = (1.0, 0.3, 0.1, 0.03, 0.01, 0.003, 0.001, 0.0003)


def elegir_k(n, train, val, candidatos=K_CANDIDATOS):
    """El k de add-k con menor perplejidad en validación (nunca se mira el test)."""
    resultados = [(NGramas(n, "addk", k).entrenar(train).perplejidad(val), k)
                  for k in candidatos]
    return min(resultados)[1], resultados


def crear_modelo(n, suavizado, train, val, k=None, minimo=1):
    """Entrena un modelo por nombre. Lo que haya que ajustar se ajusta en validación:
    el k de add-k y los pesos λ del interpolado."""
    if suavizado == "addk":
        if k is None:
            k, _ = elegir_k(n, train, val)
        return NGramas(n, "addk", k, minimo).entrenar(train)
    if suavizado in ("mle", "laplace"):
        return NGramas(n, suavizado, minimo=minimo).entrenar(train)
    if suavizado == "interpolado":
        return MODELOS[suavizado](n, minimo=minimo).entrenar(train, val)
    if suavizado in MODELOS:
        return MODELOS[suavizado](n, minimo=minimo).entrenar(train)
    raise ValueError(f"Suavizado desconocido: {suavizado!r}. Opciones: {', '.join(TODOS)}")


def comparar_suavizados(corpus, ns=(1, 2, 3, 4, 5), suavizados=COMPARADOS, minimo=1,
                        parte="test"):
    """Perplejidad de cada suavizado para cada n: [{'n': 3, 'addk': 5.7, 'kn': 4.9...}]."""
    evaluar_en = getattr(corpus, parte)
    filas = []
    for n in ns:
        fila = {"n": n}
        for nombre in suavizados:
            modelo = crear_modelo(n, nombre, corpus.train, corpus.val, minimo=minimo)
            fila[nombre] = modelo.perplejidad(evaluar_en)
            if nombre == "interpolado":
                fila["lambdas"] = modelo.lambdas.round(3).tolist()
        filas.append(fila)
    return filas


def tabla_perplejidad(corpus, ns=(1, 2, 3, 4, 5), parte="test"):
    """Perplejidad de MLE, Laplace y add-k (con k elegido en validación) para cada n."""
    evaluar_en = getattr(corpus, parte)
    filas = []
    for n in ns:
        k, _ = elegir_k(n, corpus.train, corpus.val)
        fila = {"n": n, "k": k}
        for nombre, modelo in (("mle", NGramas(n, "mle")),
                               ("laplace", NGramas(n, "laplace")),
                               ("addk", NGramas(n, "addk", k))):
            modelo.entrenar(corpus.train)
            fila[nombre] = modelo.perplejidad(evaluar_en)
            if nombre == "mle":
                fila["ceros"] = modelo.ceros(evaluar_en)
        filas.append(fila)
    return filas


def curva_datos(tamanos=(250, 500, 1000, 2000, 5000, 10000, 20000), ns=(2, 3, 4),
                semilla=0):
    """Perplejidad en test según cuántas frases de entrenamiento hay (gramática)."""
    curvas = {n: [] for n in ns}
    for tam in tamanos:
        corpus = corpus_gramatica(n_train=tam, semilla=semilla)
        for n in ns:
            k, _ = elegir_k(n, corpus.train, corpus.val)
            curvas[n].append(NGramas(n, "addk", k).entrenar(corpus.train)
                             .perplejidad(corpus.test))
    return list(tamanos), curvas


def calidad_generacion(modelo, train, cuantas=500, semilla=0, temperatura=1.0):
    """Genera frases y mide qué parte es gramatical y qué parte es copia literal del train.

    Lo ideal es mucho gramatical y poco copiado: que el modelo haya aprendido las reglas
    y no se limite a repetir frases que ya ha visto.
    """
    rng = np.random.default_rng(semilla)
    vistas = {tuple(f) for f in train}
    frases = [generar(modelo, rng, temperatura=temperatura) for _ in range(cuantas)]
    gramaticales = [f for f in frases if es_gramatical(f)]
    nuevas = [f for f in gramaticales if tuple(f) not in vistas]
    return {
        "gramaticales": len(gramaticales) / cuantas,
        "copiadas": sum(tuple(f) in vistas for f in frases) / cuantas,
        "nuevas_y_correctas": len(nuevas) / cuantas,
        "distintas": len({tuple(f) for f in frases}) / cuantas,
        "ejemplos": frases[:5],
    }


def tabla_calidad(corpus, ns=(1, 2, 3, 4, 5), cuantas=500, semilla=0, suavizado="addk"):
    filas = []
    for n in ns:
        modelo = crear_modelo(n, suavizado, corpus.train, corpus.val)
        fila = calidad_generacion(modelo, corpus.train, cuantas, semilla)
        fila["n"] = n
        filas.append(fila)
    return filas
