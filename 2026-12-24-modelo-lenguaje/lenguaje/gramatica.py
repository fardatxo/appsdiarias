"""Generador de frases de juguete con su probabilidad exacta.

Las frases salen de una pequeña gramática del español con concordancia de género y número
("los gatos negros que duermen comen pan"). Cada decisión al azar tiene una probabilidad
conocida, así que de cada frase sabemos exactamente con qué probabilidad la produjo la
fuente. Eso nos da algo que con texto real nunca se tiene: la perplejidad del "modelo
perfecto", el suelo al que pueden aspirar nuestros modelos.

Cada secuencia de decisiones da una frase distinta (las listas de palabras no se solapan),
así que la probabilidad de la derivación es la probabilidad de la frase.
"""

import math

import numpy as np

# (singular, plural, género). Seres que pueden hacer de sujeto.
SUJETOS = [
    ("gato", "gatos", "m"), ("niña", "niñas", "f"), ("perro", "perros", "m"),
    ("abuela", "abuelas", "f"), ("vecino", "vecinos", "m"), ("vaca", "vacas", "f"),
    ("profesor", "profesores", "m"), ("rana", "ranas", "f"), ("pájaro", "pájaros", "m"),
    ("cocinera", "cocineras", "f"), ("niño", "niños", "m"), ("médica", "médicas", "f"),
]
# Cosas que pueden hacer de complemento directo.
OBJETOS = [
    ("pan", "panes", "m"), ("manzana", "manzanas", "f"), ("libro", "libros", "m"),
    ("carta", "cartas", "f"), ("pescado", "pescados", "m"), ("pelota", "pelotas", "f"),
    ("regalo", "regalos", "m"), ("sopa", "sopas", "f"),
]
# Sitios (siempre en singular).
LUGARES = [("casa", "f"), ("parque", "m"), ("jardín", "m"), ("cocina", "f"),
           ("escuela", "f"), ("mercado", "m")]
# Una sola palabra cada una ("cerca de el" obligaría a contraer en "del")
PREPOSICIONES = [("en",), ("por",), ("hacia",)]
# (m. sing., f. sing., m. plural, f. plural)
ADJETIVOS = [
    ("negro", "negra", "negros", "negras"), ("pequeño", "pequeña", "pequeños", "pequeñas"),
    ("viejo", "vieja", "viejos", "viejas"), ("rojo", "roja", "rojos", "rojas"),
    ("feliz", "feliz", "felices", "felices"), ("grande", "grande", "grandes", "grandes"),
]
# (singular, plural)
TRANSITIVOS = [("come", "comen"), ("lee", "leen"), ("busca", "buscan"), ("mira", "miran"),
               ("lleva", "llevan"), ("tiene", "tienen")]
INTRANSITIVOS = [("duerme", "duermen"), ("canta", "cantan"), ("corre", "corren"),
                 ("salta", "saltan"), ("espera", "esperan")]
ARTICULOS = {  # (definido|indefinido, género, número) → palabra
    ("def", "m", 0): "el", ("def", "f", 0): "la", ("def", "m", 1): "los",
    ("def", "f", 1): "las", ("ind", "m", 0): "un", ("ind", "f", 0): "una",
    ("ind", "m", 1): "unos", ("ind", "f", 1): "unas",
}

# Probabilidades de las partes opcionales
P_PLURAL = 0.4
P_INDEFINIDO = 0.3
P_ADJETIVO = 0.35
P_RELATIVA = 0.25
P_RELATIVA_LUGAR = 0.5
P_TRANSITIVA = 0.6
P_LUGAR = 0.4


def pesos_zipf(n):
    """Pesos 1, 1/2, 1/3...: unas pocas palabras son mucho más frecuentes (como en la vida)."""
    p = 1.0 / np.arange(1, n + 1)
    return p / p.sum()


class Fuente:
    """Va sacando frases y suma el logaritmo de la probabilidad de cada decisión."""

    def __init__(self, semilla=0):
        self.rng = np.random.default_rng(semilla)

    def _si(self, p):
        """Decisión de sí/no con probabilidad p."""
        sale = self.rng.random() < p
        self._logp += math.log(p if sale else 1 - p)
        return sale

    def _elige(self, opciones, pesos=None):
        pesos = np.full(len(opciones), 1 / len(opciones)) if pesos is None else pesos
        i = int(self.rng.choice(len(opciones), p=pesos))
        self._logp += math.log(pesos[i])
        return opciones[i]

    def _sintagma(self, nombres, definido=None):
        """Artículo + nombre + (adjetivo). Devuelve las palabras y el número."""
        sing, plur, genero = self._elige(nombres, pesos_zipf(len(nombres)))
        numero = int(self._si(P_PLURAL))
        if definido is None:
            definido = not self._si(P_INDEFINIDO)
        palabras = [ARTICULOS[("def" if definido else "ind", genero, numero)],
                    plur if numero else sing]
        if self._si(P_ADJETIVO):
            formas = self._elige(ADJETIVOS)
            palabras.append(formas[(2 if numero else 0) + (1 if genero == "f" else 0)])
        return palabras, numero

    def _lugar(self):
        prep = self._elige(PREPOSICIONES)
        nombre, genero = self._elige(LUGARES)
        return list(prep) + [ARTICULOS[("def", genero, 0)], nombre]

    def frase(self):
        """Una frase como lista de palabras y su log-probabilidad (logaritmo natural)."""
        self._logp = 0.0
        palabras, numero = self._sintagma(SUJETOS)
        if self._si(P_RELATIVA):
            # La relativa separa el sujeto de su verbo: el verbo principal tiene que
            # concordar con un sujeto que queda lejos.
            palabras += ["que", self._elige(INTRANSITIVOS)[numero]]
            if self._si(P_RELATIVA_LUGAR):
                palabras += self._lugar()
        if self._si(P_TRANSITIVA):
            palabras.append(self._elige(TRANSITIVOS)[numero])
            objeto, _ = self._sintagma(OBJETOS)
            palabras += objeto
        else:
            palabras.append(self._elige(INTRANSITIVOS)[numero])
        if self._si(P_LUGAR):
            palabras += self._lugar()
        palabras.append(".")
        return palabras, self._logp


