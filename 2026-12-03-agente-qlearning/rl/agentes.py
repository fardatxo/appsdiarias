"""Agentes: uno aleatorio (línea base) y cuatro de diferencias temporales (TD).

Todos aprenden una tabla Q[s, a] = "cuánta recompensa futura espero si en el
estado s hago la acción a". Tras cada paso (s, a, r, s') se corrigen así:

    Q[s, a] += alfa * (objetivo - Q[s, a])

y solo cambia el `objetivo` (lo que creemos que vale de verdad Q[s, a]):

    Q-learning      r + gamma * max_a' Q[s', a']           (la MEJOR acción en s')
    SARSA           r + gamma * Q[s', a']                  (la acción que SÍ se hará)
    Expected SARSA  r + gamma * sum_a' pi(a'|s') Q[s', a'] (la media según la política)
    Double Q        r + gamma * QB[s', argmax QA[s', ·]]   (una tabla elige, otra evalúa)

Si s' es terminal (meta o trampa) el objetivo es solo r.

- Q-learning es **off-policy**: aprende el valor de jugar perfecto aunque él
  explore. SARSA es **on-policy**: aprende el valor de su propia forma de jugar,
  exploración incluida, por eso evita los sitios donde un despiste sale caro.
- alfa (tasa de aprendizaje), gamma (descuento) y la estrategia de exploración
  (ver exploracion.py) son los hiperparámetros.
"""

import numpy as np

from .exploracion import EpsilonExponencial, argmax_aleatorio  # noqa: F401 (reexportado)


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


class AgenteTabular:
    """Lo común a los agentes con tabla Q: hiperparámetros, exploración y política.

    `exploracion` es una estrategia de exploracion.py. Si no se pasa, se usa
    epsilon-greedy con decaimiento exponencial (epsilon, epsilon_min, decaimiento).
    """

    nombre = "tabular"

    def __init__(self, n_estados, n_acciones, alfa=0.5, gamma=0.95, epsilon=1.0,
                 epsilon_min=0.05, decaimiento=0.99, exploracion=None, semilla=None):
        if not 0 < alfa <= 1:
            raise ValueError("alfa debe estar en (0, 1]")
        if not 0 <= gamma <= 1:
            raise ValueError("gamma debe estar en [0, 1]")
        self.n_estados = n_estados
        self.n_acciones = n_acciones
        self.alfa = alfa
        self.gamma = gamma
        self.exploracion = exploracion or EpsilonExponencial(epsilon, epsilon_min, decaimiento)
        self.rng = np.random.default_rng(semilla)
        self.q = np.zeros((n_estados, n_acciones))

    @property
    def epsilon(self):
        """Parámetro actual de exploración (epsilon o temperatura si es softmax)."""
        return self.exploracion.valor

    def elegir_accion(self, estado, explorar=True):
        """Con explorar=False hace siempre la mejor acción (para evaluar)."""
        if explorar:
            return self.exploracion.elegir(self.q[estado], self.rng)
        return argmax_aleatorio(self.q[estado], self.rng)

    def _corregir(self, estado, accion, objetivo):
        error_td = objetivo - self.q[estado, accion]
        self.q[estado, accion] += self.alfa * error_td
        return error_td

    def aprender(self, estado, accion, recompensa, siguiente, terminado):
        raise NotImplementedError

    def fin_episodio(self):
        """Al acabar cada episodio la estrategia ajusta cuánto explora."""
        self.exploracion.fin_episodio()

    def politica(self):
        """Mejor acción para cada estado (desempates hacia la primera acción)."""
        return np.argmax(self.q, axis=1)

    def valores(self):
        """V(s) = max_a Q(s, a): lo bueno que es estar en cada casilla."""
        return np.max(self.q, axis=1)


class AgenteQLearning(AgenteTabular):
    """Q-learning: off-policy, el objetivo usa la mejor acción del siguiente estado."""

    nombre = "q-learning"

    def aprender(self, estado, accion, recompensa, siguiente, terminado):
        futuro = 0.0 if terminado else self.gamma * np.max(self.q[siguiente])
        return self._corregir(estado, accion, recompensa + futuro)


