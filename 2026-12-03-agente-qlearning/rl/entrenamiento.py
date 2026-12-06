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
    """Longitud del camino más corto desde la salida hasta una G evitando trampas
    (búsqueda en anchura). Busca sobre ESTADOS, no sobre casillas: así también
    sirve para el mapa de la llave, donde pasar dos veces por la misma casilla
    (antes y después de coger la llave) son estados distintos."""
    from collections import deque
    inicio = entorno.a_estado(entorno.inicio)
    visitados = {inicio}
    cola = deque([(inicio, 0)])
    while cola:
        estado, d = cola.popleft()
        tipo = entorno.casilla(entorno.a_posicion(estado))
        if tipo == "G":
            return d
        if tipo == "T":
            continue
        for a in range(entorno.n_acciones):
            nuevo, _, _ = entorno.transicion(estado, a)
            if nuevo not in visitados:
                visitados.add(nuevo)
                cola.append((nuevo, d + 1))
    return None


def estados_alcanzables(entorno):
    """Conjunto de estados a los que se puede llegar desde la salida. En el mapa de
    la llave, p. ej., "detrás de la puerta sin llave" no se alcanza nunca."""
    inicio = entorno.a_estado(entorno.inicio)
    vistos, pila = {inicio}, [inicio]
    while pila:
        estado = pila.pop()
        if entorno.casilla(entorno.a_posicion(estado)) in "GT":
            continue
        for a in range(entorno.n_acciones):
            nuevo, _, _ = entorno.transicion(estado, a)
            if nuevo not in vistos:
                vistos.add(nuevo)
                pila.append(nuevo)
    return vistos
