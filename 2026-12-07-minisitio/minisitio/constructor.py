"""Construcción del sitio: lee contenido/, aplica las plantillas y escribe salida/.

Estructura de un sitio:

    mi-sitio/
    ├── sitio.json        ← título, descripción, autor, url...
    ├── contenido/        ← páginas en Markdown (pueden ir en subcarpetas)
    ├── plantillas/       ← base.html y las que la extienden (entrada.html, inicio.html...)
    └── estaticos/        ← CSS, imágenes... se copian tal cual

Toda página con `fecha` en sus metadatos es una **entrada del blog**: aparece en
`sitio.entradas` (de la más nueva a la más antigua), en las páginas de sus etiquetas
y en el feed RSS.
"""

import html
import json
import re
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import frontmatter, markdown
from .plantillas import Entorno, ErrorPlantilla, Seguro, filtro_recortar, slug


class ErrorSitio(Exception):
    """Error al construir el sitio, con un mensaje pensado para el usuario."""


@dataclass
class Pagina:
    """Una página del sitio ya leída y convertida."""

    origen: Path          # ruta del .md relativa a contenido/
    metadatos: dict
    html: str             # cuerpo ya convertido a HTML
    encabezados: list = field(default_factory=list)  # para la tabla de contenidos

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

    @property
    def fecha(self):
        return self.metadatos.get("fecha")

    @property
    def etiquetas(self):
        return self.metadatos.get("etiquetas") or []

    @property
    def es_entrada(self):
        return self.fecha is not None

    @property
    def resumen(self):
        """El metadato 'resumen' o, si no hay, el texto del primer párrafo recortado."""
        if self.metadatos.get("resumen"):
            return self.metadatos["resumen"]
        m = re.search(r"<p>(.*?)</p>", self.html, re.S)
        if not m:
            return ""
        texto = html.unescape(re.sub(r"<[^>]+>", "", m.group(1)))
        return filtro_recortar(" ".join(texto.split()), 200)


@dataclass
class Resultado:
    """Resumen de una construcción, para mostrarlo por pantalla."""

    paginas: list = field(default_factory=list)
    extras: list = field(default_factory=list)   # páginas generadas: etiquetas, feed...
    borradores: int = 0
    estaticos: int = 0
    segundos: float = 0.0


# --- Compatibilidad con la versión del día 1 -------------------------------

def rellenar_plantilla(plantilla, contexto, sin_escapar=("contenido",)):
    """Renderiza un texto de plantilla. Los valores de `sin_escapar` se tratan como HTML seguro."""
    contexto = {k: (Seguro(v) if k in sin_escapar and isinstance(v, str) else v)
                for k, v in contexto.items()}
    try:
        return Entorno().renderizar_texto(plantilla, contexto)
    except ErrorPlantilla as e:
        raise ErrorSitio(str(e)) from None


# --- Lectura del sitio -----------------------------------------------------

