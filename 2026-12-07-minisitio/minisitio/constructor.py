"""Construcción del sitio: lee contenido/, aplica la plantilla y escribe salida/.

Estructura de un sitio:

    mi-sitio/
    ├── sitio.json        ← título, descripción, autor...
    ├── contenido/        ← páginas en Markdown (pueden ir en subcarpetas)
    ├── plantillas/
    │   └── base.html     ← HTML con huecos {{ pagina.titulo }}, {{ contenido }}...
    └── estaticos/        ← CSS, imágenes... se copian tal cual
"""

import html
import json
import re
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import frontmatter, markdown


class ErrorSitio(Exception):
    """Error al construir el sitio, con un mensaje pensado para el usuario."""


@dataclass
class Pagina:
    """Una página del sitio ya leída y convertida."""

    origen: Path          # ruta del .md relativa a contenido/
    metadatos: dict
    html: str             # cuerpo ya convertido a HTML

    @property
    def destino(self):
        """Ruta del .html de salida (relativa a salida/)."""
        return self.origen.with_suffix(".html")

    @property
    def url(self):
        """URL relativa a la raíz del sitio, con barras '/' siempre."""
        return self.destino.as_posix()

    @property
    def raiz(self):
        """Prefijo para llegar a la raíz desde esta página: '', '../', '../../'..."""
        return "../" * (len(self.origen.parts) - 1)

    @property
    def titulo(self):
        return self.metadatos.get("titulo") or self.origen.stem.replace("-", " ").capitalize()


@dataclass
class Resultado:
    """Resumen de una construcción, para mostrarlo por pantalla."""

    paginas: list = field(default_factory=list)
    borradores: int = 0
    estaticos: int = 0
    segundos: float = 0.0


# --- Plantillas (versión sencilla: solo sustitución de variables) ----------

_RE_VARIABLE = re.compile(r"\{\{\s*([\w.]+)\s*\}\}")


def _buscar(contexto, nombre):
    """Busca 'a.b.c' en un diccionario anidado. Devuelve '' si no existe."""
    valor = contexto
    for parte in nombre.split("."):
        if isinstance(valor, dict) and parte in valor:
            valor = valor[parte]
        else:
            return ""
    return valor


def rellenar_plantilla(plantilla, contexto, sin_escapar=("contenido",)):
    """Sustituye cada {{ variable }} por su valor.

    Los valores se escapan (para que un '<' en un título no rompa el HTML),
    salvo los indicados en `sin_escapar`, que ya son HTML generado por nosotros.
    """

    def sustituir(m):
        nombre = m.group(1)
        valor = _buscar(contexto, nombre)
        if isinstance(valor, list):
            valor = ", ".join(str(v) for v in valor)
        texto = str(valor)
        return texto if nombre in sin_escapar else html.escape(texto)

    return _RE_VARIABLE.sub(sustituir, plantilla)


# --- Lectura del sitio -----------------------------------------------------

def cargar_config(carpeta):
    """Lee sitio.json (si no existe, se usan valores por defecto)."""
    config = {"titulo": "Mi sitio", "descripcion": "", "autor": "", "salida": "salida"}
    ruta = carpeta / "sitio.json"
    if ruta.exists():
        try:
            config.update(json.loads(ruta.read_text(encoding="utf-8")))
        except json.JSONDecodeError as e:
            raise ErrorSitio(f"sitio.json no es JSON válido (línea {e.lineno}): {e.msg}") from None
    return config


def leer_paginas(carpeta_contenido, incluir_borradores=False):
    """Lee y convierte todos los .md. Devuelve (páginas, nº de borradores omitidos)."""
    paginas, borradores = [], 0
    for ruta in sorted(carpeta_contenido.rglob("*.md")):
        relativa = ruta.relative_to(carpeta_contenido)
        texto = ruta.read_text(encoding="utf-8")
        try:
            metadatos, cuerpo = frontmatter.separar(texto)
        except frontmatter.ErrorFrontmatter as e:
            raise ErrorSitio(f"{relativa}: {e}") from None
        if metadatos.get("borrador") and not incluir_borradores:
            borradores += 1
            continue
        # Si no hay título en los metadatos, vale el primer "# Título" del texto.
        if "titulo" not in metadatos:
            titulo = markdown.extraer_titulo(cuerpo)
            if titulo:
                metadatos["titulo"] = titulo
        paginas.append(Pagina(relativa, metadatos, markdown.convertir(cuerpo)))
    return paginas, borradores


def _contexto(pagina, config):
    """Variables disponibles en la plantilla para una página."""
    datos_pagina = dict(pagina.metadatos)
    datos_pagina.update(titulo=pagina.titulo, url=pagina.url)
    if "fecha" in datos_pagina:
        datos_pagina["fecha"] = datos_pagina["fecha"].isoformat()
    return {"sitio": config, "pagina": datos_pagina, "contenido": pagina.html, "raiz": pagina.raiz}


# --- Construcción ----------------------------------------------------------

def construir(carpeta, incluir_borradores=False):
    """Construye el sitio de `carpeta` y devuelve un Resultado."""
    inicio = time.perf_counter()
    carpeta = Path(carpeta)
    contenido = carpeta / "contenido"
    if not contenido.is_dir():
        raise ErrorSitio(f"no encuentro la carpeta {contenido} (¿es esta la carpeta del sitio?)")

    config = cargar_config(carpeta)
    ruta_plantilla = carpeta / "plantillas" / "base.html"
    if not ruta_plantilla.exists():
        raise ErrorSitio(f"falta la plantilla {ruta_plantilla}")
    plantilla = ruta_plantilla.read_text(encoding="utf-8")

    salida = carpeta / config["salida"]
    # Se empieza siempre de cero para no dejar páginas viejas que ya no existen.
    if salida.exists():
        shutil.rmtree(salida)
    salida.mkdir(parents=True)

    resultado = Resultado()
    resultado.paginas, resultado.borradores = leer_paginas(contenido, incluir_borradores)
    for pagina in resultado.paginas:
        destino = salida / pagina.destino
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(rellenar_plantilla(plantilla, _contexto(pagina, config)), encoding="utf-8")

    # Ficheros estáticos: se copian sin tocar, respetando las subcarpetas.
    estaticos = carpeta / "estaticos"
    if estaticos.is_dir():
        for ruta in estaticos.rglob("*"):
            if ruta.is_file():
                destino = salida / ruta.relative_to(estaticos)
                destino.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(ruta, destino)
                resultado.estaticos += 1

    resultado.segundos = time.perf_counter() - inicio
    return resultado
