"""k-means desde cero con numpy.

Idea: buscar k centros de forma que cada punto quede cerca de su centro.
Se minimiza la INERCIA = suma de distancias al cuadrado de cada punto a su centro.

Algoritmo de Lloyd (se repite hasta que nada cambia):
  1. Asignación: cada punto va al centro más cercano.
  2. Actualización: cada centro se mueve a la media de sus puntos.
Cada paso no puede subir la inercia, así que converge... pero a un mínimo LOCAL que
depende de dónde empezaron los centros. Por eso:
  - k-means++ elige centros iniciales separados entre sí.
  - n_inicios repite todo varias veces y se queda con la menor inercia.
"""

import numpy as np


def distancias_cuadrado(X, C):
    """Matriz n×k con ||x_i - c_j||² usando ||x||² - 2·x·c + ||c||² (sin bucles)."""
    d = (X ** 2).sum(1)[:, None] - 2 * X @ C.T + (C ** 2).sum(1)[None, :]
    return np.maximum(d, 0)  # errores de redondeo pueden dar -1e-15


def inicio_aleatorio(X, k, rng):
    """k puntos distintos del conjunto, al azar."""
    return X[rng.choice(len(X), k, replace=False)].copy()


def inicio_kmeanspp(X, k, rng):
    """k-means++: el primer centro al azar; cada siguiente se elige con probabilidad
    proporcional a la distancia² al centro ya elegido más cercano. Los puntos lejanos
    tienen más opciones, así que los centros empiezan repartidos."""
    centros = [X[rng.integers(len(X))]]
    d2 = distancias_cuadrado(X, np.array(centros))[:, 0]
    for _ in range(1, k):
        total = d2.sum()
        if total == 0:  # todos los puntos coinciden con algún centro
            i = rng.integers(len(X))
        else:
            i = rng.choice(len(X), p=d2 / total)
        centros.append(X[i])
        d2 = np.minimum(d2, distancias_cuadrado(X, X[i:i + 1])[:, 0])
    return np.array(centros, dtype=float)


INICIOS = {"aleatorio": inicio_aleatorio, "kmeans++": inicio_kmeanspp}


class KMeans:
    def __init__(self, k=3, inicio="kmeans++", n_inicios=10, max_iter=300,
                 tol=1e-6, semilla=0, guardar_historia=False):
        if k < 1:
            raise ValueError("k debe ser al menos 1")
        if inicio not in INICIOS:
            raise ValueError(f"inicio desconocido: {inicio!r}. Opciones: {', '.join(INICIOS)}")
        self.k, self.inicio, self.n_inicios = k, inicio, n_inicios
        self.max_iter, self.tol, self.semilla = max_iter, tol, semilla
        self.guardar_historia = guardar_historia

    def _una_vez(self, X, rng):
        """Lloyd desde unos centros iniciales. Devuelve (centros, etiquetas, inercia, iters, historia)."""
        C = INICIOS[self.inicio](X, self.k, rng)
        historia = []
        for it in range(1, self.max_iter + 1):
            d = distancias_cuadrado(X, C)
            etiquetas = d.argmin(1)
            if self.guardar_historia:
                historia.append((C.copy(), etiquetas.copy(), d[np.arange(len(X)), etiquetas].sum()))
            nuevos = C.copy()
            for j in range(self.k):
                miembros = X[etiquetas == j]
                if len(miembros):
                    nuevos[j] = miembros.mean(0)
                else:
                    # Grupo vacío: se recoloca el centro en el punto peor atendido.
                    lejano = d[np.arange(len(X)), etiquetas].argmax()
                    nuevos[j] = X[lejano]
                    d[lejano] = 0
            movimiento = ((nuevos - C) ** 2).sum()
            C = nuevos
            if movimiento <= self.tol:
                break
        d = distancias_cuadrado(X, C)
        etiquetas = d.argmin(1)
        inercia = d[np.arange(len(X)), etiquetas].sum()
        return C, etiquetas, float(inercia), it, historia

    def ajustar(self, X):
        X = np.asarray(X, dtype=float)
        if len(X) < self.k:
            raise ValueError(f"hay {len(X)} puntos y se piden {self.k} grupos")
        rng = np.random.default_rng(self.semilla)
        self.inercias_ = []
        mejor = None
        for _ in range(self.n_inicios):
            r = self._una_vez(X, rng)
            self.inercias_.append(r[2])
            if mejor is None or r[2] < mejor[2]:
                mejor = r
        self.centros_, self.etiquetas_, self.inercia_, self.n_iter_, self.historia_ = mejor
        return self

    def predecir(self, X):
        return distancias_cuadrado(np.asarray(X, dtype=float), self.centros_).argmin(1)

    def ajustar_predecir(self, X):
        return self.ajustar(X).etiquetas_


