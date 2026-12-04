"""Experimentos: comparar varios agentes/estrategias con varias semillas.

Un solo entrenamiento puede salir bien o mal por suerte. Para comparar en serio
se repite con varias semillas y se da la media ± la desviación típica.
"""

import numpy as np

from .agentes import crear_agente
from .entorno import Cuadricula
from .entrenamiento import entrenar, evaluar, jugar_episodio
from .exploracion import crear_exploracion


def configuraciones(agentes, exploraciones):
    """Todas las combinaciones (agente, exploración) con una etiqueta legible."""
    varias = len(exploraciones) > 1
    return [(f"{a}+{e}" if varias else a, a, e) for a in agentes for e in exploraciones]


def ejecutar_una(mapa, agente, exploracion, semilla, episodios, alfa=0.5, gamma=0.95,
                 resbalar=0.0, epsilon=0.1, temperatura=5.0, decaimiento=0.99):
    """Entrena y evalúa una configuración con una semilla."""
    entorno = Cuadricula(mapa, prob_resbalar=resbalar, semilla=semilla)
    estrategia = crear_exploracion(exploracion, epsilon=epsilon, episodios=episodios,
                                   temperatura=temperatura, decaimiento=decaimiento)
    ag = crear_agente(agente, entorno.n_estados, entorno.n_acciones, alfa=alfa, gamma=gamma,
                      exploracion=estrategia, semilla=semilla)
    historial = entrenar(entorno, ag, episodios)
    evaluacion = evaluar(entorno, ag, 1 if resbalar == 0 else 100)
    return entorno, ag, historial, evaluacion


def comparar(mapa, agentes, exploraciones, semillas, episodios, **hiper):
    """Devuelve {etiqueta: resultados} con métricas por semilla y un agente de ejemplo.

    Métricas:
    - online: recompensa media durante TODO el entrenamiento (explorando). Mide
      cuánto "sufre" el agente mientras aprende.
    - final: recompensa y éxito en los últimos 100 episodios de entrenamiento.
    - greedy: recompensa, éxito y pasos jugando sin explorar al terminar.
    """
    resultados = {}
    for etiqueta, agente, exploracion in configuraciones(agentes, exploraciones):
        filas = []
        curvas = []
        ejemplo = None
        for semilla in semillas:
            entorno, ag, hist, ev = ejecutar_una(mapa, agente, exploracion, semilla,
                                                 episodios, **hiper)
            if ejemplo is None:
                ejemplo = (entorno, ag)
            ultimos = slice(-min(100, episodios), None)
            filas.append([
                hist["recompensa"].mean(),
                hist["recompensa"][ultimos].mean(),
                hist["exito"][ultimos].mean(),
                ev["recompensa_media"],
                ev["tasa_exito"],
                ev["pasos_medios"],
            ])
            curvas.append(hist["recompensa"])
        resultados[etiqueta] = {
            "metricas": np.array(filas),
            "curvas": np.array(curvas),
            "ejemplo": ejemplo,
        }
    return resultados


COLUMNAS = ["online", "final", "éxito final", "greedy", "éxito greedy", "pasos greedy"]


def resumen(resultados):
    """{etiqueta: (medias, desviaciones)} por columna de COLUMNAS."""
    return {k: (v["metricas"].mean(axis=0), v["metricas"].std(axis=0))
            for k, v in resultados.items()}


def recorrido_greedy(entorno, agente):
    """Camino que sigue el agente sin explorar (para dibujarlo)."""
    *_, recorrido = jugar_episodio(entorno, agente, explorar=False, aprender=False)
    return recorrido
