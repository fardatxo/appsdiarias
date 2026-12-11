"""CLI de árboles de decisión desde cero.

Uso:
    python main.py datos                                    # lista los conjuntos
    python main.py entrenar [--datos iris] [--criterio gini] [--profundidad 3]
                            [--min-hoja 1] [--semilla 0] [--test 0.25] [--sklearn]
                            [--guardar arbol.json]
    python main.py mostrar  [--datos iris] [--profundidad 3]   # dibuja el árbol en texto
    python main.py predecir --datos iris --valores 5.1,3.5,1.4,0.2 [--modelo arbol.json]
    python main.py curva    [--datos cancer] [--max 12]        # puntuación vs profundidad
    python main.py frontera [--datos lunas] [--profundidades 1,3,6,0]
    python main.py importancia [--datos cancer]               # qué variables usa el árbol
    python main.py validar  [--datos cancer] [--k 5]          # validación cruzada + rejilla
    python main.py podar    [--datos cancer] [--k 5]          # poda por coste-complejidad

Los conjuntos `seno` y `diabetes` son de regresión: el árbol predice un número
(la media de la hoja) y se mide con MSE, MAE y R².
"""

import argparse
import sys
from pathlib import Path

import numpy as np

from arboles import graficas
from arboles.arbol import ArbolClasificacion, ArbolRegresion, cargar_arbol
from arboles.datos import CONJUNTOS, cargar, dividir
from arboles.metricas import (informe_por_clase, mae, matriz_confusion, mse, r2,
                              texto_confusion)
from arboles.validacion import busqueda_rejilla, elegir_alfa, validacion_cruzada

CARPETA_GRAFICAS = Path(__file__).parent / "graficas"
CARPETA = Path(__file__).parent


def profundidad(valor):
    """--profundidad 0 significa sin límite."""
    v = int(valor)
    if v < 0:
        raise argparse.ArgumentTypeError("la profundidad debe ser >= 0 (0 = sin límite)")
    return v or None


def clase_y_criterio(datos, criterio):
    """Elige el tipo de árbol según el conjunto y comprueba el criterio."""
    if datos.es_regresion:
        if criterio not in (None, "mse"):
            raise ValueError(f"el conjunto es de regresión: el criterio debe ser mse, no {criterio}")
        return ArbolRegresion, "mse"
    if criterio == "mse":
        raise ValueError("mse es el criterio de regresión; usa gini, entropia o error")
    return ArbolClasificacion, criterio or "gini"


def nombre_metrica(datos):
    return "R²" if datos.es_regresion else "exactitud"


def ruta_relativa(ruta):
    return Path(ruta).resolve().relative_to(CARPETA) if Path(ruta).resolve().is_relative_to(CARPETA) else ruta


def preparar(args):
    datos = cargar(args.datos, args.semilla)
    Xtr, Xte, ytr, yte = dividir(datos.X, datos.y, args.test, args.semilla)
    Clase, criterio = clase_y_criterio(datos, args.criterio)
    arbol = Clase(criterio=criterio, profundidad_max=args.profundidad,
                  min_muestras_hoja=args.min_hoja).entrenar(Xtr, ytr)
    return datos, arbol, Xtr, Xte, ytr, yte


def cmd_datos(args):
    for nombre in CONJUNTOS:
        d = cargar(nombre)
        tipo = "regresión" if d.es_regresion else f"{len(d.clases)} clases"
        print(f"{nombre:9s} {d.X.shape[0]:4d} ejemplos × {d.X.shape[1]:2d} características, "
              f"{tipo:10s} — {d.descripcion}")


