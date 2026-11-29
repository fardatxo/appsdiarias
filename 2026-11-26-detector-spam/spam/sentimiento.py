"""Segundo caso de uso: análisis de sentimiento de reseñas (positiva / negativa).

La gracia de haber separado "texto -> números" (vectorizador) de "números ->
probabilidad" (modelo) es que el MISMO pipeline sirve para otro problema de
clasificación de texto cambiando solo los datos. Aquí la clase 1 es "positivo".

El dataset se genera por código, como el de SMS, y está pensado para que las
NEGACIONES importen: la misma palabra aparece en reseñas buenas y malas según
vaya negada o no ("lo recomiendo" / "no lo recomiendo", "es horrible" / "no es
horrible"). Una bolsa de palabras normal tiene problemas con eso; marcar las
negaciones (texto.tokenizar_negaciones) lo arregla en gran parte.
"""

import csv
import random
from pathlib import Path

import numpy as np

from .experimentos import MODELOS, entrenar
from .metricas import informe
from .texto import NEGADORES, tokenizar

RUTA_RESENAS = Path(__file__).resolve().parent.parent / "datos" / "resenas.csv"
ETIQUETAS_SENTIMIENTO = ("negativo", "positivo")  # 0 = negativo, 1 = positivo

# Cada dominio tiene sus aspectos (de qué se habla) y una frase neutra de contexto.
DOMINIOS = {
    "restaurante": {
        "aspectos": ["la comida", "el servicio", "el local", "el postre", "la atención",
                     "la paella", "el camarero", "la terraza"],
        "neutras": ["Fuimos a cenar el sábado.", "Comimos un menú del día.",
                    "Reservamos para cuatro.", "Pedimos para llevar."],
        "cosa": "el restaurante",
    },
    "producto": {
        "aspectos": ["la batería", "la pantalla", "el envío", "la calidad", "el precio",
                     "el sonido", "el diseño", "el cargador"],
        "neutras": ["Lo compré hace una semana.", "Llegó en dos días.",
                    "Es mi segundo móvil de la marca.", "Lo uso para trabajar."],
        "cosa": "el producto",
    },
    "pelicula": {
        "aspectos": ["la historia", "el final", "la actuación", "la música", "el guion",
                     "la fotografía", "el ritmo", "el protagonista"],
        "neutras": ["La vimos en el cine.", "Dura casi dos horas.",
                    "Es la segunda parte de la saga.", "La vi en versión original."],
        "cosa": "la película",
    },
}

# Adjetivos que valen igual en masculino y femenino, para no liar la gramática.
POSITIVOS = ["genial", "excelente", "increíble", "impresionante", "espectacular",
             "agradable", "estupendo", "brillante"]
NEGATIVOS = ["horrible", "terrible", "decepcionante", "lamentable", "mediocre",
             "insoportable", "pésimo", "desastroso"]

# Frases sin negación: el sentimiento sale directamente de las palabras.
FRASES_POS = [
    "{Aspecto} es {pos}.", "Me encantó {aspecto}, {pos}.", "Lo recomiendo, {aspecto} {pos}.",
    "Repetiremos seguro.", "Muy contentos con {cosa}.", "{Aspecto} me pareció {pos}.",
    "Me gustó mucho {aspecto}.", "Merece la pena.", "Cinco estrellas.",
    "Todo perfecto, {aspecto} {pos}.",
]
FRASES_NEG = [
    "{Aspecto} es {neg}.", "Odié {aspecto}, {neg}.", "{Aspecto} me pareció {neg}.",
    "Una pérdida de dinero.", "Muy decepcionados con {cosa}.", "Una estrella y es mucho.",
    "{Aspecto} fue {neg}.", "Me arrepiento de haberlo elegido.",
    "Todo mal, {aspecto} {neg}.", "Me quejé de {aspecto}.",
]
# Frases CON negación: usan las palabras de la otra polaridad dándoles la vuelta.
FRASES_POS_NEGADAS = [
    "{Aspecto} no es {neg}, todo lo contrario.", "No me decepcionó.", "No tengo ninguna queja.",
    "No está nada mal.", "{Aspecto} no fue {neg} en absoluto.", "Nunca me arrepentiré.",
    "No me quejo de {aspecto}.", "No es una pérdida de dinero.",
]
FRASES_NEG_NEGADAS = [
    "{Aspecto} no es {pos}.", "No lo recomiendo.", "No me gustó {aspecto}.",
    "No merece la pena.", "No repetiremos.", "{Aspecto} no me pareció {pos}.",
    "Nunca más.", "No estamos contentos con {cosa}.",
]


def _frase(plantilla: str, dominio: dict, rng: random.Random) -> str:
    aspecto = rng.choice(dominio["aspectos"])
    return plantilla.format(aspecto=aspecto, Aspecto=aspecto[0].upper() + aspecto[1:],
                            pos=rng.choice(POSITIVOS), neg=rng.choice(NEGATIVOS),
                            cosa=dominio["cosa"])


