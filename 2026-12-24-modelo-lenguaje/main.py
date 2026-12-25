"""Línea de comandos del mini modelo de lenguaje. Ejemplos en el README."""

import argparse
import sys

import numpy as np

from lenguaje import graficas
from lenguaje.corpus import a_simbolos, cargar, unir
from lenguaje.evaluar import (COMPARADOS, TODOS, comparar_suavizados, crear_modelo as entrenar,
                              curva_datos, tabla_calidad, tabla_perplejidad)
from lenguaje.generar import generar
from lenguaje.gramatica import es_gramatical, perplejidad_real
from lenguaje.persistencia import cargar_modelo, guardar


def num(x, decimales=2):
    """Número con coma decimal, como se escribe en español."""
    return "∞" if x == float("inf") else f"{x:.{decimales}f}".replace(".", ",")


def crear_modelo(args, corpus):
    """Entrena el modelo pedido (lo que haya que ajustar, se ajusta en validación)."""
    return entrenar(args.n, args.suavizado, corpus.train, corpus.val, args.k, args.minimo)


def modelo_y_nivel(args):
    """El modelo de --cargar o uno entrenado ahora. Devuelve (modelo, nivel, ¿gramática?)."""
    if getattr(args, "cargar", None):
        modelo, extra = cargar_modelo(args.cargar)
        return modelo, extra.get("nivel", "palabras"), extra.get("corpus") == "gramatica"
    corpus = cargar(args.corpus, args.nivel, args.semilla)
    return crear_modelo(args, corpus), corpus.nivel, corpus.logps_test is not None


def cmd_corpus(args):
    corpus = cargar(args.corpus, args.nivel, args.semilla)
    print(corpus.resumen())
    if corpus.logps_test is not None:
        print(f"Perplejidad de la propia fuente en test: "
              f"{num(perplejidad_real(corpus.test, corpus.logps_test))}")
    print("\nEjemplos de train:")
    for frase in corpus.train[:args.cuantas]:
        print("  " + unir(frase, corpus.nivel))


def cmd_evaluar(args):
    corpus = cargar(args.corpus, args.nivel, args.semilla)
    ns = range(1, args.n_max + 1)
    filas = tabla_perplejidad(corpus, ns, args.parte)
    print(f"Perplejidad en {args.parte} · {corpus.resumen()}\n")
    print(f"{'n':>2} {'MLE':>9} {'ceros MLE':>10} {'Laplace':>10} {'add-k':>9}  k elegido")
    for f in filas:
        print(f"{f['n']:>2} {num(f['mle']):>9} {num(100 * f['ceros'], 1) + ' %':>10} "
              f"{num(f['laplace']):>10} {num(f['addk']):>9}  {f['k']:g}")
    if corpus.logps_test is not None and args.parte == "test":
        print(f"\nFuente real (el mínimo posible): "
              f"{num(perplejidad_real(corpus.test, corpus.logps_test))}")
    mejor = min(filas, key=lambda f: f["addk"])
    print(f"Mejor add-k: n={mejor['n']} con perplejidad {num(mejor['addk'])}")


def cmd_comparar(args):
    corpus = cargar(args.corpus, args.nivel, args.semilla)
    filas = comparar_suavizados(corpus, range(1, args.n_max + 1), minimo=args.minimo,
                                parte=args.parte)
    print(f"Perplejidad en {args.parte} · {corpus.resumen()}"
          + (f" · vocabulario: mínimo {args.minimo} apariciones" if args.minimo > 1 else "")
          + "\n")
    print(f"{'n':>2} " + " ".join(f"{s:>11}" for s in COMPARADOS) + "   λ del interpolado")
    for f in filas:
        print(f"{f['n']:>2} " + " ".join(f"{num(f[s]):>11}" for s in COMPARADOS)
              + "   " + " ".join(num(x, 3) for x in f["lambdas"]))
    if corpus.logps_test is not None and args.parte == "test":
        print(f"\nFuente real (el mínimo posible): "
              f"{num(perplejidad_real(corpus.test, corpus.logps_test))}")
    n, s, valor = min(((f["n"], s, f[s]) for f in filas for s in COMPARADOS),
                      key=lambda t: t[2])
    print(f"Mejor: {s} con n={n} (perplejidad {num(valor)})")


