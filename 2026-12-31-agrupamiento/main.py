"""Línea de comandos del proyecto de aprendizaje no supervisado. Ejemplos en el README."""

import argparse
import sys
from pathlib import Path

import numpy as np

from agrupamiento import graficas
from agrupamiento.datos import CONJUNTOS, Estandarizador, cargar, rejilla
from agrupamiento.kmeans import KMeans
from agrupamiento.pca import PCA, componentes_para, curva_reconstruccion
from agrupamiento.reduccion import comparar_minibatch, correlacion_maxima, kmeans_tras_pca
from agrupamiento.metricas import contingencia, resumen, siluetas
from agrupamiento.seleccion import barrido_k, codo, comparar_inicios, mejor_por_silueta

CARPETA_GRAFICAS = Path(__file__).parent / "graficas"


def num(x, decimales=3):
    """Número con coma decimal, como se escribe en español."""
    return f"{x:.{decimales}f}".replace(".", ",")


def preparar(args):
    datos = cargar(args.datos, semilla=args.semilla)
    X = datos.X
    if args.estandarizar:
        X = Estandarizador().ajustar_transformar(X)
    return datos, X


def cmd_conjuntos(args):
    for nombre in CONJUNTOS:
        d = cargar(nombre)
        print(f"{nombre:10s} {d.X.shape[0]:5d} muestras × {d.X.shape[1]:2d} rasgos, "
              f"{d.n_grupos} clases reales — {d.descripcion}")


def imprimir_metricas(r):
    partes = [f"grupos={r['grupos']}"]
    for clave in ("inercia", "silueta", "ari", "nmi", "pureza"):
        if clave in r:
            partes.append(f"{clave}={num(r[clave], 1 if clave == 'inercia' else 3)}")
    print("  " + "  ".join(partes))


def cmd_agrupar(args):
    datos, X = preparar(args)
    k = args.k or datos.n_grupos
    m = KMeans(k, inicio=args.inicio, n_inicios=args.n_inicios, semilla=args.semilla).ajustar(X)
    print(f"k-means sobre «{datos.nombre}» con k={k} ({args.inicio}, {args.n_inicios} inicios, "
          f"{'estandarizado' if args.estandarizar else 'sin estandarizar'})")
    print(f"  convergió en {m.n_iter_} iteraciones")
    imprimir_metricas(resumen(X, m.etiquetas_, datos.y, m.inercia_))
    tamanos = np.bincount(m.etiquetas_, minlength=k)
    print("  tamaño de cada grupo:", ", ".join(f"{g}:{t}" for g, t in enumerate(tamanos)))
    print("\nTabla clases reales (filas) × grupos encontrados (columnas):")
    tabla = contingencia(datos.y, m.etiquetas_)
    print("        " + "".join(f"{j:>6d}" for j in range(tabla.shape[1])))
    for i, fila in enumerate(tabla):
        print(f"  {i:>4d}  " + "".join(f"{v:>6d}" for v in fila))
    if args.centros and X.shape[1] <= 16:
        print("\nCentros (en las unidades de entrada):")
        nombres = datos.rasgos[:X.shape[1]]
        for j, c in enumerate(m.centros_):
            print(f"  grupo {j}: " + ", ".join(f"{n}={num(v, 2)}" for n, v in zip(nombres, c)))


def cmd_elegir_k(args):
    datos, X = preparar(args)
    ks = range(args.desde, args.hasta + 1)
    filas = barrido_k(X, ks, args.semilla, datos.y)
    print(f"Elegir k en «{datos.nombre}» (clases reales: {datos.n_grupos})")
    print(f"  {'k':>3s} {'inercia':>12s} {'silueta':>8s} {'ARI':>7s}")
    for f in filas:
        print(f"  {f['k']:>3d} {num(f['inercia'], 1):>12s} {num(f['silueta']):>8s} "
              f"{num(f['ari']):>7s}")
    print(f"  → codo: k={codo(ks, [f['inercia'] for f in filas])}"
          f"   mejor silueta: k={mejor_por_silueta(filas)}")


