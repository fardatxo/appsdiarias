"""Comando `nuevo`: crea un sitio desde cero o una entrada nueva del blog."""

import datetime
import json
import shutil
from pathlib import Path

from .constructor import ErrorSitio
from .plantillas import slug

ESQUELETO = Path(__file__).parent / "esqueleto"


def crear_sitio(carpeta, titulo="Mi sitio", hoy=None):
    """Copia el esqueleto en `carpeta` (que no debe existir o estar vacía).

    Devuelve la lista de ficheros creados (rutas relativas).
    """
    carpeta = Path(carpeta)
    if carpeta.exists() and any(carpeta.iterdir()):
        raise ErrorSitio(f"la carpeta {carpeta} ya existe y no está vacía")
    hoy = (hoy or datetime.date.today()).isoformat()
    creados = []
    for origen in sorted(ESQUELETO.rglob("*")):
        if not origen.is_file():
            continue
        relativa = origen.relative_to(ESQUELETO)
        destino = carpeta / relativa
        destino.parent.mkdir(parents=True, exist_ok=True)
        if origen.suffix == ".md":
            texto = origen.read_text(encoding="utf-8")
            destino.write_text(texto.replace("__TITULO__", titulo).replace("__FECHA__", hoy), encoding="utf-8")
        elif origen.name == "sitio.json":
            # json.dumps para que unas comillas en el título no rompan el JSON.
            config = json.loads(origen.read_text(encoding="utf-8"))
            config["titulo"] = titulo
            destino.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        else:
            shutil.copy2(origen, destino)
        creados.append(relativa.as_posix())
    return creados


def crear_entrada(carpeta_sitio, titulo, etiquetas=(), hoy=None, carpeta_blog="blog"):
    """Crea contenido/<carpeta_blog>/<slug>.md como borrador. Devuelve su ruta."""
    contenido = Path(carpeta_sitio) / "contenido"
    if not contenido.is_dir():
        raise ErrorSitio(f"no encuentro {contenido} (¿es esta la carpeta del sitio?)")
    if not titulo.strip():
        raise ErrorSitio("la entrada necesita un título")
    ruta = contenido / carpeta_blog / f"{slug(titulo)}.md"
    if ruta.exists():
        raise ErrorSitio(f"ya existe {ruta}; elige otro título")
    hoy = (hoy or datetime.date.today()).isoformat()
    lineas = ["---", f"titulo: {titulo.strip()}", f"fecha: {hoy}"]
    if etiquetas:
        lineas.append("etiquetas: " + ", ".join(etiquetas))
    # Nace como borrador para no publicarla sin querer: quita la línea cuando esté lista.
    lineas += ["borrador: sí", "---", "", "Escribe aquí tu entrada en **Markdown**.", ""]
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text("\n".join(lineas), encoding="utf-8")
    return ruta
