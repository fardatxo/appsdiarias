"""Gráficas del proyecto, guardadas como PNG pequeños."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

AZUL, NARANJA, GRIS, TEXTO = "#257de0", "#f47230", "#9c9c9c", "#191919"
CARPETA = Path(__file__).resolve().parent.parent / "graficas"


def _ejes(ancho=7, alto=4, columnas=1):
    fig, ejes = plt.subplots(1, columnas, figsize=(ancho, alto), layout="constrained")
    for eje in np.atleast_1d(ejes):
        eje.spines[["top", "right"]].set_visible(False)
        eje.spines[["left", "bottom"]].set_color(GRIS)
        eje.tick_params(colors="#666666")
        eje.grid(axis="y", color="#efefef")
        eje.set_axisbelow(True)
    return fig, ejes


def _guardar(fig, nombre):
    CARPETA.mkdir(exist_ok=True)
    ruta = CARPETA / nombre
    fig.savefig(ruta, dpi=110)
    plt.close(fig)
    return ruta


def grafica_datos(valoraciones):
    """Reparto de notas y cola larga (valoraciones por película, de más a menos)."""
    fig, (a, b) = _ejes(10, 3.8, 2)
    valores, cuentas = np.unique(valoraciones.notas.astype(int), return_counts=True)
    barras = a.bar(valores, cuentas, color=AZUL, width=0.7)
    a.bar_label(barras, color=TEXTO, padding=2)
    a.set(title="Cuántas veces se pone cada nota", xlabel="Nota", ylabel="Valoraciones")
    por_pelicula = np.sort(np.bincount(valoraciones.peliculas,
                                       minlength=valoraciones.n_peliculas))[::-1]
    b.fill_between(np.arange(1, len(por_pelicula) + 1), por_pelicula, color=AZUL, alpha=0.2)
    b.plot(np.arange(1, len(por_pelicula) + 1), por_pelicula, color=AZUL, lw=2)
    b.set(title="Cola larga: pocas películas acaparan las notas",
          xlabel="Películas, de más a menos vista", ylabel="Valoraciones", ylim=(0, None))
    return _guardar(fig, "datos.png")


def grafica_modelos(resultados, oraculo):
    """RMSE en test de cada modelo, con la línea del mejor error posible."""
    nombres = list(resultados)
    errores = [resultados[n]["rmse"] for n in nombres]
    fig, eje = _ejes(8, 3.6)
    eje.grid(False)
    barras = eje.barh(nombres, errores, color=AZUL, height=0.6)
    eje.bar_label(barras, fmt="%.3f", color=TEXTO, padding=4)
    eje.axvline(oraculo, color=NARANJA, lw=2)
    eje.text(oraculo, -0.75, f" mejor posible: {oraculo:.3f}", color=TEXTO, ha="center")
    eje.invert_yaxis()
    eje.set_xlim(0, max(errores) * 1.12)
    eje.set_xlabel("RMSE en test (estrellas; menos es mejor)")
    return _guardar(fig, "modelos.png")


def grafica_curva_k(ks, curvas, referencia):
    """RMSE en validación según el número de vecinos, para cada modo."""
    fig, eje = _ejes()
    for (nombre, errores), color in zip(curvas.items(), (AZUL, NARANJA)):
        eje.plot(ks, errores, color=color, lw=2, marker="o", ms=7, label=nombre)
    eje.axhline(referencia, color=GRIS, lw=1.5, ls="--", label="solo sesgos (sin vecinos)")
    eje.set_xscale("log", base=2)
    eje.set_xticks(ks, [str(k) for k in ks])
    eje.minorticks_off()
    eje.set(title="Error según el número de vecinos", xlabel="k (vecinos)",
            ylabel="RMSE en validación")
    eje.legend(frameon=False)
    return _guardar(fig, "curva_k.png")
