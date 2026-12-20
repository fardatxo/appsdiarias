"""Factorización de matrices: aprender rasgos ocultos de usuarios y películas.

    nota(u, i) ≈ μ + b_u + b_i + p_u · q_i

Cada usuario tiene un vector p_u (sus gustos) y cada película otro q_i (sus rasgos), de
pocos números. Nadie dice qué significa cada número: se buscan los que mejor reproducen las
notas conocidas. El error que se minimiza es

    J = Σ (nota - predicción)² + λ (Σ|p|² + Σ|q|²) + λ_sesgo (Σb_u² + Σb_i²)

y aquí hay dos formas de hacerlo: SGD (muchos pasos pequeños) y ALS (soluciones exactas
alternas). Los modelos que además usan los géneros están en `contenido.py`.
"""

from pathlib import Path

import numpy as np

from .basicos import Recomendador, mejores_no_vistas
from .datos import NOTA_MAX, NOTA_MIN, partir
from .metricas import evaluar

class Factorizacion(Recomendador):
    """Parte común. Cada subclase implementa `_vuelta()`: un repaso a todas las notas."""

    tipo = None
    parametros = ("mu", "b_usuario", "b_pelicula", "P", "Q")  # lo que se aprende y se guarda

    def __init__(self, factores, regularizacion, reg_sesgo, vueltas, paciencia, semilla):
        if factores < 1:
            raise ValueError("Hace falta al menos un factor")
        if vueltas < 1:
            raise ValueError("Hace falta al menos una vuelta")
        if regularizacion <= 0 or reg_sesgo <= 0:
            raise ValueError("La regularización debe ser mayor que 0")
        self.factores, self.vueltas = factores, vueltas
        self.regularizacion, self.reg_sesgo = regularizacion, reg_sesgo
        self.paciencia, self.semilla = paciencia, semilla

    # --- Entrenamiento ---

    def entrenar(self, valoraciones, validacion=None):
        """Con `validacion` hay parada temprana: si el error en ella no mejora durante
        `paciencia` vueltas se para, y se recuperan los parámetros de la mejor vuelta."""
        self._validacion = validacion
        return super().entrenar(valoraciones)

    def _inicializar(self):
        n_usuarios, n_peliculas = self.R.shape
        self.mu = float(self.train.notas.mean())
        self.b_usuario = np.zeros(n_usuarios)
        self.b_pelicula = np.zeros(n_peliculas)
        # Empezar en 0 no sirve: con P = Q = 0 el gradiente es 0 y no se aprende nada.
        self.P = self.rng.normal(0, 0.1, (n_usuarios, self.factores))
        self.Q = self.rng.normal(0, 0.1, (n_peliculas, self.factores))

    def _ajustar(self):
        self.rng = np.random.default_rng(self.semilla)
        self._inicializar()
        self.historial = {"train": [], "validacion": []}
        self.mejor_vuelta, mejor, guardados = self.vueltas, np.inf, None
        for vuelta in range(1, self.vueltas + 1):
            self._vuelta()
            self.puntuaciones = self._puntuar()
            self.historial["train"].append(evaluar(self, self.train)["rmse"])
            if self._validacion is None:
                continue
            error = evaluar(self, self._validacion)["rmse"]
            self.historial["validacion"].append(error)
            if error < mejor:
                mejor, self.mejor_vuelta = error, vuelta
                guardados = [np.copy(getattr(self, p)) for p in self.parametros]
            elif vuelta - self.mejor_vuelta >= self.paciencia:
                break
        if guardados is not None:
            for nombre, valor in zip(self.parametros, guardados):
                setattr(self, nombre, valor)
            self.mu = float(self.mu)

    def _vuelta(self):
        raise NotImplementedError

    def _puntuar(self):
        return self.mu + self.b_usuario[:, None] + self.b_pelicula + self.P @ self.Q.T

    def objetivo(self):
        """El valor de J, lo que el entrenamiento intenta hacer pequeño."""
        error = (self.R - self._puntuar())[self.M]
        return float((error ** 2).sum()
                     + self.regularizacion * ((self.P ** 2).sum() + (self.Q ** 2).sum())
                     + self.reg_sesgo * ((self.b_usuario ** 2).sum()
                                         + (self.b_pelicula ** 2).sum()))

    # --- Uso ---

    def similares(self, pelicula, n=5):
        """Las n películas cuyo vector de rasgos apunta en la dirección más parecida."""
        if not 0 <= pelicula < len(self.Q):
            raise ValueError(f"El id debe estar entre 0 y {len(self.Q) - 1}")
        rasgos = unitarios(self.Q)
        s = rasgos @ rasgos[pelicula]
        s[pelicula] = -np.inf
        return [(int(j), float(s[j])) for j in np.argsort(-s, kind="stable")[:n]]

    def _pesos(self, vistas):
        """Matriz W tal que [sesgo, gustos] de un usuario = W @ (notas - μ - b_i).

        Con las películas fijas, encontrar los gustos es una regresión ridge, que tiene
        solución exacta: W = (XᵀX + Λ)⁻¹ Xᵀ, con una fila de X = [1, q_i] por nota.
        """
        X = np.column_stack([np.ones(len(vistas)), self.Q[vistas]])
        castigo = np.diag([self.reg_sesgo] + [self.regularizacion] * self.Q.shape[1])
        return np.linalg.solve(X.T @ X + castigo, X.T)

    def _usuario_nuevo(self, notas):
        """Gustos de alguien de fuera del train: (vistas, W, residuos), ver `_pesos`.

        Solo se calcula SU vector; los de las películas no se tocan ("fold-in").
        """
        if not notas:
            raise ValueError("Hace falta al menos una nota")
        for i, nota in notas.items():
            if not 0 <= i < len(self.Q):
                raise ValueError(f"No existe la película {i}")
            if not NOTA_MIN <= nota <= NOTA_MAX:
                raise ValueError(f"Las notas van de {NOTA_MIN} a {NOTA_MAX}")
        vistas = np.array(list(notas))
        valores = np.array(list(notas.values()), dtype=float)
        return vistas, self._pesos(vistas), valores - self.mu - self.b_pelicula[vistas]

    def puntuar_nuevo(self, notas):
        """Nota prevista (sin recortar) de todo el catálogo a partir de {id película: nota}."""
        _, W, residuos = self._usuario_nuevo(notas)
        solucion = W @ residuos
        return self.mu + self.b_pelicula + solucion[0] + self.Q @ solucion[1:]

    def recomendar_nuevo(self, notas, n=10):
        """Las n mejores que no ha puntuado: lista de (id, nota)."""
        total = self.puntuar_nuevo(notas)
        mascara = np.zeros(len(self.Q), dtype=bool)
        mascara[list(notas)] = True
        return mejores_no_vistas(total, mascara, n)

    def explicar_nuevo(self, notas, pelicula, n=2):
        """Sus notas que más suben esa película: lista de (id, nota, aportación)."""
        vistas, W, residuos = self._usuario_nuevo(notas)
        aporta = (np.concatenate([[1.0], self.Q[pelicula]]) @ W) * residuos
        orden = np.argsort(-aporta, kind="stable")[:n]
        return [(int(vistas[j]), float(notas[int(vistas[j])]), float(aporta[j]))
                for j in orden if aporta[j] > 0]

    # --- Guardar y cargar ---

    def guardar(self, ruta):
        """Guarda parámetros y notas de train (para saber qué ha visto cada uno) en .npz."""
        ruta = Path(ruta)
        if ruta.suffix != ".npz":
            raise ValueError("El fichero del modelo debe acabar en .npz")
        ruta.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(
            ruta, tipo=self.tipo, regularizacion=self.regularizacion,
            reg_sesgo=self.reg_sesgo, vueltas=self.vueltas,
            usuarios=self.train.usuarios.astype(np.int32),
            peliculas=self.train.peliculas.astype(np.int32),
            notas=self.train.notas.astype(np.float32),
            **{p: getattr(self, p) for p in self.parametros})
        return ruta


