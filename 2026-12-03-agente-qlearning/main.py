"""CLI del agente de Q-learning.

Uso:
    python main.py mapas                                   # lista los mapas y los dibuja
    python main.py entrenar [--mapa pequeno] [--episodios 500] [--semilla 42]
                            [--alfa 0.5] [--gamma 0.95] [--decaimiento 0.99]
                            [--resbalar 0.0] [--grafica]
    python main.py jugar [--mapa pequeno] [--episodios 500] [--retardo 0.25]
    python main.py comparar [--mapa acantilado] [--agentes q-learning,sarsa,expected-sarsa]
                            [--exploraciones constante] [--semillas 10] [--grafica]
    python main.py optimo [--mapa pequeno] [--gamma 0.95] [--resbalar 0.0] [--grafica]
    python main.py barrido --parametro {alfa,gamma} [--valores 0.1,0.3,0.5,0.9] [--grafica]
    python main.py sesgo [--repeticiones 200] [--mapa pequeno] [--resbalar 0.2] [--grafica]

El mapa `llave` tiene llave (K) y puerta (D); con --solo-posicion se le esconde al
agente si lleva la llave (para ver que entonces no puede aprender).

`entrenar` acepta --guardar q.json (guarda la tabla Q) y --cargar q.json (parte de
una tabla ya entrenada); `jugar --cargar q.json` anima sin volver a entrenar.

`entrenar` y `jugar` aceptan también --agente {q-learning,sarsa,expected-sarsa,doble-q} y
--exploracion {exponencial,constante,lineal,softmax} (con --epsilon / --temperatura).
"""

import argparse
import sys
import time
from pathlib import Path

from rl.agentes import AGENTES, AgenteAleatorio
from rl.agentes import crear_agente as crear_agente_por_nombre
from rl.entorno import NOMBRES_ACCIONES
from rl.entrenamiento import camino_optimo_bfs, entrenar, evaluar, jugar_episodio
from rl.experimentos import (COLUMNAS, COLUMNAS_BARRIDO, PARAMETROS_BARRIDO, barrido,
                             comparar, recorrido_greedy, resumen)
from rl.exploracion import ESTRATEGIAS, crear_exploracion
from rl.llave import CuadriculaLlave, SoloPosicion, crear_entorno
from rl.mapas import DESCRIPCIONES, MAPAS
from rl.persistencia import cargar_q, guardar_q
from rl.planificacion import comparar_con_optimo, iteracion_politica, iteracion_valores

CARPETA_GRAFICAS = Path(__file__).parent / "graficas"
VALORES_BARRIDO = {"alfa": "0.05,0.1,0.3,0.5,0.7,0.9,1.0", "gamma": "0.5,0.7,0.8,0.9,0.95,0.99"}


def crear_agente(entorno, args):
    estrategia = crear_exploracion(args.exploracion, epsilon=args.epsilon,
                                   episodios=args.episodios, temperatura=args.temperatura,
                                   decaimiento=args.decaimiento)
    return crear_agente_por_nombre(args.agente, entorno.n_estados, entorno.n_acciones,
                                   alfa=args.alfa, gamma=args.gamma, exploracion=estrategia,
                                   semilla=args.semilla)


def preparar_agente(entorno, args):
    """Crea el agente y, si se pidió --cargar, le pone la tabla Q guardada."""
    agente = crear_agente(entorno, args)
    if getattr(args, "cargar", None):
        try:
            q, datos = cargar_q(args.cargar, entorno)
        except (OSError, ValueError) as error:
            raise SystemExit(f"Error al cargar la tabla Q: {error}")
        agente.q = q
        print(f"Tabla Q cargada de {args.cargar} (agente {datos['agente']}, "
              f"alfa={datos['alfa']}, gamma={datos['gamma']})")
    return agente