def cmd_inicios(args):
    datos, X = preparar(args)
    k = args.k or datos.n_grupos
    r = comparar_inicios(X, k, args.repeticiones, args.semilla)
    print(f"Inicializaciones en «{datos.nombre}», k={k}, {args.repeticiones} ejecuciones "
          f"de un solo inicio cada una (mejor inercia vista: {num(r['kmeans++']['mejor_global'], 1)})")
    for nombre, v in r.items():
        print(f"  {nombre:10s} inercia media {num(v['inercias'].mean(), 1):>10s}  "
              f"peor {num(v['inercias'].max(), 1):>10s}  iteraciones medias "
              f"{num(v['iteraciones'].mean(), 1):>5s}  malos mínimos {v['malos']:.0%}")


def cmd_comparar(args):
    """Comprueba que nuestro k-means y nuestras métricas coinciden con scikit-learn."""
    from sklearn.cluster import KMeans as SKMeans
    from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score, silhouette_score

    print(f"{'datos':10s} {'k':>2s} {'inercia propia':>15s} {'inercia sklearn':>16s} "
          f"{'ARI propio':>10s} {'ARI sk':>7s} {'silueta':>8s} {'sil. sk':>8s} {'NMI':>6s} {'NMI sk':>6s}")
    for nombre in args.conjuntos:
        datos = cargar(nombre, semilla=args.semilla)
        X = Estandarizador().ajustar_transformar(datos.X)
        k = datos.n_grupos
        m = KMeans(k, n_inicios=10, semilla=args.semilla).ajustar(X)
        sk = SKMeans(k, n_init=10, random_state=args.semilla).fit(X)
        r = resumen(X, m.etiquetas_, datos.y, m.inercia_)
        print(f"{nombre:10s} {k:>2d} {num(m.inercia_, 2):>15s} {num(sk.inertia_, 2):>16s} "
              f"{num(r['ari']):>10s} {num(adjusted_rand_score(datos.y, m.etiquetas_)):>7s} "
              f"{num(r['silueta']):>8s} {num(silhouette_score(X, m.etiquetas_)):>8s} "
              f"{num(r['nmi']):>6s} {num(normalized_mutual_info_score(datos.y, m.etiquetas_)):>6s}")


def cmd_graficas(args):
    """Genera todas las gráficas del README en la carpeta graficas/."""
    s = args.semilla
    # 1. Pasos de Lloyd en las manchas, empezando con centros al azar para que se vea el viaje.
    d = cargar("manchas", s)
    # Semilla 10: buen final; semilla 3: se queda en un mal mínimo local (dos centros en una mancha).
    for semilla_lloyd, fichero in ((10, "pasos_lloyd.png"), (3, "pasos_lloyd_malo.png")):
        m = KMeans(4, inicio="aleatorio", n_inicios=1, semilla=semilla_lloyd,
                   guardar_historia=True).ajustar(d.X)
        print(graficas.pasos_lloyd(d.X, m.historia_, CARPETA_GRAFICAS / fichero))
    # 2. Elegir k en manchas y en iris.
    filas = barrido_k(d.X, range(2, 9), s, d.y)
    print(graficas.elegir_k(filas, CARPETA_GRAFICAS / "elegir_k_manchas.png", "manchas (k real = 4)"))
    di = cargar("iris")
    Xi = Estandarizador().ajustar_transformar(di.X)
    filas = barrido_k(Xi, range(2, 9), s, di.y)
    print(graficas.elegir_k(filas, CARPETA_GRAFICAS / "elegir_k_iris.png", "iris estandarizado (3 especies)"))
    # 3. Aleatorio vs k-means++ en la rejilla de 15 manchas.
    dr = cargar("rejilla", s)
    r = comparar_inicios(dr.X, 15, 40, s)
    print(graficas.comparacion_inicios(r, CARPETA_GRAFICAS / "inicios_rejilla.png",
                                       "Rejilla, k=15: 40 ejecuciones de un inicio"))
    # 4. Galería: dónde funciona k-means y dónde no.
    galeria = []
    for nombre, k in (("manchas", 4), ("alargadas", 3), ("lunas", 2), ("circulos", 2)):
        dg = cargar(nombre, s)
        mg = KMeans(k, semilla=s).ajustar(dg.X)
        galeria.append((f"{nombre}: ARI {num(resumen(dg.X, mg.etiquetas_, dg.y)['ari'], 2)}",
                        dg.X, mg.etiquetas_, mg.centros_))
    print(graficas.galeria(galeria, CARPETA_GRAFICAS / "galeria_kmeans.png"))
    # 5. Diagrama de silueta de iris con k=3.
    mi = KMeans(3, semilla=s).ajustar(Xi)
    print(graficas.siluetas(siluetas(Xi, mi.etiquetas_), mi.etiquetas_,
                            CARPETA_GRAFICAS / "silueta_iris.png", "Silueta de iris, k=3"))
    # Día 2: PCA y mini-batch.
    graficas_dia2(s)


