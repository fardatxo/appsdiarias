"""Prueba de concordancia a larga distancia con pares mínimos.

En "los gatos negros que duermen en el parque **comen** pan" el verbo principal tiene que
ir en plural por "gatos", que está 7 palabras atrás. Para cada frase de la gramática con
oración de relativa se compara la probabilidad que da el modelo a la forma correcta del
verbo ("comen") y a la incorrecta ("come") justo en ese punto. Un modelo que ha entendido
la concordancia elige la correcta casi siempre; uno que no ve tan lejos acierta la mitad.

Truco de la gramática: el verbo de la relativa ("duermen") también lleva el número, así
que no hace falta ver el sujeto: basta con ver ese verbo. Sin lugar está 1 palabra atrás;
con lugar ("en el parque"), 4.
"""

from .gramatica import INTRANSITIVOS, PREPOSICIONES, TRANSITIVOS, Fuente

VERBOS = TRANSITIVOS + INTRANSITIVOS
_PREPS = {p[0] for p in PREPOSICIONES}


def pares_minimos(cuantas=600, semilla=7000):
    """[(prefijo, verbo correcto, verbo incorrecto, distancia al verbo de la relativa)]."""
    fuente = Fuente(semilla)
    pares = []
    while len(pares) < cuantas:
        frase, _ = fuente.frase()
        if "que" not in frase:
            continue
        rel = frase.index("que") + 1                  # verbo de la relativa
        j = rel + 1 + (3 if frase[rel + 1] in _PREPS else 0)  # verbo principal
        verbo = frase[j]
        sing, plur = next(v for v in VERBOS if verbo in v)
        incorrecto = plur if verbo == sing else sing
        pares.append((frase[:j], verbo, incorrecto, j - rel))
    return pares


def precision(modelo, pares):
    """% de pares en que el modelo prefiere el verbo correcto, en total y por distancia."""
    aciertos, por_distancia = 0, {}
    for prefijo, bien, mal, distancia in pares:
        contexto = modelo.contexto_de(prefijo)
        p = modelo.distribucion(contexto)
        acierto = p[modelo.vocab.indice[bien]] > p[modelo.vocab.indice[mal]]
        aciertos += int(acierto)
        total, buenos = por_distancia.get(distancia, (0, 0))
        por_distancia[distancia] = (total + 1, buenos + int(acierto))
    return {"total": aciertos / len(pares),
            "por_distancia": {d: b / t for d, (t, b) in sorted(por_distancia.items())},
            "casos": {d: t for d, (t, _) in sorted(por_distancia.items())}}
