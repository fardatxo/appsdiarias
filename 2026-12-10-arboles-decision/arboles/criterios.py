"""Medidas de impureza: cuánto de "mezclado" está un grupo de ejemplos.

Un nodo puro (todos de la misma clase) tiene impureza 0. El árbol busca
preguntas que separen los datos en grupos lo más puros posible.

Todas las funciones reciben *conteos* de clases (no etiquetas), y aceptan una
matriz de conteos (una fila por candidato) para poder evaluar muchos cortes
a la vez con numpy.
"""

import numpy as np


def _proporciones(conteos):
    """Convierte conteos en proporciones por fila. Filas vacías → todo ceros."""
    conteos = np.asarray(conteos, dtype=float)
    totales = conteos.sum(axis=-1, keepdims=True)
    with np.errstate(invalid="ignore", divide="ignore"):
        p = np.where(totales > 0, conteos / totales, 0.0)
    return p


def gini(conteos):
    """Índice de Gini: probabilidad de equivocarse si etiquetamos al azar
    según las proporciones del nodo. 1 - Σ p_k²"""
    p = _proporciones(conteos)
    vacio = np.sum(p, axis=-1) == 0          # un grupo vacío no tiene impureza
    return np.where(vacio, 0.0, 1.0 - np.sum(p * p, axis=-1))


def entropia(conteos):
    """Entropía de Shannon en bits: -Σ p_k · log2(p_k) (con 0·log 0 = 0)."""
    p = _proporciones(conteos)
    with np.errstate(divide="ignore", invalid="ignore"):
        terminos = np.where(p > 0, p * np.log2(p), 0.0)
    return -np.sum(terminos, axis=-1)


def error_clasificacion(conteos):
    """Error de clasificación: 1 - max(p_k). Más tosco; se usa para comparar."""
    p = _proporciones(conteos)
    vacio = np.sum(p, axis=-1) == 0
    return np.where(vacio, 0.0, 1.0 - np.max(p, axis=-1))


CRITERIOS = {"gini": gini, "entropia": entropia, "error": error_clasificacion}


def ganancia(conteos_padre, conteos_izq, conteos_der, criterio="gini"):
    """Reducción de impureza de un corte (ganancia de información si es entropía).

    ganancia = I(padre) - (n_izq/n)·I(izq) - (n_der/n)·I(der)
    """
    f = CRITERIOS[criterio]
    n_izq = np.sum(conteos_izq, axis=-1)
    n_der = np.sum(conteos_der, axis=-1)
    n = n_izq + n_der
    return f(conteos_padre) - (n_izq / n) * f(conteos_izq) - (n_der / n) * f(conteos_der)