# ---------- día 2: PCA y mini-batch ----------

FRACCIONES = (0.5, 0.8, 0.9, 0.95, 0.99)


def cmd_pca(args):
    datos, X = preparar(args)
    pca = PCA(args.q).ajustar(X) if args.q else PCA().ajustar(X)
    completa = PCA().ajustar(X)
    print(f"PCA sobre «{datos.nombre}» ({X.shape[0]} muestras × {X.shape[1]} rasgos, "
          f"{'estandarizado' if args.estandarizar else 'sin estandarizar'})")
    print(f"  {'CP':>4s} {'varianza':>10s} {'%':>7s} {'acumulada':>10s}")
    acumulada = 0.0
    for i, (v, r) in enumerate(zip(completa.varianza_[:args.mostrar], completa.ratio_todas_), 1):
        acumulada += r
        print(f"  {i:>4d} {num(v, 3):>10s} {num(100 * r, 1):>6s}% {num(100 * acumulada, 1):>9s}%")
    print("  componentes necesarias: " + "  ".join(
        f"{int(f * 100)} % → {componentes_para(X, f)}" for f in FRACCIONES))
    Z = pca.transformar(X)
    print(f"\nCon q={pca.n_componentes_}: varianza explicada {num(100 * pca.ratio_varianza_.sum(), 1)} %, "
          f"error de reconstrucción {num(((X - pca.reconstruir(Z)) ** 2).mean(), 4)}, "
          f"correlación máxima entre componentes {num(correlacion_maxima(Z) if Z.shape[1] > 1 else 0, 6)}")
    if X.shape[1] <= 20:
        # Qué rasgos pesan más en cada componente (los "ingredientes" de cada dirección).
        print("\nRasgos con más peso en las primeras componentes:")
        for i, c in enumerate(completa.componentes_[:min(3, X.shape[1])], 1):
            orden = np.abs(c).argsort()[::-1][:4]
            print(f"  CP{i}: " + ", ".join(f"{datos.rasgos[j]} ({num(c[j], 2)})" for j in orden))


def cmd_comprimir(args):
    """Compresión de los dígitos: cuánto se guarda y cuánto se pierde con q componentes."""
    d = cargar("digitos")
    n, dim = d.X.shape
    print(f"Comprimir {n} dígitos de {dim} píxeles con PCA")
    print(f"  {'q':>3s} {'varianza':>9s} {'error/píxel':>12s} {'números guardados':>18s} {'tamaño':>7s}")
    for f in curva_reconstruccion(d.X, args.q):
        q = f["q"]
        # Se guardan las coordenadas (n·q), las componentes (q·64) y la media (64).
        guardados = n * q + q * dim + dim
        print(f"  {q:>3d} {num(100 * f['varianza'], 1):>8s}% {num(f['error'], 3):>12s} "
              f"{guardados:>18d} {num(100 * guardados / (n * dim), 1):>6s}%")


def cmd_kmeans_pca(args):
    datos, X = preparar(args)
    k = args.k or datos.n_grupos
    qs = [q for q in args.q if q <= X.shape[1]] + [None]
    filas = kmeans_tras_pca(X, datos.y, k, qs, args.semilla, args.blanquear)
    print(f"k-means (k={k}) tras PCA{' con blanqueo' if args.blanquear else ''} sobre «{datos.nombre}»")
    print(f"  {'q':>4s} {'varianza':>9s} {'ARI':>7s} {'ms':>8s}")
    for f in filas:
        etiqueta = str(f["q"]) if f["reducido"] else f"{f['q']}*"
        print(f"  {etiqueta:>4s} {num(100 * f['varianza'], 1):>8s}% {num(f['ari']):>7s} "
              f"{num(1000 * f['segundos'], 1):>8s}")
    print("  (* = datos sin reducir)")


