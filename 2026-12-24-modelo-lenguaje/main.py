"""Línea de comandos del mini modelo de lenguaje. Ejemplos en el README."""

import argparse
import sys

import numpy as np

from lenguaje import graficas
from lenguaje.corpus import a_simbolos, cargar, unir
from lenguaje.evaluar import curva_datos, elegir_k, tabla_calidad, tabla_perplejidad
from lenguaje.generar import generar
from lenguaje.gramatica import es_gramatical, perplejidad_real
from lenguaje.ngramas import SUAVIZADOS, NGramas


def num(x, decimales=2):
    """Número con coma decimal, como se escribe en español."""
    return "∞" if x == float("inf") else f"{x:.{decimales}f}".replace(".", ",")


def crear_modelo(args, corpus):
    """Entrena el modelo pedido. Con add-k y sin --k, elige k en validación."""
    k = args.k
    if args.suavizado == "addk" and k is None:
        k, _ = elegir_k(args.n, corpus.train, corpus.val)
    return NGramas(args.n, args.suavizado, k or 0.01).entrenar(corpus.train)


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


def cmd_generar(args):
    corpus = cargar(args.corpus, args.nivel, args.semilla)
    modelo = crear_modelo(args, corpus)
    rng = np.random.default_rng(args.semilla)
    inicio = a_simbolos(args.inicio, corpus.nivel) if args.inicio else []
    print(f"{modelo} · {corpus.nombre} ({corpus.nivel}) · temperatura {num(args.temperatura)}"
          + (f" · top-{args.top_k}" if args.top_k else "") + "\n")
    for _ in range(args.cuantas):
        frase = generar(modelo, rng, inicio, args.temperatura, args.top_k, args.maximo)
        marca = ""
        if corpus.logps_test is not None:
            marca = "✓ " if es_gramatical(frase) else "✗ "
        print(f"  {marca}{unir(frase, corpus.nivel)}")


def cmd_siguiente(args):
    corpus = cargar(args.corpus, args.nivel, args.semilla)
    modelo = crear_modelo(args, corpus)
    previos = a_simbolos(args.texto, corpus.nivel)
    contexto = modelo.contexto_de(previos)
    vistas = modelo.totales.get(contexto, 0)
    print(f"{modelo} · contexto {list(contexto)} (visto {vistas} veces en train)\n")
    for simbolo, p in modelo.siguientes(previos, args.cuantas):
        barra = "█" * max(1, round(40 * p))
        print(f"  {simbolo!r:>14} {num(100 * p, 1):>6} %  {barra}")


def cmd_calidad(args):
    corpus = cargar("gramatica", "palabras", args.semilla)
    print(f"{args.cuantas} frases generadas por modelo (add-k, temperatura 1)\n")
    print(f"{'n':>2} {'gramaticales':>13} {'copiadas':>9} {'nuevas y bien':>14} {'distintas':>10}")
    for f in tabla_calidad(corpus, range(1, args.n_max + 1), args.cuantas, args.semilla):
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
        p.add_argument("--suavizado", choices=SUAVIZADOS, default="addk")
        p.add_argument("--k", type=float, help="k de add-k (si no se da, se elige en val)")

    p = sub.add_parser("corpus", help="resumen y ejemplos de un corpus")
    con_corpus(p)
    p.add_argument("--cuantas", type=int, default=5)
    p.set_defaults(funcion=cmd_corpus)

    p = sub.add_parser("evaluar", help="perplejidad de cada modelo según n")
    con_corpus(p)
    p.add_argument("--n-max", type=int, default=5)
    p.add_argument("--parte", choices=("val", "test"), default="test")
    p.set_defaults(funcion=cmd_evaluar)

    p = sub.add_parser("generar", help="inventar frases")
    con_corpus(p)
    con_modelo(p)
    p.add_argument("--cuantas", type=int, default=5)
    p.add_argument("--inicio", default="", help="texto con el que empiezan las frases")
    p.add_argument("--temperatura", type=float, default=1.0)
    p.add_argument("--top-k", type=int)
    p.add_argument("--maximo", type=int, default=60, help="longitud máxima en símbolos")
    p.set_defaults(funcion=cmd_generar)

    p = sub.add_parser("siguiente", help="los símbolos más probables tras un texto")
    con_corpus(p)
    con_modelo(p)
    p.add_argument("texto")
    p.add_argument("--cuantas", type=int, default=8)
    p.set_defaults(funcion=cmd_siguiente)

    p = sub.add_parser("calidad", help="¿cuántas frases inventadas son gramaticales?")
    p.add_argument("--n-max", type=int, default=5)
    p.add_argument("--cuantas", type=int, default=500)
    p.add_argument("--semilla", type=int, default=0)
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
