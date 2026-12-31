"""Métricas para evaluar un agrupamiento.

Internas (no necesitan la respuesta, se pueden usar con datos reales sin etiquetas):
  - inercia: cuánto se alejan los puntos de su centro (menos es mejor, pero siempre
    baja al subir k, así que no sirve sola para elegir k).
  - silueta: para cada punto, a = distancia media a los de su grupo, b = distancia
    media al grupo vecino más cercano; s = (b - a) / max(a, b). Va de -1 a 1:
    cerca de 1 = bien agrupado, 0 = en la frontera, negativo = probablemente mal.

Externas (comparan con las etiquetas reales, solo para evaluar):
  - pureza: fracción de puntos que coinciden con la clase mayoritaria de su grupo.
  - ARI (índice de Rand ajustado): ¿cuántos PARES de puntos se tratan igual (juntos o
    separados) en ambas particiones?, corregido para que el azar dé 0. Vale 1 si
    coinciden exactamente (con cualquier numeración de grupos).
  - NMI (información mutua normalizada): cuánta información da un agrupamiento sobre el otro.
"""

import numpy as np


def contingencia(a, b):
    """Tabla con cuántos puntos tienen la etiqueta i en `a` y la j en `b`."""
    _, ia = np.unique(a, return_inverse=True)
    _, ib = np.unique(b, return_inverse=True)
    tabla = np.zeros((ia.max() + 1, ib.max() + 1), dtype=np.int64)
    np.add.at(tabla, (ia, ib), 1)
    return tabla


def _pares(n):
    return n * (n - 1) / 2


def ari(reales, predichas):
    tabla = contingencia(reales, predichas)
    n = tabla.sum()
    suma_celdas = _pares(tabla).sum()
    suma_filas = _pares(tabla.sum(1)).sum()
    suma_cols = _pares(tabla.sum(0)).sum()
    esperado = suma_filas * suma_cols / _pares(n)
    maximo = (suma_filas + suma_cols) / 2
    if maximo == esperado:  # ambas particiones triviales (todo en un grupo, o todo separado)
        return 1.0
    return float((suma_celdas - esperado) / (maximo - esperado))


def _entropia(conteos):
    p = conteos[conteos > 0] / conteos.sum()
    return float(-(p * np.log(p)).sum())


def nmi(reales, predichas):
    """Información mutua normalizada con la media aritmética de las entropías."""
    tabla = contingencia(reales, predichas)
    n = tabla.sum()
    pij = tabla / n
    pi, pj = pij.sum(1, keepdims=True), pij.sum(0, keepdims=True)
    nz = pij > 0
    im = float((pij[nz] * np.log(pij[nz] / (pi @ pj)[nz])).sum())
    h = (_entropia(tabla.sum(1)) + _entropia(tabla.sum(0))) / 2
    return 1.0 if h == 0 else im / h


def pureza(reales, predichas):
    tabla = contingencia(reales, predichas)
    return float(tabla.max(0).sum() / tabla.sum())


def siluetas(X, etiquetas):
    """Silueta de cada punto (vector). Los puntos solos en su grupo valen 0."""
    X = np.asarray(X, dtype=float)
    grupos = np.unique(etiquetas)
    if len(grupos) < 2:
        raise ValueError("la silueta necesita al menos 2 grupos")
    # Distancias euclídeas entre todos los pares (n×n): vale para unos miles de puntos.
    d2 = (X ** 2).sum(1)[:, None] - 2 * X @ X.T + (X ** 2).sum(1)[None, :]
    D = np.sqrt(np.maximum(d2, 0))
    n = len(X)
    medias = np.zeros((n, len(grupos)))
    tamanos = np.zeros(len(grupos))
    for j, g in enumerate(grupos):
        m = etiquetas == g
        tamanos[j] = m.sum()
        medias[:, j] = D[:, m].sum(1)
    propio = np.searchsorted(grupos, etiquetas)
    tam_propio = tamanos[propio]
    # a: media a los OTROS de su grupo (sin contarse a sí mismo).
    a = medias[np.arange(n), propio] / np.maximum(tam_propio - 1, 1)
    medias = medias / tamanos
    medias[np.arange(n), propio] = np.inf
    b = medias.min(1)
    s = (b - a) / np.maximum(a, b)
    s[tam_propio == 1] = 0.0
    return np.nan_to_num(s)


def silueta(X, etiquetas):
    return float(siluetas(X, etiquetas).mean())


def resumen(X, etiquetas, reales=None, inercia=None):
    """Diccionario con todas las métricas que se puedan calcular."""
    r = {"grupos": int(len(np.unique(etiquetas)))}
    if inercia is not None:
        r["inercia"] = inercia
    if r["grupos"] >= 2:
        r["silueta"] = silueta(X, etiquetas)
    if reales is not None:
        r["ari"] = ari(reales, etiquetas)
        r["nmi"] = nmi(reales, etiquetas)
        r["pureza"] = pureza(reales, etiquetas)
    return r
