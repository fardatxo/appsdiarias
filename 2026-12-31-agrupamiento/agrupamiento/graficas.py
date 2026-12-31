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
