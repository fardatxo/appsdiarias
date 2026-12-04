"""Estrategias de exploración: cómo decide el agente entre explorar y explotar.

Todas tienen la misma interfaz:
    elegir(q_fila, rng)      -> acción a hacer en este estado
    probabilidades(q_fila)   -> probabilidad de cada acción (la usa Expected SARSA)
    fin_episodio()           -> ajusta el parámetro (explorar menos con el tiempo)
    valor                    -> parámetro actual (epsilon o temperatura)

- Epsilon-greedy: con prob. epsilon una acción al azar, si no la mejor según Q.
  Varía cómo cambia epsilon con los episodios: constante, lineal o exponencial.
- Softmax (Boltzmann): elige con probabilidad proporcional a exp(Q / T). Las
  acciones "casi tan buenas" se prueban más que las claramente malas. Con T alta
  es casi aleatorio; con T baja casi siempre elige la mejor.
"""

import numpy as np


def argmax_aleatorio(valores, rng):
    """Como np.argmax pero, si hay empate, elige uno al azar.
    Importante al principio, cuando toda la tabla Q vale 0."""
    maximo = np.max(valores)
    candidatos = np.flatnonzero(np.isclose(valores, maximo))
    return int(rng.choice(candidatos))


class EpsilonGreedy:
    """Base de epsilon-greedy. Las subclases solo cambian cómo evoluciona epsilon."""

    nombre = "epsilon"

    def __init__(self, epsilon):
        if not 0 <= epsilon <= 1:
            raise ValueError("epsilon debe estar en [0, 1]")
        self.epsilon = epsilon
        self.episodio = 0

    @property
    def valor(self):
        return self.epsilon

    def elegir(self, q_fila, rng):
        if rng.random() < self.epsilon:
            return int(rng.integers(len(q_fila)))
        return argmax_aleatorio(q_fila, rng)

    def probabilidades(self, q_fila):
        """epsilon/n para todas + el resto repartido entre las mejores (empates)."""
        n = len(q_fila)
        mejores = np.isclose(q_fila, np.max(q_fila))
        p = np.full(n, self.epsilon / n)
        p[mejores] += (1 - self.epsilon) / mejores.sum()
        return p

    def fin_episodio(self):
        self.episodio += 1
        self.epsilon = self._siguiente()

    def _siguiente(self):
        return self.epsilon


class EpsilonConstante(EpsilonGreedy):
    """Siempre explora lo mismo (el clásico epsilon = 0.1 de los libros)."""

    nombre = "constante"


class EpsilonExponencial(EpsilonGreedy):
    """epsilon se multiplica por `decaimiento` en cada episodio hasta `minimo`."""

    nombre = "exponencial"

    def __init__(self, inicio=1.0, minimo=0.05, decaimiento=0.99):
        super().__init__(inicio)
        self.minimo = minimo
        self.decaimiento = decaimiento

    def _siguiente(self):
        return max(self.minimo, self.epsilon * self.decaimiento)


class EpsilonLineal(EpsilonGreedy):
    """epsilon baja en línea recta de `inicio` a `minimo` en `episodios` episodios."""

    nombre = "lineal"

    def __init__(self, inicio=1.0, minimo=0.05, episodios=300):
        super().__init__(inicio)
        self.inicio = inicio
        self.minimo = minimo
        self.episodios = max(1, episodios)

    def _siguiente(self):
        fraccion = min(1.0, self.episodio / self.episodios)
        return self.inicio + (self.minimo - self.inicio) * fraccion


class Softmax:
    """Exploración de Boltzmann: P(a) ∝ exp(Q[s, a] / T). T baja con los episodios."""

    nombre = "softmax"

    def __init__(self, temperatura=5.0, minimo=0.1, decaimiento=0.99):
        if temperatura <= 0 or minimo <= 0:
            raise ValueError("la temperatura debe ser positiva")
        self.temperatura = temperatura
        self.minimo = minimo
        self.decaimiento = decaimiento

    @property
    def valor(self):
        return self.temperatura

    def probabilidades(self, q_fila):
        # Restar el máximo evita desbordar exp() y no cambia el resultado.
        z = (np.asarray(q_fila, dtype=float) - np.max(q_fila)) / self.temperatura
        e = np.exp(z)
        return e / e.sum()

    def elegir(self, q_fila, rng):
        return int(rng.choice(len(q_fila), p=self.probabilidades(q_fila)))

    def fin_episodio(self):
        self.temperatura = max(self.minimo, self.temperatura * self.decaimiento)


ESTRATEGIAS = ["exponencial", "constante", "lineal", "softmax"]


def crear_exploracion(nombre, epsilon=0.1, episodios=300, temperatura=5.0, decaimiento=0.99):
    """Crea una estrategia por nombre (lo usa la CLI)."""
    if nombre == "exponencial":
        return EpsilonExponencial(1.0, 0.05, decaimiento)
    if nombre == "constante":
        return EpsilonConstante(epsilon)
    if nombre == "lineal":
        # Llega al mínimo a mitad del entrenamiento y se queda ahí.
        return EpsilonLineal(1.0, 0.05, episodios // 2)
    if nombre == "softmax":
        return Softmax(temperatura, 0.1, decaimiento)
    raise ValueError(f"Exploración desconocida '{nombre}'. Opciones: {', '.join(ESTRATEGIAS)}")
