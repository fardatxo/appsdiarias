"""CLI del agente de Q-learning.

Uso:
    python main.py mapas                                   # lista los mapas y los dibuja
    python main.py entrenar [--mapa pequeno] [--episodios 500] [--semilla 42]
                            [--alfa 0.5] [--gamma 0.95] [--decaimiento 0.99]
                            [--resbalar 0.0] [--grafica]
    python main.py jugar [--mapa pequeno] [--episodios 500] [--retardo 0.25]
    python main.py comparar [--mapa acantilado] [--agentes q-learning,sarsa,expected-sarsa]
                            [--exploraciones constante] [--semillas 10] [--grafica]

`entrenar` y `jugar` aceptan también --agente {q-learning,sarsa,expected-sarsa} y
--exploracion {exponencial,constante,lineal,softmax} (con --epsilon / --temperatura).
"""

import argparse
import sys
import time
from pathlib import Path

from rl.agentes import AGENTES, AgenteAleatorio
from rl.agentes import crear_agente as crear_agente_por_nombre
from rl.entorno import Cuadricula, NOMBRES_ACCIONES
from rl.entrenamiento import camino_optimo_bfs, entrenar, evaluar, jugar_episodio
from rl.experimentos import COLUMNAS, comparar, recorrido_greedy, resumen
from rl.exploracion import ESTRATEGIAS, crear_exploracion
from rl.mapas import DESCRIPCIONES, MAPAS

CARPETA_GRAFICAS = Path(__file__).parent / "graficas"


def crear_agente(entorno, args):
    estrategia = crear_exploracion(args.exploracion, epsilon=args.epsilon,
                                   episodios=args.episodios, temperatura=args.temperatura,
                                   decaimiento=args.decaimiento)
    return crear_agente_por_nombre(args.agente, entorno.n_estados, entorno.n_acciones,
                                   alfa=args.alfa, gamma=args.gamma, exploracion=estrategia,
                                   semilla=args.semilla)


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
        entorno = Cuadricula(nombre)
        optimo = camino_optimo_bfs(entorno)
        print(f"== {nombre} ({entorno.alto}×{entorno.ancho}) — {DESCRIPCIONES[nombre]}")
        print(f"   camino más corto: {optimo} pasos")
        print(entorno.dibujar())
        print()


def cmd_entrenar(args):
    entorno = Cuadricula(args.mapa, prob_resbalar=args.resbalar, semilla=args.semilla)
    agente = crear_agente(entorno, args)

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
    ultimos = slice(-100, None)
    print(f"Últimos 100 episodios de entrenamiento: éxito {historial['exito'][ultimos].mean():.0%}, "
          f"recompensa media {historial['recompensa'][ultimos].mean():.1f}, "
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
    print("\nPolítica aprendida (mejor acción en cada casilla):")
    print(entorno.dibujar(politica=agente.politica()))

    if args.grafica:
        CARPETA_GRAFICAS.mkdir(exist_ok=True)
        ruta_curva = CARPETA_GRAFICAS / f"curva_{args.mapa}.png"
        ruta_valores = CARPETA_GRAFICAS / f"valores_{args.mapa}.png"
        from rl.graficas import curva_aprendizaje, mapa_valores
        curva_aprendizaje({args.agente: historial, "aleatorio": hist_base}, ruta_curva,
                          titulo=f"Mapa '{args.mapa}'")
        mapa_valores(entorno, agente, ruta_valores, titulo=f"V(s) y política — '{args.mapa}'")
        print(f"\nGráficas guardadas en {ruta_curva.name} y {ruta_valores.name}")


def cmd_jugar(args):
    """Entrena en silencio y luego anima en la terminal un episodio sin exploración."""
    entorno = Cuadricula(args.mapa, prob_resbalar=args.resbalar, semilla=args.semilla)
    agente = crear_agente(entorno, args)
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
        print(f"\nCamino más corto posible (BFS): {camino_optimo_bfs(Cuadricula(args.mapa))} pasos")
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
        if nombre == "entrenar":
            p.add_argument("--grafica", action="store_true", help="guarda las gráficas en PNG")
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
    return parser


def main(argv=None):
    args = construir_parser().parse_args(argv)
    comandos = {"mapas": cmd_mapas, "entrenar": cmd_entrenar, "jugar": cmd_jugar,
                "comparar": cmd_comparar}
    comandos[args.comando](args)


if __name__ == "__main__":
    main()
