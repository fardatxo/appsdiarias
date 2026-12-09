"""Comprobador de enlaces rotos en el sitio ya construido.

Recorre todos los .html de la carpeta de salida, apunta los `id` de cada página y
los enlaces que contiene (`href` de <a> y <link>, `src` de <img> y <script>), y
después comprueba cada enlace interno:

- que el fichero al que apunta exista (`blog/hola.html`, `../estilo.css`...);
- que, si lleva ancla (`pagina.html#seccion` o `#seccion`), la página destino tenga
  un elemento con ese `id`.

Los enlaces externos (`https://...`, `mailto:...`, `//cdn...`) no se comprueban:
eso necesitaría conexión y haría la comprobación lenta e impredecible.
"""

import posixpath
import re
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

# Qué atributo mirar en cada etiqueta.
_ATRIBUTOS = {"a": "href", "link": "href", "img": "src", "script": "src", "source": "src"}
_RE_ESQUEMA = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")


@dataclass
class EnlaceRoto:
    origen: str     # página donde está el enlace (relativa a la salida)
    linea: int
    enlace: str     # el enlace tal cual está escrito
    motivo: str

    def __str__(self):
        return f"{self.origen}:{self.linea}: {self.enlace} → {self.motivo}"


class _LectorHTML(HTMLParser):
    """Recoge los ids y los enlaces (con su número de línea) de una página."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids = set()
        self.enlaces = []  # (línea, enlace)

    def handle_starttag(self, etiqueta, atributos):
        atributos = dict(atributos)
        if atributos.get("id"):
            self.ids.add(atributos["id"])
        if etiqueta == "a" and atributos.get("name"):  # anclas al estilo antiguo
            self.ids.add(atributos["name"])
        nombre = _ATRIBUTOS.get(etiqueta)
        if nombre and atributos.get(nombre) is not None:
            self.enlaces.append((self.getpos()[0], atributos[nombre].strip()))

    handle_startendtag = handle_starttag


def es_externo(enlace):
    """True para enlaces con esquema (http:, mailto:, data:...) o que empiezan por //."""
    return bool(_RE_ESQUEMA.match(enlace)) or enlace.startswith("//")


def leer_paginas_html(salida):
    """Devuelve {ruta relativa con '/': _LectorHTML} de todos los .html de la salida."""
    paginas = {}
    for ruta in sorted(Path(salida).rglob("*.html")):
        lector = _LectorHTML()
        lector.feed(ruta.read_text(encoding="utf-8", errors="replace"))
        paginas[ruta.relative_to(salida).as_posix()] = lector
    return paginas


def _resolver(origen, ruta_enlace):
    """Ruta (relativa a la salida) a la que apunta un enlace desde la página `origen`.

    Devuelve None si el enlace se sale de la carpeta del sitio (demasiados '../').
    """
    if ruta_enlace.startswith("/"):
        combinada = ruta_enlace.lstrip("/")  # absoluto: desde la raíz del sitio
    else:
        combinada = posixpath.join(posixpath.dirname(origen), ruta_enlace)
    normal = posixpath.normpath(combinada)
    if normal == ".":
        return ""
    if normal.startswith(".."):
        return None
    return normal


def comprobar(salida):
    """Comprueba los enlaces internos de la carpeta `salida`. Devuelve (rotos, total)."""
    salida = Path(salida)
    paginas = leer_paginas_html(salida)
    rotos, total = [], 0

    for origen, lector in paginas.items():
        for linea, enlace in lector.enlaces:
            if not enlace or es_externo(enlace):
                continue
            total += 1
            partes = urlsplit(enlace)
            ruta, ancla = unquote(partes.path), unquote(partes.fragment)

            # Solo ancla: '#seccion' apunta a la misma página.
            if not ruta:
                if ancla and ancla not in lector.ids:
                    rotos.append(EnlaceRoto(origen, linea, enlace, f"no hay ningún id={ancla!r} en esta página"))
                continue

            destino = _resolver(origen, ruta)
            if destino is None:
                rotos.append(EnlaceRoto(origen, linea, enlace, "se sale de la carpeta del sitio"))
                continue
            # Un enlace a una carpeta ('blog/') sirve su index.html.
            if destino == "" or (salida / destino).is_dir():
                destino = posixpath.join(destino, "index.html") if destino else "index.html"
            if not (salida / destino).is_file():
                rotos.append(EnlaceRoto(origen, linea, enlace, f"no existe {destino}"))
                continue
            if ancla and destino in paginas and ancla not in paginas[destino].ids:
                rotos.append(EnlaceRoto(origen, linea, enlace, f"{destino} no tiene ningún id={ancla!r}"))

    return rotos, total
