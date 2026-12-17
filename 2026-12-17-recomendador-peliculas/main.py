"""Línea de comandos del recomendador de películas. Ejemplos en el README."""

import argparse
import sys

import numpy as np

from recomendador.basicos import MediaGlobal, MediaPelicula, Sesgos
from recomendador.datos import generar_mundo, partir
from recomendador.metricas import evaluar, rmse
from recomendador.vecinos import SIMILITUDES, Vecinos


def ficha(p):
    return f"{p.titulo} ({p.anio}) · {', '.join(p.generos)}"


def crear_vecinos(args, modo=None):
    return Vecinos(modo or args.modo, args.k, args.similitud, args.encogimiento, args.freno)


def cmd_datos(args, mundo):
    v = mundo.valoraciones
    por_pelicula = np.bincount(v.peliculas, minlength=v.n_peliculas)
    por_usuario = np.bincount(v.usuarios, minlength=v.n_usuarios)
    top = np.argsort(-por_pelicula, kind="stable")
    print(f"{v.n_usuarios} usuarios, {v.n_peliculas} películas, {len(v)} valoraciones")
    print(f"Matriz llena al {v.densidad():.1%} (el resto son huecos por predecir)")
    print(f"Nota media {v.notas.mean():.2f}; notas por usuario: "
          f"mín {por_usuario.min()}, mediana {np.median(por_usuario):.0f}, máx {por_usuario.max()}")
    cuota = por_pelicula[top[:v.n_peliculas // 10]].sum() / len(v)
    print(f"El 10 % de películas más vistas acapara el {cuota:.0%} de las notas\n\nMás vistas:")
    for i in top[:5]:
        print(f"  {por_pelicula[i]:4d} notas  #{i:<3d} {ficha(mundo.peliculas[i])}")
    from recomendador.graficas import grafica_datos
    print(f"\nGráfica: {grafica_datos(v)}")


def cmd_peliculas(args, mundo):
    texto = args.buscar.lower()
    halladas = [p for p in mundo.peliculas if texto in ficha(p).lower()]
    for p in halladas:
        print(f"#{p.id:<3d} {ficha(p)}")
    print(f"{len(halladas)} películas")


def cmd_evaluar(args, mundo):
    train, test = partir(mundo.valoraciones, 0.2, args.semilla)
    modelos = {
        "Media global": MediaGlobal(),
        "Media de la película": MediaPelicula(),
        "Sesgos": Sesgos(),
        "Vecinos: usuarios": crear_vecinos(args, "usuarios"),
        "Vecinos: películas": crear_vecinos(args, "peliculas"),
    }
    print(f"Train: {len(train)} notas · Test: {len(test)} notas\n")
    print(f"{'Modelo':<24}{'RMSE':>8}{'MAE':>8}")
    resultados = {}
    for nombre, modelo in modelos.items():
        r = resultados[nombre] = evaluar(modelo.entrenar(train), test)
        print(f"{nombre:<24}{r['rmse']:>8.3f}{r['mae']:>8.3f}")
    oraculo = rmse(test.notas, mundo.esperada[test.usuarios, test.peliculas])
    print(f"{'(mejor RMSE posible)':<24}{oraculo:>8.3f}")
    from recomendador.graficas import grafica_modelos
    print(f"\nGráfica: {grafica_modelos(resultados, oraculo)}")


def cmd_curva(args, mundo):
    # k se elige con validación, sacada de train. El test no se toca aquí.
    train, _ = partir(mundo.valoraciones, 0.2, args.semilla)
    entreno, validacion = partir(train, 0.2, args.semilla + 1)
    ks = [2, 5, 10, 20, 40, 80]
    curvas = {}
    print(f"{'k':<22}" + "".join(f"{k:>8}" for k in ks))
    for modo, nombre in (("usuarios", "entre usuarios"), ("peliculas", "entre películas")):
        curvas[nombre] = [
            evaluar(Vecinos(modo, k, args.similitud, args.encogimiento,
                            args.freno).entrenar(entreno), validacion)["rmse"] for k in ks]
        mejor = ks[int(np.argmin(curvas[nombre]))]
        print(f"{nombre:<22}" + "".join(f"{e:>8.3f}" for e in curvas[nombre]) +
              f"   mejor k={mejor}")
    referencia = evaluar(Sesgos().entrenar(entreno), validacion)["rmse"]
    print(f"Solo sesgos: {referencia:.3f}")
    from recomendador.graficas import grafica_curva_k
    print(f"\nGráfica: {grafica_curva_k(ks, curvas, referencia)}")


def cmd_recomendar(args, mundo):
    modelo = crear_vecinos(args).entrenar(mundo.valoraciones)
    recomendadas = modelo.recomendar(args.usuario, args.n)
    vistas = np.flatnonzero(modelo.M[args.usuario])
    favoritas = vistas[np.argsort(-modelo.R[args.usuario, vistas], kind="stable")[:5]]
    print(f"Usuario {args.usuario}: {len(vistas)} películas vistas. Algunas favoritas:")
    for i in favoritas:
        print(f"  {modelo.R[args.usuario, i]:.0f}★  {ficha(mundo.peliculas[i])}")
    print("\nRecomendadas:")
    for i, nota in recomendadas:
        print(f"  {nota:.2f}  #{i:<3d} {ficha(mundo.peliculas[i])}")
        if args.modo == "peliculas":
            motivos = [f"{mundo.peliculas[j].titulo} ({r:.0f}★)"
                       for j, r, _ in modelo.explicar(args.usuario, i, 2)]
            if motivos:
                print(f"        porque viste: {' y '.join(motivos)}")


def cmd_similares(args, mundo):
    modelo = crear_vecinos(args, "peliculas").entrenar(mundo.valoraciones)
    parecidas = modelo.similares(args.pelicula, args.n)
    print(f"Parecidas a {ficha(mundo.peliculas[args.pelicula])}:")
    for i, s in parecidas:
        print(f"  {s:.2f}  #{i:<3d} {ficha(mundo.peliculas[i])}")


def leer_notas(texto):
    """Convierte "12:5,30:2" en {12: 5.0, 30: 2.0}."""
    notas = {}
    for trozo in texto.split(","):
        try:
            pelicula, nota = trozo.split(":")
            notas[int(pelicula)] = float(nota)
        except ValueError:
            raise ValueError(f"No entiendo '{trozo}'. Formato: id:nota,id:nota") from None
    return notas


def cmd_nuevo(args, mundo):
    notas = leer_notas(args.notas)
    modelo = crear_vecinos(args, "peliculas").entrenar(mundo.valoraciones)
    recomendadas = modelo.recomendar_nuevo(notas, args.n)
    print("Tus notas:")
    for i, nota in notas.items():
        print(f"  {nota:g}★  {ficha(mundo.peliculas[i])}")
    print("\nRecomendadas:")
    for i, nota in recomendadas:
        print(f"  {nota:.2f}  #{i:<3d} {ficha(mundo.peliculas[i])}")


def crear_parser():
    parser = argparse.ArgumentParser(description="Recomendador de películas desde cero")
    sub = parser.add_subparsers(dest="comando", required=True)

    def comando(nombre, funcion, ayuda):
        p = sub.add_parser(nombre, help=ayuda)
        p.set_defaults(funcion=funcion)
        p.add_argument("--semilla", type=int, default=0, help="semilla de la partición")
        return p

    def opciones_vecinos(p, modo=False):
        p.add_argument("--k", type=int, default=20, help="número de vecinos")
        p.add_argument("--similitud", choices=SIMILITUDES, default="residuos")
        p.add_argument("--encogimiento", type=float, default=30.0,
                       help="desconfianza si hay pocas notas en común")
        p.add_argument("--freno", type=float, default=0.5,
                       help="desconfianza si los vecinos se parecen poco")
        if modo:
            p.add_argument("--modo", choices=("usuarios", "peliculas"), default="peliculas")

    comando("datos", cmd_datos, "resumen y gráfica de los datos")
    p = comando("peliculas", cmd_peliculas, "lista o busca películas")
    p.add_argument("--buscar", default="", help="texto del título, año o género")
    opciones_vecinos(comando("evaluar", cmd_evaluar, "compara los modelos en test"))
    opciones_vecinos(comando("curva", cmd_curva, "error de validación según k"))
    p = comando("recomendar", cmd_recomendar, "recomendaciones para un usuario")
    p.add_argument("--usuario", type=int, required=True)
    p.add_argument("--n", type=int, default=5)
    opciones_vecinos(p, modo=True)
    p = comando("similares", cmd_similares, "películas parecidas a otra")
    p.add_argument("--pelicula", type=int, required=True)
    p.add_argument("--n", type=int, default=5)
    opciones_vecinos(p)
    p = comando("nuevo", cmd_nuevo, "recomienda a partir de tus propias notas")
    p.add_argument("--notas", required=True, help="por ejemplo 4:5,14:4,8:1")
    p.add_argument("--n", type=int, default=5)
    opciones_vecinos(p)
    return parser


def main(argv=None):
    args = crear_parser().parse_args(argv)
    try:
        args.funcion(args, generar_mundo())
    except ValueError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
