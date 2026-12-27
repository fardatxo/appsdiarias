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


# --- Día 3: el modelo neuronal ---------------------------------------------------------------

def curva_entrenamiento(historiales, referencias, nombre="neuronal_entrenamiento.png"):
    """Perplejidad de train y val por época, con las líneas de referencia (KN, fuente)."""
    fig, ax = plt.subplots(figsize=(6, 3.6))
    colores = (AZUL, VERDE, MORADO)
    for (etiqueta, historial), color in zip(historiales.items(), colores):
        epocas = [h[0] for h in historial]
        ax.plot(epocas, [h[1] for h in historial], ":", color=color, label=f"{etiqueta} train")
        ax.plot(epocas, [h[2] for h in historial], "o-", color=color, ms=3,
                label=f"{etiqueta} val")
    for (etiqueta, valor), color in zip(referencias.items(), (NARANJA, ROJO)):
        ax.axhline(valor, color=color, ls="--", label=f"{etiqueta} ({valor:.2f})")
    ax.set(xlabel="época", ylabel="perplejidad",
           title="Red neuronal: aprende rápido y la validación dice cuándo parar")
    ax.legend(frameon=False, fontsize=7, ncol=2)
    ax.grid(alpha=0.3)
    return _guardar(fig, nombre)


def embeddings_2d(puntos, nombre="neuronal_embeddings.png"):
    """Mapa 2D (PCA) de los embeddings. `puntos`: [(palabra, x, y, categoría)]."""
    colores = {"sujeto": AZUL, "objeto": VERDE, "lugar": MORADO, "verbo sing.": NARANJA,
               "verbo plural": ROJO, "adjetivo": GRIS, "artículo": "#222222", "otra": "#bbbbbb"}
    fig, ax = plt.subplots(figsize=(7, 5.2))
    for categoria, color in colores.items():
        sel = [p for p in puntos if p[3] == categoria]
        if not sel:
            continue
        ax.scatter([p[1] for p in sel], [p[2] for p in sel], s=14, color=color,
                   label=categoria)
        for palabra, x, y, _ in sel:
            ax.annotate(palabra, (x, y), fontsize=6, color=color, xytext=(2, 2),
                        textcoords="offset points")
    ax.set(title="Embeddings aprendidos (PCA a 2D): cada tipo de palabra en su zona",
           xticks=[], yticks=[])
    ax.legend(frameon=False, fontsize=7, loc="best")
    return _guardar(fig, nombre)


def concordancia(filas, nombre="neuronal_concordancia.png"):
    """% de aciertos en los pares mínimos, a distancia 1 y 4. `filas`: [(etiqueta, res)]."""
    fig, ax = plt.subplots(figsize=(6.4, 3.4))
    etiquetas = [f[0] for f in filas]
    xs = range(len(filas))
    distancias = sorted(filas[0][1]["por_distancia"])
    ancho = 0.8 / len(distancias)
    for j, (d, color) in enumerate(zip(distancias, (VERDE, AZUL))):
        ax.bar([x + (j - (len(distancias) - 1) / 2) * ancho for x in xs],
               [100 * f[1]["por_distancia"][d] for f in filas], ancho, color=color,
               label=f"verbo de la relativa a {d} palabra{'s' if d > 1 else ''}")
    ax.axhline(50, color=GRIS, ls="--", lw=1)
    ax.set_xticks(list(xs), etiquetas, fontsize=7)
    ax.set(ylabel="% verbo correcto preferido", ylim=(0, 125), yticks=range(0, 101, 20),
           title="Concordancia a distancia: «… que duermen en el parque comen/come»")
    ax.legend(frameon=False, fontsize=7, loc="upper center", ncol=2)
    ax.grid(alpha=0.3, axis="y")
    return _guardar(fig, nombre)


def busqueda_haz(resultados, nombre="haz.png"):
    """Búsqueda en haz según el ancho. `resultados`: {etiqueta: {alfa: filas}}.

    Izquierda: log P de la mejor frase (α=0): cuanto más ancho, mejor se busca.
    Derecha: longitud media, con α=0 (las cortas ganan) y α=1 (normalizada).
    """
    fig, (izq, der) = plt.subplots(1, 2, figsize=(7.6, 3.2))
    for (etiqueta, por_alfa), color in zip(resultados.items(), (NARANJA, VERDE, AZUL)):
        filas = [f for f in por_alfa[0] if f["ancho"] != "muestreo"]
        anchos = [f["ancho"] for f in filas]
        izq.plot(anchos, [f["logp"] for f in filas], "o-", color=color, label=etiqueta)
        der.plot(anchos, [f["longitud"] for f in filas], "o-", color=color, label=f"{etiqueta}, α=0")
        filas1 = [f for f in por_alfa[1] if f["ancho"] != "muestreo"]
        der.plot(anchos, [f["longitud"] for f in filas1], "o--", color=color, alpha=0.6,
                 label=f"{etiqueta}, α=1")
    for ax in (izq, der):
        ax.set_xscale("log", base=2)
        ax.set_xticks(anchos, [str(a) for a in anchos])
        ax.set_xlabel("ancho del haz")
        ax.grid(alpha=0.3)
    izq.set(ylabel="log P media de la mejor", title="Más ancho = frase más probable")
    der.set(ylabel="símbolos añadidos", title="Las frases cortas ganan si α=0")
    izq.legend(frameon=False, fontsize=7)
    der.legend(frameon=False, fontsize=6, ncol=2)
    return _guardar(fig, nombre)
