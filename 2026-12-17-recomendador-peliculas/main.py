"""Línea de comandos del recomendador de películas. Ejemplos en el README."""

import argparse
import sys

import numpy as np

from recomendador.basicos import MediaGlobal, MediaPelicula, Sesgos
from recomendador.contenido import Contenido, Hibrido, cargar, crear, rasgos_de_genero
from recomendador.datos import GENEROS, generar_mundo, partir
from recomendador.factorizacion import (ALS, SGD, acierto_de_genero, acierto_en_mapa,
                                        entrenar_con_parada, proyectar_2d, tsne, unitarios)
from recomendador.frio import NIVELES, arranque_en_frio
from recomendador.implicito import BPR, Azar, MasPopulares, Mezcla, entrenar_bpr
from recomendador.metricas import evaluar, rmse
from recomendador.ranking import evaluar_lista
from recomendador.vecinos import SIMILITUDES, Vecinos


def ficha(p):
    return f"{p.titulo} ({p.anio}) · {', '.join(p.generos)}"


def crear_vecinos(args, modo=None):
    return Vecinos(modo or args.modo, args.k, args.similitud, args.encogimiento, args.freno)


def crear_factorizacion(args, mundo, regularizacion=None):
    """Crea el modelo pedido; lo que no se indica queda en su valor por defecto."""
    opciones = {"semilla": args.semilla}
    if args.factores is not None:
        opciones["factores"] = args.factores
    if regularizacion is None:
        regularizacion = args.regularizacion
    if regularizacion is not None:
        opciones["regularizacion"] = regularizacion
    return crear(args.modelo, rasgos_de_genero(mundo.peliculas), **opciones)


def modelo_para_usar(args, mundo, modo="peliculas"):
    """El modelo con el que recomendar: uno guardado o uno entrenado ahora mismo."""
    if args.cargar:
        modelo = cargar(args.cargar)
        if len(modelo.Q) != len(mundo.peliculas):
            raise ValueError("El modelo guardado es de otro catálogo de películas")
        return modelo
    if args.modelo == "vecinos":
        return crear_vecinos(args, modo).entrenar(mundo.valoraciones)
    if args.modelo == "populares":
        return MasPopulares().entrenar(mundo.valoraciones)
    if args.modelo == "bpr":
        opciones = {} if args.regularizacion is None else {"regularizacion": args.regularizacion}
        if args.factores is not None:
            opciones["factores"] = args.factores
        return entrenar_bpr(BPR(semilla=args.semilla, **opciones),
                            mundo.valoraciones)[0]
    if args.modelo == "mezcla":
        return Mezcla(args.peso).entrenar(mundo.valoraciones)
    return entrenar_con_parada(crear_factorizacion(args, mundo), mundo.valoraciones)[0]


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
        "Contenido (géneros)": Contenido(rasgos_de_genero(mundo.peliculas)),
        "Híbrido": Hibrido(rasgos_de_genero(mundo.peliculas)),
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
    for modelo in (crear_factorizacion(args, mundo, floja), crear_factorizacion(args, mundo)):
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


class _Ideal:
    """Hace trampas: ordena con los datos ocultos del generador. Marca el máximo posible."""

    def __init__(self, puntuaciones, train):
        self.puntuaciones, self.M = puntuaciones, train.matriz()[1]


def _modelos_para_ranking(train):
    """Todos los modelos ya entrenados. Se crean en cada semilla, con su propio train."""
    als = entrenar_con_parada(ALS(), train)[0]
    return {
        "Azar": Azar().entrenar(train),
        "Más populares": MasPopulares().entrenar(train),
        "Media de la película": MediaPelicula().entrenar(train),
        "Vecinos: usuarios": Vecinos("usuarios").entrenar(train),
        "Vecinos: películas": Vecinos("peliculas").entrenar(train),
        "Factorización: SGD": entrenar_con_parada(SGD(), train)[0],
        "Factorización: ALS": als,
        "BPR (lo visto)": entrenar_bpr(BPR(), train)[0],
        "BPR (lo que gustó)": entrenar_bpr(BPR(nota_minima=4), train)[0],
        "Mezcla (peso 0,5)": Mezcla(0.5, als).entrenar(train),
    }


