"""Gráficas en PNG con matplotlib (backend sin ventana)."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from .entorno import MOVIMIENTOS  # noqa: E402
from .entrenamiento import media_movil  # noqa: E402


def curva_aprendizaje(historiales, ruta, ventana=50, titulo="Curva de aprendizaje"):
    """historiales: dict nombre -> historial devuelto por entrenar()."""
    fig, ejes = plt.subplots(1, 3, figsize=(13, 3.6))
    for nombre, h in historiales.items():
        x = np.arange(len(media_movil(h["recompensa"], ventana))) + ventana
        ejes[0].plot(x, media_movil(h["recompensa"], ventana), label=nombre)
        ejes[1].plot(x, media_movil(h["pasos"], ventana), label=nombre)
        ejes[2].plot(x, media_movil(h["exito"], ventana) * 100, label=nombre)
    ejes[0].set_title("Recompensa por episodio")
    ejes[1].set_title("Pasos por episodio")
    ejes[2].set_title("% de episodios que llegan a la meta")
    for eje in ejes:
        eje.set_xlabel("episodio")
        eje.grid(alpha=0.3)
    ejes[0].legend()
    fig.suptitle(f"{titulo} (media móvil de {ventana})")
    fig.tight_layout()
    fig.savefig(ruta, dpi=80)
    plt.close(fig)


def mapa_valores(entorno, agente, ruta, titulo="Valor de cada casilla y política"):
    """Mapa de calor de V(s) = max_a Q(s,a) con la flecha de la mejor acción."""
    valores = agente.valores().reshape(entorno.alto, entorno.ancho).astype(float)
    politica = agente.politica()
    mascara = np.zeros_like(valores, dtype=bool)
    for f in range(entorno.alto):
        for c in range(entorno.ancho):
            if entorno.filas[f][c] in "#GT":
                mascara[f, c] = True
    fig, eje = plt.subplots(figsize=(entorno.ancho * 0.6 + 1.5, entorno.alto * 0.6 + 0.8))
    imagen = eje.imshow(np.ma.masked_array(valores, mascara), cmap="viridis")
    fig.colorbar(imagen, ax=eje, fraction=0.04)
    for f in range(entorno.alto):
        for c in range(entorno.ancho):
            ch = entorno.filas[f][c]
            if ch == "#":
                eje.add_patch(plt.Rectangle((c - .5, f - .5), 1, 1, color="#333"))
            elif ch in "GT":
                eje.add_patch(plt.Rectangle((c - .5, f - .5), 1, 1,
                                            color="#2a9d4a" if ch == "G" else "#c0392b"))
                eje.text(c, f, ch, ha="center", va="center", color="white", weight="bold")
            else:
                df, dc = MOVIMIENTOS[int(politica[entorno.a_estado((f, c))])]
                eje.arrow(c - dc * 0.25, f - df * 0.25, dc * 0.3, df * 0.3,
                          head_width=0.18, color="white", length_includes_head=True)
    eje.set_xticks([])
    eje.set_yticks([])
    eje.set_title(titulo)
    fig.tight_layout()
    fig.savefig(ruta, dpi=80)
    plt.close(fig)


def curvas_comparadas(resultados, ruta, ventana=20, titulo="Comparación", recorte=None):
    """Recompensa por episodio (media de las semillas ± desviación) para cada
    configuración. `recorte` limita el eje Y por abajo para que se lean bien las
    curvas cuando hay episodios muy malos al principio."""
    fig, eje = plt.subplots(figsize=(8, 4))
    for nombre, r in resultados.items():
        suaves = np.array([media_movil(c, ventana) for c in r["curvas"]])
        media, desv = suaves.mean(axis=0), suaves.std(axis=0)
        x = np.arange(len(media)) + ventana
        eje.plot(x, media, label=nombre)
        eje.fill_between(x, media - desv, media + desv, alpha=0.2)
    if recorte is not None:
        eje.set_ylim(bottom=recorte)
    n = len(next(iter(resultados.values()))["curvas"])
    eje.set_title(f"{titulo} — media de {n} semillas ± desviación (media móvil {ventana})")
    eje.set_xlabel("episodio")
    eje.set_ylabel("recompensa por episodio (explorando)")
    eje.grid(alpha=0.3)
    eje.legend()
    fig.tight_layout()
    fig.savefig(ruta, dpi=80)
    plt.close(fig)
