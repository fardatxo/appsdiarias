"""Gráficas en PNG (pequeñas) para el README."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # sin ventana: solo ficheros
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator, NullFormatter, ScalarFormatter

CARPETA = Path(__file__).resolve().parent.parent / "graficas"
AZUL, NARANJA, VERDE, GRIS = "#2a6fdb", "#e8833a", "#3a9e5c", "#888888"


def _guardar(fig, nombre):
    CARPETA.mkdir(exist_ok=True)
    ruta = CARPETA / nombre
    fig.tight_layout()
    fig.savefig(ruta, dpi=90)
    plt.close(fig)
    return ruta


def _eje_log(ax):
    """Eje Y logarítmico con números normales (5, 10, 20...) en vez de 10^1."""
    ax.set_yscale("log")
    bajo, alto = ax.get_ylim()
    marcas = [m for m in (2, 3, 4, 5, 6, 8, 10, 15, 20, 30, 50, 80, 100, 200, 500)
              if bajo <= m <= alto]
    ax.yaxis.set_major_locator(FixedLocator(marcas))
    ax.yaxis.set_major_formatter(ScalarFormatter())
    ax.yaxis.set_minor_formatter(NullFormatter())


def perplejidad_por_n(filas, real=None, titulo="", nombre="perplejidad_n.png"):
    """Perplejidad de Laplace y add-k según n, con la de la fuente como referencia."""
    ns = [f["n"] for f in filas]
    fig, ax = plt.subplots(figsize=(6, 3.6))
    ax.plot(ns, [f["laplace"] for f in filas], "o-", color=NARANJA, label="Laplace (k=1)")
    ax.plot(ns, [f["addk"] for f in filas], "o-", color=AZUL, label="add-k (k elegido en val)")
    if real is not None:
        ax.axhline(real, color=GRIS, ls="--", label=f"fuente real ({real:.2f})")
    ax.set(xlabel="n (tamaño del n-grama)", ylabel="perplejidad en test", title=titulo,
           xticks=ns)
    _eje_log(ax)
    ax.legend(frameon=False)
    ax.grid(alpha=0.3)
    return _guardar(fig, nombre)


def curva_datos(tamanos, curvas, real=None, nombre="curva_datos.png"):
    fig, ax = plt.subplots(figsize=(6, 3.6))
    for (n, valores), color in zip(curvas.items(), (NARANJA, AZUL, VERDE)):
        ax.plot(tamanos, valores, "o-", color=color, label=f"n={n}")
    if real is not None:
        ax.axhline(real, color=GRIS, ls="--", label=f"fuente real ({real:.2f})")
    ax.set(xlabel="frases de entrenamiento", ylabel="perplejidad en test",
           title="Más datos: los n grandes empiezan a compensar")
    ax.set_xscale("log")
    ax.legend(frameon=False)
    ax.grid(alpha=0.3)
    return _guardar(fig, nombre)


def calidad(filas, nombre="calidad_generacion.png"):
    ns = [f["n"] for f in filas]
    fig, ax = plt.subplots(figsize=(6, 3.4))
    ancho = 0.38
    ax.bar([n - ancho / 2 for n in ns], [100 * f["gramaticales"] for f in filas], ancho,
           color=AZUL, label="gramaticales")
    ax.bar([n + ancho / 2 for n in ns], [100 * f["nuevas_y_correctas"] for f in filas],
           ancho, color=VERDE, label="gramaticales y nuevas")
    ax.set(xlabel="n", ylabel="% de frases generadas", xticks=ns, ylim=(0, 100),
           title="Frases inventadas por add-k")
    ax.legend(frameon=False)
    ax.grid(alpha=0.3, axis="y")
    return _guardar(fig, nombre)


ROJO, MORADO = "#c94040", "#8a5cc7"
ESTILO = {"addk": ("add-k", NARANJA, "o-"), "interpolado": ("interpolado (EM)", VERDE, "s-"),
          "backoff": ("backoff", MORADO, "^-"), "absoluto": ("descuento absoluto", GRIS, "v-"),
          "kn": ("Kneser-Ney", AZUL, "o-")}


def suavizados(filas, real=None, titulo="", nombre="suavizados.png"):
    """Perplejidad de cada suavizado según n (día 2)."""
    ns = [f["n"] for f in filas]
    fig, ax = plt.subplots(figsize=(6, 3.6))
    for clave, (etiqueta, color, marca) in ESTILO.items():
        if clave in filas[0]:
            ax.plot(ns, [f[clave] for f in filas], marca, color=color, label=etiqueta,
                    lw=2 if clave == "kn" else 1.2, ms=4)
    if real is not None:
        ax.axhline(real, color=ROJO, ls="--", label=f"fuente real ({real:.2f})")
    ax.set(xlabel="n (tamaño del n-grama)", ylabel="perplejidad en test", title=titulo,
           xticks=ns)
    _eje_log(ax)
    ax.legend(frameon=False, fontsize=8)
    ax.grid(alpha=0.3)
    return _guardar(fig, nombre)


def calidad_suavizados(calidades, nombre="calidad_suavizados.png"):
    """% de frases generadas gramaticales según n, para varios suavizados."""
    fig, ax = plt.subplots(figsize=(6, 3.4))
    for clave, filas in calidades.items():
        etiqueta, color, marca = ESTILO[clave]
        ax.plot([f["n"] for f in filas], [100 * f["gramaticales"] for f in filas], marca,
                color=color, label=etiqueta)
    ns = [f["n"] for f in next(iter(calidades.values()))]
    ax.set(xlabel="n", ylabel="% de frases gramaticales", xticks=ns, ylim=(0, 100),
           title="Con buen suavizado, n grande ya no da ensalada de palabras")
    ax.legend(frameon=False)
    ax.grid(alpha=0.3)
    return _guardar(fig, nombre)