def imprimir_comparacion_optimo(entorno, agente, gamma):
    """Compara la Q del agente con la óptima de programación dinámica."""
    if not gamma < 1:
        print("(Con gamma = 1 no se calcula la solución óptima por programación dinámica.)")
        return None
    vi = iteracion_valores(entorno, gamma=gamma)
    cmp = comparar_con_optimo(entorno, agente.q, vi["q"], recorrido_greedy(entorno, agente))
    inicio = entorno.a_estado(entorno.inicio)
    print(f"Frente a la solución óptima (iteración de valores, gamma={gamma}): "
          f"acción óptima en el {cmp['acierto']:.0%} de las casillas "
          f"({cmp['acierto_camino']:.0%} en su camino), error medio |Q − Q*| = "
          f"{cmp['error_q']:.2f}, V(salida) = {agente.q[inicio].max():.2f} "
          f"(óptimo {vi['q'][inicio].max():.2f})")
    return vi


def entorno_desde_args(args):
    """Crea el entorno del mapa pedido; con --solo-posicion esconde la llave al agente."""
    entorno = crear_entorno(args.mapa, prob_resbalar=args.resbalar, semilla=args.semilla)
    if getattr(args, "solo_posicion", False):
        if not isinstance(entorno, CuadriculaLlave):
            raise SystemExit("--solo-posicion solo tiene sentido en un mapa con llave (--mapa llave)")
        entorno = SoloPosicion(entorno)
    return entorno


def imprimir_politica(entorno, politica):
    """Dibuja la política; en el mapa de la llave, sus dos capas."""
    if isinstance(entorno, CuadriculaLlave):
        for llave in (False, True):
            print(f"[{'con' if llave else 'sin'} la llave]")
            print(entorno.dibujar(politica=politica, llave=llave))
    else:
        print(entorno.dibujar(politica=politica))


def lista_numeros(texto):
    try:
        valores = [float(x) for x in texto.split(",") if x.strip()]
    except ValueError:
        raise SystemExit(f"Lista de números no válida: '{texto}'")
    if not valores:
        raise SystemExit("La lista de valores está vacía")
    return valores


def lista(texto, validos):
    """Convierte "a,b,c" en lista comprobando que cada valor existe."""
    elementos = [x.strip() for x in texto.split(",") if x.strip()]
    malos = [x for x in elementos if x not in validos]
    if malos or not elementos:
        raise SystemExit(f"Valores no válidos: {', '.join(malos) or '(vacío)'}. "
                         f"Opciones: {', '.join(validos)}")
    return elementos


def cmd_mapas(args):
    for nombre in MAPAS:
        entorno = crear_entorno(nombre)
        optimo = camino_optimo_bfs(entorno)
        print(f"== {nombre} ({entorno.alto}×{entorno.ancho}) — {DESCRIPCIONES[nombre]}")
        print(f"   camino más corto: {optimo} pasos")
        print(entorno.dibujar())
        print()


