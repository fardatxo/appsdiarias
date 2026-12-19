"""Recomendar con datos implícitos: sin notas, solo se sabe quién ha visto qué.

Es lo habitual en la práctica: casi nadie puntúa, pero todos dejan rastro de lo que ven o
compran. No hay "no me gusta": que algo no esté visto puede ser desinterés o que no lo
conoce. Por eso BPR no intenta acertar un valor, sino el ORDEN.
"""

import numpy as np

from .basicos import Recomendador, mejores_no_vistas
from .datos import partir
from .factorizacion import ALS, entrenar_con_parada, unitarios
from .ranking import listas, matriz_relevantes, ndcg


class _SinNota(Recomendador):
    """Sus puntuaciones solo sirven para ordenar: no son estrellas y no se recortan a 1..5."""

    def predecir(self, usuarios, peliculas):
        raise ValueError("Este modelo ordena películas, no predice notas")

    def recomendar(self, usuario, n=10):
        if not 0 <= usuario < self.train.n_usuarios:
            raise ValueError(f"El usuario debe estar entre 0 y {self.train.n_usuarios - 1}")
        return [(i, float(self.puntuaciones[usuario, i]))
                for i, _ in mejores_no_vistas(self.puntuaciones[usuario], self.M[usuario], n)]


class Azar(_SinNota):
    """Recomienda sin mirar nada: el suelo de cualquier métrica."""

    def __init__(self, semilla=0):
        self.semilla = semilla

    def _ajustar(self):
        pass

    def _puntuar(self):
        return np.random.default_rng(self.semilla).random(self.R.shape)


class MasPopulares(_SinNota):
    """A todos lo mismo: lo que más gente ha visto (quitando lo que ya vio cada uno)."""

    def _ajustar(self):
        self.veces = self.M.sum(axis=0).astype(float)

    def _puntuar(self):
        return np.tile(self.veces, (self.R.shape[0], 1))


def sigmoide(x):
    return 1 / (1 + np.exp(-np.clip(x, -30, 30)))


