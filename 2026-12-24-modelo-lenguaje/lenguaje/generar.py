"""Generar texto con un modelo de lenguaje: muestrear el siguiente símbolo una y otra vez."""

import numpy as np

from .ngramas import FIN


def ajustar(p, temperatura=1.0, top_k=None):
    """Retoca una distribución antes de muestrear.

    - temperatura < 1: más conservador (las opciones probables ganan aún más peso);
      temperatura > 1: más arriesgado; tendiendo a 0 elige siempre la más probable.
    - top_k: solo deja las k opciones más probables.
    """
    if temperatura < 0:
        raise ValueError("La temperatura no puede ser negativa")
    p = np.asarray(p, dtype=float).copy()
    if top_k is not None:
        if top_k < 1:
            raise ValueError("top_k tiene que ser al menos 1")
        corte = np.argsort(-p, kind="stable")[top_k:]
        p[corte] = 0.0
    if temperatura == 0:
        q = np.zeros_like(p)
        q[int(np.argmax(p))] = 1.0
        return q
    with np.errstate(divide="ignore"):
        logp = np.log(p) / temperatura
    logp -= logp.max()
    q = np.exp(logp)
    return q / q.sum()


def generar_con_probs(modelo, rng, inicio=(), temperatura=1.0, top_k=None, maximo=60,
                      sin_desconocidos=True):
    """Como `generar`, pero devuelve también la probabilidad de cada símbolo elegido.

    La probabilidad es la del modelo *sin* retocar (antes de temperatura y top-k): así se
    ve si el modelo eligió algo que de verdad le parecía probable o si fue el azar. La
    última entrada es la del fin de frase (o None si se cortó por longitud).
    """
    frase, probs = list(inicio), []
    for _ in range(maximo):
        p = modelo.distribucion(modelo.contexto_de(frase))
        if sin_desconocidos and p[modelo.vocab.desconocido] < 1:
            # <unk> no es una palabra de verdad: no se escribe
            p = p.copy()
            p[modelo.vocab.desconocido] = 0.0
            p /= p.sum()
        i = int(rng.choice(len(p), p=ajustar(p, temperatura, top_k)))
        probs.append(float(p[i]))
        if modelo.vocab.simbolos[i] == FIN:
            return frase, probs
        frase.append(modelo.vocab.simbolos[i])
    probs.append(None)
    return frase, probs


def generar(modelo, rng, inicio=(), temperatura=1.0, top_k=None, maximo=60,
            sin_desconocidos=True):
    """Genera una frase (lista de símbolos) que empieza por `inicio`."""
    return generar_con_probs(modelo, rng, inicio, temperatura, top_k, maximo,
                             sin_desconocidos)[0]
