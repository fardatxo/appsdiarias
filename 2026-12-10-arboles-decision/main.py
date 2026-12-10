"""CLI de árboles de decisión desde cero.

Uso:
    python main.py datos                                    # lista los conjuntos
    python main.py entrenar [--datos iris] [--criterio gini] [--profundidad 3]
                            [--min-hoja 1] [--semilla 0] [--test 0.25] [--sklearn]
    python main.py mostrar  [--datos iris] [--profundidad 3]   # dibuja el árbol en texto
    python main.py predecir --datos iris --valores 5.1,3.5,1.4,0.2 [--profundidad 3]
    python main.py curva    [--datos cancer] [--max 12]        # exactitud vs profundidad
    python main.py frontera [--datos lunas] [--profundidades 1,3,6,0]
"""

import argparse
import sys
from pathlib import Path

import numpy as np

from arboles import graficas
from arboles.arbol import ArbolClasificacion
from arboles.datos import CONJUNTOS, cargar, dividir
from arboles.metricas import informe_por_clase, matriz_confusion, texto_confusion

CARPETA_GRAFICAS = Path(__file__).parent / "graficas"


def profundidad(valor):
    """--profundidad 0 significa sin límite."""
    v = int(valor)
    if v < 0:
        raise argparse.ArgumentTypeError("la profundidad debe ser >= 0 (0 = sin límite)")
    return v or None


def preparar(args):
    datos = cargar(args.datos, args.semilla)
    Xtr, Xte, ytr, yte = dividir(datos.X, datos.y, args.test, args.semilla)
    arbol = ArbolClasificacion(criterio=args.criterio, profundidad_max=args.profundidad,
                               min_muestras_hoja=args.min_hoja).entrenar(Xtr, ytr)
    return datos, arbol, Xtr, Xte, ytr, yte


def cmd_datos(args):
    for nombre in CONJUNTOS:
        d = cargar(nombre)
        print(f"{nombre:9s} {d.X.shape[0]:4d} ejemplos × {d.X.shape[1]:2d} características, "
              f"{len(d.clases)} clases — {d.descripcion}")


def cmd_entrenar(args):
    datos, arbol, Xtr, Xte, ytr, yte = preparar(args)
    pred = arbol.predecir(Xte)
    print(f"Conjunto: {args.datos} ({len(Xtr)} entrenamiento / {len(Xte)} test)")
    print(f"Árbol: criterio={args.criterio}, profundidad={arbol.profundidad}, "
          f"hojas={arbol.n_hojas}, nodos={arbol.n_nodos}")
    print(f"Exactitud entrenamiento: {arbol.puntuar(Xtr, ytr):.3f}")
    print(f"Exactitud test:          {arbol.puntuar(Xte, yte):.3f}\n")
    m = matriz_confusion(yte, pred, len(datos.clases))
    print(texto_confusion(m, datos.clases))
    print(f"\n{'clase':12s} precisión  recall    F1   soporte")
    for nombre, fila in zip(datos.clases, informe_por_clase(m)):
        print(f"{nombre[:12]:12s} {fila['precision']:8.3f} {fila['recall']:7.3f} "
              f"{fila['f1']:6.3f} {fila['soporte']:8d}")
    if args.sklearn:
        from sklearn.tree import DecisionTreeClassifier
        crit = {"gini": "gini", "entropia": "entropy"}.get(args.criterio)
        if crit is None:
            print("\n(scikit-learn no tiene el criterio 'error'; se omite la comparación)")
            return
        sk = DecisionTreeClassifier(criterion=crit, max_depth=args.profundidad,
                                    min_samples_leaf=args.min_hoja, random_state=0)
        sk.fit(Xtr, ytr)
        print(f"\nscikit-learn: exactitud test {sk.score(Xte, yte):.3f}, "
              f"profundidad {sk.get_depth()}, hojas {sk.get_n_leaves()}")
        print(f"Predicciones iguales en test: {np.mean(sk.predict(Xte) == pred):.1%}")


def cmd_mostrar(args):
    datos, arbol, *_ = preparar(args)
    print(arbol.texto(datos.nombres, datos.clases))


def cmd_predecir(args):
    datos, arbol, *_ = preparar(args)
    try:
        x = np.array([float(v) for v in args.valores.split(",")])
    except ValueError:
        sys.exit("error: --valores debe ser una lista de números separados por comas")
    if len(x) != len(datos.nombres):
        sys.exit(f"error: {args.datos} necesita {len(datos.nombres)} valores "
                 f"({', '.join(datos.nombres)})")
    proba = arbol.predecir_proba(x)[0]
    print("Camino por el árbol:")
    for paso in arbol.camino(x, datos.nombres):
        print(f"  {paso}")
    clase = int(arbol.clases_[np.argmax(proba)])
    print(f"\nPredicción: {datos.clases[clase]}")
    for c, p in zip(arbol.clases_, proba):
        print(f"  {datos.clases[int(c)]:12s} {p:6.1%}")


