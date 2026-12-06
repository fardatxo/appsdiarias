"""Experimentos: comparar varios agentes/estrategias con varias semillas.

Un solo entrenamiento puede salir bien o mal por suerte. Para comparar en serio
se repite con varias semillas y se da la media ± la desviación típica.
"""

import numpy as np

from .agentes import crear_agente
from .llave import crear_entorno
from .entrenamiento import entrenar, evaluar, jugar_episodio
from .exploracion import crear_exploracion


def configuraciones(agentes, exploraciones):
    """Todas las combinaciones (agente, exploración) con una etiqueta legible."""
    varias = len(exploraciones) > 1
    return [(f"{a}+{e}" if varias else a, a, e) for a in agentes for e in exploraciones]


def ejecutar_una(mapa, agente, exploracion, semilla, episodios, alfa=0.5, gamma=0.95,
                 resbalar=0.0, epsilon=0.1, temperatura=5.0, decaimiento=0.99):
    """Entrena y evalúa una configuración con una semilla."""
    entorno = crear_entorno(mapa, prob_resbalar=resbalar, semilla=semilla)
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


# --- barrido de hiperparámetros (día 3) -----------------------------------
PARAMETROS_BARRIDO = ("alfa", "gamma")
COLUMNAS_BARRIDO = ["online", "éxito final", "éxito greedy", "acierto", "error Q"]


def barrido(mapa, parametro, valores, semillas, episodios, agente="q-learning",
            exploracion="exponencial", **hiper):
    """Entrena con cada valor de `parametro` (alfa o gamma) y varias semillas.

    Además de la recompensa, compara la Q aprendida con la Q* óptima calculada por
    iteración de valores CON EL MISMO gamma (si cambia gamma, cambia el problema y
    también su solución óptima).

    Devuelve {valor: matriz (semillas × COLUMNAS_BARRIDO)}.
    """
    from .planificacion import comparar_con_optimo, iteracion_valores

    if parametro not in PARAMETROS_BARRIDO:
        raise ValueError(f"Solo se puede barrer: {', '.join(PARAMETROS_BARRIDO)}")
    resultados = {}
    for valor in valores:
        config = dict(hiper, **{parametro: valor})
        entorno_modelo = crear_entorno(mapa, prob_resbalar=config.get("resbalar", 0.0))
        q_optima = iteracion_valores(entorno_modelo, gamma=config.get("gamma", 0.95))["q"]
        filas = []
        for semilla in semillas:
            entorno, ag, hist, ev = ejecutar_una(mapa, agente, exploracion, semilla,
                                                 episodios, **config)
            cmp = comparar_con_optimo(entorno, ag.q, q_optima)
            ultimos = slice(-min(100, episodios), None)
            filas.append([hist["recompensa"].mean(), hist["exito"][ultimos].mean(),
                          ev["tasa_exito"], cmp["acierto"], cmp["error_q"]])
        resultados[valor] = np.array(filas)
    return resultados


# --- sesgo de sobreestimación (día 4) -------------------------------------
COLUMNAS_SESGO = ["V(salida)", "sesgo V(salida)", "sesgo medio Q", "error Q", "acierto",
                  "éxito greedy"]


def sesgo(mapa, agentes, semillas, episodios, resbalar=0.2, gamma=0.95, **hiper):
    """Compara lo que cada agente CREE que vale cada estado con lo que vale de verdad.

    El valor verdadero Q* sale de iteración de valores. El sesgo es la media de
    (Q aprendida − Q*) CON signo: si es positivo, el agente sobreestima. Con
    suelo resbaladizo las recompensas son ruidosas y ahí se ve el sesgo del max
    de Q-learning frente a Double Q-learning.

    Devuelve (v_optimo_salida, {agente: matriz semillas × COLUMNAS_SESGO}).
    """
    from .llave import crear_entorno
    from .planificacion import comparar_con_optimo, estados_activos, iteracion_valores

    modelo_entorno = crear_entorno(mapa, prob_resbalar=resbalar)
    q_optima = iteracion_valores(modelo_entorno, gamma=gamma)["q"]
    activos = estados_activos(modelo_entorno)
    salida = modelo_entorno.a_estado(modelo_entorno.inicio)
    v_optimo = float(q_optima[salida].max())
    resultados = {}
    for agente in agentes:
        filas = []
        for semilla in semillas:
            entorno, ag, _, ev = ejecutar_una(mapa, agente, "exponencial", semilla, episodios,
                                              resbalar=resbalar, gamma=gamma, **hiper)
            q = ag.q
            cmp = comparar_con_optimo(entorno, q, q_optima)
            v = float(q[salida].max())
            filas.append([v, v - v_optimo, float((q[activos] - q_optima[activos]).mean()),
                          cmp["error_q"], cmp["acierto"], ev["tasa_exito"]])
        resultados[agente] = np.array(filas)
    return v_optimo, resultados