def cmd_ranking(args, mundo):
    if args.semillas < 1:
        raise ValueError("Hace falta al menos una semilla")
    medidas = {}
    for semilla in range(args.semilla, args.semilla + args.semillas):
        train, test = partir(mundo.valoraciones, 0.2, semilla)
        modelos = _modelos_para_ranking(train)
        modelos["(máximo: qué verá)"] = _Ideal(mundo.interes, train)
        modelos["(máximo: qué le gusta)"] = _Ideal(mundo.esperada, train)
        for nombre, modelo in modelos.items():
            medidas.setdefault(nombre, []).append(evaluar_lista(
                modelo, test, args.k, args.nota_minima, mundo.peliculas, mundo.esperada))
    columnas = (("precision", "Prec."), ("recall", "Recall"), ("ndcg", "NDCG"),
                ("auc", "AUC"), ("cobertura", "Cobert."), ("diversidad", "Divers."),
                ("popularidad", "Popul."), ("nota_real", "Nota"))
    acierto = "vista" if args.nota_minima <= 1 else f"vista y con nota >= {args.nota_minima}"
    print(f"Listas de {args.k} · acierto = {acierto} en test · media de {args.semillas} "
          "particiones\n")
    print(f"{'Modelo':<24}" + "".join(f"{titulo:>9}" for _, titulo in columnas) + "   ±NDCG")
    medias = {}
    for nombre, lista in medidas.items():
        m = medias[nombre] = {c: float(np.mean([r[c] for r in lista])) for c, _ in columnas}
        print(f"{nombre:<24}" + "".join(f"{m[c]:>9.3f}" for c, _ in columnas)
              + f"{np.std([r['ndcg'] for r in lista]):>8.3f}")
    techo = {"ndcg": medias.pop("(máximo: qué verá)")["ndcg"],
             "nota_real": medias.pop("(máximo: qué le gusta)")["nota_real"]}
    if args.k == 10 and args.nota_minima == 1:  # la gráfica del README es de este caso
        from recomendador.graficas import grafica_ranking
        print(f"\nGráfica: {grafica_ranking(medias, techo)}")


def cmd_mezcla(args, mundo):
    # El peso se elige con validación, sacada de train. El test no se toca aquí.
    pesos = [0, 0.25, 0.5, 1, 2, 4, 8]
    filas = {peso: [] for peso in pesos}
    for semilla in range(args.semilla, args.semilla + 3):
        train, _ = partir(mundo.valoraciones, 0.2, semilla)
        entreno, validacion = partir(train, 0.2, semilla + 1)
        als = entrenar_con_parada(ALS(), entreno)[0]
        for peso in pesos:
            modelo = Mezcla(peso, als).entrenar(entreno)
            vistas = evaluar_lista(modelo, validacion, esperada=mundo.esperada)
            gustaron = evaluar_lista(modelo, validacion, nota_minima=4)
            filas[peso].append((vistas["ndcg"], gustaron["ndcg"], vistas["cobertura"],
                                vistas["nota_real"]))
    print("Validación, media de 3 particiones:\n")
    print(f"{'peso':>5}{'NDCG vistas':>13}{'NDCG gustaron':>15}{'cobertura':>11}{'nota real':>11}")
    medias = {peso: np.mean(f, axis=0) for peso, f in filas.items()}
    for peso, (a, b, c, d) in medias.items():
        print(f"{peso:>5g}{a:>13.3f}{b:>15.3f}{c:>11.2f}{d:>11.2f}")
    from recomendador.graficas import grafica_mezcla
    print(f"\nGráfica: {grafica_mezcla(pesos, [m[0] for m in medias.values()], [m[3] for m in medias.values()])}")


def cmd_gusto(args, mundo):
    # Otros mundos con las mismas reglas, pero donde el gusto pesa más o menos al elegir.
    pesos = [0, 0.5, 1, 2, 4]
    curvas = {"BPR": [], "Más populares": [], "máximo posible": []}
    print("NDCG@10 en test según cuánto influye el gusto en lo que se ve:\n")
    print(f"{'peso':>5}" + "".join(f"{n:>16}" for n in curvas))
    for peso in pesos:
        otro = generar_mundo(peso_gusto=peso)
        valores = []
        for semilla in range(args.semilla, args.semilla + 3):
            train, test = partir(otro.valoraciones, 0.2, semilla)
            modelos = (entrenar_bpr(BPR(), train)[0], MasPopulares().entrenar(train),
                       _Ideal(otro.interes, train))
            valores.append([evaluar_lista(m, test)["ndcg"] for m in modelos])
        medias = np.mean(valores, axis=0)
        for lista, valor in zip(curvas.values(), medias):
            lista.append(float(valor))
        print(f"{peso:>5g}" + "".join(f"{v:>16.3f}" for v in medias))
    from recomendador.graficas import grafica_gusto
    print(f"\nGráfica: {grafica_gusto(pesos, curvas)}")


