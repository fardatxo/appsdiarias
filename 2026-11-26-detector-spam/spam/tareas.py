"""Las dos tareas del proyecto (spam y sentimiento) con su configuración por defecto,
y una función para tener un modelo listo: cargarlo del JSON o, si no existe,
entrenarlo con todos los datos y guardarlo."""

from pathlib import Path

import numpy as np

from .datos import ETIQUETAS, RUTA_CSV, cargar_csv, dividir_train_test, generar_mensajes, guardar_csv
from .experimentos import entrenar
from .metricas import informe
from .persistencia import cargar_modelo, guardar_modelo
from .sentimiento import ETIQUETAS_SENTIMIENTO, RUTA_RESENAS, generar_resenas, guardar_resenas

CARPETA_MODELOS = Path(__file__).resolve().parent.parent / "modelos"

# La configuración por defecto de cada tarea es la que mejor salió en sus pruebas
# (ver README): logística + TF-IDF para spam (aguanta bien las erratas) y Naive Bayes
# con negaciones marcadas para las reseñas.
TAREAS = {
    "spam": {
        "descripcion": "SMS spam / ham",
        "csv": RUTA_CSV,
        "etiquetas": ETIQUETAS,
        "repr": "tfidf",
        "modelo": "logistica",
        "alfa": 1.0,
        "C": 10.0,
    },
    "sentimiento": {
        "descripcion": "reseñas positivas / negativas",
        "csv": RUTA_RESENAS,
        "etiquetas": ETIQUETAS_SENTIMIENTO,
        "repr": "bolsa-negaciones",
        "modelo": "bayes",
        "alfa": 1.0,
        "C": 10.0,
    },
}


def config(tarea: str) -> dict:
    if tarea not in TAREAS:
        raise ValueError(f"Tarea desconocida: {tarea!r}. Opciones: {', '.join(TAREAS)}")
    return TAREAS[tarea]


def cargar_datos(tarea: str, csv: Path | None = None):
    """(textos, y) de la tarea. Si el CSV por defecto no existe, lo genera (semilla fija)."""
    cfg = config(tarea)
    ruta = Path(csv) if csv else cfg["csv"]
    if not ruta.exists() and csv is None:
        if tarea == "spam":
            guardar_csv(generar_mensajes(), ruta)
        else:
            guardar_resenas(generar_resenas(), ruta)
    return cargar_csv(ruta, cfg["etiquetas"])


def entrenar_tarea(tarea: str, representacion=None, modelo=None, alfa=None, C=None,
                   csv=None, semilla: int = 0):
    """Entrena con TODOS los datos (para usar el modelo) y mide antes en un test
    aparte (25 %) para guardar unas métricas honestas en los metadatos.

    Devuelve (vectorizador, modelo, meta)."""
    cfg = config(tarea)
    representacion = representacion or cfg["repr"]
    modelo = modelo or cfg["modelo"]
    alfa = cfg["alfa"] if alfa is None else alfa
    C = cfg["C"] if C is None else C
    textos, y = cargar_datos(tarea, csv)

    tx_train, tx_test, y_train, y_test = dividir_train_test(textos, y, semilla=semilla)
    vec, mod = entrenar(tx_train, y_train, representacion, modelo, alfa=alfa, C=C)
    inf = informe(y_test, mod.predecir(vec.transformar(tx_test)))
    metricas_test = {k: round(float(inf[k]), 4) for k in ("exactitud", "precision", "recall", "f1")}

    vec, mod = entrenar(textos, y, representacion, modelo, alfa=alfa, C=C)
    meta = {
        "tarea": tarea,
        "etiquetas": list(cfg["etiquetas"]),
        "representacion": representacion,
        "modelo": modelo,
        "alfa": alfa,
        "C": C,
        "n_textos": len(textos),
        "proporcion_clase_1": round(float(np.mean(y)), 4),
        "metricas_test": metricas_test,
    }
    return vec, mod, meta


def ruta_modelo(tarea: str, carpeta: Path = CARPETA_MODELOS) -> Path:
    return Path(carpeta) / f"{tarea}.json"


def cargar_o_entrenar(tarea: str, carpeta: Path = CARPETA_MODELOS):
    """Carga modelos/<tarea>.json; si no existe, entrena la configuración por
    defecto, la guarda y la devuelve. Devuelve (vec, modelo, meta)."""
    ruta = ruta_modelo(tarea, carpeta)
    if ruta.exists():
        return cargar_modelo(ruta)
    vec, mod, meta = entrenar_tarea(tarea)
    guardar_modelo(ruta, vec, mod, meta)
    return vec, mod, meta
