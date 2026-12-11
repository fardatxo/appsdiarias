"""Conjuntos de datos (incluidos en scikit-learn o generados) y partición train/test."""

from dataclasses import dataclass

import numpy as np
from sklearn import datasets


@dataclass
class Datos:
    X: np.ndarray
    y: np.ndarray
    nombres: list          # nombre de cada característica
    clases: list           # nombre de cada clase (índice = etiqueta); vacío en regresión
    descripcion: str
    tipo: str = "clasificacion"     # "clasificacion" o "regresion"

    @property
    def es_regresion(self):
        return self.tipo == "regresion"


def _lunas(semilla):
    X, y = datasets.make_moons(n_samples=400, noise=0.28, random_state=semilla)
    return Datos(X, y, ["x1", "x2"], ["luna A", "luna B"],
                 "2 lunas entrelazadas con ruido (2D, ideal para ver fronteras)")


def _circulos(semilla):
    X, y = datasets.make_circles(n_samples=400, noise=0.12, factor=0.5, random_state=semilla)
    return Datos(X, y, ["x1", "x2"], ["fuera", "dentro"],
                 "un círculo dentro de otro (2D): los cortes rectos lo tienen difícil")


def _seno(semilla):
    """Curva seno con ruido: el ejemplo más claro de cómo un árbol de regresión
    aproxima una función con escalones."""
    rng = np.random.default_rng(semilla)
    x = np.sort(rng.uniform(0, 2 * np.pi, 240))
    y = np.sin(x) + rng.normal(0, 0.25, len(x))
    return Datos(x.reshape(-1, 1), y, ["x"], [],
                 "y = sen(x) + ruido (1D, regresión: se ve cada escalón)", "regresion")


def _diabetes(_semilla):
    b = datasets.load_diabetes()
    return Datos(b.data.astype(float), b.target.astype(float), list(b.feature_names), [],
                 "442 pacientes, 10 medidas, progresión de la diabetes al año", "regresion")


def _sklearn(cargador, descripcion, clases=None):
    def cargar(_semilla):
        b = cargador()
        nombres = [str(n).replace(" ", "_").replace("(cm)", "").strip("_") for n in b.feature_names]
        return Datos(b.data.astype(float), b.target, nombres,
                     clases or [str(c) for c in b.target_names], descripcion)
    return cargar


CONJUNTOS = {
    "iris": _sklearn(datasets.load_iris, "150 flores de iris, 4 medidas, 3 especies"),
    "vino": _sklearn(datasets.load_wine, "178 vinos, 13 análisis químicos, 3 bodegas",
                     ["bodega_0", "bodega_1", "bodega_2"]),
    "cancer": _sklearn(datasets.load_breast_cancer,
                       "569 tumores de mama, 30 medidas, maligno/benigno",
                       ["maligno", "benigno"]),
    "lunas": _lunas,
    "circulos": _circulos,
    # regresión
    "seno": _seno,
    "diabetes": _diabetes,
}


def cargar(nombre, semilla=0):
    if nombre not in CONJUNTOS:
        raise ValueError(f"conjunto desconocido: {nombre!r} (opciones: {', '.join(CONJUNTOS)})")
    return CONJUNTOS[nombre](semilla)


def dividir(X, y, proporcion_test=0.25, semilla=0, estratificar=True):
    """Parte los datos en entrenamiento y test.

    Con `estratificar`, cada clase se reparte en la misma proporción en las dos
    partes (así una clase rara no se queda toda en un lado).
    """
    if not 0 < proporcion_test < 1:
        raise ValueError("proporcion_test debe estar entre 0 y 1")
    rng = np.random.default_rng(semilla)
    y = np.asarray(y)
    if y.dtype.kind == "f":
        estratificar = False          # en regresión no hay clases que repartir
    if estratificar:
        test = []
        for c in np.unique(y):
            idx = rng.permutation(np.flatnonzero(y == c))
            n_test = int(round(len(idx) * proporcion_test))
            test.extend(idx[:n_test])
        test = np.array(sorted(test), dtype=int)
    else:
        test = np.sort(rng.permutation(len(y))[: int(round(len(y) * proporcion_test))])
    entreno = np.setdiff1d(np.arange(len(y)), test)
    return X[entreno], X[test], y[entreno], y[test]
