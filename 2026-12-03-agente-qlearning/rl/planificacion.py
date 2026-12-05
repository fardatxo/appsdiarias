"""Programación dinámica: la solución "de libro" cuando SÍ conocemos el entorno.

Q-learning y SARSA aprenden sin saber cómo funciona el mundo (model-free): solo
ven (s, a, r, s'). Pero en nuestra cuadrícula podemos escribir el **modelo**
completo: para cada estado y acción, a qué estados se puede llegar, con qué
probabilidad y qué recompensa da. Con el modelo se puede calcular la solución
óptima exacta sin jugar ni un solo episodio:

- **Iteración de valores**: aplicar una y otra vez la ecuación de optimalidad de
  Bellman  V(s) <- max_a sum_s' P(s'|s,a) [r + gamma V(s')]  hasta que no cambie.
- **Iteración de política**: empezar con una política cualquiera y alternar
  (1) evaluarla exactamente (un sistema de ecuaciones lineales) y
  (2) mejorarla eligiendo en cada estado la mejor acción según esa evaluación,
  hasta que la política ya no cambie.

Las dos llegan a la misma Q* óptima. Sirve de "regla" para medir lo bien que
han aprendido los agentes que no conocen el modelo.

Nota: aquí no existe el límite de pasos del entorno (horizonte infinito con
descuento), por eso gamma tiene que ser menor que 1.
"""

import numpy as np

from .entorno import Cuadricula


def modelo(entorno: Cuadricula):
    """Modelo del entorno: modelo[s][a] = lista de (prob, s', recompensa, terminal).

    Con suelo resbaladizo (p) la acción elegida sale con prob 1 - p y cada una
    de las dos perpendiculares con p / 2, igual que en Cuadricula.paso().
    Los estados terminales y los muros no tienen transiciones (lista vacía).
    """
    p = entorno.prob_resbalar
    recompensas = entorno.recompensas
    tabla = []
    for s in range(entorno.n_estados):
        filas_s = []
        if entorno.es_terminal(s) or entorno.es_muro(s):
            tabla.append([[] for _ in range(entorno.n_acciones)])
            continue
        pos = entorno.a_posicion(s)
        for a in range(entorno.n_acciones):
            # Acciones reales posibles con su probabilidad.
            reales = [(a, 1.0 - p)]
            if p > 0:
                reales += [((a + 1) % 4, p / 2), ((a + 3) % 4, p / 2)]
            acumulado = {}
            for real, prob in reales:
                destino = entorno.a_estado(entorno.destino(pos, real))
                acumulado[destino] = acumulado.get(destino, 0.0) + prob
            transiciones = []
            for destino, prob in acumulado.items():
                tipo = entorno.casilla(entorno.a_posicion(destino))
                if tipo == "G":
                    r, fin = recompensas["meta"], True
                elif tipo == "T":
                    r, fin = recompensas["trampa"], True
                else:
                    r, fin = recompensas["paso"], False
                transiciones.append((prob, destino, r, fin))
            filas_s.append(transiciones)
        tabla.append(filas_s)
    return tabla


def _comprobar_gamma(gamma):
    if not 0 <= gamma < 1:
        raise ValueError("Para programación dinámica gamma debe estar en [0, 1)")


def q_desde_v(entorno, mod, v, gamma):
    """Q(s,a) = sum_s' P(s'|s,a) [r + gamma V(s')] (sin futuro si s' es terminal)."""
    q = np.zeros((entorno.n_estados, entorno.n_acciones))
    for s, acciones in enumerate(mod):
        for a, transiciones in enumerate(acciones):
            q[s, a] = sum(prob * (r + (0.0 if fin else gamma * v[s2]))
                          for prob, s2, r, fin in transiciones)
    return q


def estados_activos(entorno):
    """Estados donde el agente decide algo: ni muros ni terminales."""
    return np.array([s for s in range(entorno.n_estados)
                     if not entorno.es_terminal(s) and not entorno.es_muro(s)])


