"""Interfaz de línea de comandos: python -m minisitio <comando> ..."""

import argparse
import sys
from pathlib import Path

from . import __version__, markdown
from .constructor import ErrorSitio, construir
from .nuevo import crear_entrada, crear_sitio


def cmd_construir(args):
    resultado = construir(args.carpeta, incluir_borradores=args.borradores)
    for pagina in resultado.paginas:
        print(f"  ✓ {pagina.origen.as_posix():30} → {pagina.url}")
    for extra in resultado.extras:
        print(f"  + {'(generada)':30} → {extra}")
    print(
        f"\n{len(resultado.paginas)} páginas, {len(resultado.extras)} generadas, "
        f"{resultado.estaticos} estáticos"
        + (f", {resultado.borradores} borradores omitidos" if resultado.borradores else "")
        + f" en {resultado.segundos * 1000:.0f} ms"
    )


def cmd_convertir(args):
    """Convierte un único fichero Markdown (o la entrada estándar) a HTML."""
    texto = Path(args.fichero).read_text(encoding="utf-8") if args.fichero != "-" else sys.stdin.read()
    print(markdown.convertir(texto))


def cmd_nuevo(args):
    """Crea un sitio nuevo o una entrada nueva del blog."""
    if args.que == "sitio":
        creados = crear_sitio(args.nombre, titulo=args.titulo or Path(args.nombre).name)
        for ruta in creados:
            print(f"  + {ruta}")
        print(f"\nSitio creado en {args.nombre}. Pruébalo con:\n"
              f"  python -m minisitio construir {args.nombre}")
    else:
        etiquetas = [e.strip() for e in (args.etiquetas or "").split(",") if e.strip()]
        ruta = crear_entrada(args.sitio, args.nombre, etiquetas)
        print(f"Entrada creada (como borrador): {ruta}")


def crear_parser():
    parser = argparse.ArgumentParser(
        prog="minisitio", description="Generador de sitios estáticos a partir de Markdown."
    )
    parser.add_argument("--version", action="version", version=f"minisitio {__version__}")
    sub = parser.add_subparsers(dest="comando", required=True)

    p = sub.add_parser("construir", help="genera el HTML del sitio en su carpeta de salida")
    p.add_argument("carpeta", nargs="?", default=".", help="carpeta del sitio (por defecto, la actual)")
    p.add_argument("--borradores", action="store_true", help="incluye también las páginas en borrador")
    p.set_defaults(funcion=cmd_construir)

    p = sub.add_parser("convertir", help="convierte un fichero Markdown a HTML y lo muestra")
    p.add_argument("fichero", help="fichero .md, o '-' para leer de la entrada estándar")
    p.set_defaults(funcion=cmd_convertir)

    p = sub.add_parser("nuevo", help="crea un sitio nuevo o una entrada del blog")
    p.add_argument("que", choices=["sitio", "entrada"], help="qué crear")
    p.add_argument("nombre", help="carpeta del sitio nuevo, o título de la entrada")
    p.add_argument("--titulo", help="(sitio) título del sitio; por defecto, el nombre de la carpeta")
    p.add_argument("--sitio", default=".", help="(entrada) carpeta del sitio (por defecto, la actual)")
    p.add_argument("--etiquetas", help='(entrada) etiquetas separadas por comas: "python, web"')
    p.set_defaults(funcion=cmd_nuevo)
    return parser


def main(argv=None):
    args = crear_parser().parse_args(argv)
    try:
        args.funcion(args)
    except (ErrorSitio, FileNotFoundError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0