def cmd_entrenar(args):
    entorno = entorno_desde_args(args)
    agente = preparar_agente(entorno, args)

    # Línea base: un agente que no aprende nada.
    base = AgenteAleatorio(entorno.n_acciones, semilla=args.semilla)
    hist_base = entrenar(entorno, base, args.episodios)
    res_base = evaluar(entorno, base, 200)

    inicio = time.perf_counter()
    historial = entrenar(entorno, agente, args.episodios)
    segundos = time.perf_counter() - inicio
    resultado = evaluar(entorno, agente, 200)

    print(f"Mapa '{args.mapa}' — {args.episodios} episodios en {segundos:.2f} s "
          f"(agente={args.agente}, exploración={args.exploracion}, alfa={args.alfa}, "
          f"gamma={args.gamma}, resbalar={args.resbalar})")
    if args.episodios > 0:
        ultimos = slice(-100, None)
        print(f"Últimos 100 episodios de entrenamiento: éxito "
              f"{historial['exito'][ultimos].mean():.0%}, recompensa media "
              f"{historial['recompensa'][ultimos].mean():.1f}, "
              f"{'temperatura' if args.exploracion == 'softmax' else 'epsilon'} final "
              f"{agente.epsilon:.3f}")
    print()
    print(f"{'Evaluación (200 episodios, sin explorar)':<42}{'éxito':>8}{'recompensa':>12}{'pasos':>8}")
    for nombre, r in [("aleatorio", res_base), (args.agente, resultado)]:
        print(f"{nombre:<42}{r['tasa_exito']:>8.0%}{r['recompensa_media']:>12.1f}"
              f"{r['pasos_medios']:>8.1f}")
    optimo = camino_optimo_bfs(entorno)
    if args.resbalar == 0:
        print(f"Camino más corto posible (BFS): {optimo} pasos")
    if isinstance(entorno, SoloPosicion):
        print("(El agente solo ve la casilla, no si lleva la llave: no hay solución óptima "
              "comparable.)")
        print("\nPolítica aprendida (la misma acción con y sin llave):")
        print(entorno.dibujar(politica=agente.politica()))
    else:
        imprimir_comparacion_optimo(entorno, agente, args.gamma)
        print("\nPolítica aprendida (mejor acción en cada casilla):")
        imprimir_politica(entorno, agente.politica())

    if args.guardar:
        ruta = guardar_q(agente, entorno, args.guardar, mapa=args.mapa,
                         extra={"episodios": args.episodios, "semilla": args.semilla,
                                "exploracion": args.exploracion, "resbalar": args.resbalar})
        print(f"\nTabla Q guardada en {ruta}")

    if args.grafica and args.episodios > 0:
        CARPETA_GRAFICAS.mkdir(exist_ok=True)
        ruta_curva = CARPETA_GRAFICAS / f"curva_{args.mapa}.png"
        ruta_valores = CARPETA_GRAFICAS / f"valores_{args.mapa}.png"
        from rl.graficas import curva_aprendizaje, mapa_valores
        curva_aprendizaje({args.agente: historial, "aleatorio": hist_base}, ruta_curva,
                          titulo=f"Mapa '{args.mapa}'")
        if isinstance(entorno, CuadriculaLlave):
            from rl.graficas import mapa_valores_llave
            mapa_valores_llave(entorno, agente.q, ruta_valores,
                               titulo=f"V(s) y política — '{args.mapa}' ({args.agente})")
        else:
            mapa_valores(entorno, agente, ruta_valores,
                         titulo=f"V(s) y política — '{args.mapa}'")
        print(f"\nGráficas guardadas en {ruta_curva.name} y {ruta_valores.name}")


def cmd_jugar(args):
    """Entrena en silencio y luego anima en la terminal un episodio sin exploración."""
    entorno = entorno_desde_args(args)
    agente = preparar_agente(entorno, args)
    if not args.cargar:
        entrenar(entorno, agente, args.episodios)
    total, pasos, exito, recorrido = jugar_episodio(entorno, agente, explorar=False, aprender=False)
    animar = sys.stdout.isatty() and args.retardo > 0
    for i, pos in enumerate(recorrido):
        if animar:
            print("\033[H\033[J", end="")  # limpia la pantalla
        print(f"Paso {i}/{len(recorrido) - 1}")
        print(entorno.dibujar(posicion_agente=pos))
        if i < len(recorrido) - 1:
            estado = entorno.a_estado(pos)
            print(f"Q = {', '.join(f'{n}:{v:.1f}' for n, v in zip(NOMBRES_ACCIONES, agente.q[estado]))}")
        print()
        if animar:
            time.sleep(args.retardo)
    print(f"{'¡Meta!' if exito else 'No ha llegado a la meta.'} {pasos} pasos, recompensa {total:.1f}")


