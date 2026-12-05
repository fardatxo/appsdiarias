"""Guardar y cargar la tabla Q en JSON.

JSON es texto legible: se puede abrir el fichero y ver los números. Junto a la
tabla se guardan los datos necesarios para no mezclar tablas de mapas distintos
(nombre del mapa, tamaño) y los hiperparámetros con los que se entrenó.
"""

import json
from pathlib import Path

import numpy as np

VERSION = 1


def guardar_q(agente, entorno, ruta, mapa=None, extra=None):
    """Escribe la tabla Q del agente y sus metadatos en `ruta` (JSON)."""
    datos = {
        "version": VERSION,
        "agente": getattr(agente, "nombre", "tabular"),
        "mapa": mapa,
        "filas": entorno.filas,
        "n_estados": int(entorno.n_estados),
        "n_acciones": int(entorno.n_acciones),
        "alfa": agente.alfa,
        "gamma": agente.gamma,
        "extra": extra or {},
        # Redondeo a 6 decimales: el fichero queda más pequeño y no se pierde nada útil.
        "q": np.round(agente.q, 6).tolist(),
    }
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
    return ruta


def cargar_q(ruta, entorno=None):
    """Lee un JSON de guardar_q(). Si se pasa `entorno`, comprueba que el mapa
    coincide (mismas filas) para no usar una tabla en un mundo que no es el suyo.
    Devuelve (q, datos)."""
    ruta = Path(ruta)
    if not ruta.exists():
        raise FileNotFoundError(f"No existe el fichero {ruta}")
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError(f"{ruta} no es un JSON válido: {error}") from None
    if datos.get("version") != VERSION or "q" not in datos:
        raise ValueError(f"{ruta} no es una tabla Q guardada por este programa")
    q = np.array(datos["q"], dtype=float)
    if q.shape != (datos["n_estados"], datos["n_acciones"]):
        raise ValueError("La tabla Q no tiene el tamaño indicado en el fichero")
    if entorno is not None and list(datos["filas"]) != list(entorno.filas):
        raise ValueError(f"La tabla de {ruta} es de otro mapa ('{datos.get('mapa')}')")
    return q, datos