def cmd_guardar(args):
    corpus = cargar(args.corpus, args.nivel, args.semilla)
    modelo = crear_modelo(args, corpus)
    nombre = "gramatica" if corpus.logps_test is not None else args.corpus
    ruta = guardar(modelo, args.salida, {"corpus": nombre, "nivel": corpus.nivel})
    print(f"{modelo} guardado en {ruta} ({ruta.stat().st_size / 1024:.0f} KB) · "
          f"perplejidad en test {num(modelo.perplejidad(corpus.test))}")


def cmd_generar(args):
    modelo, nivel, es_gramatica = modelo_y_nivel(args)
    rng = np.random.default_rng(args.semilla)
    inicio = a_simbolos(args.inicio, nivel) if args.inicio else []
    print(f"{modelo} · {nivel} · temperatura {num(args.temperatura)}"
          + (f" · top-{args.top_k}" if args.top_k else "") + "\n")
    for _ in range(args.cuantas):
        maximo = args.maximo or (300 if nivel == "caracteres" else 60)
        frase = generar(modelo, rng, inicio, args.temperatura, args.top_k, maximo)
        marca = ""
        if es_gramatica:
            marca = "✓ " if es_gramatical(frase) else "✗ "
        print(f"  {marca}{unir(frase, nivel)}")


def cmd_siguiente(args):
    modelo, nivel, _ = modelo_y_nivel(args)
    previos = a_simbolos(args.texto, nivel)
    contexto = modelo.contexto_de(previos)
    vistas = modelo.totales.get(contexto, 0)
    print(f"{modelo} · contexto {list(contexto)} (visto {vistas} veces en train)\n")
    for simbolo, p in modelo.siguientes(previos, args.cuantas):
        barra = "█" * max(1, round(40 * p))
        print(f"  {simbolo!r:>14} {num(100 * p, 1):>6} %  {barra}")


def cmd_calidad(args):
    corpus = cargar("gramatica", "palabras", args.semilla)
    print(f"{args.cuantas} frases generadas por modelo ({args.suavizado}, temperatura 1)\n")
    print(f"{'n':>2} {'gramaticales':>13} {'copiadas':>9} {'nuevas y bien':>14} {'distintas':>10}")
    for f in tabla_calidad(corpus, range(1, args.n_max + 1), args.cuantas, args.semilla,
                           args.suavizado):
        pct = lambda x: num(100 * x, 1) + " %"
        print(f"{f['n']:>2} {pct(f['gramaticales']):>13} {pct(f['copiadas']):>9} "
              f"{pct(f['nuevas_y_correctas']):>14} {pct(f['distintas']):>10}")


def cmd_graficas(args):
    corpus = cargar("gramatica", "palabras", args.semilla)
    real = perplejidad_real(corpus.test, corpus.logps_test)
    rutas = [graficas.perplejidad_por_n(tabla_perplejidad(corpus), real,
                                        "Gramática de juguete (palabras)",
                                        "perplejidad_gramatica.png")]
    readmes = cargar("readmes", "caracteres", args.semilla)
    rutas.append(graficas.perplejidad_por_n(tabla_perplejidad(readmes, range(1, 9)), None,
                                            "README del repo (caracteres)",
                                            "perplejidad_readmes.png"))
    tamanos, curvas = curva_datos(semilla=args.semilla)
    rutas.append(graficas.curva_datos(tamanos, curvas, real))
    rutas.append(graficas.calidad(tabla_calidad(corpus, semilla=args.semilla)))
    # Día 2: los suavizados que combinan órdenes
    rutas.append(graficas.suavizados(comparar_suavizados(corpus), real,
                                     "Gramática de juguete (palabras)",
                                     "suavizados_gramatica.png"))
    rutas.append(graficas.suavizados(comparar_suavizados(readmes, range(1, 9)), None,
                                     "README del repo (caracteres)",
                                     "suavizados_readmes.png"))
    calidades = {s: tabla_calidad(corpus, semilla=args.semilla, suavizado=s)
                 for s in ("addk", "interpolado", "kn")}
    rutas.append(graficas.calidad_suavizados(calidades))
    for ruta in rutas:
        print(f"Guardada {ruta.relative_to(ruta.parent.parent)}")