class SGD(Factorizacion):
    """Descenso de gradiente estocástico: mirar unas pocas notas, corregir y seguir.

    Para cada nota, con e = nota - predicción:
        p_u += α (e q_i - λ' p_u)        q_i += α (e p_u - λ' q_i)
        b_u += α (e - λ'_s b_u)          b_i += α (e - λ'_s b_i)
    Aquí λ' se aplica por cada nota, así que un usuario con muchas notas recibe más castigo
    en total. Se procesan lotes pequeños en vez de notas sueltas para aprovechar numpy.
    """

    tipo = "sgd"

    def __init__(self, factores=10, regularizacion=0.15, reg_sesgo=0.1, vueltas=300,
                 tasa=0.02, lote=32, paciencia=20, semilla=0):
        super().__init__(factores, regularizacion, reg_sesgo, vueltas, paciencia, semilla)
        if tasa <= 0 or lote < 1:
            raise ValueError("La tasa y el lote deben ser mayores que 0")
        self.tasa, self.lote = tasa, lote

    def _gradientes(self, u, i, notas):
        """Lo que hay que sumar a b_u, b_i, p_u y q_i por cada nota del lote (sin α)."""
        p, q = self.P[u], self.Q[i]
        e = notas - (self.mu + self.b_usuario[u] + self.b_pelicula[i] + (p * q).sum(axis=1))
        return (e - self.reg_sesgo * self.b_usuario[u],
                e - self.reg_sesgo * self.b_pelicula[i],
                e[:, None] * q - self.regularizacion * p,
                e[:, None] * p - self.regularizacion * q)

    def _vuelta(self):
        t = self.train
        orden = self.rng.permutation(len(t))  # barajar evita aprender el orden de los datos
        for inicio in range(0, len(t), self.lote):
            filas = orden[inicio:inicio + self.lote]
            u, i = t.usuarios[filas], t.peliculas[filas]
            g_bu, g_bi, g_p, g_q = self._gradientes(u, i, t.notas[filas])
            # np.add.at y no "+=": si un usuario sale dos veces en el lote, suma las dos.
            np.add.at(self.b_usuario, u, self.tasa * g_bu)
            np.add.at(self.b_pelicula, i, self.tasa * g_bi)
            np.add.at(self.P, u, self.tasa * g_p)
            np.add.at(self.Q, i, self.tasa * g_q)