def cmd_curva(args):
    datos = cargar(args.datos, args.semilla)
    Xtr, Xte, ytr, yte = dividir(datos.X, datos.y, args.test, args.semilla)
    profs = list(range(1, args.max + 1))
    tr, te = [], []
    print("prof  hojas  train   test")
    for p in profs:
        a = ArbolClasificacion(criterio=args.criterio, profundidad_max=p,
                               min_muestras_hoja=args.min_hoja).entrenar(Xtr, ytr)
        tr.append(a.puntuar(Xtr, ytr))
        te.append(a.puntuar(Xte, yte))
        print(f"{p:4d} {a.n_hojas:6d}  {tr[-1]:.3f}  {te[-1]:.3f}")
    mejor = int(np.argmax(te))
    print(f"\nMejor profundidad en test: {profs[mejor]} ({te[mejor]:.3f})")
    CARPETA_GRAFICAS.mkdir(exist_ok=True)
    ruta = CARPETA_GRAFICAS / f"curva_profundidad_{args.datos}.png"
    graficas.curva_profundidad(profs, tr, te, ruta,
                               f"{args.datos}: exactitud según la profundidad ({args.criterio})")
    print(f"Gráfica guardada en {ruta.relative_to(Path(__file__).parent)}")


def cmd_frontera(args):
    datos = cargar(args.datos, args.semilla)
    if datos.X.shape[1] != 2:
        sys.exit("error: la frontera solo se puede dibujar con datos 2D (lunas, circulos)")
    Xtr, Xte, ytr, yte = dividir(datos.X, datos.y, args.test, args.semilla)
    CARPETA_GRAFICAS.mkdir(exist_ok=True)
    for p in [profundidad(v) for v in args.profundidades.split(",")]:
        a = ArbolClasificacion(criterio=args.criterio, profundidad_max=p).entrenar(Xtr, ytr)
        nombre = "sin_limite" if p is None else f"p{p}"
        ruta = CARPETA_GRAFICAS / f"frontera_{args.datos}_{nombre}.png"
        titulo = (f"{args.datos}, profundidad {'sin límite' if p is None else p}: "
                  f"train {a.puntuar(Xtr, ytr):.2f} / test {a.puntuar(Xte, yte):.2f}, "
                  f"{a.n_hojas} hojas")
        graficas.frontera(a, datos.X, datos.y, datos.clases, ruta, titulo)
        print(f"{titulo} → {ruta.relative_to(Path(__file__).parent)}")


def crear_parser():
    p = argparse.ArgumentParser(description="Árboles de decisión desde cero (CART)")
    sub = p.add_subparsers(dest="comando", required=True)

    def comunes(sp, datos="iris", prof=3):
        sp.add_argument("--datos", default=datos, choices=list(CONJUNTOS))
        sp.add_argument("--criterio", default="gini", choices=["gini", "entropia", "error"])
        sp.add_argument("--profundidad", type=profundidad, default=prof,
                        help="profundidad máxima (0 = sin límite)")
        sp.add_argument("--min-hoja", type=int, default=1, help="mínimo de ejemplos por hoja")
        sp.add_argument("--semilla", type=int, default=0)
        sp.add_argument("--test", type=float, default=0.25, help="proporción para test")

    sub.add_parser("datos", help="lista los conjuntos de datos").set_defaults(func=cmd_datos)
    sp = sub.add_parser("entrenar", help="entrena y evalúa un árbol")
    comunes(sp)
    sp.add_argument("--sklearn", action="store_true", help="compara con scikit-learn")
    sp.set_defaults(func=cmd_entrenar)
    sp = sub.add_parser("mostrar", help="dibuja el árbol en texto")
    comunes(sp)
    sp.set_defaults(func=cmd_mostrar)
    sp = sub.add_parser("predecir", help="clasifica un ejemplo y explica el camino")
    comunes(sp)
    sp.add_argument("--valores", required=True, help="valores separados por comas")
    sp.set_defaults(func=cmd_predecir)
    sp = sub.add_parser("curva", help="exactitud train/test según la profundidad")
    comunes(sp, datos="cancer")
    sp.add_argument("--max", type=int, default=12)
    sp.set_defaults(func=cmd_curva)
    sp = sub.add_parser("frontera", help="dibuja la frontera de decisión (datos 2D)")
    comunes(sp, datos="lunas")
    sp.add_argument("--profundidades", default="1,3,6,0", help="lista; 0 = sin límite")
    sp.set_defaults(func=cmd_frontera)
    return p


def main(argv=None):
    args = crear_parser().parse_args(argv)
    try:
        args.func(args)
    except ValueError as e:
        sys.exit(f"error: {e}")


if __name__ == "__main__":
    main()