def cmd_minibatch(args):
    filas = comparar_minibatch(lambda n, s: rejilla(n=n, semilla=s), args.tamanos, 15, args.semilla)
    print("k-means normal (10 inicios) vs mini-batch (lotes de 256, 100 pasos) en la rejilla de 15 manchas")
    print(f"  {'puntos':>8s} {'t normal':>9s} {'t mini':>8s} {'×':>6s} {'inercia de más':>15s} "
          f"{'ARI normal':>10s} {'ARI mini':>9s}")
    for f in filas:
        print(f"  {f['n']:>8d} {num(f['t_normal'], 3):>8s}s {num(f['t_mini'], 3):>7s}s "
              f"{num(f['t_normal'] / f['t_mini'], 1):>6s} {num(100 * f['exceso'], 2):>14s}% "
              f"{num(f['ari_normal']):>10s} {num(f['ari_mini']):>9s}")


def cmd_comparar_pca(args):
    """Nuestra PCA frente a la de scikit-learn: varianzas y proyecciones."""
    from sklearn.decomposition import PCA as SKPCA

    print(f"{'datos':10s} {'q':>3s} {'var. propia':>12s} {'var. sklearn':>13s} "
          f"{'dif. máx. proyección':>21s} {'dif. máx. blanqueo':>19s}")
    for nombre in args.conjuntos:
        d = cargar(nombre, semilla=args.semilla)
        X = d.X if nombre == "digitos" else Estandarizador().ajustar_transformar(d.X)
        q = min(args.q, X.shape[1])
        propia, sk = PCA(q).ajustar(X), SKPCA(q).fit(X)
        dif = np.abs(propia.transformar(X) - sk.transform(X)).max()
        dif_b = np.abs(PCA(q, blanquear=True).ajustar_transformar(X)
                       - SKPCA(q, whiten=True).fit_transform(X)).max()
        print(f"{nombre:10s} {q:>3d} {num(100 * propia.ratio_varianza_.sum(), 2):>11s}% "
              f"{num(100 * sk.explained_variance_ratio_.sum(), 2):>12s}% {dif:>21.1e} {dif_b:>19.1e}")


def graficas_dia2(s):
    dv, dd = cargar("vino"), cargar("digitos")
    Xv = Estandarizador().ajustar_transformar(dv.X)
    pv, pd = PCA().ajustar(Xv), PCA().ajustar(dd.X)
    print(graficas.varianza_explicada({"vino (estandarizado, 13 rasgos)": pv.ratio_todas_,
                                       "dígitos (64 píxeles)": pd.ratio_todas_},
                                      CARPETA_GRAFICAS / "varianza_explicada.png"))
    print(graficas.proyecciones([("vino: 2 primeras componentes", pv.transformar(Xv)[:, :2], dv.y),
                                 ("dígitos: 2 primeras componentes", pd.transformar(dd.X)[:, :2], dd.y)],
                                CARPETA_GRAFICAS / "proyeccion_pca.png"))
    # Un ejemplo de cada dígito, reconstruido con cada vez más componentes.
    indices = [int(np.flatnonzero(dd.y == c)[0]) for c in range(10)]
    originales = dd.X[indices]
    por_q = {}
    for q in (2, 5, 10, 20, 40):
        p = PCA(q).ajustar(dd.X)
        por_q[q] = p.reconstruir(p.transformar(originales))
    print(graficas.reconstrucciones(originales, por_q, CARPETA_GRAFICAS / "reconstruccion_digitos.png"))
    print(graficas.componentes_imagen(pd.media_, pd.componentes_[:8],
                                      CARPETA_GRAFICAS / "componentes_digitos.png"))
    print(graficas.error_reconstruccion(curva_reconstruccion(dd.X, range(1, 65)),
                                        CARPETA_GRAFICAS / "error_reconstruccion.png"))
    resultados = {
        "vino (estandarizado)": kmeans_tras_pca(Xv, dv.y, 3, list(range(1, 14)), s),
        "dígitos": kmeans_tras_pca(dd.X, dd.y, 10, [1, 2, 3, 4, 5, 6, 8, 10, 15, 20, 30, 40, 64], s),
    }
    print(graficas.ari_tras_pca(resultados, CARPETA_GRAFICAS / "kmeans_tras_pca.png"))
    filas = comparar_minibatch(lambda n, sem: rejilla(n=n, semilla=sem),
                               [1_000, 3_000, 10_000, 30_000, 100_000, 300_000], 15, s)
    print(graficas.minibatch(filas, CARPETA_GRAFICAS / "minibatch.png"))


