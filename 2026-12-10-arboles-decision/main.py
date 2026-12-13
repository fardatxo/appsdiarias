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
    python main.py bosque   [--datos cancer] [--arboles 100] [--max-carac sqrt]
                            [--valores ...]                   # random forest + OOB
    python main.py arboles  [--datos cancer] [--max 300]      # puntuación vs nº de árboles
    python main.py comparar [--datos cancer] [--semillas 10]  # árbol vs bagging vs bosque
    python main.py permutacion [--datos cancer]               # importancia por permutación
    python main.py boosting [--datos cancer] [--iter 200] [--tasa 0.1] [--profundidad 3]
                            [--submuestra 1.0] [--sklearn]    # gradient boosting
    python main.py adaboost [--datos lunas] [--iter 200] [--sklearn]   # AdaBoost con tocones
    python main.py tasas    [--datos cancer] [--tasas 1,0.3,0.1,0.03]  # efecto de la tasa

Los conjuntos `seno` y `diabetes` son de regresión: el árbol predice un número
(la media de la hoja) y se mide con MSE, MAE y R².
"""

import argparse
import sys
from pathlib import Path

import numpy as np

from arboles import graficas
from arboles.arbol import ArbolClasificacion, ArbolRegresion, cargar_arbol
from arboles.boosting import AdaBoost, GradientBoostingClasificacion, GradientBoostingRegresion
from arboles.bosque import (BosqueClasificacion, BosqueRegresion, comparar_modelos,
                            importancia_permutacion)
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


def max_carac(valor):
    """--max-carac: sqrt, log2, todas, un entero (nº de características) o una fracción."""
    if valor in ("sqrt", "log2", "defecto"):
        return valor
    if valor == "todas":
        return None
    try:
        v = int(valor)
        if v < 1:
            raise argparse.ArgumentTypeError("el número de características debe ser >= 1")
        return v
    except ValueError:
        pass
    try:
        v = float(valor)
        if not 0 < v <= 1:
            raise argparse.ArgumentTypeError("la fracción debe estar en (0, 1]")
        return v
    except ValueError:
        raise argparse.ArgumentTypeError(
            "usa sqrt, log2, todas, un entero o una fracción (0.33)") from None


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


# ---------------------------------------------------------------------------
# Día 3: bagging y random forest
# ---------------------------------------------------------------------------
def crear_bosque(datos, args, max_caracteristicas="defecto", n_arboles=None, semilla=None):
    """Bosque del tipo adecuado (clasificación o regresión) con las opciones de la CLI."""
    _, criterio = clase_y_criterio(datos, args.criterio)
    Bosque = BosqueRegresion if datos.es_regresion else BosqueClasificacion
    if max_caracteristicas == "defecto":
        max_caracteristicas = args.max_carac
    if max_caracteristicas == "defecto":            # sin --max-carac: lo habitual
        max_caracteristicas = 1 / 3 if datos.es_regresion else "sqrt"
    return Bosque(n_arboles=n_arboles or args.arboles, max_caracteristicas=max_caracteristicas,
                  profundidad_max=args.profundidad, min_muestras_hoja=args.min_hoja,
                  criterio=None if datos.es_regresion else criterio,
                  semilla=args.semilla if semilla is None else semilla)


def texto_max_carac(bosque):
    m = bosque.max_caracteristicas
    if m is None:
        return "todas (bagging)"
    return f"{m:.2f}" if isinstance(m, float) else str(m)


def cmd_bosque(args):
    datos = cargar(args.datos, args.semilla)
    Xtr, Xte, ytr, yte = dividir(datos.X, datos.y, args.test, args.semilla)
    Clase, criterio = clase_y_criterio(datos, args.criterio)
    metrica = nombre_metrica(datos)
    bosque = crear_bosque(datos, args).entrenar(Xtr, ytr)
    arbol = Clase(criterio=criterio, profundidad_max=args.profundidad,
                  min_muestras_hoja=args.min_hoja).entrenar(Xtr, ytr)
    oob, cobertura = bosque.puntuacion_oob()
    hojas = np.mean([a.n_hojas for a in bosque.arboles_])
    print(f"Conjunto: {args.datos} ({len(Xtr)} entrenamiento / {len(Xte)} test)")
    print(f"Bosque: {bosque.n_arboles} árboles, características por nodo: "
          f"{texto_max_carac(bosque)}, {hojas:.0f} hojas de media por árbol\n")
    print(f"{'':22s}{'train':>8s}{'test':>8s}{'OOB':>8s}   ({metrica})")
    print(f"{'un árbol':22s}{arbol.puntuar(Xtr, ytr):8.3f}{arbol.puntuar(Xte, yte):8.3f}")
    print(f"{'bosque':22s}{bosque.puntuar(Xtr, ytr):8.3f}{bosque.puntuar(Xte, yte):8.3f}"
          f"{oob:8.3f}")
    print(f"\nOOB: cada ejemplo de entrenamiento se predice solo con los árboles que no lo "
          f"vieron ({cobertura:.0%} de los ejemplos tienen al menos uno).")
    if args.sklearn:
        from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
        Sk = RandomForestRegressor if datos.es_regresion else RandomForestClassifier
        sk = Sk(n_estimators=bosque.n_arboles, max_features=bosque.max_caracteristicas,
                max_depth=args.profundidad, min_samples_leaf=args.min_hoja, oob_score=True,
                random_state=args.semilla).fit(Xtr, ytr)
        print(f"{'scikit-learn':22s}{sk.score(Xtr, ytr):8.3f}{sk.score(Xte, yte):8.3f}"
              f"{sk.oob_score_:8.3f}")
        print("(los números no son idénticos: el azar de las muestras es distinto)")
    if args.valores:
        x = np.array([float(v) for v in args.valores.split(",")])
        if len(x) != Xtr.shape[1]:
            sys.exit(f"error: se esperaban {Xtr.shape[1]} valores, llegaron {len(x)}")
        print("\nPredicción del ejemplo:")
        if datos.es_regresion:
            print(f"  {bosque.predecir(x)[0]:.3f}  (los árboles discrepan con una desviación "
                  f"típica de {bosque.dispersion(x)[0]:.3f})")
        else:
            votos = bosque.votos(x)
            proba = bosque.predecir_proba(x)[0]
            print(f"  {datos.clases[int(bosque.predecir(x)[0])]}")
            for c, nombre in enumerate(datos.clases):
                print(f"  {nombre:12s} {votos[c]:4d} votos  prob. media {proba[c]:6.1%}")
    CARPETA_GRAFICAS.mkdir(exist_ok=True)
    if datos.X.shape[1] == 2 and not datos.es_regresion:
        ruta = CARPETA_GRAFICAS / f"frontera_{args.datos}_bosque.png"
        graficas.frontera(bosque, datos.X, datos.y, datos.clases, ruta,
                          f"{args.datos}, bosque de {bosque.n_arboles} árboles: "
                          f"train {bosque.puntuar(Xtr, ytr):.2f} / test {bosque.puntuar(Xte, yte):.2f}",
                          resolucion=150)
        print(f"\nFrontera → {ruta_relativa(ruta)}")
    elif datos.es_regresion and datos.X.shape[1] == 1:
        ruta = CARPETA_GRAFICAS / f"bosque_{args.datos}.png"
        graficas.regresion_1d(
            [(f"un árbol: R² test {arbol.puntuar(Xte, yte):.2f}", arbol),
             (f"bosque ({bosque.n_arboles}): R² test {bosque.puntuar(Xte, yte):.2f}", bosque)],
            datos.X, datos.y, ruta, f"{args.datos}: la media de muchos escalones suaviza")
        print(f"\nGráfica → {ruta_relativa(ruta)}")


def cmd_arboles(args):
    datos = cargar(args.datos, args.semilla)
    Xtr, Xte, ytr, yte = dividir(datos.X, datos.y, args.test, args.semilla)
    Clase, criterio = clase_y_criterio(datos, args.criterio)
    metrica = nombre_metrica(datos)
    bosque = crear_bosque(datos, args, n_arboles=args.max).entrenar(Xtr, ytr)
    pasos = sorted({k for k in (1, 2, 3, 5, 7, 10, 15, 20, 30, 50, 75, 100, 150, 200, 300,
                                500, 1000) if k <= args.max} | {args.max})
    filas = bosque.curva_n_arboles(Xte, yte, pasos)
    arbol = Clase(criterio=criterio, profundidad_max=args.profundidad,
                  min_muestras_hoja=args.min_hoja).entrenar(Xtr, ytr)
    print(f"{args.datos}: {metrica} según el número de árboles "
          f"(características por nodo: {texto_max_carac(bosque)})\n")
    print(f"{'árboles':>8s}{'test':>8s}{'OOB':>8s}")
    for k, test, oob in filas:
        print(f"{k:8d}{test:8.3f}{'' if oob is None else f'{oob:8.3f}'}")
    print(f"\nUn árbol solo (mismos límites): {arbol.puntuar(Xte, yte):.3f}")
    CARPETA_GRAFICAS.mkdir(exist_ok=True)
    ruta = CARPETA_GRAFICAS / f"n_arboles_{args.datos}.png"
    graficas.curva_n_arboles(filas, ruta, f"{args.datos}: random forest según nº de árboles",
                             metrica, ("un árbol solo (test)", arbol.puntuar(Xte, yte)))
    print(f"Gráfica guardada en {ruta_relativa(ruta)}")


def cmd_comparar(args):
    datos = cargar(args.datos, 0)
    Clase, criterio = clase_y_criterio(datos, args.criterio)
    metrica = nombre_metrica(datos)
    fabricas = {
        "un árbol": lambda s: Clase(criterio=criterio, profundidad_max=args.profundidad,
                                    min_muestras_hoja=args.min_hoja),
        "bagging": lambda s: crear_bosque(datos, args, max_caracteristicas=None, semilla=s),
        "random forest": lambda s: crear_bosque(datos, args, semilla=s),
    }
    # boosting (100 iteraciones, tasa 0.1, árboles de profundidad 3 / tocones)
    if datos.es_regresion or len(datos.clases) == 2:
        fabricas["grad. boosting"] = lambda s: crear_boosting(datos, 100, 0.1, 3, semilla=s)
    if not datos.es_regresion:
        fabricas["adaboost"] = lambda s: AdaBoost(n_iteraciones=100)
    semillas = list(range(args.semillas))
    res = comparar_modelos(fabricas, lambda s: cargar(args.datos, s), dividir, semillas,
                           args.test)
    print(f"{args.datos}: {metrica} en test con {len(semillas)} particiones distintas "
          f"({args.arboles} árboles por bosque)\n")
    print(f"{'modelo':16s}{'media':>8s}{'desv.':>8s}{'mín':>8s}{'máx':>8s}")
    for nombre, v in res.items():
        print(f"{nombre:16s}{v.mean():8.3f}{v.std():8.3f}{v.min():8.3f}{v.max():8.3f}")
    gana = np.mean(res["random forest"] > res["un árbol"])
    print(f"\nEl bosque supera al árbol solo en {gana:.0%} de las particiones.")
    mejor = max(res, key=lambda k: res[k].mean())
    print(f"Mejor media: {mejor}.")
    CARPETA_GRAFICAS.mkdir(exist_ok=True)
    ruta = CARPETA_GRAFICAS / f"comparar_{args.datos}.png"
    graficas.comparacion(res, ruta, f"{args.datos}: {len(semillas)} particiones train/test",
                         f"{metrica} test")
    print(f"Gráfica guardada en {ruta_relativa(ruta)}")


def cmd_permutacion(args):
    datos = cargar(args.datos, args.semilla)
    Xtr, Xte, ytr, yte = dividir(datos.X, datos.y, args.test, args.semilla)
    bosque = crear_bosque(datos, args).entrenar(Xtr, ytr)
    medias, desv = importancia_permutacion(bosque, Xte, yte, args.repeticiones, args.semilla)
    impureza = bosque.importancias_
    print(f"{args.datos}: bosque de {bosque.n_arboles} árboles, {nombre_metrica(datos)} "
          f"test {bosque.puntuar(Xte, yte):.3f}\n")
    print(f"{'variable':26s}{'caída al permutar':>18s}{'impureza':>10s}")
    for j in np.argsort(medias)[::-1][: args.top]:
        print(f"{datos.nombres[j][:26]:26s}{medias[j]:10.3f} ± {desv[j]:.3f}{impureza[j]:10.3f}")
    negativas = int(np.sum(medias <= 0))
    print(f"\n{negativas} variables no empeoran nada (o mejoran por azar) al permutarlas.")
    CARPETA_GRAFICAS.mkdir(exist_ok=True)
    ruta = CARPETA_GRAFICAS / f"permutacion_{args.datos}.png"
    graficas.importancias_dobles(datos.nombres, impureza, medias, desv, ruta,
                                 f"{args.datos}: dos formas de medir la importancia")
    print(f"Gráfica guardada en {ruta_relativa(ruta)}")


# ---------------------------------------------------------------------------
# Día 4: boosting
# ---------------------------------------------------------------------------
def crear_boosting(datos, n_iter, tasa, prof, min_hoja=1, submuestra=1.0, semilla=0,
                   validacion=0.0, paciencia=10):
    """Gradient boosting de regresión o de clasificación binaria."""
    if not datos.es_regresion and len(datos.clases) != 2:
        raise ValueError(f"gradient boosting aquí es solo binario y el conjunto tiene "
                         f"{len(datos.clases)} clases; prueba adaboost o bosque")
    Clase = GradientBoostingRegresion if datos.es_regresion else GradientBoostingClasificacion
    return Clase(n_iteraciones=n_iter, tasa=tasa, profundidad_max=prof,
                 min_muestras_hoja=min_hoja, submuestra=submuestra, validacion=validacion,
                 paciencia=paciencia, semilla=semilla)


class _Etapa:
    """Adaptador: un modelo de boosting que solo usa sus primeras k iteraciones."""

    def __init__(self, modelo, k):
        self.modelo, self.k = modelo, k

    def predecir(self, X):
        return self.modelo.predecir(X, self.k)


def cmd_boosting(args):
    datos = cargar(args.datos, args.semilla)
    Xtr, Xte, ytr, yte = dividir(datos.X, datos.y, args.test, args.semilla)
    metrica = nombre_metrica(datos)
    nombre_perdida = "MSE" if datos.es_regresion else "log-loss"
    gb = crear_boosting(datos, args.iter, args.tasa, args.profundidad, args.min_hoja,
                        args.submuestra, args.semilla, args.parada,
                        args.paciencia).entrenar(Xtr, ytr)
    Clase, criterio = clase_y_criterio(datos, None)
    arbol = Clase(criterio=criterio).entrenar(Xtr, ytr)
    bosque = (BosqueRegresion(100, semilla=args.semilla) if datos.es_regresion
              else BosqueClasificacion(100, semilla=args.semilla)).entrenar(Xtr, ytr)
    curva_tr, curva_te = gb.curva_iteraciones(Xtr, ytr), gb.curva_iteraciones(Xte, yte)
    print(f"Conjunto: {args.datos} ({len(Xtr)} entrenamiento / {len(Xte)} test)")
    prof_txt = "sin límite" if gb.profundidad_max is None else gb.profundidad_max
    print(f"Gradient boosting: {len(gb.arboles_)} árboles de profundidad {prof_txt}, "
          f"tasa {gb.tasa}, submuestra {gb.submuestra}")
    if gb.mejor_iteracion_ is not None:
        print(f"Parada temprana: {gb.validacion:.0%} del entrenamiento como validación; "
              f"se probaron {len(gb.curva_validacion_)} iteraciones y se queda con "
              f"{gb.mejor_iteracion_} ({nombre_perdida} validación "
              f"{min(gb.curva_validacion_):.4f}).")
    print()
    print(f"{'iteración':>10s}{nombre_perdida + ' train':>16s}{metrica + ' train':>16s}"
          f"{metrica + ' test':>16s}")
    n_gb = len(gb.arboles_)
    for k in sorted({1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, n_gb}):
        if k <= n_gb:
            print(f"{k:10d}{gb.perdidas_[k - 1]:16.4f}{curva_tr[k - 1]:16.3f}{curva_te[k - 1]:16.3f}")
    mejor = int(np.argmax(curva_te)) + 1
    print(f"\nMejor iteración en test: {mejor} ({curva_te[mejor - 1]:.3f}). "
          f"(Elegirla mirando el test es hacer trampa: en la práctica se usa validación.)")
    print(f"\n{'':22s}{'train':>8s}{'test':>8s}   ({metrica})")
    for nombre, m in (("árbol sin límite", arbol), ("random forest (100)", bosque),
                      ("gradient boosting", gb)):
        print(f"{nombre:22s}{m.puntuar(Xtr, ytr):8.3f}{m.puntuar(Xte, yte):8.3f}")
    if args.sklearn:
        from sklearn.ensemble import GradientBoostingClassifier, GradientBoostingRegressor
        Sk = GradientBoostingRegressor if datos.es_regresion else GradientBoostingClassifier
        sk = Sk(n_estimators=n_gb, learning_rate=gb.tasa,
                max_depth=gb.profundidad_max, min_samples_leaf=args.min_hoja,
                subsample=gb.submuestra, random_state=args.semilla).fit(Xtr, ytr)
        print(f"{'scikit-learn':22s}{sk.score(Xtr, ytr):8.3f}{sk.score(Xte, yte):8.3f}")
        pred = gb.predecir(Xte) if datos.es_regresion else gb.predecir_proba(Xte)[:, 1]
        pred_sk = sk.predict(Xte) if datos.es_regresion else sk.predict_proba(Xte)[:, 1]
        print(f"Diferencia máxima con scikit-learn en test: {np.abs(pred - pred_sk).max():.2e}"
              f" (0 si eligen los mismos cortes; los empates pueden romperse distinto)")
    if args.valores:
        x = np.array([float(v) for v in args.valores.split(",")])
        if len(x) != Xtr.shape[1]:
            sys.exit(f"error: se esperaban {Xtr.shape[1]} valores, llegaron {len(x)}")
        F = gb.puntuaciones_por_etapa(x)[:, 0]
        print(f"\nPredicción del ejemplo, sumando árbol a árbol (F0 = {gb.inicial_:.3f}):")
        for k in sorted({1, 5, 20, n_gb}):
            if k <= n_gb:
                texto = (f"{F[k - 1]:.3f}" if datos.es_regresion else
                         f"F = {F[k - 1]:+.3f} → p({datos.clases[1]}) = {1 / (1 + np.exp(-F[k - 1])):.3f}")
                print(f"  tras {k:4d} árboles: {texto}")
    CARPETA_GRAFICAS.mkdir(exist_ok=True)
    ruta = CARPETA_GRAFICAS / f"boosting_{args.datos}.png"
    graficas.curva_iteraciones(
        [("train", curva_tr), ("test", curva_te)], ruta,
        f"{args.datos}: gradient boosting (tasa {gb.tasa}, profundidad {prof_txt})",
        metrica, [("un árbol sin límite (test)", arbol.puntuar(Xte, yte)),
                  ("random forest (test)", bosque.puntuar(Xte, yte))])
    print(f"\nCurva → {ruta_relativa(ruta)}")
    if datos.X.shape[1] == 2 and not datos.es_regresion:
        ruta = CARPETA_GRAFICAS / f"frontera_{args.datos}_boosting.png"
        graficas.frontera(gb, datos.X, datos.y, datos.clases, ruta,
                          f"{args.datos}, gradient boosting: train {gb.puntuar(Xtr, ytr):.2f}"
                          f" / test {gb.puntuar(Xte, yte):.2f}", resolucion=150)
        print(f"Frontera → {ruta_relativa(ruta)}")
    elif datos.es_regresion and datos.X.shape[1] == 1:
        ruta = CARPETA_GRAFICAS / f"boosting_etapas_{args.datos}.png"
        etapas = sorted({k for k in (1, 5, 20, n_gb) if k <= n_gb})
        graficas.regresion_1d([(f"tras {k} árboles", _Etapa(gb, k)) for k in etapas],
                              datos.X, datos.y, ruta,
                              f"{args.datos}: cada árbol corrige un poco a los anteriores")
        print(f"Etapas → {ruta_relativa(ruta)}")


def cmd_adaboost(args):
    datos = cargar(args.datos, args.semilla)
    if datos.es_regresion:
        raise ValueError("AdaBoost aquí es de clasificación; para regresión usa boosting")
    Xtr, Xte, ytr, yte = dividir(datos.X, datos.y, args.test, args.semilla)
    ada = AdaBoost(n_iteraciones=args.iter, tasa=args.tasa).entrenar(Xtr, ytr)
    tocon = ArbolClasificacion(profundidad_max=1).entrenar(Xtr, ytr)
    arbol3 = ArbolClasificacion(profundidad_max=3).entrenar(Xtr, ytr)
    curva_tr, curva_te = ada.curva_iteraciones(Xtr, ytr), ada.curva_iteraciones(Xte, yte)
    print(f"Conjunto: {args.datos} ({len(Xtr)} entrenamiento / {len(Xte)} test)")
    print(f"AdaBoost (SAMME): {len(ada.tocones_)} tocones, tasa {ada.tasa}\n")
    print("Primeros tocones (cada uno es UNA pregunta):")
    for i, (t, a, e) in enumerate(zip(ada.tocones_[:6], ada.alfas_, ada.errores_), start=1):
        print(f"  {i}. {t.texto(datos.nombres, datos.clases):55s} error pond. {e:.3f}  "
              f"alfa {a:.3f}")
    print(f"\n{'iteración':>10s}{'train':>8s}{'test':>8s}")
    for k in sorted({1, 2, 5, 10, 20, 50, 100, 200, 500, len(ada.tocones_)}):
        if k <= len(ada.tocones_):
            print(f"{k:10d}{curva_tr[k - 1]:8.3f}{curva_te[k - 1]:8.3f}")
    print(f"\n{'':22s}{'train':>8s}{'test':>8s}   (exactitud)")
    for nombre, m in (("un tocón", tocon), ("árbol profundidad 3", arbol3), ("adaboost", ada)):
        print(f"{nombre:22s}{m.puntuar(Xtr, ytr):8.3f}{m.puntuar(Xte, yte):8.3f}")
    if args.sklearn:
        from sklearn.ensemble import AdaBoostClassifier
        from sklearn.tree import DecisionTreeClassifier
        sk = AdaBoostClassifier(DecisionTreeClassifier(max_depth=1), n_estimators=args.iter,
                                learning_rate=args.tasa, random_state=args.semilla).fit(Xtr, ytr)
        print(f"{'scikit-learn':22s}{sk.score(Xtr, ytr):8.3f}{sk.score(Xte, yte):8.3f}")
        print("(sus tocones usan Gini ponderado y aquí se minimiza el error ponderado: "
              "eligen cortes algo distintos)")
    dificiles = np.argsort(ada.pesos_)[::-1][:5]
    reparto = np.sort(ada.pesos_)[::-1]
    print(f"\nLos 5 ejemplos más difíciles acumulan el {reparto[:5].sum():.0%} del peso "
          f"(empezaron con el {5 / len(ytr):.1%}). Índices: {', '.join(map(str, dificiles))}")
    CARPETA_GRAFICAS.mkdir(exist_ok=True)
    ruta = CARPETA_GRAFICAS / f"adaboost_{args.datos}.png"
    graficas.curva_iteraciones(
        [("train", curva_tr), ("test", curva_te)], ruta,
        f"{args.datos}: AdaBoost con tocones (tasa {ada.tasa})", "exactitud",
        [("un tocón (test)", tocon.puntuar(Xte, yte)),
         ("árbol profundidad 3 (test)", arbol3.puntuar(Xte, yte))], escala_log=True)
    print(f"Curva → {ruta_relativa(ruta)}")
    if datos.X.shape[1] == 2:
        ruta = CARPETA_GRAFICAS / f"pesos_adaboost_{args.datos}.png"
        graficas.pesos_adaboost(ada, Xtr, ytr, datos.clases, ruta,
                                f"{args.datos}: frontera de AdaBoost y peso final de cada punto")
        print(f"Pesos → {ruta_relativa(ruta)}")


def cmd_tasas(args):
    datos = cargar(args.datos, args.semilla)
    Xtr, Xte, ytr, yte = dividir(datos.X, datos.y, args.test, args.semilla)
    metrica = nombre_metrica(datos)
    try:
        tasas = [float(t) for t in args.tasas.split(",")]
    except ValueError:
        raise ValueError("--tasas debe ser una lista de números separados por comas") from None
    series = []
    print(f"{args.datos}: gradient boosting con {args.iter} árboles de profundidad "
          f"{args.profundidad or 'sin límite'} y distintas tasas de aprendizaje ({metrica} en test)\n")
    print(f"{'tasa':>6s}{'iter. 10':>10s}{'iter. 100':>11s}{'final':>8s}{'mejor':>8s}{'en iter.':>10s}")
    for tasa in tasas:
        gb = crear_boosting(datos, args.iter, tasa, args.profundidad, args.min_hoja,
                            semilla=args.semilla).entrenar(Xtr, ytr)
        c = gb.curva_iteraciones(Xte, yte)
        series.append((f"tasa {tasa}", c))
        it100 = f"{c[99]:11.3f}" if len(c) >= 100 else f"{'-':>11s}"
        print(f"{tasa:6.2f}{c[min(9, len(c) - 1)]:10.3f}{it100}{c[-1]:8.3f}"
              f"{c.max():8.3f}{int(np.argmax(c)) + 1:10d}")
    print("\nTasa alta: aprende rápido pero se pasa (sobreajusta antes). Tasa baja: necesita "
          "más árboles,\npero suele llegar más lejos y es más estable.")
    CARPETA_GRAFICAS.mkdir(exist_ok=True)
    ruta = CARPETA_GRAFICAS / f"tasas_{args.datos}.png"
    graficas.curva_iteraciones(series, ruta, f"{args.datos}: {metrica} test según la tasa",
                               f"{metrica} test", escala_log=True)
    print(f"Gráfica guardada en {ruta_relativa(ruta)}")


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

    def bosque_comunes(sp, arboles=100):
        comunes(sp, datos="cancer", prof=None)
        sp.add_argument("--arboles", type=int, default=arboles, help="número de árboles")
        sp.add_argument("--max-carac", type=max_carac, default="defecto",
                        help="características por nodo: sqrt (defecto en clasificación), "
                             "log2, todas (= bagging), un entero o una fracción "
                             "(1/3 por defecto en regresión)")

    sp = sub.add_parser("bosque", help="entrena un random forest y mide el error OOB")
    bosque_comunes(sp)
    sp.add_argument("--sklearn", action="store_true", help="compara con scikit-learn")
    sp.add_argument("--valores", help="predice un ejemplo (valores separados por comas)")
    sp.set_defaults(func=cmd_bosque)
    sp = sub.add_parser("arboles", help="puntuación test y OOB según el número de árboles")
    bosque_comunes(sp)
    sp.add_argument("--max", type=int, default=300, help="número máximo de árboles")
    sp.set_defaults(func=cmd_arboles)
    sp = sub.add_parser("comparar", help="árbol vs bagging vs random forest, varias semillas")
    bosque_comunes(sp, arboles=50)
    sp.add_argument("--semillas", type=int, default=10, help="número de particiones")
    sp.set_defaults(func=cmd_comparar)
    sp = sub.add_parser("permutacion", help="importancia por permutación frente a impureza")
    bosque_comunes(sp)
    sp.add_argument("--repeticiones", type=int, default=5)
    sp.add_argument("--top", type=int, default=10)
    sp.set_defaults(func=cmd_permutacion)

    sp = sub.add_parser("boosting", help="gradient boosting (regresión o clasificación binaria)")
    comunes(sp, datos="cancer", prof=3)
    sp.add_argument("--iter", type=int, default=200, help="número de árboles (iteraciones)")
    sp.add_argument("--tasa", type=float, default=0.1, help="tasa de aprendizaje (0, 1]")
    sp.add_argument("--submuestra", type=float, default=1.0,
                    help="fracción de datos por árbol (<1 = boosting estocástico)")
    sp.add_argument("--parada", type=float, default=0.0,
                    help="fracción del entrenamiento para validar y parar antes (p. ej. 0.2)")
    sp.add_argument("--paciencia", type=int, default=10,
                    help="iteraciones sin mejorar en validación antes de parar")
    sp.add_argument("--sklearn", action="store_true", help="compara con scikit-learn")
    sp.add_argument("--valores", help="predice un ejemplo y muestra cómo se va sumando")
    sp.set_defaults(func=cmd_boosting)
    sp = sub.add_parser("adaboost", help="AdaBoost (SAMME) con tocones")
    comunes(sp, datos="lunas", prof=1)
    sp.add_argument("--iter", type=int, default=200, help="número máximo de tocones")
    sp.add_argument("--tasa", type=float, default=1.0, help="tasa de aprendizaje (0, 2]")
    sp.add_argument("--sklearn", action="store_true", help="compara con scikit-learn")
    sp.set_defaults(func=cmd_adaboost)
    sp = sub.add_parser("tasas", help="gradient boosting con varias tasas de aprendizaje")
    comunes(sp, datos="cancer", prof=3)
    sp.add_argument("--iter", type=int, default=300, help="número de árboles")
    sp.add_argument("--tasas", default="1,0.3,0.1,0.03")
    sp.set_defaults(func=cmd_tasas)
    return p


def main(argv=None):
    args = crear_parser().parse_args(argv)
    if getattr(args, "k", 5) < 2:
        sys.exit("error: --k debe ser al menos 2")
    for opcion in ("arboles", "max", "semillas", "repeticiones", "iter"):
        if getattr(args, opcion, 1) < 1:
            sys.exit(f"error: --{opcion} debe ser al menos 1")
    try:
        args.func(args)
    except ValueError as e:
        sys.exit(f"error: {e}")


if __name__ == "__main__":
    main()
