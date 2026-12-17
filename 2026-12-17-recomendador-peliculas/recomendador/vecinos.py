"""Filtrado colaborativo por vecinos (k-NN) y medidas de similitud."""

import numpy as np

from .basicos import Recomendador, Sesgos, mejores_no_vistas
from .datos import NOTA_MAX, NOTA_MIN

SIMILITUDES = ("coseno", "pearson", "residuos")


def similitud(R, M, tipo="residuos", encogimiento=0.0):
    """Similitud entre todas las filas de R usando solo las columnas que comparten.

    - coseno: sobre las notas tal cual (casi siempre alta: todas las notas son positivas).
    - pearson: correlación; resta a cada fila su media en las columnas comunes.
    - residuos: coseno, pero R debe traer ya las notas sin los sesgos.

    Con `encogimiento` λ se multiplica por n/(n+λ), con n = columnas en común: coincidir
    en 2 películas no es prueba de nada, coincidir en 30 sí.
    Los bucles sobre pares se sustituyen por productos de matrices con la máscara.
    """
    if tipo not in SIMILITUDES:
        raise ValueError(f"Similitud desconocida: {tipo}. Opciones: {', '.join(SIMILITUDES)}")
    M = M.astype(float)
    R = R * M
    n = M @ M.T
    producto = R @ R.T
    cuadrados = (R ** 2) @ M.T  # [a, b] = Σ r_a² en las columnas comunes a y b
    norma_a, norma_b = cuadrados, cuadrados.T
    if tipo == "pearson":
        suma = R @ M.T
        comunes = np.maximum(n, 1)
        producto = producto - suma * suma.T / comunes
        norma_a = cuadrados - suma ** 2 / comunes
        norma_b = norma_a.T
    denominador = np.sqrt(np.maximum(norma_a, 0) * np.maximum(norma_b, 0))
    S = np.divide(producto, denominador, out=np.zeros_like(producto),
                  where=denominador > 1e-9)
    S = np.clip(S, -1, 1)
    if encogimiento > 0:
        S = S * n / (n + encogimiento)
    np.fill_diagonal(S, 0)  # nadie es vecino de sí mismo
    return S


def media_de_vecinos(S, residuos, M, k, freno=0.0):
    """Media ponderada de los residuos de los k vecinos más parecidos que tienen nota.

    Filas = quien recibe la predicción. Solo cuentan vecinos con similitud positiva; si
    no hay ninguno la corrección es 0 (queda la predicción de los sesgos).

    `freno` se suma al divisor: si los vecinos se parecen muy poco (similitudes que suman
    0.05, por ejemplo), la corrección se queda cerca de 0 en vez de creerles del todo.
    """
    if k < 1:
        raise ValueError("k debe ser al menos 1")
    orden = np.argsort(-S, axis=1, kind="stable")
    resultado = np.zeros(residuos.shape)
    for a in range(S.shape[0]):
        vecinos = orden[a]
        vecinos = vecinos[S[a, vecinos] > 0]
        conocidas = M[vecinos]
        # Por columna, deja solo los k primeros vecinos que tienen esa nota.
        usados = conocidas & (np.cumsum(conocidas, axis=0) <= k)
        pesos = S[a, vecinos][:, None] * usados
        total = pesos.sum(axis=0)
        suma = (pesos * residuos[vecinos]).sum(axis=0)
        np.divide(suma, total + freno, out=resultado[a], where=total > 0)
    return resultado


class Vecinos(Recomendador):
    """k-NN sobre usuarios ("a gente como tú le gustó") o películas ("se parece a").

    predicción = sesgos + media ponderada de cuánto se desviaron los vecinos de los suyos
    """

    def __init__(self, modo="peliculas", k=20, tipo="residuos", encogimiento=30.0,
                 freno=0.5):
        if modo not in ("usuarios", "peliculas"):
            raise ValueError("El modo debe ser 'usuarios' o 'peliculas'")
        if k < 1:
            raise ValueError("k debe ser al menos 1")
        self.modo, self.k, self.tipo = modo, k, tipo
        self.encogimiento, self.freno = encogimiento, freno

    def _ajustar(self):
        self.base = Sesgos().entrenar(self.train)
        self.sesgos = self.base._puntuar()
        self.residuos = (self.R - self.sesgos) * self.M
        fuente = self.residuos if self.tipo == "residuos" else self.R
        if self.modo == "usuarios":
            self.S = similitud(fuente, self.M, self.tipo, self.encogimiento)
        else:
            self.S = similitud(fuente.T, self.M.T, self.tipo, self.encogimiento)

    def _puntuar(self):
        if self.modo == "usuarios":
            correccion = media_de_vecinos(self.S, self.residuos, self.M, self.k, self.freno)
        else:
            correccion = media_de_vecinos(self.S, self.residuos.T, self.M.T, self.k,
                                          self.freno).T
        return self.sesgos + correccion

    def similares(self, fila, n=5):
        """Los n más parecidos a una película (o usuario, según el modo)."""
        if not 0 <= fila < len(self.S):
            raise ValueError(f"El id debe estar entre 0 y {len(self.S) - 1}")
        orden = np.argsort(-self.S[fila], kind="stable")[:n]
        return [(int(j), float(self.S[fila, j])) for j in orden if self.S[fila, j] > 0]

    def explicar(self, usuario, pelicula, n=3):
        """Películas vistas que más empujan la nota: (id, nota puesta, aportación)."""
        if self.modo != "peliculas":
            raise ValueError("Solo se explican recomendaciones del modo 'peliculas'")
        vistas = np.flatnonzero(self.M[usuario])
        s = self.S[pelicula, vistas]
        orden = np.argsort(-s, kind="stable")[:self.k]
        orden = orden[s[orden] > 0]
        if len(orden) == 0:
            return []
        aporta = s[orden] * self.residuos[usuario, vistas[orden]] / (s[orden].sum() + self.freno)
        mejores = np.argsort(-aporta, kind="stable")[:n]
        return [(int(vistas[orden[j]]), float(self.R[usuario, vistas[orden[j]]]),
                 float(aporta[j])) for j in mejores if aporta[j] > 0]

    def recomendar_nuevo(self, notas, n=10):
        """Recomienda a alguien que no estaba en el train a partir de {id película: nota}.

        Es la ventaja práctica del modo 'peliculas': las similitudes entre películas ya
        están calculadas, así que no hace falta reentrenar.
        """
        if self.modo != "peliculas":
            raise ValueError("Un usuario nuevo necesita el modo 'peliculas'")
        if not notas:
            raise ValueError("Hace falta al menos una nota")
        for i, nota in notas.items():
            if not 0 <= i < len(self.S):
                raise ValueError(f"No existe la película {i}")
            if not NOTA_MIN <= nota <= NOTA_MAX:
                raise ValueError(f"Las notas van de {NOTA_MIN} a {NOTA_MAX}")
        vistas = np.array(list(notas))
        valores = np.array(list(notas.values()), dtype=float)
        base = self.base.mu + self.base.b_pelicula
        b = (valores - base[vistas]).sum() / (len(vistas) + self.base.regularizacion)
        base = base + b
        M = np.zeros((len(self.S), 1), dtype=bool)
        residuos = np.zeros((len(self.S), 1))
        M[vistas, 0] = True
        residuos[vistas, 0] = valores - base[vistas]
        total = base + media_de_vecinos(self.S, residuos, M, self.k, self.freno)[:, 0]
        return mejores_no_vistas(total, M[:, 0], n)
