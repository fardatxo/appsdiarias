"""Lectura del "frontmatter": los metadatos al principio de cada página.

Formato (un subconjunto muy pequeño de YAML):

    ---
    titulo: Mi primera entrada
    fecha: 2026-12-07
    etiquetas: python, web
    borrador: no
    ---
    # Aquí empieza el Markdown
"""

import datetime


class ErrorFrontmatter(ValueError):
    """Metadatos mal escritos (se indica la línea para poder arreglarlo)."""


def _interpretar_valor(clave, valor):
    """Convierte el texto de un valor al tipo de Python que le corresponde."""
    if valor.lower() in ("si", "sí", "true", "yes"):
        return True
    if valor.lower() in ("no", "false"):
        return False
    if clave == "fecha":
        try:
            return datetime.date.fromisoformat(valor)
        except ValueError:
            raise ErrorFrontmatter(f"fecha no válida: {valor!r} (usa AAAA-MM-DD)") from None
    if clave == "etiquetas":
        return [e.strip() for e in valor.split(",") if e.strip()]
    if valor.lstrip("-").isdigit():
        return int(valor)
    # Las comillas son opcionales: "hola" y hola valen lo mismo.
    if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in "\"'":
        return valor[1:-1]
    return valor


def separar(texto):
    """Separa un documento en (metadatos, cuerpo).

    Si el documento no empieza por '---', no tiene metadatos y todo es cuerpo.
    """
    texto = texto.replace("\r\n", "\n").lstrip("﻿")
    if not texto.startswith("---\n"):
        return {}, texto

    lineas = texto.split("\n")
    metadatos = {}
    for numero, linea in enumerate(lineas[1:], start=2):
        if linea.strip() == "---":
            cuerpo = "\n".join(lineas[numero:])
            return metadatos, cuerpo
        if not linea.strip() or linea.lstrip().startswith("#"):
            continue  # líneas vacías y comentarios
        if ":" not in linea:
            raise ErrorFrontmatter(f"línea {numero}: falta ':' en {linea!r}")
        clave, valor = linea.split(":", 1)
        clave = clave.strip().lower()
        if not clave:
            raise ErrorFrontmatter(f"línea {numero}: clave vacía")
        metadatos[clave] = _interpretar_valor(clave, valor.strip())

    raise ErrorFrontmatter("el bloque de metadatos no se cierra con '---'")