def cmd_comparar(args):
    """Entrena varias configuraciones con varias semillas y las compara."""
    agentes = lista(args.agentes, list(AGENTES))
    exploraciones = lista(args.exploraciones, ESTRATEGIAS)
    semillas = list(range(args.semilla, args.semilla + args.semillas))
    inicio = time.perf_counter()
    resultados = comparar(args.mapa, agentes, exploraciones, semillas, args.episodios,
                          alfa=args.alfa, gamma=args.gamma, resbalar=args.resbalar,
                          epsilon=args.epsilon, temperatura=args.temperatura,
                          decaimiento=args.decaimiento)
    segundos = time.perf_counter() - inicio
    print(f"Mapa '{args.mapa}' — {len(resultados)} configuraciones × {len(semillas)} semillas × "
          f"{args.episodios} episodios en {segundos:.1f} s (alfa={args.alfa}, gamma={args.gamma}"
          f"{', epsilon=' + str(args.epsilon) if 'constante' in exploraciones else ''})")
    print("Media ± desviación típica entre semillas. online = recompensa media durante todo el"
          " entrenamiento;\nfinal = últimos 100 episodios; greedy = jugando sin explorar al final.\n")
    ancho = max(len(k) for k in resultados) + 2
    print(f"{'configuración':<{ancho}}" + "".join(f"{c:>15}" for c in COLUMNAS))
    for nombre, (medias, desv) in resumen(resultados).items():
        celdas = []
        for i, (m, d) in enumerate(zip(medias, desv)):
            es_tasa = COLUMNAS[i].startswith("éxito")
            celdas.append(f"{m:.0%} ± {d:.0%}" if es_tasa else f"{m:.1f} ± {d:.1f}")
        print(f"{nombre:<{ancho}}" + "".join(f"{c:>15}" for c in celdas))
    if args.resbalar == 0:
        print(f"\nCamino más corto posible (BFS): {camino_optimo_bfs(crear_entorno(args.mapa))} pasos")
        print("Camino que sigue cada agente sin explorar (semilla "
              f"{semillas[0]}; * = casillas pisadas):")
        for nombre, r in resultados.items():
            entorno, agente = r["ejemplo"]
            print(f"\n{nombre}")
            print(entorno.dibujar(recorrido=recorrido_greedy(entorno, agente)))

    if args.grafica:
        from rl.graficas import curvas_comparadas
        CARPETA_GRAFICAS.mkdir(exist_ok=True)
        sufijo = "agentes" if len(agentes) > 1 else "exploracion"
        ruta = CARPETA_GRAFICAS / f"comparar_{sufijo}_{args.mapa}.png"
        recorte = -60 if args.mapa == "acantilado" else None
        curvas_comparadas(resultados, ruta, titulo=f"'{args.mapa}'", recorte=recorte)
        print(f"\nGráfica guardada en {ruta.name}")


def cmd_optimo(args):
    """Solución exacta por programación dinámica y comparación con un agente que aprende."""
    entorno = crear_entorno(args.mapa, prob_resbalar=args.resbalar, semilla=args.semilla)
    try:
        inicio = time.perf_counter()
        vi = iteracion_valores(entorno, gamma=args.gamma)
        t_vi = time.perf_counter() - inicio
        inicio = time.perf_counter()
        pi = iteracion_politica(entorno, gamma=args.gamma)
        t_pi = time.perf_counter() - inicio
    except ValueError as error:
        raise SystemExit(f"Error: {error}")
    estado_inicio = entorno.a_estado(entorno.inicio)
    print(f"Mapa '{args.mapa}' (gamma={args.gamma}, resbalar={args.resbalar}) — "
          f"programación dinámica conociendo el modelo del entorno\n")
    print(f"Iteración de valores:  {vi['iteraciones']:>4} barridos en {t_vi * 1000:.1f} ms")
    print(f"Iteración de política: {pi['iteraciones']:>4} mejoras  en {t_pi * 1000:.1f} ms "
          f"(estados que cambian en cada mejora: {pi['cambios']})")
    diferencia = float(abs(vi["q"] - pi["q"]).max())
    print(f"Diferencia máxima entre las dos Q*: {diferencia:.1e} → "
          f"{'llegan a la misma solución' if diferencia < 1e-4 else '¡no coinciden!'}")
    print(f"V*(salida) = {vi['v'][estado_inicio]:.3f}  (recompensa descontada esperada "
          f"jugando perfecto)")
    print("\nPolítica óptima:")
    imprimir_politica(entorno, vi["politica"])

    # Ahora un agente SIN modelo aprende jugando, y se compara con la solución exacta.
    args.cargar = None
    agente = crear_agente(entorno, args)
    entrenar(entorno, agente, args.episodios)
    print(f"\n{args.agente} tras {args.episodios} episodios (sin conocer el modelo):")
    imprimir_comparacion_optimo(entorno, agente, args.gamma)
    imprimir_politica(entorno, agente.politica())

    if args.grafica:
        from rl.graficas import grafica_optimo
        CARPETA_GRAFICAS.mkdir(exist_ok=True)
        sufijo = f"_resbalar{args.resbalar:g}" if args.resbalar else ""
        ruta = CARPETA_GRAFICAS / f"optimo_{args.mapa}{sufijo}.png"
        grafica_optimo(entorno, vi, pi, agente.q, ruta,
                       titulo=f"'{args.mapa}' — gamma={args.gamma}, resbalar={args.resbalar}")
        print(f"\nGráfica guardada en {ruta.name}")