def cmd_entrenar(args):
    datos, arbol, Xtr, Xte, ytr, yte = preparar(args)
    pred = arbol.predecir(Xte)
    print(f"Conjunto: {args.datos} ({len(Xtr)} entrenamiento / {len(Xte)} test)")
    print(f"Árbol: criterio={arbol.criterio}, profundidad={arbol.profundidad}, "
          f"hojas={arbol.n_hojas}, nodos={arbol.n_nodos}")
    if datos.es_regresion:
        pred_tr = arbol.predecir(Xtr)
        print(f"{'':14s}{'MSE':>10s}{'MAE':>9s}{'R²':>8s}")
        print(f"{'entrenamiento':14s}{mse(ytr, pred_tr):10.3f}{mae(ytr, pred_tr):9.3f}"
              f"{r2(ytr, pred_tr):8.3f}")
        print(f"{'test':14s}{mse(yte, pred):10.3f}{mae(yte, pred):9.3f}{r2(yte, pred):8.3f}")
        print(f"(predecir siempre la media daría R² = 0; desviación típica de y en test: "
              f"{np.std(yte):.3f})")
    else:
        print(f"Exactitud entrenamiento: {arbol.puntuar(Xtr, ytr):.3f}")
        print(f"Exactitud test:          {arbol.puntuar(Xte, yte):.3f}\n")
        m = matriz_confusion(yte, pred, len(datos.clases))
        print(texto_confusion(m, datos.clases))
        print(f"\n{'clase':12s} precisión  recall    F1   soporte")
        for nombre, fila in zip(datos.clases, informe_por_clase(m)):
            print(f"{nombre[:12]:12s} {fila['precision']:8.3f} {fila['recall']:7.3f} "
                  f"{fila['f1']:6.3f} {fila['soporte']:8d}")
    if args.sklearn:
        comparar_sklearn(args, datos, arbol, Xtr, Xte, ytr, yte, pred)
    if args.guardar:
        arbol.guardar(args.guardar)
        print(f"\nÁrbol guardado en {args.guardar}")


def comparar_sklearn(args, datos, arbol, Xtr, Xte, ytr, yte, pred):
    from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor
    if datos.es_regresion:
        sk = DecisionTreeRegressor(max_depth=args.profundidad, min_samples_leaf=args.min_hoja,
                                   random_state=0).fit(Xtr, ytr)
        print(f"\nscikit-learn: R² test {sk.score(Xte, yte):.3f}, profundidad {sk.get_depth()}, "
              f"hojas {sk.get_n_leaves()}")
        print(f"Diferencia máxima entre predicciones en test: "
              f"{np.abs(sk.predict(Xte) - pred).max():.2e}")
        return
    crit = {"gini": "gini", "entropia": "entropy"}.get(arbol.criterio)
    if crit is None:
        print("\n(scikit-learn no tiene el criterio 'error'; se omite la comparación)")
        return
    sk = DecisionTreeClassifier(criterion=crit, max_depth=args.profundidad,
                                min_samples_leaf=args.min_hoja, random_state=0).fit(Xtr, ytr)
    print(f"\nscikit-learn: exactitud test {sk.score(Xte, yte):.3f}, "
          f"profundidad {sk.get_depth()}, hojas {sk.get_n_leaves()}")
    print(f"Predicciones iguales en test: {np.mean(sk.predict(Xte) == pred):.1%}")


def cmd_mostrar(args):
    datos, arbol, *_ = preparar(args)
    print(arbol.texto(datos.nombres, datos.clases or None))


def cmd_predecir(args):
    datos = cargar(args.datos, args.semilla)
    if args.modelo:
        arbol = cargar_arbol(args.modelo)
        if (arbol.TIPO == "regresion") != datos.es_regresion \
                or arbol.n_caracteristicas_ != len(datos.nombres):
            sys.exit(f"error: el modelo {args.modelo} no corresponde al conjunto {args.datos}")
        print(f"(árbol cargado de {args.modelo}: {arbol.n_hojas} hojas)")
    else:
        _, arbol, *_ = preparar(args)
    try:
        x = np.array([float(v) for v in args.valores.split(",")])
    except ValueError:
        sys.exit("error: --valores debe ser una lista de números separados por comas")
    if len(x) != len(datos.nombres):
        sys.exit(f"error: {args.datos} necesita {len(datos.nombres)} valores "
                 f"({', '.join(datos.nombres)})")
    print("Camino por el árbol:")
    for paso in arbol.camino(x, datos.nombres):
        print(f"  {paso}")
    if datos.es_regresion:
        hoja = arbol.hoja_de(x)
        print(f"\nPredicción: {hoja.valor:.4g}  (media de los {hoja.n_muestras} ejemplos "
              f"de la hoja, desviación {np.sqrt(hoja.impureza):.3g})")
        return
    proba = arbol.predecir_proba(x)[0]
    clase = int(arbol.clases_[np.argmax(proba)])
    print(f"\nPredicción: {datos.clases[clase]}")
    for c, p in zip(arbol.clases_, proba):
        print(f"  {datos.clases[int(c)]:12s} {p:6.1%}")


