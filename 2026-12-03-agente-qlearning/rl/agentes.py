"""Agentes: uno aleatorio (línea base) y Q-learning tabular.

Q-learning aprende una tabla Q[s, a] = "cuánta recompensa futura espero si
en el estado s hago la acción a y después sigo jugando lo mejor posible".
Tras cada paso (s, a, r, s') se actualiza con la ecuación de Bellman:

    objetivo = r + gamma * max_a' Q[s', a']      (solo r si s' es terminal)
    Q[s, a] += alfa * (objetivo - Q[s, a])

- alfa  (tasa de aprendizaje): cuánto nos movemos hacia el objetivo.
- gamma (descuento): cuánto valen las recompensas futuras frente a las inmediatas.
- epsilon (exploración): probabilidad de hacer una acción al azar en vez de la mejor.
"""

import numpy as np


def argmax_aleatorio(valores, rng):
    """Como np.argmax pero, si hay empate, elige uno al azar.
    Importante al principio, cuando toda la tabla Q vale 0."""
    maximo = np.max(valores)
    candidatos = np.flatnonzero(np.isclose(valores, maximo))
    return int(rng.choice(candidatos))


class AgenteAleatorio:
    """Elige siempre una acción al azar. Sirve para saber qué es "no aprender nada"."""

    nombre = "aleatorio"

    def __init__(self, n_acciones, semilla=None):
        self.n_acciones = n_acciones
        self.rng = np.random.default_rng(semilla)

    def elegir_accion(self, estado, explorar=True):
        return int(self.rng.integers(self.n_acciones))

    def aprender(self, *args, **kwargs):
        pass

    def fin_episodio(self):
        pass


class AgenteQLearning:
    """Q-learning tabular con exploración epsilon-greedy y epsilon decreciente."""

    nombre = "q-learning"

    def __init__(self, n_estados, n_acciones, alfa=0.5, gamma=0.95,
                 epsilon=1.0, epsilon_min=0.05, decaimiento=0.99, semilla=None):
        if not 0 < alfa <= 1:
            raise ValueError("alfa debe estar en (0, 1]")
        if not 0 <= gamma <= 1:
            raise ValueError("gamma debe estar en [0, 1]")
        self.n_estados = n_estados
        self.n_acciones = n_acciones
        self.alfa = alfa
        self.gamma = gamma
        self.epsilon = epsilon
        self.epsilon_min = epsilon_min
        self.decaimiento = decaimiento
        self.rng = np.random.default_rng(semilla)
        self.q = np.zeros((n_estados, n_acciones))

    def elegir_accion(self, estado, explorar=True):
        """epsilon-greedy: con prob. epsilon explora, si no explota la tabla Q."""
        if explorar and self.rng.random() < self.epsilon:
            return int(self.rng.integers(self.n_acciones))
        return argmax_aleatorio(self.q[estado], self.rng)

    def aprender(self, estado, accion, recompensa, siguiente, terminado):
        """Actualización de Q-learning (off-policy: usa el max, no la acción que se hará)."""
        futuro = 0.0 if terminado else self.gamma * np.max(self.q[siguiente])
        error_td = recompensa + futuro - self.q[estado, accion]
        self.q[estado, accion] += self.alfa * error_td
        return error_td

    def fin_episodio(self):
        """Al acabar cada episodio exploramos un poco menos (decaimiento exponencial)."""
        self.epsilon = max(self.epsilon_min, self.epsilon * self.decaimiento)

    def politica(self):
        """Mejor acción para cada estado (desempates hacia la primera acción)."""
        return np.argmax(self.q, axis=1)

    def valores(self):
        """V(s) = max_a Q(s, a): lo bueno que es estar en cada casilla."""
        return np.max(self.q, axis=1)
