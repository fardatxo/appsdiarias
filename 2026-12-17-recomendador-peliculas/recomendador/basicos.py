"""Modelos de referencia: cualquier recomendador "listo" tiene que ganarles."""

import numpy as np

from .datos import NOTA_MAX, NOTA_MIN


def mejores_no_vistas(puntuaciones, vistas, n):
    """Ordena por puntuación, quita las vistas y devuelve (id, nota recortada a 1..5)."""
    if n < 1:
        raise ValueError("Hay que pedir al menos una recomendación")
    orden = np.argsort(-puntuaciones, kind="stable")
    orden = orden[~vistas[orden]][:n]
    return [(int(i), float(np.clip(puntuaciones[i], NOTA_MIN, NOTA_MAX))) for i in orden]


class Recomendador:
    """Parte común: guardar el train, recortar notas y ordenar recomendaciones.

    Cada modelo implementa `_ajustar()` y `_puntuar()` (matriz completa usuario × película).
    """

    def entrenar(self, valoraciones):
        if len(valoraciones) == 0:
            raise ValueError("No hay valoraciones con las que entrenar")
        self.train = valoraciones
        self.R, self.M = valoraciones.matriz()
        self._ajustar()
        self.puntuaciones = self._puntuar()  # sin recortar: pueden pasarse de 5
        return self

    def predecir(self, usuarios, peliculas):
        return np.clip(self.puntuaciones[usuarios, peliculas], NOTA_MIN, NOTA_MAX)

    def recomendar(self, usuario, n=10):
        """Las n películas NO vistas con mayor puntuación: lista de (id, nota).

        Se ordena ANTES de recortar a 1..5; si no, todas las que pasan de 5 empatarían.
        """
        if not 0 <= usuario < self.train.n_usuarios:
            raise ValueError(f"El usuario debe estar entre 0 y {self.train.n_usuarios - 1}")
        return mejores_no_vistas(self.puntuaciones[usuario], self.M[usuario], n)


class MediaGlobal(Recomendador):
    """Predice siempre la nota media de todo el conjunto."""

    def _ajustar(self):
        self.mu = self.train.notas.mean()

    def _puntuar(self):
        return np.full(self.R.shape, self.mu)


class MediaPelicula(Recomendador):
    """Predice la nota media de cada película (la global si no tiene notas)."""

    def _ajustar(self):
        n = self.M.sum(axis=0)
        mu = self.train.notas.mean()
        self.medias = np.where(n > 0, self.R.sum(axis=0) / np.maximum(n, 1), mu)

    def _puntuar(self):
        return np.tile(self.medias, (self.R.shape[0], 1))


class Sesgos(Recomendador):
    """nota ≈ media global + sesgo del usuario + sesgo de la película.

    Se ajusta alternando: fijados unos sesgos, los otros tienen solución exacta. La
    regularización acerca a 0 los sesgos apoyados en pocas notas.
    """

    def __init__(self, regularizacion=5.0, vueltas=15):
        self.regularizacion = regularizacion
        self.vueltas = vueltas

    def _ajustar(self):
        R, M, reg = self.R, self.M, self.regularizacion
        self.mu = self.train.notas.mean()
        self.b_usuario = np.zeros(R.shape[0])
        self.b_pelicula = np.zeros(R.shape[1])
        for _ in range(self.vueltas):
            resto = (R - self.mu - self.b_usuario[:, None]) * M
            self.b_pelicula = resto.sum(axis=0) / (M.sum(axis=0) + reg)
            resto = (R - self.mu - self.b_pelicula[None, :]) * M
            self.b_usuario = resto.sum(axis=1) / (M.sum(axis=1) + reg)

    def _puntuar(self):
        return self.mu + self.b_usuario[:, None] + self.b_pelicula[None, :]
