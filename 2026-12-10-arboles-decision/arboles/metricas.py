"""Métricas de clasificación calculadas a mano."""

import numpy as np


def exactitud(y_real, y_pred):
    """Proporción de aciertos (accuracy)."""
    y_real, y_pred = np.asarray(y_real), np.asarray(y_pred)
    return float(np.mean(y_real == y_pred))


def matriz_confusion(y_real, y_pred, n_clases):
    """M[i, j] = ejemplos de la clase real i que se predijeron como j."""
    m = np.zeros((n_clases, n_clases), dtype=int)
    for r, p in zip(y_real, y_pred):
        m[int(r), int(p)] += 1
    return m


def informe_por_clase(m):
    """Precisión, exhaustividad (recall) y F1 de cada clase a partir de la matriz.

    - precisión: de los que dije que eran clase c, ¿cuántos lo eran?
    - exhaustividad: de los que eran clase c, ¿cuántos encontré?
    - F1: media armónica de las dos.
    """
    filas = []
    for c in range(len(m)):
        vp = m[c, c]
        pred = m[:, c].sum()
        real = m[c, :].sum()
        precision = vp / pred if pred else 0.0
        recall = vp / real if real else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        filas.append({"precision": float(precision), "recall": float(recall),
                      "f1": float(f1), "soporte": int(real)})
    return filas


def texto_confusion(m, clases):
    ancho = max(8, max(len(c) for c in clases) + 1)
    cab = "real \\ pred".ljust(ancho + 2) + "".join(c[:ancho].rjust(ancho) for c in clases)
    lineas = [cab]
    for i, c in enumerate(clases):
        lineas.append(c[:ancho].ljust(ancho + 2) + "".join(str(v).rjust(ancho) for v in m[i]))
    return "\n".join(lineas)


# ---------- regresión ----------
def mse(y_real, y_pred):
    """Error cuadrático medio: penaliza mucho los errores grandes."""
    y_real, y_pred = np.asarray(y_real, float), np.asarray(y_pred, float)
    return float(np.mean((y_real - y_pred) ** 2))


def mae(y_real, y_pred):
    """Error absoluto medio: cuánto se equivoca de media, en las unidades de y."""
    y_real, y_pred = np.asarray(y_real, float), np.asarray(y_pred, float)
    return float(np.mean(np.abs(y_real - y_pred)))


def r2(y_real, y_pred):
    """R² = 1 - SSE/SST. 1 es perfecto; 0 es lo mismo que predecir siempre la media;
    puede ser negativo si el modelo es peor que eso."""
    y_real, y_pred = np.asarray(y_real, float), np.asarray(y_pred, float)
    sst = np.sum((y_real - y_real.mean()) ** 2)
    return float(1 - np.sum((y_real - y_pred) ** 2) / sst) if sst > 0 else 0.0
