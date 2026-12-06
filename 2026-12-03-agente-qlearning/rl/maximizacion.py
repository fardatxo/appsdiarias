"""El ejemplo clásico del sesgo de maximización (Sutton y Barto, ejemplo 6.7).

Un mundo diminuto con dos estados que deciden algo:

    fin  <--derecha--  A  --izquierda-->  B  --(cualquier acción)-->  fin
        recompensa 0        recompensa 0       recompensa ~ Normal(-0.1, 1)

- Desde A, "derecha" acaba enseguida con 0.
- "izquierda" lleva a B, y desde B cualquiera de sus acciones acaba con una
  recompensa aleatoria de media -0.1. Ir a la izquierda es, en promedio, PEOR.

Pero B tiene muchas acciones y cada Q[B, b] es una estimación con ruido. El
máximo de muchas estimaciones ruidosas suele salir positivo aunque todas valgan
-0.1 de media, así que Q-learning cree que Q[A, izquierda] > 0 y va a la
izquierda mucho más de lo debido. Double Q-learning corrige ese sesgo.

Para que todos los estados tengan el mismo número de acciones (la tabla Q es
una matriz), en A la acción 0 es "izquierda" y todas las demás son "derecha".
"""

import numpy as np

A, B, FIN = 0, 1, 2
IZQUIERDA = 0


class EntornoMaximizacion:
    n_estados = 3

    def __init__(self, n_acciones=8, media=-0.1, desviacion=1.0, semilla=None):
        if n_acciones < 2:
            raise ValueError("Hacen falta al menos 2 acciones")
        self.n_acciones = n_acciones
        self.media = media
        self.desviacion = desviacion
        self.rng = np.random.default_rng(semilla)
        self.estado = A

    def reiniciar(self):
        self.estado = A
        return A

    def paso(self, accion):
        if self.estado == A:
            if accion == IZQUIERDA:
                self.estado = B
                return B, 0.0, False, False
            self.estado = FIN
            return FIN, 0.0, True, False
        self.estado = FIN
        return FIN, float(self.rng.normal(self.media, self.desviacion)), True, False


def experimento_maximizacion(agentes, repeticiones=200, episodios=300, n_acciones=8,
                             alfa=0.1, epsilon=0.1, semilla=0):
    """% de episodios en los que el agente va a la IZQUIERDA desde A, episodio a
    episodio, promediado sobre muchas repeticiones independientes.

    Devuelve {agente: array(episodios)} y el porcentaje óptimo (el que se tiene
    solo por explorar: epsilon / n_acciones, porque lo ideal es no ir nunca).
    """
    from .agentes import crear_agente
    from .exploracion import EpsilonConstante

    resultados = {}
    for nombre in agentes:
        izquierda = np.zeros(episodios)
        for r in range(repeticiones):
            entorno = EntornoMaximizacion(n_acciones, semilla=semilla + r)
            agente = crear_agente(nombre, entorno.n_estados, n_acciones, alfa=alfa, gamma=1.0,
                                  exploracion=EpsilonConstante(epsilon), semilla=semilla + r)
            for ep in range(episodios):
                estado = entorno.reiniciar()
                terminado = False
                while not terminado:
                    accion = agente.elegir_accion(estado)
                    if estado == A and accion == IZQUIERDA:
                        izquierda[ep] += 1
                    siguiente, recompensa, terminado, _ = entorno.paso(accion)
                    agente.aprender(estado, accion, recompensa, siguiente, terminado)
                    estado = siguiente
                agente.fin_episodio()
        resultados[nombre] = izquierda / repeticiones
    return resultados, epsilon / n_acciones
