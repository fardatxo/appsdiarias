"""Mezcla de dos modelos: P(w) = a·P_neuronal(w) + (1 − a)·P_kneser_ney(w).

Los dos modelos se equivocan de forma distinta: Kneser-Ney recuerda muy bien las
combinaciones exactas que ha visto, y la red generaliza a combinaciones parecidas. Mezclar
sus probabilidades suele mejorar a los dos. El peso `a` se elige en validación.
"""

import math

import numpy as np

from .neuronal import Neuronal, softmax

PESOS = np.round(np.linspace(0, 1, 21), 2)


def probs_objetivo(modelo, frases):
    """La probabilidad que da el modelo a cada símbolo que de verdad viene (array)."""
    if isinstance(modelo, Neuronal):
        X, y = modelo.ejemplos(frases)
        salida = []
        for i in range(0, len(X), 4096):
            p = softmax(modelo._adelante(X[i:i + 4096])[2])
            salida.append(p[np.arange(len(p)), y[i:i + 4096]])
        return np.concatenate(salida) if salida else np.zeros(0)
    resultado = []
    for frase in frases:
        simbolos = modelo._rellenar(frase)
        for i in range(modelo.n - 1, len(simbolos)):
            resultado.append(modelo.prob(simbolos[i], simbolos[i - modelo.n + 1:i]))
    return np.array(resultado)


def perplejidad_de(p):
    with np.errstate(divide="ignore"):
        return math.exp(-np.log(p).mean())


class Mezcla:
    """Interpolación lineal de dos modelos con el mismo vocabulario."""

    suavizado = "mezcla"

    def __init__(self, a, b, peso=None):
        if a.vocab.simbolos != b.vocab.simbolos:
            raise ValueError("Los dos modelos tienen que tener el mismo vocabulario")
        self.a, self.b, self.peso = a, b, peso
        self.vocab, self.n = a.vocab, max(a.n, b.n)
        self.curva = []   # [(peso, perplejidad en validación)]

    def __repr__(self):
        return f"Mezcla({self.peso:g}·{self.a!r} + {1 - self.peso:g}·{self.b!r})"

    def ajustar(self, val):
        """Elige el peso con menor perplejidad en validación."""
        pa, pb = probs_objetivo(self.a, val), probs_objetivo(self.b, val)
        self.curva = [(float(w), perplejidad_de(w * pa + (1 - w) * pb)) for w in PESOS]
        self.peso = min(self.curva, key=lambda t: t[1])[0]
        return self

    def contexto_de(self, previos):
        return tuple(previos)   # cada modelo recorta lo que necesita

    def distribucion(self, contexto):
        pa = self.a.distribucion(self.a.contexto_de(contexto))
        pb = self.b.distribucion(self.b.contexto_de(contexto))
        return self.peso * pa + (1 - self.peso) * pb

    def prob(self, simbolo, contexto):
        i = self.vocab.indice.get(simbolo, self.vocab.desconocido)
        return float(self.distribucion(contexto)[i])

    def perplejidad(self, frases):
        return perplejidad_de(self.peso * probs_objetivo(self.a, frases)
                              + (1 - self.peso) * probs_objetivo(self.b, frases))

    def siguientes(self, previos, cuantos=5):
        p = self.distribucion(tuple(previos))
        mejores = np.argsort(-p, kind="stable")[:cuantos]
        return [(self.vocab.simbolos[i], float(p[i])) for i in mejores]