def generar_frases(n, semilla=0):
    """n frases y sus log-probabilidades."""
    fuente = Fuente(semilla)
    frases, logps = [], []
    for _ in range(n):
        f, lp = fuente.frase()
        frases.append(f)
        logps.append(lp)
    return frases, np.array(logps)


def perplejidad_real(frases, logps):
    """Perplejidad de la propia fuente: el mejor valor que puede lograr cualquier modelo.

    Se cuenta un símbolo por palabra más el fin de frase, igual que en los modelos.
    """
    simbolos = sum(len(f) + 1 for f in frases)
    return math.exp(-float(np.sum(logps)) / simbolos)


# ---------------------------------------------------------------------------------------
# Reconocedor: el camino inverso. Dada una frase, ¿la puede producir la gramática? ¿Con qué
# probabilidad? Sirve para medir cuántas frases inventadas por un modelo son correctas.


class _NoGramatical(Exception):
    pass


class _Lector:
    def __init__(self, frase):
        self.frase, self.i, self.logp = list(frase), 0, 0.0

    def mira(self, desplazamiento=0):
        j = self.i + desplazamiento
        return self.frase[j] if j < len(self.frase) else None

    def toma(self):
        palabra = self.mira()
        if palabra is None:
            raise _NoGramatical
        self.i += 1
        return palabra

    def decision(self, sale, p):
        self.logp += math.log(p if sale else 1 - p)


def _leer_sintagma(lector, nombres, definido=None):
    articulo = lector.toma()
    claves = [k for k, v in ARTICULOS.items() if v == articulo]
    if not claves:
        raise _NoGramatical
    tipo, genero, numero = claves[0]
    if definido is not None and (tipo == "def") != definido:
        raise _NoGramatical
    palabra = lector.toma()
    posiciones = [j for j, (s, p, g) in enumerate(nombres)
                  if g == genero and (p if numero else s) == palabra]
    if not posiciones:
        raise _NoGramatical
    lector.logp += math.log(pesos_zipf(len(nombres))[posiciones[0]])
    lector.decision(numero == 1, P_PLURAL)
    if definido is None:
        lector.decision(tipo == "ind", P_INDEFINIDO)
    forma = (2 if numero else 0) + (1 if genero == "f" else 0)
    adjetivos = [a for a in ADJETIVOS if lector.mira() in a]
    lector.decision(bool(adjetivos), P_ADJETIVO)
    if adjetivos:
        if lector.toma() != adjetivos[0][forma]:
            raise _NoGramatical  # adjetivo que no concuerda
        lector.logp += math.log(1 / len(ADJETIVOS))
    return numero


def _empieza_lugar(lector):
    return any(lector.mira(j) == palabra for prep in PREPOSICIONES
               for j, palabra in enumerate(prep[:1]))


def _leer_lugar(lector):
    prep = next(p for p in PREPOSICIONES if p[0] == lector.mira())
    for palabra in prep:
        if lector.toma() != palabra:
            raise _NoGramatical
    lector.logp += math.log(1 / len(PREPOSICIONES))
    articulo, nombre = lector.toma(), lector.toma()
    if (nombre, "m") in LUGARES and articulo == "el" or \
            (nombre, "f") in LUGARES and articulo == "la":
        lector.logp += math.log(1 / len(LUGARES))
    else:
        raise _NoGramatical


def _leer_verbo(lector, verbos, numero):
    palabra = lector.toma()
    if not any(v[numero] == palabra for v in verbos):
        raise _NoGramatical  # verbo desconocido o que no concuerda con el sujeto
    lector.logp += math.log(1 / len(verbos))


def logprob(frase):
    """Log-probabilidad de la frase según la fuente, o None si no es gramatical."""
    lector = _Lector(frase)
    try:
        numero = _leer_sintagma(lector, SUJETOS)
        relativa = lector.mira() == "que"
        lector.decision(relativa, P_RELATIVA)
        if relativa:
            lector.toma()
            _leer_verbo(lector, INTRANSITIVOS, numero)
            lugar = _empieza_lugar(lector)
            lector.decision(lugar, P_RELATIVA_LUGAR)
            if lugar:
                _leer_lugar(lector)
        transitiva = any(lector.mira() in v for v in TRANSITIVOS)
        lector.decision(transitiva, P_TRANSITIVA)
        if transitiva:
            _leer_verbo(lector, TRANSITIVOS, numero)
            _leer_sintagma(lector, OBJETOS)
        else:
            _leer_verbo(lector, INTRANSITIVOS, numero)
        lugar = _empieza_lugar(lector)
        lector.decision(lugar, P_LUGAR)
        if lugar:
            _leer_lugar(lector)
        if lector.toma() != "." or lector.mira() is not None:
            raise _NoGramatical
    except (_NoGramatical, StopIteration):
        return None
    return lector.logp


def es_gramatical(frase):
    return logprob(frase) is not None