def iteracion_valores(entorno, gamma=0.95, theta=1e-8, max_iter=10_000):
    """Iteración de valores. Devuelve dict con v, q, politica, iteraciones e historial
    de deltas (el mayor cambio de V en cada barrido, para ver cómo converge)."""
    _comprobar_gamma(gamma)
    mod = modelo(entorno)
    activos = estados_activos(entorno)
    v = np.zeros(entorno.n_estados)
    deltas = []
    for iteracion in range(1, max_iter + 1):
        q = q_desde_v(entorno, mod, v, gamma)
        nuevo = np.zeros_like(v)
        nuevo[activos] = q[activos].max(axis=1)
        delta = float(np.max(np.abs(nuevo - v)))
        deltas.append(delta)
        v = nuevo
        if delta < theta:
            break
    q = q_desde_v(entorno, mod, v, gamma)
    return {"v": v, "q": q, "politica": np.argmax(q, axis=1),
            "iteraciones": iteracion, "deltas": deltas}


def evaluar_politica(entorno, mod, politica, gamma):
    """Evaluación EXACTA de una política determinista: resuelve el sistema lineal
        V = R_pi + gamma P_pi V   =>   (I - gamma P_pi) V = R_pi
    donde R_pi es la recompensa esperada de un paso y P_pi la matriz de transición
    hacia estados no terminales."""
    n = entorno.n_estados
    p_pi = np.zeros((n, n))
    r_pi = np.zeros(n)
    for s in estados_activos(entorno):
        for prob, s2, r, fin in mod[s][int(politica[s])]:
            r_pi[s] += prob * r
            if not fin:
                p_pi[s, s2] += prob
    return np.linalg.solve(np.eye(n) - gamma * p_pi, r_pi)


def iteracion_politica(entorno, gamma=0.95, max_iter=1000, politica_inicial=None):
    """Iteración de política. Devuelve dict con v, q, politica, iteraciones y
    cuántos estados cambiaron de acción en cada mejora."""
    _comprobar_gamma(gamma)
    mod = modelo(entorno)
    activos = estados_activos(entorno)
    politica = (np.zeros(entorno.n_estados, dtype=int) if politica_inicial is None
                else np.array(politica_inicial, dtype=int))
    cambios = []
    for iteracion in range(1, max_iter + 1):
        v = evaluar_politica(entorno, mod, politica, gamma)
        q = q_desde_v(entorno, mod, v, gamma)
        nueva = politica.copy()
        for s in activos:
            # Solo se cambia si hay una acción ESTRICTAMENTE mejor (evita bucles por empates).
            mejor = int(np.argmax(q[s]))
            if q[s, mejor] > q[s, politica[s]] + 1e-9:
                nueva[s] = mejor
        n_cambios = int(np.sum(nueva != politica))
        cambios.append(n_cambios)
        politica = nueva
        if n_cambios == 0:
            break
    return {"v": v, "q": q, "politica": politica, "iteraciones": iteracion,
            "cambios": cambios}


def acciones_optimas(q_optima, tolerancia=1e-6):
    """Matriz booleana: True si la acción es óptima en ese estado (puede haber empates,
    p. ej. varios caminos igual de cortos)."""
    return q_optima >= q_optima.max(axis=1, keepdims=True) - tolerancia


def comparar_con_optimo(entorno, q_aprendida, q_optima, recorrido=None):
    """Compara una tabla Q aprendida con la óptima.

    - acierto: % de estados activos donde la mejor acción aprendida es una de las óptimas.
    - acierto_camino: lo mismo pero solo en las casillas del recorrido indicado (el
      camino que de verdad sigue el agente), que es donde más ha practicado.
    - error_q: error absoluto medio |Q - Q*| sobre todos los pares (s, a) activos.
    - error_v_inicio: diferencia entre V(salida) aprendido y el óptimo.
    """
    activos = estados_activos(entorno)
    optimas = acciones_optimas(q_optima)
    elegidas = np.argmax(q_aprendida, axis=1)
    bien = optimas[np.arange(entorno.n_estados), elegidas]
    resultado = {
        "acierto": float(bien[activos].mean()),
        "error_q": float(np.abs(q_aprendida[activos] - q_optima[activos]).mean()),
        "error_v_inicio": float(q_aprendida[entorno.a_estado(entorno.inicio)].max()
                                - q_optima[entorno.a_estado(entorno.inicio)].max()),
    }
    if recorrido:
        en_camino = sorted({entorno.a_estado(p) for p in recorrido} & set(activos.tolist()))
        resultado["acierto_camino"] = float(bien[en_camino].mean()) if en_camino else 1.0
    return resultado