def cargar_config(carpeta):
    """Lee sitio.json (si no existe, se usan valores por defecto)."""
    config = {"titulo": "Mi sitio", "descripcion": "", "autor": "", "url": "", "salida": "salida"}
    ruta = carpeta / "sitio.json"
    if ruta.exists():
        try:
            datos = json.loads(ruta.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            raise ErrorSitio(f"sitio.json no es JSON válido (línea {e.lineno}): {e.msg}") from None
        if not isinstance(datos, dict):
            raise ErrorSitio("sitio.json debe ser un objeto: { \"titulo\": \"...\", ... }")
        config.update(datos)
    salida = str(config.get("salida") or "salida")
    # La salida se borra en cada construcción: nunca puede ser la propia carpeta del sitio
    # ni una de sus carpetas de trabajo.
    if Path(salida).is_absolute() or ".." in Path(salida).parts or \
            Path(salida).parts[:1] in (("contenido",), ("plantillas",), ("estaticos",), (".",), ()):
        raise ErrorSitio(f"sitio.json: 'salida' no válida ({salida!r}); usa una subcarpeta como \"salida\"")
    config["salida"] = salida
    return config


def leer_paginas(carpeta_contenido, incluir_borradores=False):
    """Lee y convierte todos los .md. Devuelve (páginas, nº de borradores omitidos)."""
    paginas, borradores = [], 0
    for ruta in sorted(carpeta_contenido.rglob("*.md")):
        relativa = ruta.relative_to(carpeta_contenido)
        try:
            texto = ruta.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            raise ErrorSitio(f"{relativa}: no está guardado en UTF-8 (guárdalo con esa codificación)") from None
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
        cuerpo_html, encabezados = markdown.convertir_con_indice(cuerpo)
        paginas.append(Pagina(relativa, metadatos, cuerpo_html, encabezados))
    return paginas, borradores


# --- Datos para las plantillas ---------------------------------------------

def _datos_pagina(pagina):
    """Diccionario con lo que una plantilla puede usar de una página."""
    datos = dict(pagina.metadatos)
    datos.update(titulo=pagina.titulo, url=pagina.url, fecha=pagina.fecha,
                 etiquetas=pagina.etiquetas, resumen=pagina.resumen,
                 indice=[e for e in pagina.encabezados if 2 <= e["nivel"] <= 3],
                 indice_html=Seguro(markdown.indice_html(pagina.encabezados)))
    return datos


def agrupar_etiquetas(entradas):
    """Lista de etiquetas {nombre, slug, url, total, entradas}, ordenada por nombre.

    Se agrupan por slug, así 'Python' y 'python' son la misma etiqueta.
    """
    grupos = {}
    for entrada in entradas:
        # Diccionario por slug: si una entrada repite etiqueta ('Web, web') cuenta una vez.
        for clave, nombre in {slug(n): n for n in reversed(entrada["etiquetas"])}.items():
            grupo = grupos.setdefault(clave, {"nombre": nombre, "slug": clave,
                                              "url": f"etiquetas/{clave}.html", "entradas": []})
            grupo["entradas"].append(entrada)
    for grupo in grupos.values():
        grupo["total"] = len(grupo["entradas"])
    return sorted(grupos.values(), key=lambda g: g["slug"])


def datos_del_sitio(paginas, config):
    """Variable `sitio` de las plantillas: la configuración + entradas + etiquetas."""
    todas = {p.url: _datos_pagina(p) for p in paginas}
    entradas = sorted((todas[p.url] for p in paginas if p.es_entrada),
                      key=lambda e: (e["fecha"], e["url"]), reverse=True)
    # Enlaces entre entradas: 'anterior' es la más antigua, 'siguiente' la más nueva.
    for i, entrada in enumerate(entradas):
        entrada["siguiente"] = entradas[i - 1] if i > 0 else None
        entrada["anterior"] = entradas[i + 1] if i + 1 < len(entradas) else None
    sitio = dict(config)
    sitio.update(paginas=list(todas.values()), entradas=entradas,
                 etiquetas=agrupar_etiquetas(entradas))
    return sitio, todas


def elegir_plantilla(pagina, entorno):
    """La de los metadatos ('plantilla: x.html') o, si no, entrada.html / pagina.html / base.html."""
    if pagina.metadatos.get("plantilla"):
        return pagina.metadatos["plantilla"]
    candidatas = (["entrada.html"] if pagina.es_entrada else []) + ["pagina.html", "base.html"]
    for nombre in candidatas:
        if entorno.existe(nombre):
            return nombre
    raise ErrorSitio(f"{pagina.origen.as_posix()}: no hay plantilla (crea plantillas/base.html)")


# Plantilla interna del feed RSS 2.0 (el escape HTML también vale para XML).
PLANTILLA_FEED = """<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0">
<channel>
  <title>{{ sitio.titulo }}</title>
  <link>{{ base }}/</link>
  <description>{{ sitio.descripcion }}</description>
  <language>es</language>
{% si sitio.entradas %}
  <lastBuildDate>{{ sitio.entradas.0.fecha | fecha("rfc822") }}</lastBuildDate>
{% fin %}
{% para e en sitio.entradas | limite(20) %}
  <item>
    <title>{{ e.titulo }}</title>
    <link>{{ base }}/{{ e.url }}</link>
    <guid>{{ base }}/{{ e.url }}</guid>
    <pubDate>{{ e.fecha | fecha("rfc822") }}</pubDate>
    <description>{{ e.resumen }}</description>
  </item>
{% fin %}
</channel>
</rss>
"""


# --- Construcción ----------------------------------------------------------

def _escribir(ruta, texto):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto, encoding="utf-8")


def construir(carpeta, incluir_borradores=False):
    """Construye el sitio de `carpeta` y devuelve un Resultado."""
    inicio = time.perf_counter()
    carpeta = Path(carpeta)
    contenido = carpeta / "contenido"
    if not contenido.is_dir():
        raise ErrorSitio(f"no encuentro la carpeta {contenido} (¿es esta la carpeta del sitio?)")

    config = cargar_config(carpeta)
    entorno = Entorno(carpeta / "plantillas", plantillas={"__feed__.xml": PLANTILLA_FEED})
    resultado = Resultado()
    resultado.paginas, resultado.borradores = leer_paginas(contenido, incluir_borradores)
    sitio, datos = datos_del_sitio(resultado.paginas, config)

    # Primero se renderiza todo en memoria: si una plantilla falla, la salida anterior
    # se queda como estaba en vez de quedar a medias.
    ficheros = {}
    try:
        for pagina in resultado.paginas:
            contexto = {"sitio": sitio, "pagina": datos[pagina.url],
                        "contenido": Seguro(pagina.html), "raiz": pagina.raiz}
            ficheros[pagina.destino] = entorno.renderizar(elegir_plantilla(pagina, entorno), contexto)

        # Una página por etiqueta, si el sitio tiene plantillas/etiqueta.html.
        if entorno.existe("etiqueta.html"):
            for etiqueta in sitio["etiquetas"]:
                contexto = {"sitio": sitio, "etiqueta": etiqueta, "raiz": "../", "contenido": "",
                            "pagina": {"titulo": f"Etiqueta: {etiqueta['nombre']}", "url": etiqueta["url"]}}
                ficheros[Path(etiqueta["url"])] = entorno.renderizar("etiqueta.html", contexto)
                resultado.extras.append(etiqueta["url"])

        # Feed RSS: necesita la URL pública del sitio para que los enlaces sean absolutos.
        if config.get("url") and sitio["entradas"]:
            contexto = {"sitio": sitio, "base": config["url"].rstrip("/")}
            ficheros[Path("feed.xml")] = entorno.renderizar("__feed__.xml", contexto)
            resultado.extras.append("feed.xml")
    except ErrorPlantilla as e:
        raise ErrorSitio(str(e)) from None

    salida = carpeta / config["salida"]
    # Se empieza siempre de cero para no dejar páginas viejas que ya no existen.
    if salida.exists():
        shutil.rmtree(salida)
    salida.mkdir(parents=True)
    for ruta, texto in ficheros.items():
        _escribir(salida / ruta, texto)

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
