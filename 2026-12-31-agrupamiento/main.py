"""Línea de comandos del proyecto de aprendizaje no supervisado. Ejemplos en el README."""

import argparse
import sys
from pathlib import Path

import numpy as np

from agrupamiento import graficas
from agrupamiento.datos import CONJUNTOS, Estandarizador, cargar
from agrupamiento.kmeans import KMeans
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

    sub.add_parser("graficas", help="genera las gráficas PNG del README")
    return p


ORDENES = {"conjuntos": cmd_conjuntos, "agrupar": cmd_agrupar, "elegir-k": cmd_elegir_k,
           "inicios": cmd_inicios, "comparar-sklearn": cmd_comparar, "graficas": cmd_graficas}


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
