"""Línea de comandos del recomendador de películas. Ejemplos en el README."""

import argparse
import sys

import numpy as np

from recomendador.basicos import MediaGlobal, MediaPelicula, Sesgos
from recomendador.datos import GENEROS, generar_mundo, partir
from recomendador.factorizacion import (ALS, MODELOS, SGD, acierto_de_genero,
                                        acierto_en_mapa, cargar, entrenar_con_parada,
                                        proyectar_2d, tsne, unitarios)
from recomendador.metricas import evaluar, rmse
from recomendador.vecinos import SIMILITUDES, Vecinos


def ficha(p):
    return f"{p.titulo} ({p.anio}) · {', '.join(p.generos)}"


def crear_vecinos(args, modo=None):
    return Vecinos(modo or args.modo, args.k, args.similitud, args.encogimiento, args.freno)


def crear_factorizacion(args, regularizacion=None):
    """Crea el SGD o ALS pedido; lo que no se indica queda en su valor por defecto."""
    opciones = {"factores": args.factores, "semilla": args.semilla}
    if regularizacion is None:
        regularizacion = args.regularizacion
    if regularizacion is not None:
        opciones["regularizacion"] = regularizacion
    return MODELOS[args.modelo](**opciones)


def modelo_para_usar(args, mundo, modo="peliculas"):
    """El modelo con el que recomendar: uno guardado o uno entrenado ahora mismo."""
    if args.cargar:
        modelo = cargar(args.cargar)
        if len(modelo.Q) != len(mundo.peliculas):
            raise ValueError("El modelo guardado es de otro catálogo de películas")
        return modelo
    if args.modelo == "vecinos":
        return crear_vecinos(args, modo).entrenar(mundo.valoraciones)
    return entrenar_con_parada(crear_factorizacion(args), mundo.valoraciones)[0]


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
        "Factorización: SGD": SGD(),
        "Factorización: ALS": ALS(),
    }
    print(f"Train: {len(train)} notas · Test: {len(test)} notas\n")
    print(f"{'Modelo':<24}{'RMSE':>8}{'MAE':>8}")
    resultados = {}
    for nombre, modelo in modelos.items():
        if isinstance(modelo, (SGD, ALS)):
            entrenar_con_parada(modelo, train)
        else:
            modelo.entrenar(train)
        r = resultados[nombre] = evaluar(modelo, test)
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


def cmd_factores(args, mundo):
    # Sin parada temprana, para ver el sobreajuste que evita la regularización.
    train, _ = partir(mundo.valoraciones, 0.2, args.semilla)
    entreno, validacion = partir(train, 0.2, args.semilla + 1)
    factores, regs = [1, 2, 5, 10, 20, 40], [3.0, 8.0, 20.0]
    curvas = {}
    print("ALS, 30 vueltas. RMSE en validación:\n")
    print(f"{'factores':<12}" + "".join(f"{f:>8}" for f in factores))
    for reg in regs:
        curvas[reg] = [evaluar(ALS(f, reg, vueltas=30).entrenar(entreno), validacion)["rmse"]
                       for f in factores]
        print(f"{f'λ = {reg:g}':<12}" + "".join(f"{e:>8.3f}" for e in curvas[reg]))
    error, reg, f = min((e, r, f) for r in regs for f, e in zip(factores, curvas[r]))
    print(f"\nMejor: {f} factores con λ = {reg:g} ({error:.3f})")
    from recomendador.graficas import grafica_factores
    print(f"Gráfica: {grafica_factores(factores, curvas)}")


def cmd_aprendizaje(args, mundo):
    train, _ = partir(mundo.valoraciones, 0.2, args.semilla)
    entreno, validacion = partir(train, 0.2, args.semilla + 1)
    historiales = {}
    floja = {"sgd": 0.01, "als": 1.0}[args.modelo]
    for modelo in (crear_factorizacion(args, floja), crear_factorizacion(args)):
        modelo.vueltas = modelo.paciencia = args.vueltas  # sin parar, para ver la curva entera
        h = modelo.entrenar(entreno, validacion).historial
        titulo = f"{args.modelo.upper()} con λ = {modelo.regularizacion:g}"
        historiales[titulo] = h
        mejor = modelo.mejor_vuelta
        print(f"{titulo}: mejor vuelta {mejor} (train {h['train'][mejor - 1]:.3f}, validación "
              f"{h['validacion'][mejor - 1]:.3f}); al final train {h['train'][-1]:.3f}, "
              f"validación {h['validacion'][-1]:.3f}")
    from recomendador.graficas import grafica_aprendizaje
    print(f"\nGráfica: {grafica_aprendizaje(historiales, f'aprendizaje_{args.modelo}.png')}")


def cmd_entrenar(args, mundo):
    modelo, _ = entrenar_con_parada(crear_factorizacion(args), mundo.valoraciones)
    ruta = modelo.guardar(args.salida)
    print(f"{args.modelo.upper()} con {modelo.factores} factores, {modelo.mejor_vuelta} vueltas "
          f"elegidas con validación.\nGuardado en {ruta} ({ruta.stat().st_size / 1024:.0f} KB)")


