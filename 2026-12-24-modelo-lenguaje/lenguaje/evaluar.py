"""Experimentos: comparar modelos por perplejidad y medir la calidad del texto generado."""

import numpy as np

from .corpus import corpus_gramatica
from .generar import generar
from .gramatica import es_gramatical
from .ngramas import NGramas
from .mezcla import Mezcla
from .neuronal import Neuronal
from .suavizado import MODELOS

# Todos los modelos que se pueden pedir por nombre
TODOS = ("mle", "laplace", "addk") + tuple(MODELOS) + ("neuronal", "mezcla")
COMPARADOS = ("addk",) + tuple(MODELOS)

K_CANDIDATOS = (1.0, 0.3, 0.1, 0.03, 0.01, 0.003, 0.001, 0.0003)


def elegir_k(n, train, val, candidatos=K_CANDIDATOS):
    """El k de add-k con menor perplejidad en validación (nunca se mira el test)."""
    resultados = [(NGramas(n, "addk", k).entrenar(train).perplejidad(val), k)
                  for k in candidatos]
    return min(resultados)[1], resultados


def crear_modelo(n, suavizado, train, val, k=None, minimo=1):
    """Entrena un modelo por nombre. Lo que haya que ajustar se ajusta en validación:
    el k de add-k y los pesos λ del interpolado."""
    if suavizado == "addk":
        if k is None:
            k, _ = elegir_k(n, train, val)
        return NGramas(n, "addk", k, minimo).entrenar(train)
    if suavizado in ("mle", "laplace"):
        return NGramas(n, suavizado, minimo=minimo).entrenar(train)
    if suavizado == "interpolado":
        return MODELOS[suavizado](n, minimo=minimo).entrenar(train, val)
    if suavizado in MODELOS:
        return MODELOS[suavizado](n, minimo=minimo).entrenar(train)
    if suavizado == "neuronal":
        # n-1 símbolos de contexto, igual que un n-grama
        return Neuronal(contexto=n - 1, minimo=minimo).entrenar(train, val)
    if suavizado == "mezcla":
        # Red con el mismo contexto + Kneser-Ney del mismo n, peso elegido en validación
        red = Neuronal(contexto=n - 1, minimo=minimo).entrenar(train, val)
        kn = MODELOS["kn"](n, minimo=minimo).entrenar(train)
        return Mezcla(red, kn).ajustar(val)
    raise ValueError(f"Suavizado desconocido: {suavizado!r}. Opciones: {', '.join(TODOS)}")


def comparar_suavizados(corpus, ns=(1, 2, 3, 4, 5), suavizados=COMPARADOS, minimo=1,
                        parte="test"):
    """Perplejidad de cada suavizado para cada n: [{'n': 3, 'addk': 5.7, 'kn': 4.9...}]."""
    evaluar_en = getattr(corpus, parte)
    filas = []
    for n in ns:
        fila = {"n": n}
        for nombre in suavizados:
            modelo = crear_modelo(n, nombre, corpus.train, corpus.val, minimo=minimo)
            fila[nombre] = modelo.perplejidad(evaluar_en)
            if nombre == "interpolado":
                fila["lambdas"] = modelo.lambdas.round(3).tolist()
        filas.append(fila)
    return filas


def tabla_perplejidad(corpus, ns=(1, 2, 3, 4, 5), parte="test"):
    """Perplejidad de MLE, Laplace y add-k (con k elegido en validación) para cada n."""
    evaluar_en = getattr(corpus, parte)
    filas = []
    for n in ns:
        k, _ = elegir_k(n, corpus.train, corpus.val)
        fila = {"n": n, "k": k}
        for nombre, modelo in (("mle", NGramas(n, "mle")),
                               ("laplace", NGramas(n, "laplace")),
                               ("addk", NGramas(n, "addk", k))):
            modelo.entrenar(corpus.train)
            fila[nombre] = modelo.perplejidad(evaluar_en)
            if nombre == "mle":
                fila["ceros"] = modelo.ceros(evaluar_en)
        filas.append(fila)
    return filas


def curva_datos(tamanos=(250, 500, 1000, 2000, 5000, 10000, 20000), ns=(2, 3, 4),
                semilla=0):
    """Perplejidad en test según cuántas frases de entrenamiento hay (gramática)."""
    curvas = {n: [] for n in ns}
    for tam in tamanos:
        corpus = corpus_gramatica(n_train=tam, semilla=semilla)
        for n in ns:
            k, _ = elegir_k(n, corpus.train, corpus.val)
            curvas[n].append(NGramas(n, "addk", k).entrenar(corpus.train)
                             .perplejidad(corpus.test))
    return list(tamanos), curvas


def calidad_generacion(modelo, train, cuantas=500, semilla=0, temperatura=1.0):
    """Genera frases y mide qué parte es gramatical y qué parte es copia literal del train.

    Lo ideal es mucho gramatical y poco copiado: que el modelo haya aprendido las reglas
    y no se limite a repetir frases que ya ha visto.
    """
    rng = np.random.default_rng(semilla)
    vistas = {tuple(f) for f in train}
    frases = [generar(modelo, rng, temperatura=temperatura) for _ in range(cuantas)]
    gramaticales = [f for f in frases if es_gramatical(f)]
    nuevas = [f for f in gramaticales if tuple(f) not in vistas]
    return {
        "gramaticales": len(gramaticales) / cuantas,
        "copiadas": sum(tuple(f) in vistas for f in frases) / cuantas,
        "nuevas_y_correctas": len(nuevas) / cuantas,
        "distintas": len({tuple(f) for f in frases}) / cuantas,
        "ejemplos": frases[:5],
    }