def crear_parser():
    parser = argparse.ArgumentParser(description="Mini modelo de lenguaje por n-gramas")
    sub = parser.add_subparsers(dest="orden", required=True)

    def con_corpus(p):
        p.add_argument("--corpus", default="gramatica",
                       help="gramatica, readmes o la ruta de un .txt (por defecto: gramatica)")
        p.add_argument("--nivel", choices=("palabras", "caracteres"), default="palabras")
        p.add_argument("--semilla", type=int, default=0)

    def con_modelo(p):
        p.add_argument("-n", type=int, default=3, help="tamaño del n-grama (por defecto 3)")
        p.add_argument("--suavizado", choices=TODOS, default="kn",
                       help="por defecto kn (Kneser-Ney interpolado)")
        p.add_argument("--k", type=float, help="k de add-k (si no se da, se elige en val)")
        p.add_argument("--minimo", type=int, default=1,
                       help="apariciones mínimas para entrar en el vocabulario (si no, <unk>)")

    def con_cargar(p):
        p.add_argument("--cargar", metavar="MODELO.json",
                       help="usar un modelo guardado con 'guardar' en vez de entrenar")

    p = sub.add_parser("corpus", help="resumen y ejemplos de un corpus")
    con_corpus(p)
    p.add_argument("--cuantas", type=int, default=5)
    p.set_defaults(funcion=cmd_corpus)

    p = sub.add_parser("evaluar", help="perplejidad de cada modelo según n")
    con_corpus(p)
    p.add_argument("--n-max", type=int, default=5)
    p.add_argument("--parte", choices=("val", "test"), default="test")
    p.set_defaults(funcion=cmd_evaluar)

    p = sub.add_parser("comparar", help="perplejidad de cada suavizado según n")
    con_corpus(p)
    p.add_argument("--n-max", type=int, default=5)
    p.add_argument("--minimo", type=int, default=1,
                   help="apariciones mínimas para entrar en el vocabulario (si no, <unk>)")
    p.add_argument("--parte", choices=("val", "test"), default="test")
    p.set_defaults(funcion=cmd_comparar)

    p = sub.add_parser("guardar", help="entrenar un modelo y guardarlo en JSON")
    con_corpus(p)
    con_modelo(p)
    p.add_argument("salida", help="fichero .json de salida")
    p.set_defaults(funcion=cmd_guardar)

    p = sub.add_parser("generar", help="inventar frases")
    con_corpus(p)
    con_modelo(p)
    con_cargar(p)
    p.add_argument("--cuantas", type=int, default=5)
    p.add_argument("--inicio", default="", help="texto con el que empiezan las frases")
    p.add_argument("--temperatura", type=float, default=1.0)
    p.add_argument("--top-k", type=int)
    p.add_argument("--maximo", type=int,
                   help="longitud máxima en símbolos (por defecto 60 palabras o 300 letras)")
    p.set_defaults(funcion=cmd_generar)

    p = sub.add_parser("siguiente", help="los símbolos más probables tras un texto")
    con_corpus(p)
    con_modelo(p)
    con_cargar(p)
    p.add_argument("texto")
    p.add_argument("--cuantas", type=int, default=8)
    p.set_defaults(funcion=cmd_siguiente)

    p = sub.add_parser("calidad", help="¿cuántas frases inventadas son gramaticales?")
    p.add_argument("--n-max", type=int, default=5)
    p.add_argument("--cuantas", type=int, default=500)
    p.add_argument("--semilla", type=int, default=0)
    p.add_argument("--suavizado", choices=TODOS, default="addk")
    p.set_defaults(funcion=cmd_calidad)

    p = sub.add_parser("graficas", help="regenerar las gráficas de graficas/")
    p.add_argument("--semilla", type=int, default=0)
    p.set_defaults(funcion=cmd_graficas)
    return parser


def main(argv=None):
    args = crear_parser().parse_args(argv)
    try:
        args.funcion(args)
    except ValueError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