def cmd_barrido(args):
    """Efecto de un hiperparámetro (alfa o gamma) con varias semillas."""
    valores = lista_numeros(args.valores)
    semillas = list(range(args.semilla, args.semilla + args.semillas))
    hiper = dict(alfa=args.alfa, gamma=args.gamma, resbalar=args.resbalar,
                 epsilon=args.epsilon, temperatura=args.temperatura,
                 decaimiento=args.decaimiento)
    inicio = time.perf_counter()
    try:
        resultados = barrido(args.mapa, args.parametro, valores, semillas, args.episodios,
                             agente=args.agente, exploracion=args.exploracion, **hiper)
    except ValueError as error:
        raise SystemExit(f"Error: {error}")
    segundos = time.perf_counter() - inicio
    print(f"Barrido de {args.parametro} en '{args.mapa}' — {args.agente} + {args.exploracion}, "
          f"{len(semillas)} semillas × {args.episodios} episodios, resbalar={args.resbalar} "
          f"({segundos:.1f} s)")
    print("acierto = % de casillas donde elige una acción óptima; error Q = |Q − Q*| medio "
          "(Q* por iteración de valores con el mismo gamma).\n")
    print(f"{args.parametro:>8}" + "".join(f"{c:>16}" for c in COLUMNAS_BARRIDO))
    for valor, m in resultados.items():
        medias, desv = m.mean(axis=0), m.std(axis=0)
        celdas = []
        for nombre, me, de in zip(COLUMNAS_BARRIDO, medias, desv):
            porcentaje = nombre.startswith(("éxito", "acierto"))
            celdas.append(f"{me:.0%} ± {de:.0%}" if porcentaje else f"{me:.2f} ± {de:.2f}")
        print(f"{valor:>8g}" + "".join(f"{c:>16}" for c in celdas))
    if args.grafica:
        from rl.graficas import grafica_barrido
        CARPETA_GRAFICAS.mkdir(exist_ok=True)
        sufijo = f"_resbalar{args.resbalar:g}" if args.resbalar else ""
        ruta = CARPETA_GRAFICAS / f"barrido_{args.parametro}_{args.mapa}{sufijo}.png"
        grafica_barrido(resultados, args.parametro, ruta,
                        titulo=f"('{args.mapa}', resbalar={args.resbalar})")
        print(f"\nGráfica guardada en {ruta.name}")