def tabla_calidad(corpus, ns=(1, 2, 3, 4, 5), cuantas=500, semilla=0, suavizado="addk"):
    filas = []
    for n in ns:
        modelo = crear_modelo(n, suavizado, corpus.train, corpus.val)
        fila = calidad_generacion(modelo, corpus.train, cuantas, semilla)
        fila["n"] = n
        filas.append(fila)
    return filas


# --- Día 3: el modelo neuronal ---------------------------------------------------------------

def comparar_neuronal(corpus, n_kn=3, contexto=8, oculta=64, minimo=1, lr=0.001, dim=16,
                      informar=None):
    """Entrena Kneser-Ney, la red y la mezcla de las dos; perplejidad en test de cada uno."""
    kn = MODELOS["kn"](n_kn, minimo=minimo).entrenar(corpus.train)
    red = Neuronal(contexto=contexto, dim=dim, oculta=oculta, lr=lr, minimo=minimo)
    red.entrenar(corpus.train, corpus.val, informar)
    mezcla = Mezcla(red, kn).ajustar(corpus.val)
    return {"kn": kn, "red": red, "mezcla": mezcla,
            "perplejidad": {"kn": kn.perplejidad(corpus.test),
                            "red": red.perplejidad(corpus.test),
                            "mezcla": mezcla.perplejidad(corpus.test)}}


def categoria(palabra):
    """Tipo de palabra en la gramática de juguete (para colorear el mapa de embeddings)."""
    from . import gramatica as g
    if any(palabra in s[:2] for s in g.SUJETOS):
        return "sujeto"
    if any(palabra in o[:2] for o in g.OBJETOS):
        return "objeto"
    if any(palabra == l[0] for l in g.LUGARES):
        return "lugar"
    verbos = g.TRANSITIVOS + g.INTRANSITIVOS
    if any(palabra == v[0] for v in verbos):
        return "verbo sing."
    if any(palabra == v[1] for v in verbos):
        return "verbo plural"
    if any(palabra in a for a in g.ADJETIVOS):
        return "adjetivo"
    if palabra in g.ARTICULOS.values():
        return "artículo"
    return "otra"


def mapa_embeddings(red, simbolos=None):
    """Proyección 2D con PCA (SVD de los embeddings centrados): [(símbolo, x, y, categoría)]."""
    simbolos = [s for s in (simbolos or red.vocab.simbolos) if s in red.entrada
                and not s.startswith("<")]
    E = np.array([red.embedding(s) for s in simbolos])
    E = E - E.mean(axis=0)
    _, _, Vt = np.linalg.svd(E, full_matrices=False)
    xy = E @ Vt[:2].T
    return [(s, float(x), float(y), categoria(s)) for s, (x, y) in zip(simbolos, xy)]


def pureza_vecinos(red, k=3):
    """% de palabras cuyos k vecinos más cercanos son de su misma categoría gramatical."""
    palabras = [s for s in red.vocab.simbolos if categoria(s) != "otra"]
    buenos = total = 0
    for s in palabras:
        for vecino, _ in [v for v in red.vecinos(s, k + 5) if categoria(v[0]) != "otra"][:k]:
            total += 1
            buenos += categoria(vecino) == categoria(s)
    return buenos / total


# --- Día 4: búsqueda en haz ------------------------------------------------------------------

def prefijos_de(frases, cuantos=100):
    """Comienzos de frases de test (2 o 3 palabras), sin repetir, para continuar."""
    vistos, prefijos = set(), []
    for i, frase in enumerate(frases):
        p = tuple(frase[:2 + i % 2])
        if p not in vistos:
            vistos.add(p)
            prefijos.append(list(p))
        if len(prefijos) == cuantos:
            break
    return prefijos


def experimento_haz(modelo, prefijos, anchos=(1, 2, 4, 8, 16), alfa=0.0, semilla=0):
    """Para cada ancho: log P media de la mejor continuación, % gramatical y longitud.

    Se añade una fila "muestreo" (temperatura 1) para comparar: las frases muestreadas son
    mucho menos probables que la mejor, y sin embargo igual de correctas o más.
    """
    from .haz import busqueda_haz
    filas = []
    for ancho in anchos:
        mejores = [busqueda_haz(modelo, p, ancho, alfa=alfa)[0] for p in prefijos]
        filas.append({
            "ancho": ancho,
            "logp": float(np.mean([m["logp"] for m in mejores])),
            "gramaticales": float(np.mean([es_gramatical(m["frase"]) for m in mejores])),
            "longitud": float(np.mean([m["longitud"] for m in mejores])),
            "distintas": len({tuple(m["frase"]) for m in mejores}) / len(mejores),
        })
    from .generar import generar_con_probs
    rng = np.random.default_rng(semilla)
    muestras = [generar_con_probs(modelo, rng, p) for p in prefijos]
    filas.append({
        "ancho": "muestreo",
        "logp": float(np.mean([sum(np.log(q)) for _, q in muestras if q[-1] is not None])),
        "gramaticales": float(np.mean([es_gramatical(f) for f, _ in muestras])),
        "longitud": float(np.mean([len(q) for _, q in muestras])),
        "distintas": len({tuple(f) for f, _ in muestras}) / len(muestras),
    })
    return filas
