"""CLI del agente de Q-learning.

Uso:
    python main.py mapas                                   # lista los mapas y los dibuja
    python main.py entrenar [--mapa pequeno] [--episodios 500] [--semilla 42]
                            [--alfa 0.5] [--gamma 0.95] [--decaimiento 0.99]
                            [--resbalar 0.0] [--grafica]
    python main.py jugar [--mapa pequeno] [--episodios 500] [--retardo 0.25]
"""

import argparse
import sys
import time
from pathlib import Path

from rl.agentes import AgenteAleatorio, AgenteQLearning
from rl.entorno import Cuadricula, NOMBRES_ACCIONES
from rl.entrenamiento import camino_optimo_bfs, entrenar, evaluar, jugar_episodio
from rl.mapas import DESCRIPCIONES, MAPAS

CARPETA_GRAFICAS = Path(__file__).parent / "graficas"


def crear_agente(entorno, args):
    return AgenteQLearning(entorno.n_estados, entorno.n_acciones, alfa=args.alfa,
                           gamma=args.gamma, decaimiento=args.decaimiento, semilla=args.semilla)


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
          f"(alfa={args.alfa}, gamma={args.gamma}, decaimiento={args.decaimiento}, "
          f"resbalar={args.resbalar})")
    ultimos = slice(-100, None)
    print(f"Últimos 100 episodios de entrenamiento: éxito {historial['exito'][ultimos].mean():.0%}, "
          f"recompensa media {historial['recompensa'][ultimos].mean():.1f}, "
          f"epsilon final {agente.epsilon:.3f}")
    print()
    print(f"{'Evaluación (200 episodios, sin explorar)':<42}{'éxito':>8}{'recompensa':>12}{'pasos':>8}")
    for nombre, r in [("aleatorio", res_base), ("q-learning", resultado)]:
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
        curva_aprendizaje({"q-learning": historial, "aleatorio": hist_base}, ruta_curva,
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


def construir_parser():
    parser = argparse.ArgumentParser(description="Agente que aprende con Q-learning")
    sub = parser.add_subparsers(dest="comando", required=True)
    sub.add_parser("mapas", help="lista y dibuja los mapas disponibles")
    for nombre, ayuda in [("entrenar", "entrena, evalúa y muestra la política"),
                          ("jugar", "entrena y anima un episodio en la terminal")]:
        p = sub.add_parser(nombre, help=ayuda)
        p.add_argument("--mapa", default="pequeno", choices=sorted(MAPAS))
        p.add_argument("--episodios", type=int, default=500)
        p.add_argument("--semilla", type=int, default=42)
        p.add_argument("--alfa", type=float, default=0.5)
        p.add_argument("--gamma", type=float, default=0.95)
        p.add_argument("--decaimiento", type=float, default=0.99)
        p.add_argument("--resbalar", type=float, default=0.0,
                       help="probabilidad de resbalar (0 = determinista)")
        if nombre == "entrenar":
            p.add_argument("--grafica", action="store_true", help="guarda las gráficas en PNG")
        else:
            p.add_argument("--retardo", type=float, default=0.25)
    return parser


def main(argv=None):
    args = construir_parser().parse_args(argv)
    {"mapas": cmd_mapas, "entrenar": cmd_entrenar, "jugar": cmd_jugar}[args.comando](args)


if __name__ == "__main__":
    main()
