"""Búsqueda en haz (*beam search*): buscar la continuación MÁS PROBABLE, no una al azar.

Muestrear (generar.py) da frases variadas. Pero a veces se quiere la mejor: la frase con
mayor probabilidad según el modelo. Probar todas es imposible (V^L frases de longitud L),
así que hay dos atajos:

- **Voraz** (*greedy*): en cada paso, la palabra más probable. Rápido, pero una buena
  palabra ahora puede llevar a un callejón sin salida después.
- **En haz** (ancho B): se mantienen las B frases a medias más probables. En cada paso se
  alarga cada una con sus B mejores palabras y de las B·B candidatas se quedan otra vez las
  B mejores. Con B=1 es la voraz; con B más grande se equivoca menos, pero tarda más.

Problema conocido: cada palabra multiplica por un número < 1, así que las frases **cortas**
siempre salen más probables.
Y ojo: un haz más ancho suele encontrar frases más probables, pero no está garantizado
para cada frase (puede descartar pronto el camino que el haz estrecho sí siguió). Por eso se suele dividir por la longitud elevada a α:

    puntuación = log P(frase) / longitud^α        (α=0: sin corregir; α=1: media por símbolo)
"""

import math

import numpy as np

from .ngramas import FIN


def puntuacion(logp, longitud, alfa=0.0):
    """log P normalizada por la longitud (símbolos predichos, contando el fin)."""
    return logp / (longitud ** alfa) if alfa else logp


def _logprobs(modelo, frase, sin_desconocidos):
    p = modelo.distribucion(modelo.contexto_de(frase))
    if sin_desconocidos and p[modelo.vocab.desconocido] < 1:
        p = p.copy()
        p[modelo.vocab.desconocido] = 0.0
        p /= p.sum()
    with np.errstate(divide="ignore"):
        return np.log(p)


def busqueda_haz(modelo, inicio=(), ancho=5, maximo=30, alfa=0.0, sin_desconocidos=True):
    """Las mejores frases que empiezan por `inicio`, de mejor a peor.

    Devuelve una lista de diccionarios {"frase", "logp", "longitud", "puntuacion",
    "terminada"}. `logp` es la log-probabilidad de lo añadido (incluido el fin de frase).
    """
    if ancho < 1:
        raise ValueError("El ancho del haz tiene que ser al menos 1")
    if maximo < 1:
        raise ValueError("La longitud máxima tiene que ser al menos 1")
    inicio = list(inicio)
    vivas = [(0.0, inicio)]          # (log P acumulada, frase a medias)
    terminadas = []
    # maximo símbolos nuevos como mucho, y un paso más para poder poner el fin de frase
    for paso in range(1, maximo + 2):
        candidatas = []
        for logp, frase in vivas:
            lp = _logprobs(modelo, frase, sin_desconocidos)
            # Basta con mirar las `ancho` mejores palabras de cada frase: ninguna otra
            # puede entrar entre las `ancho` mejores candidatas
            for i in np.argsort(-lp, kind="stable")[:ancho]:
                if lp[i] == -math.inf:
                    break
                candidatas.append((logp + float(lp[i]), frase, int(i)))
        candidatas.sort(key=lambda t: -t[0])
        previas, vivas = vivas, []
        for logp, frase, i in candidatas:
            if modelo.vocab.simbolos[i] == FIN:
                terminadas.append((logp, frase, paso, True))
            elif len(vivas) < ancho and paso <= maximo:
                vivas.append((logp, frase + [modelo.vocab.simbolos[i]]))
        if not vivas:
            break
        # Sin normalizar (α=0) la probabilidad solo puede bajar: si la mejor frase viva ya
        # está por debajo de las `ancho` mejores terminadas, no puede ganar a ninguna
        if alfa == 0 and len(terminadas) >= ancho:
            umbral = sorted((t[0] for t in terminadas), reverse=True)[ancho - 1]
            if vivas[0][0] < umbral:
                break
    if not terminadas:   # nada llegó al fin de frase: se devuelven las vivas tal cual
        terminadas = [(logp, frase, len(frase) - len(inicio), False)
                      for logp, frase in (vivas or previas)]
    resultado = [{"frase": frase, "logp": logp, "longitud": longitud,
                  "puntuacion": puntuacion(logp, longitud, alfa), "terminada": fin}
                 for logp, frase, longitud, fin in terminadas]
    resultado.sort(key=lambda r: -r["puntuacion"])
    return resultado[:ancho]


def voraz(modelo, inicio=(), maximo=30):
    """La búsqueda voraz es un haz de ancho 1."""
    return busqueda_haz(modelo, inicio, ancho=1, maximo=maximo)[0]
