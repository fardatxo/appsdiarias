"""Interfaz de línea de comandos: python -m minisitio <comando> ..."""

import argparse
import sys
from pathlib import Path

from . import __version__, enlaces, markdown
from .constructor import ErrorSitio, cargar_config, construir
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
    if args.comprobar:
        return informar_enlaces(Path(args.carpeta))
    return 0


def informar_enlaces(carpeta):
    """Comprueba los enlaces de la salida y muestra los rotos. Devuelve el código de salida."""
    salida = carpeta / cargar_config(carpeta)["salida"]
    rotos, total = enlaces.comprobar(salida)
    for roto in rotos:
        print(f"  ✗ {roto}")
    if rotos:
        print(f"\n{len(rotos)} enlaces rotos de {total} enlaces internos.")
        return 1
    print(f"Enlaces: los {total} enlaces internos funcionan.")
    return 0


def cmd_comprobar(args):
    """Construye el sitio (sin borradores) y comprueba sus enlaces internos."""
    carpeta = Path(args.carpeta)
    if not args.sin_construir:
        construir(carpeta)
    elif not (carpeta / cargar_config(carpeta)["salida"]).is_dir():
        raise ErrorSitio("no hay salida que comprobar: construye el sitio primero")
    return informar_enlaces(carpeta)


def cmd_servir(args):
    """Servidor de desarrollo con reconstrucción y recarga automáticas."""
    from .servidor import servir  # import aquí: solo hace falta para este comando
    if not (Path(args.carpeta) / "contenido").is_dir():
        raise ErrorSitio(f"no encuentro {Path(args.carpeta) / 'contenido'} (¿es esta la carpeta del sitio?)")
    servir(args.carpeta, host=args.host, puerto=args.puerto, incluir_borradores=args.borradores)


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
    p.add_argument("--comprobar", action="store_true", help="después, busca enlaces internos rotos")
    p.set_defaults(funcion=cmd_construir)

    p = sub.add_parser("servir", help="servidor de desarrollo que reconstruye al guardar cambios")
    p.add_argument("carpeta", nargs="?", default=".", help="carpeta del sitio (por defecto, la actual)")
    p.add_argument("--puerto", type=int, default=8000, help="puerto (por defecto 8000)")
    p.add_argument("--host", default="127.0.0.1", help="dirección (por defecto solo este equipo)")
    p.add_argument("--borradores", action="store_true", help="muestra también los borradores")
    p.set_defaults(funcion=cmd_servir)

    p = sub.add_parser("comprobar", help="construye el sitio y busca enlaces internos rotos")
    p.add_argument("carpeta", nargs="?", default=".", help="carpeta del sitio (por defecto, la actual)")
    p.add_argument("--sin-construir", action="store_true", help="comprueba la salida que ya hay")
    p.set_defaults(funcion=cmd_comprobar)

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
        return args.funcion(args) or 0
    except ErrorSitio as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    except OSError as e:  # fichero que no existe, sin permisos, puerto ocupado...
        print(f"error: {e.strerror or e}" + (f": {e.filename}" if e.filename else ""), file=sys.stderr)
        return 1
