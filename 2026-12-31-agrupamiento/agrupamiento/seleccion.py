"""Experimentos: elegir k y comparar inicializaciones."""

import numpy as np

from .kmeans import KMeans
from .metricas import ari, silueta


def barrido_k(X, ks=range(2, 11), semilla=0, reales=None):
    """Ajusta k-means para cada k y devuelve inercia, silueta (y ARI si hay etiquetas)."""
    filas = []
    for k in ks:
        m = KMeans(k, semilla=semilla).ajustar(X)
        fila = {"k": k, "inercia": m.inercia_, "silueta": silueta(X, m.etiquetas_)}
        if reales is not None:
            fila["ari"] = ari(reales, m.etiquetas_)
        filas.append(fila)
    return filas


def codo(ks, inercias):
    """Método del codo automático: el k cuyo punto (normalizado) queda más lejos de la
    recta que une el primero y el último de la curva de inercia."""
    ks = np.asarray(list(ks), dtype=float)
    y = np.asarray(inercias, dtype=float)
    if len(ks) < 3:
        return int(ks[0])
    xn = (ks - ks[0]) / (ks[-1] - ks[0])
    yn = (y - y[-1]) / (y[0] - y[-1]) if y[0] != y[-1] else np.zeros_like(y)
    # La recta va de (0, 1) a (1, 0): distancia ∝ |x + y - 1|. La curva queda por debajo.
    distancia = 1 - xn - yn
    return int(ks[distancia.argmax()])


def mejor_por_silueta(filas):
    return max(filas, key=lambda f: f["silueta"])["k"]


def comparar_inicios(X, k, repeticiones=30, semilla=0):
    """Una sola ejecución (n_inicios=1) con cada inicialización y muchas semillas:
    muestra lo a menudo que cada una cae en un mal mínimo local."""
    resultados = {}
    for inicio in ("aleatorio", "kmeans++"):
        inercias, iters = [], []
        for r in range(repeticiones):
            m = KMeans(k, inicio=inicio, n_inicios=1, semilla=semilla + r).ajustar(X)
            inercias.append(m.inercia_)
            iters.append(m.n_iter_)
        resultados[inicio] = {"inercias": np.array(inercias), "iteraciones": np.array(iters)}
    mejor = min(v["inercias"].min() for v in resultados.values())
    for v in resultados.values():
        # "Malo" = más de un 1 % por encima de la mejor inercia encontrada.
        v["malos"] = float((v["inercias"] > mejor * 1.01).mean())
        v["mejor_global"] = mejor
    return resultados
