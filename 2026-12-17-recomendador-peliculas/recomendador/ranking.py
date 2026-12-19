"""Métricas de la LISTA recomendada: ¿lo bueno sale arriba?, ¿es variada?, ¿es lo de siempre?

El RMSE juzga todas las notas por igual, pero el usuario solo ve las k primeras películas.
Aquí se ordenan todas las que no ha visto en train y se mira qué hay al principio.
"""

import numpy as np

from .datos import GENEROS


def listas(puntuaciones, vistas, k):
    """Las k películas no vistas con más puntuación de cada usuario (matriz usuario × k)."""
    if not 1 <= k <= puntuaciones.shape[1]:
        raise ValueError(f"k debe estar entre 1 y {puntuaciones.shape[1]}")
    if (~vistas).sum(axis=1).min() < k:
        raise ValueError(f"Hay usuarios a los que les quedan menos de {k} películas por ver")
    candidatas = np.where(vistas, -np.inf, puntuaciones)
    return np.argsort(-candidatas, axis=1, kind="stable")[:, :k]


def matriz_relevantes(apartadas, nota_minima=1):
    """Máscara usuario × película de los aciertos posibles: vistas en test con esa nota o más."""
    relevantes = np.zeros((apartadas.n_usuarios, apartadas.n_peliculas), dtype=bool)
    filas = apartadas.notas >= nota_minima
    relevantes[apartadas.usuarios[filas], apartadas.peliculas[filas]] = True
    return relevantes


# --- Acierto: cada función devuelve un valor POR USUARIO (nan si no tiene relevantes) ---

def _sobre(numerador, denominador):
    return np.divide(numerador, denominador, out=np.full(len(numerador), np.nan),
                     where=denominador > 0)


def precision(top, relevantes):
    """De las k recomendadas, qué parte era un acierto."""
    aciertos = np.take_along_axis(relevantes, top, axis=1).mean(axis=1)
    return np.where(relevantes.any(axis=1), aciertos, np.nan)


def recall(top, relevantes):
    """De todos los aciertos posibles, qué parte está entre las k recomendadas."""
    aciertos = np.take_along_axis(relevantes, top, axis=1).sum(axis=1).astype(float)
    return _sobre(aciertos, relevantes.sum(axis=1))


def ndcg(top, relevantes):
    """Como la precisión, pero acertar en el puesto 1 vale más que en el 10.

    El acierto del puesto p vale 1/log2(p+1). Se divide por lo que sacaría la lista
    perfecta, así que 1 = todos los aciertos arriba del todo.
    """
    descuento = 1 / np.log2(np.arange(top.shape[1]) + 2)
    logrado = np.take_along_axis(relevantes, top, axis=1) @ descuento
    posibles = np.minimum(relevantes.sum(axis=1), top.shape[1])
    ideal = np.concatenate([[0], np.cumsum(descuento)])[posibles]
    return _sobre(logrado, ideal)


def auc(puntuaciones, vistas, relevantes):
    """Probabilidad de puntuar más un acierto que otra película cualquiera no vista.

    0,5 = al azar; 1 = todos los aciertos por delante. Los empates cuentan la mitad. Mira la
    lista entera, no solo el principio, y es justo lo que BPR intenta mejorar.
    """
    resultado = np.full(len(puntuaciones), np.nan)
    for u, s in enumerate(puntuaciones):
        buenas = s[relevantes[u]][:, None]
        otras = s[~vistas[u] & ~relevantes[u]][None, :]
        if buenas.size and otras.size:
            resultado[u] = ((buenas > otras) + 0.5 * (buenas == otras)).mean()
    return resultado


# --- Más allá del acierto ---

def cobertura(top, n_peliculas):
    """Parte del catálogo que se recomienda a alguien."""
    return len(np.unique(top)) / n_peliculas


def matriz_generos(peliculas):
    G = np.zeros((len(peliculas), len(GENEROS)))
    for p in peliculas:
        G[p.id, [GENEROS.index(g) for g in p.generos]] = 1
    return G


def diversidad(top, generos):
    """Media de 1 - similitud de género (coseno) entre las parejas de cada lista."""
    k = top.shape[1]
    if k < 2:
        return 0.0
    G = generos / np.linalg.norm(generos, axis=1, keepdims=True)
    elegidas = G[top]
    S = elegidas @ elegidas.transpose(0, 2, 1)
    parejas = ~np.eye(k, dtype=bool)
    return float(1 - S[:, parejas].mean())


def popularidad(top, vistas):
    """Qué parte de los usuarios ha visto ya, de media, cada película recomendada."""
    return float(vistas.mean(axis=0)[top].mean())


def evaluar_lista(modelo, apartadas, k=10, nota_minima=1, peliculas=None, esperada=None):
    """Todas las métricas de un modelo ya entrenado, en un diccionario.

    `esperada` es la nota media real de cada usuario y película. Solo se conoce porque los
    datos son inventados, y permite saber si lo recomendado gustaría de verdad.
    """
    top = listas(modelo.puntuaciones, modelo.M, k)
    relevantes = matriz_relevantes(apartadas, nota_minima)
    if not relevantes.any():
        raise ValueError("Ningún usuario tiene películas relevantes apartadas")
    resultado = {
        "precision": float(np.nanmean(precision(top, relevantes))),
        "recall": float(np.nanmean(recall(top, relevantes))),
        "ndcg": float(np.nanmean(ndcg(top, relevantes))),
        "auc": float(np.nanmean(auc(modelo.puntuaciones, modelo.M, relevantes))),
        "cobertura": cobertura(top, modelo.M.shape[1]),
        "popularidad": popularidad(top, modelo.M),
    }
    if peliculas is not None:
        resultado["diversidad"] = diversidad(top, matriz_generos(peliculas))
    if esperada is not None:
        resultado["nota_real"] = float(np.take_along_axis(esperada, top, axis=1).mean())
    return resultado
