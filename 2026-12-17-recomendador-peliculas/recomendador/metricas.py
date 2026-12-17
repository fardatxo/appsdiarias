"""Métricas de error al predecir notas."""

import numpy as np


def rmse(reales, predichas):
    """Raíz del error cuadrático medio: en "estrellas", castiga más los fallos grandes."""
    return float(np.sqrt(np.mean((np.asarray(reales) - np.asarray(predichas)) ** 2)))


def mae(reales, predichas):
    """Error absoluto medio: de media, a cuántas estrellas nos quedamos."""
    return float(np.mean(np.abs(np.asarray(reales) - np.asarray(predichas))))


def evaluar(modelo, valoraciones):
    """RMSE y MAE de un modelo entrenado sobre unas valoraciones apartadas."""
    predichas = modelo.predecir(valoraciones.usuarios, valoraciones.peliculas)
    return {"rmse": rmse(valoraciones.notas, predichas),
            "mae": mae(valoraciones.notas, predichas)}
