"""Experimentos del día 2: k-means después de PCA y k-means mini-batch frente al normal."""

import time

import numpy as np

from .kmeans import KMeans, KMeansMiniBatch
from .metricas import ari
from .pca import PCA


def kmeans_tras_pca(X, reales, k, qs, semilla=0, blanquear=False):
    """Para cada nº de componentes q: reducir con PCA, agrupar con k-means y medir.
    q = None significa sin reducir (los datos tal cual)."""
    filas = []
    for q in qs:
        if q is None:
            Z, varianza = X, 1.0
        else:
            pca = PCA(q, blanquear=blanquear).ajustar(X)
            Z, varianza = pca.transformar(X), float(pca.ratio_varianza_.sum())
        t0 = time.perf_counter()
        m = KMeans(k, semilla=semilla).ajustar(Z)
        filas.append({"q": q if q is not None else X.shape[1], "reducido": q is not None,
                      "varianza": varianza, "ari": ari(reales, m.etiquetas_),
                      "segundos": time.perf_counter() - t0})
    return filas


def _medir(modelo, X):
    t0 = time.perf_counter()
    modelo.ajustar(X)
    return time.perf_counter() - t0


def comparar_minibatch(generador, tamanos, k, semilla=0):
    """Tiempo e inercia de k-means normal y mini-batch con cada tamaño de datos.
    `generador(n, semilla)` devuelve un objeto Datos."""
    filas = []
    for n in tamanos:
        d = generador(n, semilla)
        normal = KMeans(k, n_inicios=10, semilla=semilla)
        mini = KMeansMiniBatch(k, semilla=semilla)
        t_normal, t_mini = _medir(normal, d.X), _medir(mini, d.X)
        filas.append({"n": n, "t_normal": t_normal, "t_mini": t_mini,
                      "inercia_normal": normal.inercia_, "inercia_mini": mini.inercia_,
                      "exceso": mini.inercia_ / normal.inercia_ - 1,
                      "ari_normal": ari(d.y, normal.etiquetas_),
                      "ari_mini": ari(d.y, mini.etiquetas_)})
    return filas


def covarianza(X):
    """Matriz de covarianza (para comprobar el blanqueo: debe salir la identidad)."""
    Xc = X - X.mean(0)
    return Xc.T @ Xc / (len(X) - 1)


def correlacion_maxima(Z):
    """Mayor |correlación| entre dos columnas distintas. Tras PCA debe ser ~0."""
    c = np.corrcoef(Z, rowvar=False)
    np.fill_diagonal(c, 0)
    return float(np.abs(c).max())