def generar_resenas(n: int = 1000, prop_negacion: float = 0.45, ruido: float = 0.02,
                    semilla: int = 7) -> list[tuple[str, str]]:
    """Genera n reseñas (texto, etiqueta) sin duplicados, mitad positivas y mitad negativas.

    Cada reseña tiene 1-3 frases de su polaridad (cada una con probabilidad
    `prop_negacion` de ser una frase negada) y a veces una frase neutra delante.
    `ruido` = proporción de etiquetas invertidas, como en el dataset de SMS.
    """
    rng = random.Random(semilla)
    vistas: set[str] = set()
    resenas: list[tuple[str, str]] = []
    intentos = 0
    while len(resenas) < n and intentos < n * 50:
        intentos += 1
        positiva = rng.random() < 0.5
        dominio = DOMINIOS[rng.choice(list(DOMINIOS))]
        frases = []
        if rng.random() < 0.4:
            frases.append(rng.choice(dominio["neutras"]))
        for _ in range(rng.choice([1, 2, 2, 3])):
            negada = rng.random() < prop_negacion
            if positiva:
                pool = FRASES_POS_NEGADAS if negada else FRASES_POS
            else:
                pool = FRASES_NEG_NEGADAS if negada else FRASES_NEG
            frases.append(_frase(rng.choice(pool), dominio, rng))
        texto = " ".join(frases)
        if texto in vistas:
            continue
        vistas.add(texto)
        etiqueta = positiva
        if rng.random() < ruido:
            etiqueta = not etiqueta
        resenas.append((texto, ETIQUETAS_SENTIMIENTO[int(etiqueta)]))
    return resenas


def guardar_resenas(resenas: list[tuple[str, str]], ruta: Path = RUTA_RESENAS) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with open(ruta, "w", newline="", encoding="utf-8") as f:
        escritor = csv.writer(f)
        escritor.writerow(["etiqueta", "texto"])
        for texto, etiqueta in resenas:
            escritor.writerow([etiqueta, texto])


# --- Evaluación: ¿cuánto ayudan las negaciones? ----------------------------

# Frases escritas a mano (no generadas) en parejas casi iguales con sentido contrario.
# Una bolsa de palabras sin negaciones las ve casi idénticas.
PARES_PRUEBA = [
    ("Lo recomiendo.", 1), ("No lo recomiendo.", 0),
    ("Me gustó el final.", 1), ("No me gustó el final.", 0),
    ("La pantalla es horrible.", 0), ("La pantalla no es horrible.", 1),
    ("El servicio fue excelente.", 1), ("El servicio no fue excelente.", 0),
    ("Merece la pena, la música es brillante.", 1), ("No merece la pena, la música no es brillante.", 0),
    ("Me decepcionó la batería.", 0), ("No me decepcionó la batería.", 1),
    ("Repetiremos seguro.", 1), ("No repetiremos.", 0),
    ("La actuación es mediocre.", 0), ("La actuación no es mediocre, es genial.", 1),
]

REPRESENTACIONES_SENTIMIENTO = ("bolsa", "bolsa-negaciones", "tfidf", "tfidf-negaciones",
                                "tfidf-bigramas")


def tiene_negacion(texto: str) -> bool:
    return any(t in NEGADORES for t in tokenizar(texto))


def comparar_sentimiento(tx_train, y_train, tx_test, y_test, alfa=1.0, C=10.0):
    """Una fila por representación × modelo con la exactitud en test, en el
    subconjunto de test con alguna negación y en los PARES_PRUEBA escritos a mano."""
    con_neg = np.array([tiene_negacion(t) for t in tx_test])
    tx_pares = [t for t, _ in PARES_PRUEBA]
    y_pares = np.array([e for _, e in PARES_PRUEBA])
    filas = []
    for rep in REPRESENTACIONES_SENTIMIENTO:
        for mod_nombre in MODELOS:
            vec, mod = entrenar(tx_train, y_train, rep, mod_nombre, alfa=alfa, C=C)
            pred = mod.predecir(vec.transformar(tx_test))
            inf = informe(y_test, pred)
            filas.append({
                "representacion": rep, "modelo": mod_nombre, "terminos": len(vec.vocabulario),
                "exactitud": inf["exactitud"], "f1": inf["f1"],
                "exactitud_con_negacion": float(np.mean(pred[con_neg] == y_test[con_neg])),
                "exactitud_sin_negacion": float(np.mean(pred[~con_neg] == y_test[~con_neg])),
                "pares": float(np.mean(mod.predecir(vec.transformar(tx_pares)) == y_pares)),
            })
    return filas, int(con_neg.sum())
