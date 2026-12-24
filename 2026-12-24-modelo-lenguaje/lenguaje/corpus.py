"""Corpus: de texto a listas de símbolos (palabras o caracteres) y partición train/val/test."""

import re
from pathlib import Path

import numpy as np

from .gramatica import generar_frases

DATOS = Path(__file__).resolve().parent.parent / "datos"
CORPUS_README = DATOS / "readmes.txt"

# Palabra (con tildes, ñ y números), o un signo de puntuación suelto
_TOKEN = re.compile(r"\w+|[^\w\s]", re.UNICODE)
# Fin de frase: . ! ? seguidos de espacio, o salto de línea
_FIN_FRASE = re.compile(r"(?<=[.!?])\s+|\n+")


def tokenizar(texto):
    """'¡Hola, mundo!' → ['¡', 'hola', ',', 'mundo', '!'] (en minúsculas)."""
    return _TOKEN.findall(texto.lower())


def partir_en_frases(texto):
    """Corta un texto en frases no vacías."""
    return [f.strip() for f in _FIN_FRASE.split(texto) if f.strip()]


def a_simbolos(frase, nivel):
    """Una frase (texto) como lista de símbolos: palabras o caracteres."""
    if nivel == "palabras":
        return tokenizar(frase)
    if nivel == "caracteres":
        # Espacios repetidos fuera; se conserva la caja para que el texto generado se lea bien
        return list(re.sub(r"\s+", " ", frase))
    raise ValueError(f"Nivel desconocido: {nivel!r} (usa 'palabras' o 'caracteres')")


def unir(simbolos, nivel):
    """Lo contrario de a_simbolos, para enseñar texto generado."""
    if nivel == "caracteres":
        return "".join(simbolos)
    texto = " ".join(simbolos)
    # Quita el espacio antes de los signos que van pegados a la palabra anterior
    texto = re.sub(r" ([.,;:!?)\]])", r"\1", texto)
    return re.sub(r"([¿¡(\[]) ", r"\1", texto)


def partir(frases, val=0.1, test=0.1, semilla=0):
    """Baraja las frases y las separa en train, validación y test."""
    orden = np.random.default_rng(semilla).permutation(len(frases))
    n_test, n_val = int(len(frases) * test), int(len(frases) * val)
    test_idx, val_idx = orden[:n_test], orden[n_test:n_test + n_val]
    train_idx = orden[n_test + n_val:]
    tomar = lambda idx: [frases[i] for i in sorted(idx)]
    return tomar(train_idx), tomar(val_idx), tomar(test_idx)


class Corpus:
    """Frases ya convertidas a símbolos, separadas en train/val/test."""

    def __init__(self, nombre, nivel, train, val, test, logps_test=None):
        self.nombre, self.nivel = nombre, nivel
        self.train, self.val, self.test = train, val, test
        self.logps_test = logps_test  # solo en la gramática: probabilidad real de cada frase

    def resumen(self):
        n = lambda frases: sum(len(f) for f in frases)
        vocab = {s for f in self.train for s in f}
        return (f"{self.nombre} ({self.nivel}): {len(self.train)}/{len(self.val)}/"
                f"{len(self.test)} frases train/val/test, {n(self.train)} símbolos de "
                f"train, {len(vocab)} símbolos distintos")


def corpus_gramatica(n_train=5000, n_val=1000, n_test=1000, semilla=0):
    """Frases de la gramática de juguete. Cada parte con su semilla: nunca se mezclan."""
    train, _ = generar_frases(n_train, semilla)
    val, _ = generar_frases(n_val, semilla + 1000)
    test, logps = generar_frases(n_test, semilla + 2000)
    return Corpus("gramática", "palabras", train, val, test, logps)


def corpus_texto(texto, nivel="palabras", nombre="texto", semilla=0, minimo=3):
    """Un texto cualquiera. Se descartan frases de menos de `minimo` palabras."""
    frases = [a_simbolos(f, nivel) for f in partir_en_frases(texto)
              if len(tokenizar(f)) >= minimo]
    if len(frases) < 10:
        raise ValueError("El texto es demasiado corto: hacen falta al menos 10 frases")
    train, val, test = partir(frases, semilla=semilla)
    return Corpus(nombre, nivel, train, val, test)


def corpus_readmes(nivel="palabras", semilla=0):
    """Los README de los proyectos anteriores del repo (copiados en datos/readmes.txt)."""
    texto = CORPUS_README.read_text(encoding="utf-8")
    return corpus_texto(texto, nivel, "readmes", semilla)


def cargar(nombre, nivel="palabras", semilla=0, n_train=5000):
    """Corpus por nombre: 'gramatica', 'readmes' o la ruta de un fichero de texto."""
    if nombre in ("gramatica", "gramática"):
        if nivel != "palabras":
            raise ValueError("La gramática solo está a nivel de palabras")
        return corpus_gramatica(n_train=n_train, semilla=semilla)
    if nombre == "readmes":
        return corpus_readmes(nivel, semilla)
    ruta = Path(nombre)
    if not ruta.is_file():
        raise ValueError(f"No existe el corpus ni el fichero: {nombre}")
    return corpus_texto(ruta.read_text(encoding="utf-8"), nivel, ruta.stem, semilla)