def cmd_curva(args):
    datos = cargar(args.datos, args.semilla)
    Xtr, Xte, ytr, yte = dividir(datos.X, datos.y, args.test, args.semilla)
    Clase, criterio = clase_y_criterio(datos, args.criterio)
    metrica = nombre_metrica(datos)
    profs = list(range(1, args.max + 1))
    tr, te = [], []
    print(f"prof  hojas  train   test   ({metrica})")
    for p in profs:
        a = Clase(criterio=criterio, profundidad_max=p,
                  min_muestras_hoja=args.min_hoja).entrenar(Xtr, ytr)
        tr.append(a.puntuar(Xtr, ytr))
        te.append(a.puntuar(Xte, yte))
        print(f"{p:4d} {a.n_hojas:6d}  {tr[-1]:.3f}  {te[-1]:.3f}")
    mejor = int(np.argmax(te))
    print(f"\nMejor profundidad en test: {profs[mejor]} ({te[mejor]:.3f})")
    CARPETA_GRAFICAS.mkdir(exist_ok=True)
    ruta = CARPETA_GRAFICAS / f"curva_profundidad_{args.datos}.png"
    graficas.curva_profundidad(profs, tr, te, ruta,
                               f"{args.datos}: {metrica} según la profundidad ({criterio})",
                               metrica)
    print(f"Gráfica guardada en {ruta_relativa(ruta)}")


def cmd_frontera(args):
    datos = cargar(args.datos, args.semilla)
    Xtr, Xte, ytr, yte = dividir(datos.X, datos.y, args.test, args.semilla)
    Clase, criterio = clase_y_criterio(datos, args.criterio)
    CARPETA_GRAFICAS.mkdir(exist_ok=True)
    profs = [profundidad(v) for v in args.profundidades.split(",")]
    if datos.es_regresion:
        if datos.X.shape[1] != 1:
            sys.exit("error: la curva de regresión solo se puede dibujar con datos 1D (seno)")
        modelos = []
        for p in profs:
            a = Clase(profundidad_max=p, min_muestras_hoja=args.min_hoja).entrenar(Xtr, ytr)
            etiqueta = (f"prof. {'sin límite' if p is None else p}: {a.n_hojas} hojas, "
                        f"R² test {a.puntuar(Xte, yte):.2f}")
            print(etiqueta)
            modelos.append((etiqueta, a))
        ruta = CARPETA_GRAFICAS / f"escalones_{args.datos}.png"
        graficas.regresion_1d(modelos, datos.X, datos.y, ruta,
                              f"{args.datos}: árbol de regresión = función en escalones")
        print(f"→ {ruta_relativa(ruta)}")
        return
    if datos.X.shape[1] != 2:
        sys.exit("error: la frontera solo se puede dibujar con datos 2D (lunas, circulos)")
    for p in profs:
        a = Clase(criterio=criterio, profundidad_max=p).entrenar(Xtr, ytr)
        nombre = "sin_limite" if p is None else f"p{p}"
        ruta = CARPETA_GRAFICAS / f"frontera_{args.datos}_{nombre}.png"
        titulo = (f"{args.datos}, profundidad {'sin límite' if p is None else p}: "
                  f"train {a.puntuar(Xtr, ytr):.2f} / test {a.puntuar(Xte, yte):.2f}, "
                  f"{a.n_hojas} hojas")
        graficas.frontera(a, datos.X, datos.y, datos.clases, ruta, titulo)
        print(f"{titulo} → {ruta_relativa(ruta)}")


def cmd_importancia(args):
    datos, arbol, *_ = preparar(args)
    imp = arbol.importancias_
    orden = np.argsort(imp)[::-1]
    print(f"Importancia de variables ({args.datos}, {arbol.n_hojas} hojas). "
          f"Variables usadas: {int(np.sum(imp > 0))} de {len(imp)}\n")
    for i in orden[: args.top]:
        if imp[i] == 0:
            break
        print(f"{datos.nombres[i][:24]:24s} {imp[i]:6.3f} {'█' * int(round(imp[i] * 40))}")
    CARPETA_GRAFICAS.mkdir(exist_ok=True)
    ruta = CARPETA_GRAFICAS / f"importancia_{args.datos}.png"
    graficas.importancias(datos.nombres, imp, ruta,
                          f"{args.datos}: importancia de variables ({arbol.n_hojas} hojas)",
                          args.top)
    print(f"\nGráfica guardada en {ruta_relativa(ruta)}")


