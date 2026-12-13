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


def curva_profundidad(profundidades, exactitud_train, exactitud_test, ruta, titulo="",
                      etiqueta="exactitud"):
    """Exactitud (o R²) en train y test según la profundidad máxima (sobreajuste)."""
    fig, ax = plt.subplots(figsize=(6, 4), dpi=90)
    ax.plot(profundidades, exactitud_train, "o-", color=COLORES[0], label="entrenamiento")
    ax.plot(profundidades, exactitud_test, "s-", color=COLORES[1], label="test")
    mejor = int(np.argmax(exactitud_test))
    ax.axvline(profundidades[mejor], color="#a0aec0", linestyle="--", linewidth=1)
    ax.set_xlabel("profundidad máxima")
    ax.set_ylabel(etiqueta)
    ax.set_title(titulo, fontsize=10)
    ax.grid(alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(ruta)
    plt.close(fig)


def regresion_1d(modelos, X, y, ruta, titulo=""):
    """Datos 1D y la predicción en escalones de varios árboles de regresión.

    modelos: lista de (etiqueta, modelo entrenado).
    """
    xs = np.linspace(X[:, 0].min(), X[:, 0].max(), 800).reshape(-1, 1)
    fig, ax = plt.subplots(figsize=(6.5, 4), dpi=90)
    ax.scatter(X[:, 0], y, s=9, color="#a0aec0", label="datos")
    for i, (etiqueta, modelo) in enumerate(modelos):
        ax.plot(xs[:, 0], modelo.predecir(xs), color=COLORES[i % len(COLORES)],
                linewidth=1.6, label=etiqueta)
    ax.set_xlabel("x")
    ax.set_ylabel("y")
    ax.set_title(titulo, fontsize=10)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(ruta)
    plt.close(fig)


def importancias(nombres, valores, ruta, titulo="", maximo=12):
    """Barras horizontales con las variables más importantes."""
    orden = np.argsort(valores)[::-1][:maximo][::-1]
    fig, ax = plt.subplots(figsize=(6, 0.35 * len(orden) + 1.2), dpi=90)
    ax.barh([nombres[i] for i in orden], [valores[i] for i in orden], color=COLORES[0])
    ax.set_xlabel("importancia (reducción de impureza, suma 1)")
    ax.set_title(titulo, fontsize=10)
    ax.grid(alpha=0.3, axis="x")
    fig.tight_layout()
    fig.savefig(ruta)
    plt.close(fig)


def curva_poda(hojas, train, test, valid, ruta, titulo="", etiqueta="exactitud",
               hojas_elegidas=None):
    """Puntuación según el número de hojas de cada árbol de la ruta de poda."""
    fig, ax = plt.subplots(figsize=(6.5, 4), dpi=90)
    ax.plot(hojas, train, "o-", markersize=3, color=COLORES[0], label="entrenamiento")
    ax.plot(hojas, test, "s-", markersize=3, color=COLORES[1], label="test")
    if valid is not None:
        ax.plot(hojas, valid, "^-", markersize=3, color=COLORES[2],
                label="validación cruzada")
    if hojas_elegidas is not None:
        ax.axvline(hojas_elegidas, color="#a0aec0", linestyle="--", linewidth=1,
                   label=f"elegido ({hojas_elegidas} hojas)")
    ax.set_xscale("log")
    ax.set_xlabel("número de hojas (escala log) ← más podado")
    ax.set_ylabel(etiqueta)
    ax.set_title(titulo, fontsize=10)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(ruta)
    plt.close(fig)


def curva_n_arboles(filas, ruta, titulo="", etiqueta="exactitud", referencia=None):
    """Puntuación en test y OOB según el número de árboles del bosque.

    filas: lista de (n_arboles, test, oob). referencia: (texto, valor) de un
    árbol solo, que se dibuja como línea horizontal.
    """
    ks = [f[0] for f in filas]
    fig, ax = plt.subplots(figsize=(6.5, 4), dpi=90)
    ax.plot(ks, [f[1] for f in filas], "o-", markersize=3, color=COLORES[1], label="test")
    if all(f[2] is not None for f in filas):
        ax.plot(ks, [f[2] for f in filas], "^-", markersize=3, color=COLORES[2],
                label="out-of-bag (sin usar el test)")
    if referencia is not None:
        ax.axhline(referencia[1], color="#a0aec0", linestyle="--", linewidth=1,
                   label=referencia[0])
    ax.set_xscale("log")
    ax.set_xlabel("número de árboles (escala log)")
    ax.set_ylabel(etiqueta)
    ax.set_title(titulo, fontsize=10)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(ruta)
    plt.close(fig)


def comparacion(resultados, ruta, titulo="", etiqueta="exactitud test"):
    """Caja por modelo con las puntuaciones de cada semilla (y los puntos)."""
    nombres = list(resultados)
    fig, ax = plt.subplots(figsize=(6.5, 4), dpi=90)
    ax.boxplot([resultados[n] for n in nombres], widths=0.5)
    ax.set_xticks(range(1, len(nombres) + 1), nombres)
    rng = np.random.default_rng(0)
    for i, n in enumerate(nombres, start=1):
        ax.scatter(i + rng.uniform(-0.12, 0.12, len(resultados[n])), resultados[n], s=12,
                   color=COLORES[(i - 1) % len(COLORES)], zorder=3)
    ax.set_ylabel(etiqueta)
    ax.set_title(titulo, fontsize=10)
    ax.grid(alpha=0.3, axis="y")
    fig.tight_layout()
    fig.savefig(ruta)
    plt.close(fig)


def importancias_dobles(nombres, impureza, permutacion, desv, ruta, titulo="", maximo=10):
    """Importancia por impureza (entrenamiento) frente a por permutación (test)."""
    orden = np.argsort(permutacion)[::-1][:maximo][::-1]
    pos = np.arange(len(orden))
    imp_norm = np.asarray(impureza) / max(np.max(impureza), 1e-12)
    perm_norm = np.asarray(permutacion) / max(np.max(permutacion), 1e-12)
    fig, ax = plt.subplots(figsize=(6.5, 0.42 * len(orden) + 1.4), dpi=90)
    ax.barh(pos + 0.2, perm_norm[orden], height=0.4, color=COLORES[1],
            xerr=np.asarray(desv)[orden] / max(np.max(permutacion), 1e-12),
            label="permutación (test)")
    ax.barh(pos - 0.2, imp_norm[orden], height=0.4, color=COLORES[0],
            label="reducción de impureza (train)")
    ax.set_yticks(pos, [nombres[i] for i in orden])
    ax.set_xlabel("importancia relativa (1 = la mayor de cada tipo)")
    ax.set_title(titulo, fontsize=10)
    ax.grid(alpha=0.3, axis="x")
    ax.legend(fontsize=8, loc="lower right")
    fig.tight_layout()
    fig.savefig(ruta)
    plt.close(fig)


def curva_iteraciones(series, ruta, titulo="", etiqueta="exactitud", referencias=(),
                      escala_log=False):
    """Puntuación según la iteración de boosting.

    series: lista de (etiqueta, array con una puntuación por iteración).
    referencias: lista de (texto, valor) que se dibujan como líneas horizontales.
    """
    fig, ax = plt.subplots(figsize=(6.5, 4), dpi=90)
    for i, (nombre, valores) in enumerate(series):
        ax.plot(np.arange(1, len(valores) + 1), valores, color=COLORES[i % len(COLORES)],
                linewidth=1.5, label=nombre)
    estilos = ["--", ":", "-."]
    for i, (texto, valor) in enumerate(referencias):
        ax.axhline(valor, color="#718096", linestyle=estilos[i % 3], linewidth=1, label=texto)
    if escala_log:
        ax.set_xscale("log")
    ax.set_xlabel("iteración (nº de árboles)")
    ax.set_ylabel(etiqueta)
    ax.set_title(titulo, fontsize=10)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(ruta)
    plt.close(fig)


def pesos_adaboost(modelo, X, y, clases, ruta, titulo=""):
    """Frontera de AdaBoost con cada punto dibujado según su peso final.

    Los puntos grandes son los que más ha fallado: AdaBoost se obsesiona con ellos.
    """
    margen = 0.5
    x0, x1 = X[:, 0].min() - margen, X[:, 0].max() + margen
    y0, y1 = X[:, 1].min() - margen, X[:, 1].max() + margen
    xx, yy = np.meshgrid(np.linspace(x0, x1, 150), np.linspace(y0, y1, 150))
    zz = np.searchsorted(modelo.clases_, modelo.predecir(np.c_[xx.ravel(), yy.ravel()]))
    colores = COLORES[: len(clases)]
    fig, ax = plt.subplots(figsize=(5.5, 4.5), dpi=90)
    ax.contourf(xx, yy, zz.reshape(xx.shape), levels=np.arange(len(clases) + 1) - 0.5,
                colors=colores, alpha=0.18)
    tam = 4 + 600 * modelo.pesos_ / modelo.pesos_.max()
    for c, nombre in enumerate(clases):
        m = y == c
        ax.scatter(X[m, 0], X[m, 1], s=tam[m], color=colores[c], label=nombre,
                   edgecolor="white", linewidth=0.4, alpha=0.8)
    ax.set_title(titulo, fontsize=10)
    ax.legend(fontsize=8, loc="upper right", markerscale=0.4)
    ax.set_xlabel("x1")
    ax.set_ylabel("x2")
    fig.tight_layout()
    fig.savefig(ruta)
    plt.close(fig)
