"""Modelo de lenguaje de n-gramas: P(siguiente símbolo | los n-1 anteriores).

Un modelo de lenguaje da una probabilidad a cada continuación posible de un texto. El de
n-gramas hace la suposición más sencilla: solo importan los últimos n-1 símbolos (una
cadena de Markov de orden n-1). Entrenar es contar:

    P(w | contexto) = veces(contexto, w) / veces(contexto)      (máxima verosimilitud)

El problema: lo que no se ha visto nunca tiene probabilidad 0, y con n grande casi todo
está sin ver. Por eso se *suaviza*: se quita un poco de probabilidad a lo visto para
dársela a lo no visto.
"""

import math
from collections import Counter, defaultdict

import numpy as np

INICIO, FIN, DESCONOCIDO = "<s>", "</s>", "<unk>"
SUAVIZADOS = ("mle", "laplace", "addk")


class Vocabulario:
    """Símbolos conocidos ↔ números. Lo que sale menos de `minimo` veces pasa a ser <unk>."""

    def __init__(self, frases, minimo=1):
        cuenta = Counter(s for f in frases for s in f)
        conocidos = sorted(s for s, c in cuenta.items() if c >= minimo)
        # Lo que el modelo puede predecir: símbolos conocidos, <unk> y el fin de frase.
        # <s> no se predice nunca (solo sirve de contexto).
        self.simbolos = conocidos + [DESCONOCIDO, FIN]
        self.indice = {s: i for i, s in enumerate(self.simbolos)}
        self.fin = self.indice[FIN]
        self.desconocido = self.indice[DESCONOCIDO]

    @classmethod
    def desde_simbolos(cls, simbolos):
        """Reconstruye un vocabulario guardado (la lista ya incluye <unk> y </s>)."""
        vocab = cls.__new__(cls)
        vocab.simbolos = list(simbolos)
        vocab.indice = {s: i for i, s in enumerate(vocab.simbolos)}
        vocab.fin = vocab.indice[FIN]
        vocab.desconocido = vocab.indice[DESCONOCIDO]
        return vocab

    def __len__(self):
        return len(self.simbolos)

    def __contains__(self, simbolo):
        return simbolo in self.indice

    def normalizar(self, frase):
        """Cambia los símbolos que no conoce por <unk>."""
        return [s if s in self.indice else DESCONOCIDO for s in frase]


class NGramas:
    """Modelo de n-gramas con suavizado sencillo.

    - mle: máxima verosimilitud, sin suavizar (lo no visto vale 0).
    - laplace: suma 1 a todas las cuentas.
    - addk: suma k (un número pequeño como 0,01): Laplace pero menos bruto.
    """

    def __init__(self, n=3, suavizado="addk", k=0.01, minimo=1):
        if n < 1:
            raise ValueError("n tiene que ser al menos 1")
        if suavizado not in SUAVIZADOS:
            raise ValueError(f"Suavizado desconocido: {suavizado!r}. Opciones: {SUAVIZADOS}")
        if suavizado == "addk" and k <= 0:
            raise ValueError("k tiene que ser positivo")
        self.n, self.suavizado, self.minimo = n, suavizado, minimo
        self.k = {"mle": 0.0, "laplace": 1.0, "addk": k}[suavizado]

    def __repr__(self):
        extra = f", k={self.k:g}" if self.suavizado == "addk" else ""
        return f"NGramas(n={self.n}, {self.suavizado}{extra})"

    def _rellenar(self, frase):
        """['hola'] con n=3 → ['<s>', '<s>', 'hola', '</s>']."""
        return [INICIO] * (self.n - 1) + self.vocab.normalizar(frase) + [FIN]

    def entrenar(self, frases):
        self.vocab = Vocabulario(frases, self.minimo)
        self.cuentas = defaultdict(Counter)   # contexto (tupla) → cuántas veces sigue cada símbolo
        for frase in frases:
            simbolos = self._rellenar(frase)
            for i in range(self.n - 1, len(simbolos)):
                contexto = tuple(simbolos[i - self.n + 1:i])
                self.cuentas[contexto][simbolos[i]] += 1
        self._preparar()
        return self

    def _preparar(self):
        """Calcula lo que se deriva de las cuentas (también al cargar un modelo guardado)."""
        self.totales = {c: sum(v.values()) for c, v in self.cuentas.items()}
        self.n_ngramas = sum(self.totales.values())

    def contexto_de(self, previos):
        """Los últimos n-1 símbolos (rellenando con <s> si hay menos)."""
        if self.n == 1:
            return ()
        previos = [INICIO] * (self.n - 1) + self.vocab.normalizar(list(previos))
        return tuple(previos[-(self.n - 1):])

    def prob(self, simbolo, contexto):
        """P(simbolo | contexto). El contexto es una tupla de n-1 símbolos."""
        contexto = tuple(contexto)
        if simbolo not in self.vocab:
            simbolo = DESCONOCIDO
        visto = self.cuentas.get(contexto)
        cuenta = visto[simbolo] if visto else 0
        total = self.totales.get(contexto, 0)
        denominador = total + self.k * len(self.vocab)
        if denominador == 0:
            return 0.0  # mle con un contexto nunca visto: no sabe nada
        return (cuenta + self.k) / denominador

    def distribucion(self, contexto):
        """Probabilidad de cada símbolo del vocabulario tras el contexto (array que suma 1)."""
        contexto = tuple(contexto)
        p = np.full(len(self.vocab), self.k, dtype=float)
        for simbolo, c in self.cuentas.get(contexto, {}).items():
            p[self.vocab.indice[simbolo]] += c
        total = p.sum()
        if total == 0:  # mle sin datos: uniforme, para poder seguir generando
            return np.full(len(self.vocab), 1 / len(self.vocab))
        return p / total

    def logprob_frase(self, frase):
        """Suma de log P de cada símbolo (incluido el fin) y cuántos símbolos se han predicho."""
        simbolos = self._rellenar(frase)
        total = 0.0
        for i in range(self.n - 1, len(simbolos)):
            p = self.prob(simbolos[i], simbolos[i - self.n + 1:i])
            if p == 0:
                return -math.inf, len(simbolos) - self.n + 1
            total += math.log(p)
        return total, len(simbolos) - self.n + 1

    def perplejidad(self, frases):
        """exp(-media de log P por símbolo). Es 'entre cuántas opciones duda' el modelo.

        Un modelo que acierta siempre con seguridad tiene perplejidad 1; uno que reparte por
        igual entre V símbolos, V. Si alguna frase tiene probabilidad 0, sale infinito.
        """
        logp, simbolos = 0.0, 0
        for frase in frases:
            lp, n = self.logprob_frase(frase)
            logp += lp
            simbolos += n
        if simbolos == 0:
            raise ValueError("No hay frases para evaluar")
        return math.exp(-logp / simbolos) if logp > -math.inf else math.inf

    def ceros(self, frases):
        """Proporción de símbolos a los que el modelo da probabilidad 0 (el problema del MLE)."""
        nulos = total = 0
        for frase in frases:
            simbolos = self._rellenar(frase)
            for i in range(self.n - 1, len(simbolos)):
                total += 1
                nulos += self.prob(simbolos[i], simbolos[i - self.n + 1:i]) == 0
        return nulos / total

    def siguientes(self, previos, cuantos=5):
        """Los símbolos más probables tras un texto: [(símbolo, probabilidad), ...]."""
        p = self.distribucion(self.contexto_de(previos))
        mejores = np.argsort(-p, kind="stable")[:cuantos]
        return [(self.vocab.simbolos[i], float(p[i])) for i in mejores]
