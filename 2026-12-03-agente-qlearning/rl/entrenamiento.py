"""Bucles de entrenamiento y evaluación, comunes a todos los agentes."""

import numpy as np


def jugar_episodio(entorno, agente, explorar=True, aprender=True):
    """Juega un episodio completo. Devuelve (recompensa_total, pasos, exito, recorrido)."""
    estado = entorno.reiniciar()
    recorrido = [entorno.a_posicion(estado)]
    total, exito = 0.0, False
    while True:
        accion = agente.elegir_accion(estado, explorar=explorar)
        siguiente, recompensa, terminado, truncado = entorno.paso(accion)
        if aprender:
            # Si se trunca por tiempo NO es terminal: el futuro sigue valiendo algo.
            agente.aprender(estado, accion, recompensa, siguiente, terminado)
        total += recompensa
        estado = siguiente
        recorrido.append(entorno.a_posicion(estado))
        if terminado or truncado:
            exito = terminado and entorno.casilla(entorno.a_posicion(estado)) == "G"
            break
    if aprender:
        agente.fin_episodio()
    return total, entorno.pasos, exito, recorrido


def entrenar(entorno, agente, episodios):
    """Entrena durante `episodios` y guarda el historial para las gráficas."""
    historial = {"recompensa": [], "pasos": [], "exito": [], "epsilon": []}
    for _ in range(episodios):
        total, pasos, exito, _ = jugar_episodio(entorno, agente)
        historial["recompensa"].append(total)
        historial["pasos"].append(pasos)
        historial["exito"].append(exito)
        historial["epsilon"].append(getattr(agente, "epsilon", 1.0))
    return {k: np.array(v) for k, v in historial.items()}


def evaluar(entorno, agente, episodios=100):
    """Evalúa sin explorar ni aprender (lo que de verdad ha aprendido el agente)."""
    recompensas, pasos, exitos = [], [], []
    for _ in range(episodios):
        total, n, exito, _ = jugar_episodio(entorno, agente, explorar=False, aprender=False)
        recompensas.append(total)
        pasos.append(n)
        exitos.append(exito)
    return {
        "tasa_exito": float(np.mean(exitos)),
        "recompensa_media": float(np.mean(recompensas)),
        "pasos_medios": float(np.mean(pasos)),
    }


def media_movil(valores, ventana=50):
    """Suaviza una serie para que la curva de aprendizaje se lea mejor."""
    valores = np.asarray(valores, dtype=float)
    if len(valores) < ventana:
        ventana = max(1, len(valores))
    nucleo = np.ones(ventana) / ventana
    return np.convolve(valores, nucleo, mode="valid")


def camino_optimo_bfs(entorno):
    """Longitud del camino más corto de S a una G evitando trampas (búsqueda en anchura).
    Sirve para comprobar que la política aprendida es óptima."""
    from collections import deque
    inicio = entorno.inicio
    visitados = {inicio}
    cola = deque([(inicio, 0)])
    while cola:
        pos, d = cola.popleft()
        if entorno.casilla(pos) == "G":
            return d
        if entorno.casilla(pos) == "T":
            continue
        for a in range(entorno.n_acciones):
            nueva = entorno.destino(pos, a)
            if nueva not in visitados:
                visitados.add(nueva)
                cola.append((nueva, d + 1))
    return None