class AgenteSarsa(AgenteTabular):
    """SARSA (State, Action, Reward, State', Action'): on-policy.

    Para actualizar necesita saber qué acción a' hará en s'. La elige aquí y la
    guarda, y la próxima llamada a elegir_accion(s') la devuelve: así la acción
    con la que aprende es exactamente la que luego ejecuta.
    """

    nombre = "sarsa"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._pendiente = None  # (estado, acción) ya decidida para el siguiente paso

    def elegir_accion(self, estado, explorar=True):
        if explorar and self._pendiente is not None and self._pendiente[0] == estado:
            accion = self._pendiente[1]
            self._pendiente = None
            return accion
        return super().elegir_accion(estado, explorar)

    def aprender(self, estado, accion, recompensa, siguiente, terminado):
        if terminado:
            self._pendiente = None
            return self._corregir(estado, accion, recompensa)
        siguiente_accion = self.exploracion.elegir(self.q[siguiente], self.rng)
        self._pendiente = (siguiente, siguiente_accion)
        return self._corregir(estado, accion,
                              recompensa + self.gamma * self.q[siguiente, siguiente_accion])

    def fin_episodio(self):
        self._pendiente = None
        super().fin_episodio()


class AgenteExpectedSarsa(AgenteTabular):
    """Expected SARSA: en vez de UNA acción a' al azar usa el valor esperado bajo la
    política. Es on-policy como SARSA pero con menos ruido (menos varianza)."""

    nombre = "expected-sarsa"

    def aprender(self, estado, accion, recompensa, siguiente, terminado):
        if terminado:
            futuro = 0.0
        else:
            p = self.exploracion.probabilidades(self.q[siguiente])
            futuro = self.gamma * float(np.dot(p, self.q[siguiente]))
        return self._corregir(estado, accion, recompensa + futuro)


class AgenteDobleQ(AgenteTabular):
    """Double Q-learning (van Hasselt, 2010): contra el sesgo de sobreestimación.

    El problema: Q-learning usa max_a' Q[s', a'] y, cuando las estimaciones tienen
    ruido (p. ej. por los resbalones), el máximo de varias estimaciones ruidosas
    tiende a ser MAYOR que el verdadero máximo. El error se acumula y el agente
    cree que las cosas valen más de lo que valen.

    La solución: dos tablas independientes, QA y QB. En cada paso se elige una
    al azar para actualizar; esa tabla ELIGE la mejor acción en s' y la otra la
    EVALÚA:
        QA[s, a] += alfa * (r + gamma * QB[s', argmax_a' QA[s', a']] - QA[s, a])
    Como el ruido de una tabla no coincide con el de la otra, el máximo deja de
    estar inflado. Para actuar se usa la suma (QA + QB); `q` es su media.
    """

    nombre = "doble-q"

    def __init__(self, n_estados, n_acciones, **kwargs):
        super().__init__(n_estados, n_acciones, **kwargs)
        self.qa = np.zeros((n_estados, n_acciones))
        self.qb = np.zeros((n_estados, n_acciones))

    @property
    def q(self):
        return (self.qa + self.qb) / 2

    @q.setter
    def q(self, valor):
        # Al cargar una tabla guardada, las dos tablas empiezan iguales.
        self.qa = np.array(valor, dtype=float)
        self.qb = np.array(valor, dtype=float)

    def elegir_accion(self, estado, explorar=True):
        # Solo la fila del estado (más rápido que calcular toda la tabla media).
        fila = (self.qa[estado] + self.qb[estado]) / 2
        if explorar:
            return self.exploracion.elegir(fila, self.rng)
        return argmax_aleatorio(fila, self.rng)

    def aprender(self, estado, accion, recompensa, siguiente, terminado):
        actualizar, evaluar = (self.qa, self.qb) if self.rng.random() < 0.5 else (self.qb, self.qa)
        if terminado:
            objetivo = recompensa
        else:
            mejor = argmax_aleatorio(actualizar[siguiente], self.rng)
            objetivo = recompensa + self.gamma * evaluar[siguiente, mejor]
        error_td = objetivo - actualizar[estado, accion]
        actualizar[estado, accion] += self.alfa * error_td
        return error_td


AGENTES = {
    "q-learning": AgenteQLearning,
    "sarsa": AgenteSarsa,
    "expected-sarsa": AgenteExpectedSarsa,
    "doble-q": AgenteDobleQ,
}


def crear_agente(nombre, n_estados, n_acciones, **kwargs):
    """Crea un agente por nombre (lo usan la CLI y los experimentos)."""
    if nombre not in AGENTES:
        raise ValueError(f"Agente desconocido '{nombre}'. Opciones: {', '.join(AGENTES)}")
    return AGENTES[nombre](n_estados, n_acciones, **kwargs)