class ALS(Factorizacion):
    """Mínimos cuadrados alternos.

    Buscar P y Q a la vez es difícil, pero con Q fija cada usuario es una regresión ridge
    independiente con solución exacta, y al revés. Se alternan: J nunca puede subir y no
    hay tasa de aprendizaje que ajustar.
    """

    tipo = "als"

    def __init__(self, factores=10, regularizacion=8.0, reg_sesgo=5.0, vueltas=50,
                 paciencia=10, semilla=0):
        super().__init__(factores, regularizacion, reg_sesgo, vueltas, paciencia, semilla)

    def _resolver(self, objetivo, M, otros, centro=None):
        """Resuelve de golpe una regresión ridge por fila; devuelve (sesgos, vectores).

        El castigo empuja cada solución hacia 0 o, si se da, hacia su fila de `centro`.
        """
        X = np.column_stack([np.ones(len(otros)), otros])
        f = X.shape[1]
        # A[fila] = Σ x xᵀ de las notas de esa fila + castigo
        productos = (X[:, :, None] * X[:, None, :]).reshape(len(X), f * f)
        A = (M.astype(float) @ productos).reshape(-1, f, f)
        A += np.diag([self.reg_sesgo] + [self.regularizacion] * (f - 1))
        if centro is not None:  # se busca solo la diferencia respecto al centro
            objetivo = objetivo - centro @ X.T
        solucion = np.linalg.solve(A, ((objetivo * M) @ X)[:, :, None])[:, :, 0]
        if centro is not None:
            solucion = solucion + centro
        return solucion[:, 0], solucion[:, 1:]

    def _vuelta(self):
        # Los usuarios van los últimos: así su vector es exacto y `explicar` también.
        self.b_pelicula, self.Q = self._resolver(
            (self.R - self.mu - self.b_usuario[:, None]).T, self.M.T, self.P)
        self.b_usuario, self.P = self._resolver(
            self.R - self.mu - self.b_pelicula, self.M, self.Q)

    def aportaciones(self, usuario, pelicula):
        """Reparto EXACTO de la predicción entre las notas del usuario: (ids, aportación).

        predicción = μ + b_i + Σ aportaciones, porque los gustos del usuario son una
        combinación lineal de sus notas (ver `_pesos`).
        """
        vistas = np.flatnonzero(self.M[usuario])
        if len(vistas) == 0:
            return vistas, np.zeros(0)
        x = np.concatenate([[1.0], self.Q[pelicula]])
        residuo = self.R[usuario, vistas] - self.mu - self.b_pelicula[vistas]
        return vistas, (x @ self._pesos(vistas)) * residuo

    def explicar(self, usuario, pelicula, n=3):
        """Películas que gustaron (4 o 5) y más suben la nota: (id, nota, aportación)."""
        vistas, aporta = self.aportaciones(usuario, pelicula)
        orden = [j for j in np.argsort(-aporta, kind="stable")
                 if aporta[j] > 0 and self.R[usuario, vistas[j]] >= 4]
        return [(int(vistas[j]), float(self.R[usuario, vistas[j]]), float(aporta[j]))
                for j in orden[:n]]


