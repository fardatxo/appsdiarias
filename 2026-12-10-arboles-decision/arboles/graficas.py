"""Gráficas en PNG con matplotlib (sin ventana: backend Agg)."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

COLORES = ["#2b6cb0", "#dd6b20", "#2f855a", "#b83280", "#718096"]


def frontera(modelo, X, y, clases, ruta, titulo="", resolucion=300):
    """Pinta la frontera de decisión de un modelo 2D sobre los puntos."""
    margen = 0.5
    x0, x1 = X[:, 0].min() - margen, X[:, 0].max() + margen
    y0, y1 = X[:, 1].min() - margen, X[:, 1].max() + margen
    xx, yy = np.meshgrid(np.linspace(x0, x1, resolucion), np.linspace(y0, y1, resolucion))
    malla = np.c_[xx.ravel(), yy.ravel()]
    zz = np.searchsorted(modelo.clases_, modelo.predecir(malla)).reshape(xx.shape)
    colores = COLORES[: len(clases)]
    fig, ax = plt.subplots(figsize=(5.5, 4.5), dpi=90)
    ax.contourf(xx, yy, zz, levels=np.arange(len(clases) + 1) - 0.5,
                colors=colores, alpha=0.22)
    for c, nombre in enumerate(clases):
        m = y == c
        ax.scatter(X[m, 0], X[m, 1], s=14, color=colores[c], label=nombre, edgecolor="white",
                   linewidth=0.4)
    ax.set_title(titulo, fontsize=10)
    ax.legend(fontsize=8, loc="upper right")
    ax.set_xlabel("x1")
    ax.set_ylabel("x2")
    fig.tight_layout()
    fig.savefig(ruta)
    plt.close(fig)


def curva_profundidad(profundidades, exactitud_train, exactitud_test, ruta, titulo=""):
    """Exactitud en train y test según la profundidad máxima (sobreajuste)."""
    fig, ax = plt.subplots(figsize=(6, 4), dpi=90)
    ax.plot(profundidades, exactitud_train, "o-", color=COLORES[0], label="entrenamiento")
    ax.plot(profundidades, exactitud_test, "s-", color=COLORES[1], label="test")
    mejor = int(np.argmax(exactitud_test))
    ax.axvline(profundidades[mejor], color="#a0aec0", linestyle="--", linewidth=1)
    ax.set_xlabel("profundidad máxima")
    ax.set_ylabel("exactitud")
    ax.set_title(titulo, fontsize=10)
    ax.grid(alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(ruta)
    plt.close(fig)
