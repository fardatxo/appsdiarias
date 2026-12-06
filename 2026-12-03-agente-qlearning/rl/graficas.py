"""Gráficas en PNG con matplotlib (backend sin ventana)."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from .entorno import MOVIMIENTOS  # noqa: E402
from .entrenamiento import estados_alcanzables, media_movil  # noqa: E402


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


def mapa_valores(entorno, agente, ruta, titulo="Valor de cada casilla y política", q=None,
                 eje=None, llave=False):
    """Mapa de calor de V(s) = max_a Q(s,a) con la flecha de la mejor acción.
    Se le puede pasar un agente o directamente una tabla `q` (p. ej. la óptima).
    Con `eje` dibuja dentro de una figura ya creada en vez de guardar un PNG.
    En el mapa de la llave, `llave` elige la capa (sin llave / con llave)."""
    if q is None:
        q = agente.q
    n_pos = entorno.alto * entorno.ancho
    q = q[n_pos * int(llave): n_pos * (int(llave) + 1)]  # en mapas normales, toda la tabla
    valores = q.max(axis=1).reshape(entorno.alto, entorno.ancho).astype(float)
    politica = np.argmax(q, axis=1)
    # Se ocultan muros, terminales y casillas a las que no se puede llegar en esta capa.
    alcanzables = estados_alcanzables(entorno)
    mascara = np.zeros_like(valores, dtype=bool)
    for f in range(entorno.alto):
        for c in range(entorno.ancho):
            if (entorno.filas[f][c] in "#GT"
                    or entorno.a_estado((f, c), llave) not in alcanzables):
                mascara[f, c] = True
    propia = eje is None
    if propia:
        fig, eje = plt.subplots(figsize=(entorno.ancho * 0.6 + 1.5, entorno.alto * 0.6 + 0.8))
    else:
        fig = eje.figure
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
            elif mascara[f, c]:
                eje.add_patch(plt.Rectangle((c - .5, f - .5), 1, 1, color="#ddd"))
                if ch in "KD":
                    eje.text(c, f, ch, ha="center", va="center", color="#999", weight="bold")
            else:
                if ch in "KD":
                    eje.text(c + 0.3, f - 0.3, ch, ha="center", va="center", color="orange",
                             weight="bold", fontsize=8)
                df, dc = MOVIMIENTOS[int(politica[f * entorno.ancho + c])]
                eje.arrow(c - dc * 0.25, f - df * 0.25, dc * 0.3, df * 0.3,
                          head_width=0.18, color="white", length_includes_head=True)
    eje.set_xticks([])
    eje.set_yticks([])
    eje.set_title(titulo)
    if propia:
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


def grafica_optimo(entorno, vi, pi, q_aprendida, ruta, titulo=""):
    """Tres paneles: convergencia de iteración de valores y de política, V* óptimo
    y V aprendido por el agente (para compararlos a simple vista)."""
    ancho_mapa = entorno.ancho * 0.55 + 1.2
    fig, ejes = plt.subplots(1, 3, figsize=(4.2 + 2 * ancho_mapa, entorno.alto * 0.55 + 1.6),
                             gridspec_kw={"width_ratios": [1.3, 1, 1]})
    ejes[0].semilogy(np.arange(1, len(vi["deltas"]) + 1),
                     np.maximum(vi["deltas"], 1e-12), marker=".", label="iteración de valores")
    ejes[0].set_xlabel("barrido")
    ejes[0].set_ylabel("mayor cambio de V (escala log)")
    ejes[0].set_title(f"Convergencia (política: {pi['iteraciones']} mejoras)", fontsize=9)
    ejes[0].grid(alpha=0.3)
    mapa_valores(entorno, None, None, titulo="V* óptimo (prog. dinámica)", q=vi["q"], eje=ejes[1])
    mapa_valores(entorno, None, None, titulo="V aprendido", q=q_aprendida, eje=ejes[2])
    fig.suptitle(titulo)
    fig.tight_layout()
    fig.savefig(ruta, dpi=80)
    plt.close(fig)


def grafica_barrido(resultados, parametro, ruta, titulo=""):
    """resultados: {valor: matriz semillas × COLUMNAS_BARRIDO} de experimentos.barrido.
    Dibuja recompensa online, % de acciones óptimas y error de Q frente al valor."""
    valores = list(resultados)
    medias = np.array([resultados[v].mean(axis=0) for v in valores])
    desv = np.array([resultados[v].std(axis=0) for v in valores])
    paneles = [(0, "recompensa media (online)", 1), (3, "% acciones óptimas", 100),
               (4, "error medio |Q − Q*|", 1)]
    fig, ejes = plt.subplots(1, 3, figsize=(12, 3.4))
    for eje, (col, nombre, escala) in zip(ejes, paneles):
        eje.errorbar(valores, medias[:, col] * escala, yerr=desv[:, col] * escala,
                     marker="o", capsize=3)
        eje.set_xlabel(parametro)
        eje.set_title(nombre)
        eje.grid(alpha=0.3)
    n = len(next(iter(resultados.values())))
    fig.suptitle(f"Barrido de {parametro} {titulo} — media de {n} semillas ± desviación")
    fig.tight_layout()
    fig.savefig(ruta, dpi=80)
    plt.close(fig)


def mapa_valores_llave(entorno, q, ruta, titulo=""):
    """Las dos capas de la tabla Q del mapa de la llave, una al lado de la otra."""
    fig, ejes = plt.subplots(1, 2, figsize=(2 * (entorno.ancho * 0.6 + 1.5),
                                            entorno.alto * 0.6 + 1.0))
    for eje, llave in zip(ejes, (False, True)):
        mapa_valores(entorno, None, None, q=q, eje=eje, llave=llave,
                     titulo="con la llave" if llave else "sin la llave")
    fig.suptitle(titulo)
    fig.tight_layout()
    fig.savefig(ruta, dpi=80)
    plt.close(fig)


def curva_maximizacion(resultados, optimo, ruta, ventana=5):
    """% de episodios que van a la izquierda desde A (ejemplo del sesgo de maximización)."""
    fig, eje = plt.subplots(figsize=(7, 3.6))
    for nombre, serie in resultados.items():
        suave = media_movil(serie, ventana) * 100
        eje.plot(np.arange(len(suave)) + ventana, suave, label=nombre)
    eje.axhline(optimo * 100, color="gray", linestyle="--", label="óptimo (solo por explorar)")
    eje.set_xlabel("episodio")
    eje.set_ylabel("% de veces que va a la izquierda")
    eje.set_title("Sesgo de maximización: ir a B (media −0.1) parece buena idea")
    eje.grid(alpha=0.3)
    eje.legend()
    fig.tight_layout()
    fig.savefig(ruta, dpi=80)
    plt.close(fig)