def cmd_validar(args):
    datos = cargar(args.datos, args.semilla)
    Xtr, Xte, ytr, yte = dividir(datos.X, datos.y, args.test, args.semilla)
    Clase, criterio = clase_y_criterio(datos, args.criterio)
    metrica = nombre_metrica(datos)
    profs = [profundidad(v) for v in args.profundidades.split(",")]
    hojas = [int(v) for v in args.min_hojas.split(",")]
    print(f"Validación cruzada {args.k}-fold sobre los {len(Xtr)} ejemplos de entrenamiento "
          f"({metrica}). El test ({len(Xte)}) no se mira hasta el final.\n")
    resultados = busqueda_rejilla(Clase, {"profundidad_max": profs, "min_muestras_hoja": hojas},
                                  Xtr, ytr, args.k, args.semilla, fijos={"criterio": criterio})
    print(f"{'profundidad':>11s} {'min_hoja':>8s} {'media':>7s} {'± desv':>7s}")
    for r in resultados[: args.top]:
        p = r["parametros"]
        prof = "sin límite" if p["profundidad_max"] is None else p["profundidad_max"]
        print(f"{prof!s:>11s} {p['min_muestras_hoja']:8d} {r['media']:7.3f} "
              f"{r['desviacion']:7.3f}")
    mejor = resultados[0]["parametros"]
    final = Clase(criterio=criterio, **mejor).entrenar(Xtr, ytr)
    defecto = validacion_cruzada(lambda: Clase(criterio=criterio), Xtr, ytr, args.k, args.semilla)
    print(f"\nSin límites (por defecto): validación {defecto.mean():.3f} ± {defecto.std():.3f}")
    print(f"Mejor combinación → reentrenado con todo el entrenamiento: {final.n_hojas} hojas, "
          f"{metrica} test = {final.puntuar(Xte, yte):.3f}")


def cmd_podar(args):
    datos = cargar(args.datos, args.semilla)
    Xtr, Xte, ytr, yte = dividir(datos.X, datos.y, args.test, args.semilla)
    Clase, criterio = clase_y_criterio(datos, args.criterio)
    metrica = nombre_metrica(datos)
    completo = Clase(criterio=criterio, min_muestras_hoja=args.min_hoja).entrenar(Xtr, ytr)
    ruta = completo.ruta_poda()
    print(f"Árbol completo: {completo.n_hojas} hojas, {metrica} train "
          f"{completo.puntuar(Xtr, ytr):.3f} / test {completo.puntuar(Xte, yte):.3f}")
    print(f"Ruta de poda: {len(ruta)} subárboles, de {ruta[0]['hojas']} hojas a 1\n")
    if args.sklearn:
        from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor
        Sk = DecisionTreeRegressor if datos.es_regresion else DecisionTreeClassifier
        extra = {} if datos.es_regresion else {
            "criterion": {"gini": "gini", "entropia": "entropy"}.get(criterio, "gini")}
        sk = Sk(random_state=0, min_samples_leaf=args.min_hoja, **extra)
        sk_alfas = sk.cost_complexity_pruning_path(Xtr, ytr).ccp_alphas
        nuestros = np.array([r["alfa"] for r in ruta])
        iguales = len(sk_alfas) == len(nuestros) and np.allclose(sk_alfas, nuestros, atol=1e-12)
        print(f"Ruta de alfas idéntica a scikit-learn: {'sí' if iguales else 'no'} "
              f"({len(nuestros)} frente a {len(sk_alfas)} alfas)\n")

    sel = elegir_alfa(Clase, Xtr, ytr, args.k, args.semilla,
                      {"criterio": criterio, "min_muestras_hoja": args.min_hoja})
    print(f"{'alfa':>10s} {'hojas':>6s} {'train':>7s} {'valid.':>7s} {'test':>7s}")
    filas = []
    for alfa, media in zip(sel["candidatos"], sel["medias"]):
        podado = completo.podar(alfa)
        filas.append((podado.n_hojas, podado.puntuar(Xtr, ytr), media, podado.puntuar(Xte, yte)))
        marca = ("  ← mejor" if alfa == sel["mejor_alfa"] else "") + \
                ("  ← 1 EE" if alfa == sel["alfa_1ee"] else "")
        print(f"{alfa:10.5f} {filas[-1][0]:6d} {filas[-1][1]:7.3f} {media:7.3f} "
              f"{filas[-1][3]:7.3f}{marca}")
    mejor = completo.podar(sel["mejor_alfa"])
    simple = completo.podar(sel["alfa_1ee"])
    print(f"\nResumen ({metrica} en test):")
    print(f"  sin podar           {completo.n_hojas:4d} hojas  {completo.puntuar(Xte, yte):.3f}")
    print(f"  alfa por validación {mejor.n_hojas:4d} hojas  {mejor.puntuar(Xte, yte):.3f}"
          f"  (alfa = {sel['mejor_alfa']:.5f})")
    print(f"  regla de 1 EE       {simple.n_hojas:4d} hojas  {simple.puntuar(Xte, yte):.3f}"
          f"  (alfa = {sel['alfa_1ee']:.5f})")
    hojas, tr, va, te = map(list, zip(*filas))
    CARPETA_GRAFICAS.mkdir(exist_ok=True)
    ruta_png = CARPETA_GRAFICAS / f"poda_{args.datos}.png"
    graficas.curva_poda(hojas, tr, te, va, ruta_png,
                        f"{args.datos}: poda por coste-complejidad", metrica, mejor.n_hojas)
    print(f"Gráfica guardada en {ruta_relativa(ruta_png)}")
    if args.guardar:
        mejor.guardar(args.guardar)
        print(f"Árbol podado guardado en {args.guardar}")


