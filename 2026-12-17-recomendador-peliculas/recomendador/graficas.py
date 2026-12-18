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


def grafica_factores(factores, curvas):
    """RMSE en validación según el número de factores, una línea por regularización.

    λ es una cantidad ordenada, así que se pinta con un solo tono de claro a oscuro.
    """
    fig, eje = _ejes(7.5)
    for (reg, errores), color in zip(sorted(curvas.items()), ("#86b6ef", AZUL, "#0d366b")):
        eje.plot(factores, errores, color=color, lw=2, marker="o", ms=7, label=f"λ = {reg:g}")
    eje.set_xscale("log", base=2)
    eje.set_xticks(factores, [str(f) for f in factores])
    eje.minorticks_off()
    eje.set(title="ALS: la regularización importa más que el número de factores",
            xlabel="Número de factores", ylabel="RMSE en validación")
    eje.legend(frameon=False)
    return _guardar(fig, "factores.png")


def grafica_aprendizaje(historiales, nombre):
    """Error en train y validación por vuelta; un panel por regularización."""
    fig, ejes = _ejes(10, 3.8, len(historiales))
    for eje, (titulo, h) in zip(ejes, historiales.items()):
        x = np.arange(1, len(h["train"]) + 1)
        eje.plot(x, h["train"], color=AZUL, lw=2, label="train")
        eje.plot(x, h["validacion"], color=NARANJA, lw=2, label="validación")
        mejor = int(np.argmin(h["validacion"]))
        eje.plot(x[mejor], h["validacion"][mejor], "o", ms=8, color=NARANJA, mec="white")
        eje.annotate(f"mejor: {h['validacion'][mejor]:.3f} (vuelta {mejor + 1})",
                     (x[mejor], h["validacion"][mejor]), xytext=(8 if mejor < len(x) / 2 else 0, -18), color=TEXTO,
                     textcoords="offset points", ha="left" if mejor < len(x) / 2 else "right")
        eje.set(title=titulo, xlabel="Vuelta")
    tope = max(max(h["validacion"]) for h in historiales.values())
    suelo = min(min(h["train"]) for h in historiales.values())
    for eje in ejes:
        eje.set_ylim(suelo - 0.05, tope + 0.1)
    ejes[0].set_ylabel("RMSE")
    ejes[-1].legend(frameon=False, loc="lower left")  # ahí nunca hay curvas
    return _guardar(fig, nombre)


def grafica_mapa(puntos, peliculas, generos):
    """Mapa de películas repetido por género: en azul ese género, en gris el resto."""
    fig, ejes = plt.subplots(2, 5, figsize=(11, 5), layout="constrained",
                             sharex=True, sharey=True)
    for eje, genero in zip(ejes.flat, generos):
        es = np.array([genero in p.generos for p in peliculas])
        eje.scatter(*puntos[~es].T, s=10, color="#d4d4d4")
        eje.scatter(*puntos[es].T, s=24, color=AZUL, edgecolor="white", linewidth=0.5)
        eje.set_title(genero, fontsize=10, color=TEXTO)
        eje.set(xticks=[], yticks=[])
        eje.spines[:].set_color("#e0e0e0")
    fig.suptitle("Cada punto es una película; cerca = factores parecidos (t-SNE)", fontsize=11)
    return _guardar(fig, "mapa.png")
