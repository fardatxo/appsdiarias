"""Guardar y cargar un modelo entrenado (vectorizador + modelo) en un fichero JSON.

Entrenar cuesta tiempo; predecir, casi nada. En una aplicación real se entrena una
vez, se guarda el resultado y la aplicación solo lo carga. Usamos JSON (y no
pickle) porque:
  - se puede abrir y leer: el vocabulario, los idf y los pesos están a la vista;
  - cargar un pickle de otra persona puede ejecutar código arbitrario, un JSON no;
  - Python escribe los float en JSON con todos sus dígitos (repr), así que al
    cargar se recuperan EXACTAMENTE los mismos números y las mismas predicciones.

Lo que hay que guardar es justo lo que se aprendió al entrenar:
  - vectorizador: opciones + vocabulario (en orden de columnas) + idf si es TF-IDF;
  - Naive Bayes: clases, log P(clase) y log P(término | clase);
  - regresión logística: pesos w, sesgo b y C.
"""

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from .bayes import NaiveBayesMultinomial
from .logistica import RegresionLogistica
from .vectorizador import BolsaDePalabras, VectorizadorTfIdf

VERSION_FORMATO = 1


def _bolsa_a_dict(bolsa: BolsaDePalabras) -> dict:
    return {
        "min_frecuencia": bolsa.min_frecuencia,
        "max_palabras": bolsa.max_palabras,
        "quitar_vacias": bolsa.quitar_vacias,
        "ngramas": list(bolsa.ngramas),
        "analizador": bolsa.analizador,
        "vocabulario": bolsa.palabras,  # lista en el orden de las columnas
    }


def _bolsa_desde_dict(d: dict) -> BolsaDePalabras:
    bolsa = BolsaDePalabras(min_frecuencia=d["min_frecuencia"], max_palabras=d["max_palabras"],
                            quitar_vacias=d["quitar_vacias"], ngramas=tuple(d["ngramas"]),
                            analizador=d["analizador"])
    bolsa.vocabulario = {t: i for i, t in enumerate(d["vocabulario"])}
    return bolsa


def vectorizador_a_dict(vec) -> dict:
    if isinstance(vec, VectorizadorTfIdf):
        if vec.tfidf.idf_ is None:
            raise RuntimeError("El vectorizador no está entrenado")
        return {"tipo": "tfidf", "sublineal": vec.tfidf.sublineal,
                "normalizar": vec.tfidf.normalizar, "idf": vec.tfidf.idf_.tolist(),
                "bolsa": _bolsa_a_dict(vec.bolsa)}
    if isinstance(vec, BolsaDePalabras):
        if not vec.vocabulario:
            raise RuntimeError("El vectorizador no está entrenado")
        return {"tipo": "bolsa", "bolsa": _bolsa_a_dict(vec)}
    raise TypeError(f"No sé guardar vectorizadores de tipo {type(vec).__name__}")


def vectorizador_desde_dict(d: dict):
    if d["tipo"] == "bolsa":
        return _bolsa_desde_dict(d["bolsa"])
    if d["tipo"] == "tfidf":
        vec = VectorizadorTfIdf(sublineal=d["sublineal"])
        vec.tfidf.normalizar = d["normalizar"]
        vec.bolsa = _bolsa_desde_dict(d["bolsa"])
        vec.tfidf.idf_ = np.array(d["idf"], dtype=np.float64)
        if len(vec.tfidf.idf_) != len(vec.bolsa.vocabulario):
            raise ValueError("Fichero corrupto: idf y vocabulario tienen tamaños distintos")
        return vec
    raise ValueError(f"Tipo de vectorizador desconocido: {d['tipo']!r}")


def modelo_a_dict(modelo) -> dict:
    if isinstance(modelo, NaiveBayesMultinomial):
        modelo._comprobar()
        return {"tipo": "bayes", "alfa": modelo.alfa, "clases": modelo.clases_.tolist(),
                "log_prior": modelo.log_prior_.tolist(),
                "log_verosimilitud": modelo.log_verosimilitud_.tolist()}
    if isinstance(modelo, RegresionLogistica):
        modelo._comprobar()
        return {"tipo": "logistica", "C": modelo.C, "w": modelo.w_.tolist(),
                "b": float(modelo.b_), "iteraciones": modelo.iteraciones_}
    raise TypeError(f"No sé guardar modelos de tipo {type(modelo).__name__}")


def modelo_desde_dict(d: dict):
    if d["tipo"] == "bayes":
        m = NaiveBayesMultinomial(alfa=d["alfa"])
        m.clases_ = np.array(d["clases"])
        m.log_prior_ = np.array(d["log_prior"], dtype=np.float64)
        m.log_verosimilitud_ = np.array(d["log_verosimilitud"], dtype=np.float64)
        return m
    if d["tipo"] == "logistica":
        m = RegresionLogistica(C=d["C"])
        m.w_ = np.array(d["w"], dtype=np.float64)
        m.b_ = float(d["b"])
        m.iteraciones_ = d.get("iteraciones", 0)
        return m
    raise ValueError(f"Tipo de modelo desconocido: {d['tipo']!r}")


def guardar_modelo(ruta, vec, modelo, meta: dict | None = None) -> Path:
    """Escribe el JSON y devuelve la ruta. `meta` guarda información extra (tarea,
    etiquetas, métricas…) que no hace falta para predecir pero sí para entenderlo."""
    ruta = Path(ruta)
    datos = {
        "formato": VERSION_FORMATO,
        "creado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "meta": meta or {},
        "vectorizador": vectorizador_a_dict(vec),
        "modelo": modelo_a_dict(modelo),
    }
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False)
    return ruta


def cargar_modelo(ruta):
    """Devuelve (vectorizador, modelo, meta) listos para predecir."""
    ruta = Path(ruta)
    if not ruta.exists():
        raise FileNotFoundError(f"No existe el modelo {ruta}. Créalo con: python main.py entrenar")
    try:
        with open(ruta, encoding="utf-8") as f:
            datos = json.load(f)
    except json.JSONDecodeError as error:
        raise ValueError(f"{ruta} no es un JSON válido: {error}") from error
    if datos.get("formato") != VERSION_FORMATO:
        raise ValueError(f"Formato de modelo no soportado: {datos.get('formato')!r}")
    vec = vectorizador_desde_dict(datos["vectorizador"])
    modelo = modelo_desde_dict(datos["modelo"])
    n_vocab = len(vec.vocabulario)
    n_pesos = (len(modelo.w_) if isinstance(modelo, RegresionLogistica)
               else modelo.log_verosimilitud_.shape[1])
    if n_vocab != n_pesos:
        raise ValueError(f"Fichero corrupto: {n_vocab} términos pero {n_pesos} pesos")
    return vec, modelo, datos.get("meta", {})