def cmd_frio(args, mundo):
    titulos = {"peliculas": "Película nueva", "usuarios": "Usuario nuevo"}
    paneles = {}
    for eje, titulo in titulos.items():
        curvas = arranque_en_frio(mundo, eje, semilla=args.semilla)
        paneles[titulo] = curvas
        print(f"{titulo}: RMSE en test según las notas que se conocen\n")
        print(f"{'notas':<18}" + "".join(f"{n:>8}" for n in NIVELES))
        for nombre, errores in curvas.items():
            print(f"{nombre:<18}" + "".join(f"{e:>8.3f}" for e in errores))
        print()
    from recomendador.graficas import grafica_frio
    print(f"Gráfica: {grafica_frio(NIVELES, paneles)}")


def cmd_estreno(args, mundo):
    modelo = entrenar_con_parada(Hibrido(rasgos_de_genero(mundo.peliculas)),
                                 mundo.valoraciones)[0]
    generos = [g.strip().lower() for g in args.generos.split(",") if g.strip()]
    notas = np.clip(modelo.estreno(generos), 1, 5)
    print(f"Estreno de {', '.join(generos)}, sin ninguna nota todavía.")
    print(f"Nota media prevista: {notas.mean():.2f}; "
          f"le pondría un 4 o más el {(notas >= 3.5).mean():.0%} de los usuarios\n")
    print("A quién avisar primero:")
    for u in np.argsort(-notas, kind="stable")[:max(args.n, 1)]:
        print(f"  {notas[u]:.2f}  usuario {u}")


def cmd_web(args, mundo):
    from web.servidor import servir
    servir(mundo, args.puerto)


def cmd_entrenar(args, mundo):
    modelo, _ = entrenar_con_parada(crear_factorizacion(args, mundo), mundo.valoraciones)
    ruta = modelo.guardar(args.salida)
    print(f"{args.modelo.upper()} con {modelo.factores} factores, {modelo.mejor_vuelta} vueltas "
          f"elegidas con validación.\nGuardado en {ruta} ({ruta.stat().st_size / 1024:.0f} KB)")


def cmd_mapa(args, mundo):
    modelo, _ = entrenar_con_parada(crear_factorizacion(args, mundo), mundo.valoraciones)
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
    solo_orden = isinstance(modelo, (MasPopulares, BPR, Mezcla))
    print("\nRecomendadas" + (" (el número es una puntuación para ordenar, no estrellas):"
                              if solo_orden else ":"))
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
        p.add_argument("--factores", type=int, help="rasgos ocultos (10; híbrido, 15)")
        p.add_argument("--regularizacion", type=float, help="λ de la factorización")

    def opciones_uso(p, otros=()):
        opciones_factorizacion(p, ("vecinos", "als", "sgd", "contenido", "hibrido", *otros))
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
    p = comando("ranking", cmd_ranking, "compara la calidad de las listas de cada modelo")
    p.add_argument("--k", type=int, default=10, help="películas por lista")
    p.add_argument("--nota-minima", type=int, choices=range(1, 6), default=1,
                   help="nota desde la que una película de test cuenta como acierto")
    p.add_argument("--semillas", type=int, default=5, help="particiones que se promedian")
    comando("mezcla", cmd_mezcla, "popularidad frente a gusto: elegir el peso")
    comando("gusto", cmd_gusto, "cuándo aprende algo BPR de lo que se ve")
    comando("frio", cmd_frio, "arranque en frío: error con pocas notas (unos dos minutos)")
    p = comando("estreno", cmd_estreno, "a quién le gustaría una película sin notas")
    p.add_argument("--generos", required=True, help="por ejemplo fantasia,terror")
    p.add_argument("--n", type=int, default=5)
    p = comando("web", cmd_web, "demo web para puntuar películas")
    p.add_argument("--puerto", type=int, default=8000)
    p = comando("entrenar", cmd_entrenar, "entrena un modelo y lo guarda")
    opciones_factorizacion(p, ("als", "sgd", "contenido", "hibrido"))
    p.add_argument("--salida", default="modelos/als.npz", metavar="FICHERO.npz")
    opciones_factorizacion(comando("mapa", cmd_mapa, "mapa 2D de las películas"))
    p = comando("recomendar", cmd_recomendar, "recomendaciones para un usuario")
    p.add_argument("--usuario", type=int, required=True)
    p.add_argument("--n", type=int, default=5)
    opciones_vecinos(p, modo=True)
    opciones_uso(p, ("bpr", "mezcla", "populares"))
    p.add_argument("--peso", type=float, default=0.5, help="peso del gusto en la mezcla")
    p = comando("similares", cmd_similares, "películas parecidas a otra")
    p.add_argument("--pelicula", type=int, required=True)
    p.add_argument("--n", type=int, default=5)
    opciones_vecinos(p)
    opciones_uso(p, ("bpr",))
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