def cmd_sesgo(args):
    """Sesgo de sobreestimación: Q-learning contra Double Q-learning."""
    from rl.experimentos import COLUMNAS_SESGO, sesgo
    from rl.maximizacion import experimento_maximizacion

    agentes = lista(args.agentes, list(AGENTES))
    print("1) Ejemplo del sesgo de maximización (Sutton y Barto, ej. 6.7): desde A, ir a "
          "la izquierda\n   lleva a B, donde todo da de media −0.1. Lo correcto es no ir.\n")
    inicio = time.perf_counter()
    curvas, optimo = experimento_maximizacion(agentes, repeticiones=args.repeticiones,
                                              episodios=args.episodios_ab, semilla=args.semilla)
    print(f"   {args.repeticiones} repeticiones × {args.episodios_ab} episodios "
          f"({time.perf_counter() - inicio:.1f} s); % de veces que va a la izquierda:")
    print(f"   {'agente':<16}{'pico':>8}{'ep. 1-50':>10}{'últimos 100':>13}")
    for nombre, serie in curvas.items():
        print(f"   {nombre:<16}{serie.max():>8.0%}{serie[:50].mean():>10.0%}"
              f"{serie[-100:].mean():>13.1%}")
    print(f"   óptimo (solo por explorar): {optimo:.1%}\n")

    semillas = list(range(args.semilla, args.semilla + args.semillas))
    inicio = time.perf_counter()
    v_opt, resultados = sesgo(args.mapa, agentes, semillas, args.episodios,
                              resbalar=args.resbalar, gamma=args.gamma, alfa=args.alfa,
                              decaimiento=args.decaimiento)
    print(f"2) Mapa '{args.mapa}' con resbalar={args.resbalar}: lo que el agente cree que vale "
          f"frente a la verdad\n   (V*(salida) = {v_opt:.2f} por iteración de valores; sesgo = "
          f"aprendido − óptimo, con signo; {len(semillas)} semillas × {args.episodios} "
          f"episodios, {time.perf_counter() - inicio:.1f} s)\n")
    print(f"   {'agente':<16}" + "".join(f"{c:>17}" for c in COLUMNAS_SESGO))
    for nombre, m in resultados.items():
        celdas = []
        for c, me, de in zip(COLUMNAS_SESGO, m.mean(axis=0), m.std(axis=0)):
            porcentaje = c.startswith(("acierto", "éxito"))
            signo = "+" if c.startswith(("sesgo", "V(")) else ""
            celdas.append(f"{me:.0%} ± {de:.0%}" if porcentaje else f"{me:{signo}.2f} ± {de:.2f}")
        print(f"   {nombre:<16}" + "".join(f"{c:>17}" for c in celdas))
    if args.grafica:
        from rl.graficas import curva_maximizacion
        CARPETA_GRAFICAS.mkdir(exist_ok=True)
        ruta = CARPETA_GRAFICAS / "sesgo_maximizacion.png"
        curva_maximizacion(curvas, optimo, ruta)
        print(f"\nGráfica guardada en {ruta.name}")


def anadir_hiperparametros(p, episodios=500):
    p.add_argument("--mapa", default="pequeno", choices=sorted(MAPAS))
    p.add_argument("--episodios", type=int, default=episodios)
    p.add_argument("--semilla", type=int, default=42)
    p.add_argument("--alfa", type=float, default=0.5)
    p.add_argument("--gamma", type=float, default=0.95)
    p.add_argument("--decaimiento", type=float, default=0.99,
                   help="factor por episodio de epsilon (exponencial) o de la temperatura")
    p.add_argument("--epsilon", type=float, default=0.1, help="epsilon de la exploración constante")
    p.add_argument("--temperatura", type=float, default=5.0, help="temperatura inicial de softmax")
    p.add_argument("--resbalar", type=float, default=0.0,
                   help="probabilidad de resbalar (0 = determinista)")