def crear_parser():
    p = argparse.ArgumentParser(description="Árboles de decisión desde cero (CART)")
    sub = p.add_subparsers(dest="comando", required=True)

    def comunes(sp, datos="iris", prof=3):
        sp.add_argument("--datos", default=datos, choices=list(CONJUNTOS))
        sp.add_argument("--criterio", default=None, choices=["gini", "entropia", "error", "mse"],
                        help="gini por defecto en clasificación; mse en regresión")
        sp.add_argument("--profundidad", type=profundidad, default=prof,
                        help="profundidad máxima (0 = sin límite)")
        sp.add_argument("--min-hoja", type=int, default=1, help="mínimo de ejemplos por hoja")
        sp.add_argument("--semilla", type=int, default=0)
        sp.add_argument("--test", type=float, default=0.25, help="proporción para test")

    sub.add_parser("datos", help="lista los conjuntos de datos").set_defaults(func=cmd_datos)
    sp = sub.add_parser("entrenar", help="entrena y evalúa un árbol")
    comunes(sp)
    sp.add_argument("--sklearn", action="store_true", help="compara con scikit-learn")
    sp.add_argument("--guardar", help="guarda el árbol entrenado en un JSON")
    sp.set_defaults(func=cmd_entrenar)
    sp = sub.add_parser("mostrar", help="dibuja el árbol en texto")
    comunes(sp)
    sp.set_defaults(func=cmd_mostrar)
    sp = sub.add_parser("predecir", help="predice un ejemplo y explica el camino")
    comunes(sp)
    sp.add_argument("--valores", required=True, help="valores separados por comas")
    sp.add_argument("--modelo", help="usa un árbol guardado (JSON) en vez de entrenar")
    sp.set_defaults(func=cmd_predecir)
    sp = sub.add_parser("curva", help="puntuación train/test según la profundidad")
    comunes(sp, datos="cancer")
    sp.add_argument("--max", type=int, default=12)
    sp.set_defaults(func=cmd_curva)
    sp = sub.add_parser("frontera", help="frontera de decisión (2D) o escalones (regresión 1D)")
    comunes(sp, datos="lunas")
    sp.add_argument("--profundidades", default="1,3,6,0", help="lista; 0 = sin límite")
    sp.set_defaults(func=cmd_frontera)
    sp = sub.add_parser("importancia", help="importancia de cada variable")
    comunes(sp, datos="cancer", prof=4)
    sp.add_argument("--top", type=int, default=10)
    sp.set_defaults(func=cmd_importancia)
    sp = sub.add_parser("validar", help="validación cruzada y búsqueda en rejilla")
    comunes(sp, datos="cancer")
    sp.add_argument("--k", type=int, default=5, help="número de folds")
    sp.add_argument("--profundidades", default="1,2,3,4,5,6,8,0")
    sp.add_argument("--min-hojas", default="1,5,10,20")
    sp.add_argument("--top", type=int, default=8)
    sp.set_defaults(func=cmd_validar)
    sp = sub.add_parser("podar", help="poda por coste-complejidad con alfa por validación")
    comunes(sp, datos="cancer")
    sp.add_argument("--k", type=int, default=5, help="número de folds")
    sp.add_argument("--sklearn", action="store_true", help="compara la ruta con scikit-learn")
    sp.add_argument("--guardar", help="guarda el árbol podado en un JSON")
    sp.set_defaults(func=cmd_podar)
    return p


def main(argv=None):
    args = crear_parser().parse_args(argv)
    if getattr(args, "k", 5) < 2:
        sys.exit("error: --k debe ser al menos 2")
    try:
        args.func(args)
    except ValueError as e:
        sys.exit(f"error: {e}")


if __name__ == "__main__":
    main()