class BPR(_SinNota):
    """Bayesian Personalized Ranking: aprender a ordenar por parejas.

        x_ui = b_i + p_u · q_i

    Se toman tríos (usuario u, película vista i, película no vista j) y se pide que i quede
    por delante de j. La probabilidad de acertar el orden es sigmoide(x_ui - x_uj), y se
    minimiza -log(probabilidad) + λ/2 · |parámetros|². Con g = sigmoide(x_uj - x_ui), que
    vale casi 1 si el orden está mal y casi 0 si ya está bien:

        p_u += α (g (q_i - q_j) - λ p_u)
        q_i += α (g p_u - λ q_i)          q_j += α (-g p_u - λ q_j)
        b_i += α (g - λ b_i)              b_j += α (-g - λ b_j)

    No hay sesgo de usuario: sumaría lo mismo a todas sus películas y no cambia el orden.
    """

    def __init__(self, factores=10, regularizacion=0.05, vueltas=100, tasa=0.02, lote=64,
                 paciencia=20, semilla=0, nota_minima=1):
        if factores < 1 or vueltas < 1 or lote < 1:
            raise ValueError("Factores, vueltas y lote deben ser al menos 1")
        if tasa <= 0 or regularizacion < 0:
            raise ValueError("La tasa debe ser mayor que 0 y la regularización no negativa")
        self.factores, self.regularizacion, self.vueltas = factores, regularizacion, vueltas
        self.tasa, self.lote, self.paciencia = tasa, lote, paciencia
        self.semilla = semilla
        self.nota_minima = nota_minima  # 1 = cuenta todo lo visto; 4 = solo lo que gustó

    def entrenar(self, valoraciones, validacion=None):
        """Con `validacion` se para cuando el NDCG@10 en ella deja de mejorar."""
        self._validacion = validacion
        return super().entrenar(valoraciones)

    def _ajustar(self):
        self.rng = np.random.default_rng(self.semilla)
        n_usuarios, n_peliculas = self.R.shape
        self.P = self.rng.normal(0, 0.1, (n_usuarios, self.factores))
        self.Q = self.rng.normal(0, 0.1, (n_peliculas, self.factores))
        self.b = np.zeros(n_peliculas)
        filas = self.train.notas >= self.nota_minima
        if not filas.any():
            raise ValueError("No hay ninguna nota que llegue a la mínima pedida")
        self._u, self._i = self.train.usuarios[filas], self.train.peliculas[filas]
        self.historial = {"perdida": [], "ndcg": []}
        self.mejor_vuelta, mejor, guardados = self.vueltas, -np.inf, None
        relevantes = None if self._validacion is None else matriz_relevantes(
            self._validacion, self.nota_minima)
        for vuelta in range(1, self.vueltas + 1):
            self.historial["perdida"].append(self._vuelta())
            if relevantes is None:
                continue
            valor = float(np.nanmean(ndcg(listas(self._puntuar(), self.M, 10), relevantes)))
            self.historial["ndcg"].append(valor)
            if valor > mejor:
                mejor, self.mejor_vuelta = valor, vuelta
                guardados = self.P.copy(), self.Q.copy(), self.b.copy()
            elif vuelta - self.mejor_vuelta >= self.paciencia:
                break
        if guardados is not None:
            self.P, self.Q, self.b = guardados

    def _negativas(self, u):
        """Una película no vista al azar para cada usuario; las que ya vio se vuelven a tirar."""
        j = self.rng.integers(0, self.M.shape[1], len(u))
        while (repetir := self.M[u, j]).any():
            j[repetir] = self.rng.integers(0, self.M.shape[1], repetir.sum())
        return j

    def _gradientes(self, u, i, j):
        """Lo que hay que sumar a p_u, q_i, q_j, b_i y b_j (sin α), y la pérdida de cada trío."""
        p, qi, qj, lam = self.P[u], self.Q[i], self.Q[j], self.regularizacion
        x = self.b[i] - self.b[j] + (p * (qi - qj)).sum(axis=1)
        g = sigmoide(-x)
        gp = g[:, None] * p
        return (g[:, None] * (qi - qj) - lam * p, gp - lam * qi, -gp - lam * qj,
                g - lam * self.b[i], -g - lam * self.b[j]), np.logaddexp(0, -x)

    def _vuelta(self):
        """Pasa una vez por cada película vista, con una no vista distinta cada vez."""
        orden = self.rng.permutation(len(self._u))
        perdida = 0.0
        for inicio in range(0, len(orden), self.lote):
            filas = orden[inicio:inicio + self.lote]
            u, i = self._u[filas], self._i[filas]
            j = self._negativas(u)
            (g_p, g_qi, g_qj, g_bi, g_bj), coste = self._gradientes(u, i, j)
            perdida += coste.sum()
            np.add.at(self.P, u, self.tasa * g_p)
            np.add.at(self.Q, i, self.tasa * g_qi)
            np.add.at(self.Q, j, self.tasa * g_qj)
            np.add.at(self.b, i, self.tasa * g_bi)
            np.add.at(self.b, j, self.tasa * g_bj)
        return float(perdida / len(orden))

    def _puntuar(self):
        return self.b + self.P @ self.Q.T

    def similares(self, pelicula, n=5):
        """Las películas con rasgos más parecidos: las que ve el mismo tipo de gente."""
        if not 0 <= pelicula < len(self.Q):
            raise ValueError(f"El id debe estar entre 0 y {len(self.Q) - 1}")
        rasgos = unitarios(self.Q)
        s = rasgos @ rasgos[pelicula]
        s[pelicula] = -np.inf
        return [(int(j), float(s[j])) for j in np.argsort(-s, kind="stable")[:n]]


def entrenar_bpr(modelo, train, semilla=1):
    """Elige las vueltas con validación y reentrena con todo el train.

    Devuelve (modelo final, historial de la fase con validación).
    """
    entreno, validacion = partir(train, 0.2, semilla)
    modelo.entrenar(entreno, validacion)
    historial, maximo = modelo.historial, modelo.vueltas
    modelo.vueltas = modelo.mejor_vuelta
    try:
        modelo.entrenar(train)
    finally:
        modelo.vueltas = maximo
    return modelo, historial


class Mezcla(_SinNota):
    """Junta "lo verá" (popularidad) con "le gustará" (la nota que predice ALS).

        x_ui = log(1 + veces vista i) + peso · (nota predicha - sesgo del usuario)

    Peso 0 = los más populares; peso muy alto = solo ALS. El logaritmo hace que pasar de 10
    a 20 espectadores cuente igual que de 100 a 200.
    """

    def __init__(self, peso=0.5, als=None):
        if peso < 0:
            raise ValueError("El peso no puede ser negativo")
        self.peso = peso
        self.als = als  # se puede pasar un ALS ya entrenado con los mismos datos

    def _ajustar(self):
        if self.als is None:
            self.als = entrenar_con_parada(ALS(), self.train)[0]
        elif not np.array_equal(self.als.M, self.M):
            raise ValueError("El ALS de la mezcla se entrenó con otras valoraciones")

    def _puntuar(self):
        gusto = self.als.puntuaciones - self.als.b_usuario[:, None]
        return np.log1p(self.M.sum(axis=0)) + self.peso * gusto