def construir_parser():
    parser = argparse.ArgumentParser(description="Agente que aprende con Q-learning")
    sub = parser.add_subparsers(dest="comando", required=True)
    sub.add_parser("mapas", help="lista y dibuja los mapas disponibles")
    for nombre, ayuda in [("entrenar", "entrena, evalúa y muestra la política"),
                          ("jugar", "entrena y anima un episodio en la terminal")]:
        p = sub.add_parser(nombre, help=ayuda)
        anadir_hiperparametros(p)
        p.add_argument("--agente", default="q-learning", choices=list(AGENTES))
        p.add_argument("--exploracion", default="exponencial", choices=ESTRATEGIAS)
        p.add_argument("--solo-posicion", action="store_true",
                       help="mapa llave: el agente no ve si lleva la llave")
        p.add_argument("--cargar", metavar="FICHERO.json",
                       help="parte de una tabla Q guardada" +
                       (" (y sigue entrenando)" if nombre == "entrenar" else " (sin entrenar)"))
        if nombre == "entrenar":
            p.add_argument("--grafica", action="store_true", help="guarda las gráficas en PNG")
            p.add_argument("--guardar", metavar="FICHERO.json",
                           help="guarda la tabla Q entrenada en JSON")
        else:
            p.add_argument("--retardo", type=float, default=0.25)
    p = sub.add_parser("comparar", help="compara agentes o exploraciones con varias semillas")
    anadir_hiperparametros(p)
    p.set_defaults(mapa="acantilado")
    p.add_argument("--agentes", default="q-learning,sarsa,expected-sarsa",
                   help="lista separada por comas: " + ", ".join(AGENTES))
    p.add_argument("--exploraciones", default="constante",
                   help="lista separada por comas: " + ", ".join(ESTRATEGIAS))
    p.add_argument("--semillas", type=int, default=10, help="cuántas semillas (repeticiones)")
    p.add_argument("--grafica", action="store_true", help="guarda la gráfica en PNG")

    p = sub.add_parser("optimo", help="solución óptima por programación dinámica")
    anadir_hiperparametros(p)
    p.add_argument("--agente", default="q-learning", choices=list(AGENTES))
    p.add_argument("--exploracion", default="exponencial", choices=ESTRATEGIAS)
    p.add_argument("--grafica", action="store_true", help="guarda la gráfica en PNG")

    p = sub.add_parser("barrido", help="efecto de alfa o gamma con varias semillas")
    anadir_hiperparametros(p)
    p.add_argument("--parametro", required=True, choices=PARAMETROS_BARRIDO)
    p.add_argument("--valores", default=None,
                   help="lista separada por comas (por defecto según el parámetro)")
    p.add_argument("--agente", default="q-learning", choices=list(AGENTES))
    p.add_argument("--exploracion", default="exponencial", choices=ESTRATEGIAS)
    p.add_argument("--semillas", type=int, default=10, help="cuántas semillas (repeticiones)")
    p.add_argument("--grafica", action="store_true", help="guarda la gráfica en PNG")

    p = sub.add_parser("sesgo", help="sesgo de sobreestimación: Q-learning contra Double Q")
    anadir_hiperparametros(p)
    p.set_defaults(resbalar=0.2)
    p.add_argument("--agentes", default="q-learning,doble-q",
                   help="lista separada por comas: " + ", ".join(AGENTES))
    p.add_argument("--repeticiones", type=int, default=200,
                   help="repeticiones del ejemplo A/B")
    p.add_argument("--episodios-ab", type=int, default=300, help="episodios del ejemplo A/B")
    p.add_argument("--semillas", type=int, default=10, help="semillas en el mapa")
    p.add_argument("--grafica", action="store_true", help="guarda la gráfica en PNG")
    return parser


def main(argv=None):
    args = construir_parser().parse_args(argv)
    if args.comando == "barrido" and args.valores is None:
        args.valores = VALORES_BARRIDO[args.parametro]
    comandos = {"mapas": cmd_mapas, "entrenar": cmd_entrenar, "jugar": cmd_jugar,
                "comparar": cmd_comparar, "optimo": cmd_optimo, "barrido": cmd_barrido,
                "sesgo": cmd_sesgo}
    comandos[args.comando](args)


if __name__ == "__main__":
    main()