def inercia(X, etiquetas, centros):
    """Suma de distancias² de cada punto a su centro."""
    return float(((X - centros[etiquetas]) ** 2).sum())


class KMeansMiniBatch:
    """k-means mini-batch (Sculley, 2010): en vez de recorrer TODOS los puntos en cada
    iteración, toma lotes pequeños al azar y mueve cada centro un poco hacia los puntos
    del lote que le tocan.

    El paso de cada centro es 1 / (nº de puntos que ha recibido hasta ahora): al principio
    se mueve mucho y luego cada vez menos, así que acaba siendo la media de todo lo que
    ha visto (una media "en línea"). Es mucho más rápido con muchos datos a cambio de una
    inercia algo peor.

    Inicio: un mini-batch no puede salir de un mal mínimo local (igual que Lloyd), y
    repetirlo entero varias veces se come lo que se ahorra. Así que los centros iniciales
    salen de un k-means normal (k-means++ y `n_inicios` inicios) sobre una MUESTRA pequeña
    de `tam_muestra` puntos: barato, y ya deja los centros casi en su sitio.
    """

    def __init__(self, k=3, tam_lote=256, n_pasos=100, n_inicios=25, tam_muestra=None, semilla=0):
        if k < 1:
            raise ValueError("k debe ser al menos 1")
        if tam_lote < 1 or n_pasos < 1:
            raise ValueError("tam_lote y n_pasos deben ser positivos")
        self.k, self.tam_lote, self.n_pasos = k, tam_lote, n_pasos
        self.n_inicios, self.semilla = n_inicios, semilla
        self.tam_muestra = tam_muestra or max(3 * tam_lote, 10 * k)

    def ajustar(self, X):
        X = np.asarray(X, dtype=float)
        if len(X) < self.k:
            raise ValueError(f"hay {len(X)} puntos y se piden {self.k} grupos")
        rng = np.random.default_rng(self.semilla)
        muestra = X[rng.choice(len(X), min(len(X), self.tam_muestra), replace=False)]
        C = KMeans(self.k, n_inicios=self.n_inicios,
                   semilla=int(rng.integers(2 ** 31))).ajustar(muestra).centros_.copy()
        # Los puntos de la muestra cuentan como ya vistos: así el primer lote no
        # arrastra los centros de golpe.
        cuentas = np.bincount(distancias_cuadrado(muestra, C).argmin(1), minlength=self.k).astype(float)
        for _ in range(self.n_pasos):
            lote = X[rng.integers(0, len(X), self.tam_lote)]
            asignados = distancias_cuadrado(lote, C).argmin(1)
            for j in np.unique(asignados):
                puntos = lote[asignados == j]
                # Equivale a aplicar c ← c + (x - c) / cuenta punto a punto, pero de golpe.
                cuentas[j] += len(puntos)
                C[j] += (puntos.sum(0) - len(puntos) * C[j]) / cuentas[j]
        d = distancias_cuadrado(X, C)
        self.etiquetas_ = d.argmin(1)
        self.centros_ = C
        self.inercia_ = float(d[np.arange(len(X)), self.etiquetas_].sum())
        return self

    def predecir(self, X):
        return distancias_cuadrado(np.asarray(X, dtype=float), self.centros_).argmin(1)