def cmd_mapa(args, mundo):
    modelo, _ = entrenar_con_parada(crear_factorizacion(args), mundo.valoraciones)
    rasgos = unitarios(modelo.Q)
    pca, varianza = proyectar_2d(rasgos)
    puntos = tsne(rasgos)
    acierto, azar = acierto_de_genero(modelo, mundo.peliculas)
    print("De las 5 películas más cercanas a cada una, ¿cuántas comparten género?\n")
    print(f"  parejas al azar              {azar:>5.0%}")
    print(f"  con todos los factores       {acierto:>5.0%}")
    print(f"  en el mapa 2D con PCA        {acierto_en_mapa(pca, mundo.peliculas):>5.0%}"
          f"   (conserva el {varianza.sum():.0%} de la varianza)")
    print(f"  en el mapa 2D con t-SNE      {acierto_en_mapa(puntos, mundo.peliculas):>5.0%}")
    from recomendador.graficas import grafica_mapa
    print(f"\nGráfica: {grafica_mapa(puntos, mundo.peliculas, GENEROS)}")


def cmd_recomendar(args, mundo):
    modelo = modelo_para_usar(args, mundo, args.modo)
    recomendadas = modelo.recomendar(args.usuario, args.n)
    vistas = np.flatnonzero(modelo.M[args.usuario])
    favoritas = vistas[np.argsort(-modelo.R[args.usuario, vistas], kind="stable")[:5]]
    print(f"Usuario {args.usuario}: {len(vistas)} películas vistas. Algunas favoritas:")
    for i in favoritas:
        print(f"  {modelo.R[args.usuario, i]:.0f}★  {ficha(mundo.peliculas[i])}")
    print("\nRecomendadas:")
    for i, nota in recomendadas:
        print(f"  {nota:.2f}  #{i:<3d} {ficha(mundo.peliculas[i])}")
        if isinstance(modelo, ALS) or getattr(modelo, "modo", None) == "peliculas":
            motivos = [f"{mundo.peliculas[j].titulo} ({r:.0f}★)"
                       for j, r, _ in modelo.explicar(args.usuario, i, 2)]
            if motivos:
                print(f"        porque viste: {' y '.join(motivos)}")


def cmd_similares(args, mundo):
    modelo = modelo_para_usar(args, mundo)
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
    modelo = modelo_para_usar(args, mundo)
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

    def opciones_factorizacion(p, modelos=("als", "sgd")):
        p.add_argument("--modelo", choices=modelos, default=modelos[0])
        p.add_argument("--factores", type=int, default=10, help="rasgos ocultos (SGD y ALS)")
        p.add_argument("--regularizacion", type=float, help="λ de SGD o ALS")

    def opciones_uso(p):
        opciones_factorizacion(p, ("vecinos", "als", "sgd"))
        p.add_argument("--cargar", metavar="FICHERO.npz",
                       help="usa un modelo creado con 'entrenar'")

    comando("datos", cmd_datos, "resumen y gráfica de los datos")
    p = comando("peliculas", cmd_peliculas, "lista o busca películas")
    p.add_argument("--buscar", default="", help="texto del título, año o género")
    opciones_vecinos(comando("evaluar", cmd_evaluar, "compara los modelos en test"))
    opciones_vecinos(comando("curva", cmd_curva, "error de validación según k"))
    comando("factores", cmd_factores, "error según factores y regularización (ALS)")
    p = comando("aprendizaje", cmd_aprendizaje, "curvas de aprendizaje y sobreajuste")
    opciones_factorizacion(p)
    p.add_argument("--vueltas", type=int, default=60)
    p = comando("entrenar", cmd_entrenar, "entrena SGD o ALS y guarda el modelo")
    opciones_factorizacion(p)
    p.add_argument("--salida", default="modelos/als.npz", metavar="FICHERO.npz")
    opciones_factorizacion(comando("mapa", cmd_mapa, "mapa 2D de las películas"))
    p = comando("recomendar", cmd_recomendar, "recomendaciones para un usuario")
    p.add_argument("--usuario", type=int, required=True)
    p.add_argument("--n", type=int, default=5)
    opciones_vecinos(p, modo=True)
    opciones_uso(p)
    p = comando("similares", cmd_similares, "películas parecidas a otra")
    p.add_argument("--pelicula", type=int, required=True)
    p.add_argument("--n", type=int, default=5)
    opciones_vecinos(p)
    opciones_uso(p)
    p = comando("nuevo", cmd_nuevo, "recomienda a partir de tus propias notas")
    p.add_argument("--notas", required=True, help="por ejemplo 4:5,14:4,8:1")
    p.add_argument("--n", type=int, default=5)
    opciones_vecinos(p)
    opciones_uso(p)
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