def construir_parser():
    p = argparse.ArgumentParser(description="Aprendizaje no supervisado desde cero")
    p.add_argument("--semilla", type=int, default=0, help="semilla aleatoria (por defecto 0)")
    sub = p.add_subparsers(dest="orden", required=True)

    sub.add_parser("conjuntos", help="lista los conjuntos de datos disponibles")

    def con_datos(nombre, ayuda):
        s = sub.add_parser(nombre, help=ayuda)
        s.add_argument("datos", choices=list(CONJUNTOS))
        s.add_argument("--estandarizar", action="store_true",
                       help="restar la media y dividir por la desviación de cada rasgo")
        return s

    s = con_datos("agrupar", "agrupa un conjunto con k-means y muestra las métricas")
    s.add_argument("-k", type=int, help="número de grupos (por defecto, las clases reales)")
    s.add_argument("--inicio", choices=["kmeans++", "aleatorio"], default="kmeans++")
    s.add_argument("--n-inicios", type=int, default=10)
    s.add_argument("--centros", action="store_true", help="muestra los centros")

    s = con_datos("elegir-k", "barrido de k con inercia (codo), silueta y ARI")
    s.add_argument("--desde", type=int, default=2)
    s.add_argument("--hasta", type=int, default=10)

    s = con_datos("inicios", "compara la inicialización aleatoria con k-means++")
    s.add_argument("-k", type=int)
    s.add_argument("--repeticiones", type=int, default=30)

    s = sub.add_parser("comparar-sklearn", help="compara resultados con scikit-learn")
    s.add_argument("conjuntos", nargs="*", default=["manchas", "iris", "vino", "digitos"])

    s = con_datos("pca", "PCA: varianza explicada, componentes necesarias y pesos de los rasgos")
    s.add_argument("-q", type=int, help="componentes con las que medir la reconstrucción")
    s.add_argument("--mostrar", type=int, default=10, help="cuántas componentes listar")

    s = sub.add_parser("comprimir", help="comprime los dígitos con PCA (error y tamaño)")
    s.add_argument("-q", type=int, nargs="+", default=[1, 2, 5, 10, 20, 30, 40, 64])

    s = con_datos("kmeans-pca", "k-means después de reducir con PCA a q componentes")
    s.add_argument("-k", type=int)
    s.add_argument("-q", type=int, nargs="+", default=[1, 2, 3, 5, 10, 20, 30])
    s.add_argument("--blanquear", action="store_true", help="varianza 1 en cada componente")

    s = sub.add_parser("minibatch", help="k-means normal frente a mini-batch (tiempo e inercia)")
    s.add_argument("--tamanos", type=int, nargs="+", default=[1_000, 10_000, 100_000])

    s = sub.add_parser("comparar-pca", help="compara nuestra PCA con la de scikit-learn")
    s.add_argument("conjuntos", nargs="*", default=["iris", "vino", "digitos"])
    s.add_argument("-q", type=int, default=5)

    sub.add_parser("graficas", help="genera las gráficas PNG del README")
    return p


ORDENES = {"conjuntos": cmd_conjuntos, "agrupar": cmd_agrupar, "elegir-k": cmd_elegir_k,
           "inicios": cmd_inicios, "comparar-sklearn": cmd_comparar, "graficas": cmd_graficas,
           "pca": cmd_pca, "comprimir": cmd_comprimir, "kmeans-pca": cmd_kmeans_pca,
           "minibatch": cmd_minibatch, "comparar-pca": cmd_comparar_pca}


def main(argv=None):
    args = construir_parser().parse_args(argv)
    try:
        ORDENES[args.orden](args)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