def entrenar_con_parada(modelo, train, semilla=1):
    """Elige el número de vueltas con validación y reentrena con TODO el train.

    Sin el segundo paso se desperdiciaría el 20 % de las notas apartado para validar.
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


# --- Entender los factores ---

def proyectar_2d(Q):
    """PCA a 2 dimensiones: (coordenadas, proporción de varianza que conserva cada eje)."""
    centrada = Q - Q.mean(axis=0)
    U, s, _ = np.linalg.svd(centrada, full_matrices=False)
    if len(s) < 2:
        raise ValueError("Hacen falta al menos 2 factores para dibujar el mapa")
    return U[:, :2] * s[:2], s[:2] ** 2 / (s ** 2).sum()


def _afinidades(X, perplejidad):
    """Probabilidad de que cada punto "elija" a otro como vecino, según su distancia.

    Para cada punto se busca, probando por bisección, la anchura de campana con la que
    tiene unos `perplejidad` vecinos efectivos.
    """
    D = ((X[:, None] - X[None]) ** 2).sum(axis=2)
    P = np.zeros_like(D)
    for i in range(len(X)):
        otros = np.arange(len(X)) != i
        d = D[i, otros] - D[i, otros].min()
        bajo, alto, beta = 0.0, np.inf, 1.0
        for _ in range(50):
            p = np.exp(-beta * d)
            p /= p.sum()
            entropia = -(p * np.log(np.maximum(p, 1e-300))).sum()
            if abs(entropia - np.log(perplejidad)) < 1e-5:
                break
            if entropia > np.log(perplejidad):  # demasiados vecinos: estrechar
                bajo, beta = beta, beta * 2 if np.isinf(alto) else (beta + alto) / 2
            else:
                alto, beta = beta, (beta + bajo) / 2
        P[i, otros] = p
    return (P + P.T) / (2 * len(X))


def tsne(X, perplejidad=15, pasos=600, tasa=50.0):
    """t-SNE: coloca los puntos en 2D procurando que cada uno conserve sus vecinos.

    El PCA solo gira y aplasta; con 10 géneros casi ortogonales no caben en 2 ejes. t-SNE
    mueve los puntos por descenso de gradiente hasta que las vecindades en 2D (Q) se
    parecen a las originales (P). Los grupos significan algo; las distancias entre
    grupos lejanos y los ejes, no.
    """
    if not 1 < perplejidad < len(X) - 1:
        raise ValueError("La perplejidad debe estar entre 1 y el número de puntos")
    P = np.maximum(_afinidades(X, perplejidad), 1e-12)
    Y, _ = proyectar_2d(X)  # empezar en el PCA hace el resultado reproducible
    Y = Y / Y.std() * 1e-2
    velocidad = np.zeros_like(Y)
    for paso in range(pasos):
        exageracion = 4.0 if paso < 150 else 1.0  # al principio, juntar bien los grupos
        cercania = 1 / (1 + ((Y[:, None] - Y[None]) ** 2).sum(axis=2))
        np.fill_diagonal(cercania, 0)
        Q = np.maximum(cercania / cercania.sum(), 1e-12)
        fuerza = (exageracion * P - Q) * cercania
        gradiente = 4 * (fuerza.sum(axis=1)[:, None] * Y - fuerza @ Y)
        velocidad = (0.5 if paso < 150 else 0.8) * velocidad - tasa * gradiente
        Y = Y + velocidad
        Y -= Y.mean(axis=0)
    return Y


def unitarios(Q):
    """Cada fila con longitud 1: para comparar rasgos importa la dirección."""
    return Q / np.maximum(np.linalg.norm(Q, axis=1, keepdims=True), 1e-12)


def _comparten_genero(peliculas):
    generos = [set(p.generos) for p in peliculas]
    return np.array([[bool(a & b) for b in generos] for a in generos])


def acierto_de_genero(modelo, peliculas, n=5):
    """¿Las películas parecidas comparten género? Devuelve (modelo, al azar).

    El modelo nunca ve los géneros: si acierta más que el azar, los ha redescubierto.
    """
    comparten = _comparten_genero(peliculas)
    aciertos = [comparten[i, j] for i in range(len(peliculas))
                for j, _ in modelo.similares(i, n)]
    distintas = ~np.eye(len(peliculas), dtype=bool)
    return float(np.mean(aciertos)), float(comparten[distintas].mean())


def acierto_en_mapa(puntos, peliculas, n=5):
    """Lo mismo, pero con las n películas más cercanas en el dibujo 2D."""
    comparten = _comparten_genero(peliculas)
    D = ((puntos[:, None] - puntos[None]) ** 2).sum(axis=2)
    np.fill_diagonal(D, np.inf)
    vecinas = np.argsort(D, axis=1, kind="stable")[:, :n]
    return float(np.take_along_axis(comparten, vecinas, axis=1).mean())
