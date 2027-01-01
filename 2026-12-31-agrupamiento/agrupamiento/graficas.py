"""Gráficas en PNG (pequeñas, para el README)."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # sin ventana: solo ficheros
import matplotlib.pyplot as plt
import numpy as np

COLORES = ["#2a6fdb", "#e8743b", "#19a979", "#d64c8a", "#945ecf",
           "#13a4b4", "#b88a00", "#6b7280", "#c0392b", "#2e86ab"]


def _color(etiquetas):
    return [COLORES[e % len(COLORES)] for e in etiquetas]


def _guardar(fig, ruta):
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(ruta, dpi=90)
    plt.close(fig)
    return ruta


def pasos_lloyd(X, historia, ruta, pasos=(0, 1, 2, -1)):
    """Cómo se mueven los centros en las iteraciones de Lloyd."""
    pasos = [p if p >= 0 else len(historia) + p for p in pasos]
    pasos = sorted(set(min(p, len(historia) - 1) for p in pasos))
    fig, ejes = plt.subplots(1, len(pasos), figsize=(3.2 * len(pasos), 3.2))
    for eje, p in zip(np.atleast_1d(ejes), pasos):
        C, etiquetas, inercia = historia[p]
        eje.scatter(X[:, 0], X[:, 1], c=_color(etiquetas), s=6, alpha=0.6)
        eje.scatter(C[:, 0], C[:, 1], c="black", marker="X", s=90, edgecolors="white")
        eje.set_title(f"iteración {p + 1}\ninercia {inercia:.0f}", fontsize=9)
        eje.set_xticks([]); eje.set_yticks([])
    return _guardar(fig, ruta)


def elegir_k(filas, ruta, titulo=""):
    """Curva de inercia (codo) y silueta media según k."""
    ks = [f["k"] for f in filas]
    fig, (a, b) = plt.subplots(1, 2, figsize=(8, 3.2))
    a.plot(ks, [f["inercia"] for f in filas], "o-", color=COLORES[0])
    a.set_xlabel("k"); a.set_ylabel("inercia"); a.set_title("Método del codo", fontsize=10)
    b.plot(ks, [f["silueta"] for f in filas], "o-", color=COLORES[1], label="silueta")
    if "ari" in filas[0]:
        b.plot(ks, [f["ari"] for f in filas], "s--", color=COLORES[2], label="ARI (con etiquetas)")
        b.legend(fontsize=8)
    b.set_xlabel("k"); b.set_title("Silueta media", fontsize=10)
    for eje in (a, b):
        eje.set_xticks(ks); eje.grid(alpha=0.3)
    if titulo:
        fig.suptitle(titulo, fontsize=11)
    return _guardar(fig, ruta)


def comparacion_inicios(resultados, ruta, titulo=""):
    """Histograma de la inercia final con cada inicialización."""
    fig, eje = plt.subplots(figsize=(6, 3.2))
    todos = np.concatenate([v["inercias"] for v in resultados.values()])
    bordes = np.linspace(todos.min(), todos.max() + 1e-9, 25)
    for (nombre, v), color in zip(resultados.items(), COLORES):
        eje.hist(v["inercias"], bins=bordes, alpha=0.6, color=color,
                 label=f"{nombre} ({v['malos']:.0%} malos)")
    eje.set_xlabel("inercia final (1 inicio)"); eje.set_ylabel("ejecuciones")
    eje.set_title(titulo or "Inicialización aleatoria vs k-means++", fontsize=10)
    eje.legend(fontsize=8)
    return _guardar(fig, ruta)


def galeria(conjuntos, ruta):
    """Varios conjuntos 2D agrupados con k-means: dónde funciona y dónde no.
    `conjuntos` es una lista de (titulo, X, etiquetas, centros)."""
    fig, ejes = plt.subplots(1, len(conjuntos), figsize=(3.2 * len(conjuntos), 3.3))
    for eje, (titulo, X, etiquetas, centros) in zip(np.atleast_1d(ejes), conjuntos):
        eje.scatter(X[:, 0], X[:, 1], c=_color(etiquetas), s=5, alpha=0.6)
        if centros is not None:
            eje.scatter(centros[:, 0], centros[:, 1], c="black", marker="X", s=70,
                        edgecolors="white")
        eje.set_title(titulo, fontsize=9)
        eje.set_xticks([]); eje.set_yticks([])
    return _guardar(fig, ruta)


def siluetas(valores, etiquetas, ruta, titulo=""):
    """Diagrama de silueta: cada barra es un punto, ordenados por grupo y por valor."""
    fig, eje = plt.subplots(figsize=(5, 3.6))
    y0 = 0
    for g in np.unique(etiquetas):
        v = np.sort(valores[etiquetas == g])
        eje.fill_betweenx(np.arange(y0, y0 + len(v)), 0, v, color=COLORES[g % len(COLORES)],
                          alpha=0.8)
        eje.text(-0.08, y0 + len(v) / 2, str(g), fontsize=8, va="center")
        y0 += len(v) + 8
    eje.axvline(valores.mean(), color="black", ls="--", lw=1,
                label=f"media {valores.mean():.3f}")
    eje.set_xlabel("silueta"); eje.set_yticks([]); eje.legend(fontsize=8)
    eje.set_title(titulo or "Diagrama de silueta", fontsize=10)
    return _guardar(fig, ruta)


# ---------- día 2: PCA y mini-batch ----------

def varianza_explicada(curvas, ruta, maximo=20):
    """Barras con la varianza de cada componente y línea con la acumulada.
    `curvas` es un dict nombre → ratio de varianza de todas las componentes."""
    fig, ejes = plt.subplots(1, len(curvas), figsize=(4.2 * len(curvas), 3.2))
    for eje, (nombre, ratio) in zip(np.atleast_1d(ejes), curvas.items()):
        r = np.asarray(ratio)[:maximo]
        x = np.arange(1, len(r) + 1)
        eje.bar(x, r, color=COLORES[0], alpha=0.7, label="cada componente")
        eje.plot(x, np.cumsum(r), "o-", color=COLORES[1], ms=3, label="acumulada")
        eje.axhline(0.9, color="gray", ls=":", lw=1)
        eje.set_ylim(0, 1.02); eje.set_xlabel("componente"); eje.grid(alpha=0.3)
        eje.set_title(nombre, fontsize=10)
        eje.legend(fontsize=8, loc="center right")
    return _guardar(fig, ruta)


def proyecciones(paneles, ruta):
    """Datos proyectados a 2D, coloreados por clase real. `paneles`: (titulo, Z, y)."""
    fig, ejes = plt.subplots(1, len(paneles), figsize=(4 * len(paneles), 3.6))
    for eje, (titulo, Z, y) in zip(np.atleast_1d(ejes), paneles):
        for clase in np.unique(y):
            z = Z[y == clase]
            eje.scatter(z[:, 0], z[:, 1], s=6, alpha=0.6, color=COLORES[clase % len(COLORES)],
                        label=str(clase))
        eje.set_xlabel("componente 1"); eje.set_ylabel("componente 2")
        eje.set_title(titulo, fontsize=10)
        eje.legend(fontsize=6, markerscale=2, ncol=2 if len(np.unique(y)) > 5 else 1)
    return _guardar(fig, ruta)


def reconstrucciones(originales, por_q, ruta):
    """Rejilla de dígitos: primera fila los originales, luego su reconstrucción con q
    componentes. `por_q` es un dict q → matriz de reconstrucciones (mismo orden)."""
    filas = 1 + len(por_q)
    cols = len(originales)
    fig, ejes = plt.subplots(filas, cols, figsize=(0.9 * cols + 0.8, 0.95 * filas))
    todas = [("original", originales)] + [(f"q={q}", r) for q, r in por_q.items()]
    for f, (nombre, imgs) in enumerate(todas):
        for c in range(cols):
            eje = ejes[f, c]
            eje.imshow(np.clip(imgs[c], 0, 16).reshape(8, 8), cmap="gray_r", vmin=0, vmax=16)
            eje.set_xticks([]); eje.set_yticks([])
            if c == 0:
                eje.set_ylabel(nombre, fontsize=8, rotation=0, ha="right", va="center")
    return _guardar(fig, ruta)


def componentes_imagen(media, componentes, ruta):
    """La media y las primeras componentes de los dígitos vistas como imágenes 8×8
    (azul = píxeles que suben, rojo = que bajan al moverse por esa dirección)."""
    n = 1 + len(componentes)
    fig, ejes = plt.subplots(1, n, figsize=(1.1 * n, 1.5))
    ejes[0].imshow(media.reshape(8, 8), cmap="gray_r")
    ejes[0].set_title("media", fontsize=8)
    for i, (eje, c) in enumerate(zip(ejes[1:], componentes), start=1):
        limite = np.abs(c).max()
        eje.imshow(c.reshape(8, 8), cmap="RdBu", vmin=-limite, vmax=limite)
        eje.set_title(f"CP{i}", fontsize=8)
    for eje in ejes:
        eje.set_xticks([]); eje.set_yticks([])
    return _guardar(fig, ruta)


def error_reconstruccion(filas, ruta, titulo=""):
    """Error cuadrático medio de reconstrucción según el nº de componentes."""
    fig, eje = plt.subplots(figsize=(5.5, 3.2))
    qs = [f["q"] for f in filas]
    eje.plot(qs, [f["error"] for f in filas], "o-", color=COLORES[0], ms=3)
    eje.set_xlabel("componentes (q)"); eje.set_ylabel("error cuadrático medio por píxel")
    eje.grid(alpha=0.3)
    otro = eje.twinx()
    otro.plot(qs, [f["varianza"] for f in filas], "--", color=COLORES[1])
    otro.set_ylabel("varianza explicada", color=COLORES[1]); otro.set_ylim(0, 1.02)
    eje.set_title(titulo or "Reconstrucción de dígitos con PCA", fontsize=10)
    return _guardar(fig, ruta)


def ari_tras_pca(resultados, ruta):
    """ARI de k-means según cuántas componentes de PCA se usan. `resultados`: nombre → filas."""
    fig, ejes = plt.subplots(1, len(resultados), figsize=(4 * len(resultados), 3.2))
    for eje, (nombre, filas) in zip(np.atleast_1d(ejes), resultados.items()):
        reducidas = [f for f in filas if f["reducido"]]
        eje.plot([f["q"] for f in reducidas], [f["ari"] for f in reducidas], "o-",
                 color=COLORES[0], label="k-means tras PCA")
        sin = [f for f in filas if not f["reducido"]]
        if sin:
            eje.axhline(sin[0]["ari"], color=COLORES[1], ls="--",
                        label=f"sin reducir ({sin[0]['q']} rasgos)")
        eje.set_xlabel("componentes (q)"); eje.set_ylabel("ARI"); eje.grid(alpha=0.3)
        eje.set_title(nombre, fontsize=10); eje.legend(fontsize=8)
    return _guardar(fig, ruta)


def minibatch(filas, ruta):
    """Tiempo de k-means normal vs mini-batch según el tamaño de los datos."""
    fig, (a, b) = plt.subplots(1, 2, figsize=(8, 3.2))
    ns = [f["n"] for f in filas]
    a.plot(ns, [f["t_normal"] for f in filas], "o-", color=COLORES[0], label="k-means (10 inicios)")
    a.plot(ns, [f["t_mini"] for f in filas], "s-", color=COLORES[1], label="mini-batch")
    a.set_xscale("log"); a.set_yscale("log"); a.set_xlabel("puntos"); a.set_ylabel("segundos")
    a.set_title("Tiempo", fontsize=10); a.legend(fontsize=8); a.grid(alpha=0.3)
    b.plot(ns, [100 * f["exceso"] for f in filas], "o-", color=COLORES[2])
    b.set_xscale("log"); b.set_xlabel("puntos"); b.set_ylabel("% de inercia de más")
    b.set_title("Cuánto peor es la inercia del mini-batch", fontsize=10); b.grid(alpha=0.3)
    return _guardar(fig, ruta)
