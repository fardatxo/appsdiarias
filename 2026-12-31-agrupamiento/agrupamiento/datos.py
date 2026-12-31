"""Conjuntos de datos para probar los algoritmos.

- Sintéticos generados por código (sabemos la respuesta "verdadera"):
  manchas gaussianas, manchas alargadas, lunas y círculos concéntricos.
- Reales incluidos en scikit-learn: iris, vino y dígitos 8×8.

Todos devuelven un objeto `Datos` con la matriz X (n muestras × d rasgos), las
etiquetas reales y (solo para evaluar: los algoritmos NO las ven) y los nombres.
"""

from dataclasses import dataclass, field

import numpy as np


@dataclass
class Datos:
    nombre: str
    X: np.ndarray
    y: np.ndarray
    rasgos: list = field(default_factory=list)
    descripcion: str = ""

    @property
    def n_grupos(self):
        return len(np.unique(self.y))


def manchas(n=600, k=4, dispersion=0.8, semilla=0):
    """k nubes gaussianas redondas en 2D con centros separados."""
    rng = np.random.default_rng(semilla)
    angulos = np.linspace(0, 2 * np.pi, k, endpoint=False)
    centros = np.c_[np.cos(angulos), np.sin(angulos)] * 4
    y = np.arange(n) % k
    X = centros[y] + rng.normal(0, dispersion, (n, 2))
    return Datos("manchas", X, y, ["x", "y"], f"{k} manchas gaussianas redondas")


def rejilla(n=750, filas=3, columnas=5, dispersion=0.25, semilla=0):
    """15 manchas pequeñas en rejilla: con tantos grupos, empezar mal es fácil."""
    rng = np.random.default_rng(semilla)
    k = filas * columnas
    centros = np.array([(c * 2.0, f * 2.0) for f in range(filas) for c in range(columnas)])
    y = np.arange(n) % k
    X = centros[y] + rng.normal(0, dispersion, (n, 2))
    return Datos("rejilla", X, y, ["x", "y"], f"{k} manchas pequeñas en rejilla {filas}×{columnas}")


def alargadas(n=600, semilla=0):
    """Tres nubes estiradas en diagonal: k-means sufre porque asume grupos redondos."""
    rng = np.random.default_rng(semilla)
    y = np.arange(n) % 3
    base = rng.normal(0, 1, (n, 2)) * [2.5, 0.35]
    giro = np.array([[np.cos(0.7), -np.sin(0.7)], [np.sin(0.7), np.cos(0.7)]])
    X = base @ giro.T + np.array([[0, 0], [1.5, -2.5], [3, -5]])[y]
    return Datos("alargadas", X, y, ["x", "y"], "3 nubes alargadas en diagonal")


def lunas(n=600, ruido=0.08, semilla=0):
    """Dos medias lunas entrelazadas (forma no convexa)."""
    rng = np.random.default_rng(semilla)
    y = np.arange(n) % 2
    t = rng.uniform(0, np.pi, n)
    X = np.where(y[:, None] == 0,
                 np.c_[np.cos(t), np.sin(t)],
                 np.c_[1 - np.cos(t), 0.5 - np.sin(t)])
    X = X + rng.normal(0, ruido, (n, 2))
    return Datos("lunas", X, y, ["x", "y"], "2 medias lunas entrelazadas")


def circulos(n=600, ruido=0.06, semilla=0):
    """Un anillo dentro de otro: ningún método basado en centros puede separarlos."""
    rng = np.random.default_rng(semilla)
    y = np.arange(n) % 2
    t = rng.uniform(0, 2 * np.pi, n)
    radio = np.where(y == 0, 1.0, 0.45)
    X = np.c_[np.cos(t), np.sin(t)] * radio[:, None] + rng.normal(0, ruido, (n, 2))
    return Datos("circulos", X, y, ["x", "y"], "2 círculos concéntricos")


def _sklearn(cargador, nombre, descripcion):
    d = cargador()
    return Datos(nombre, d.data.astype(float), d.target, list(d.feature_names), descripcion)


def iris():
    from sklearn.datasets import load_iris
    return _sklearn(load_iris, "iris", "150 flores, 4 medidas, 3 especies")


def vino():
    from sklearn.datasets import load_wine
    return _sklearn(load_wine, "vino", "178 vinos, 13 análisis químicos, 3 bodegas")


def digitos():
    from sklearn.datasets import load_digits
    d = load_digits()
    return Datos("digitos", d.data.astype(float), d.target,
                 [f"px{i}" for i in range(64)], "1797 dígitos 8×8 (64 píxeles)")


CONJUNTOS = {
    "manchas": manchas, "rejilla": rejilla, "alargadas": alargadas, "lunas": lunas, "circulos": circulos,
    "iris": iris, "vino": vino, "digitos": digitos,
}


SINTETICOS = ("manchas", "rejilla", "alargadas", "lunas", "circulos")


def cargar(nombre, semilla=0):
    if nombre not in CONJUNTOS:
        raise ValueError(f"conjunto desconocido: {nombre!r}. Opciones: {', '.join(CONJUNTOS)}")
    f = CONJUNTOS[nombre]
    return f(semilla=semilla) if nombre in SINTETICOS else f()


class Estandarizador:
    """Resta la media y divide por la desviación de cada rasgo.

    Imprescindible en k-means: la distancia euclídea mezcla rasgos, y uno medido en
    miles (prolina del vino) aplastaría a otro medido en décimas.
    """

    def ajustar(self, X):
        self.media_ = X.mean(axis=0)
        desv = X.std(axis=0)
        self.desv_ = np.where(desv > 0, desv, 1.0)  # rasgo constante: no dividir por 0
        return self

    def transformar(self, X):
        return (X - self.media_) / self.desv_

    def ajustar_transformar(self, X):
        return self.ajustar(X).transformar(X)
