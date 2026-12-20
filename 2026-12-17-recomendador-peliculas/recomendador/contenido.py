"""Modelos que miran los géneros, pensados para el "arranque en frío".

El filtrado colaborativo no sabe nada de una película que nadie ha puntuado. Sus géneros, en
cambio, se conocen desde el primer día. Aquí hay dos formas de aprovecharlos:

- Contenido: los rasgos de cada película SON sus géneros; solo se aprende cuánto le gusta
  cada género a cada usuario.
- Híbrido: aprende rasgos como ALS, pero partiendo de lo que sugieren los géneros.
"""

from pathlib import Path

import numpy as np

from .datos import GENEROS, Valoraciones
from .factorizacion import ALS, SGD, unitarios
from .ranking import matriz_generos


def rasgos_de_genero(peliculas):
    """Matriz película × género; cada fila tiene longitud 1 para no premiar tener muchos."""
    return unitarios(matriz_generos(peliculas))


class _ConGeneros(ALS):
    """Parte común: guardar la matriz de géneros y comprobar que encaja con las notas."""

    def __init__(self, generos, factores, regularizacion, reg_sesgo, vueltas, paciencia, semilla):
        super().__init__(factores, regularizacion, reg_sesgo, vueltas, paciencia, semilla)
        self.G = np.asarray(generos, dtype=float)

    def _inicializar(self):
        if len(self.G) != self.R.shape[1]:
            raise ValueError("Hace falta una fila de géneros por película")
        super()._inicializar()


class Contenido(_ConGeneros):
    """nota ≈ μ + b_u + b_i + gustos_u · géneros_i

    Es un ALS con los rasgos de las películas fijos: una regresión ridge por usuario. No
    distingue dos películas con los mismos géneros más que por su sesgo.
    """

    tipo = "contenido"
    parametros = ("mu", "b_usuario", "b_pelicula", "P", "Q", "G")

    def __init__(self, generos, regularizacion=2.0, reg_sesgo=5.0, vueltas=15, paciencia=5,
                 semilla=0):
        super().__init__(generos, np.shape(generos)[1], regularizacion, reg_sesgo, vueltas,
                         paciencia, semilla)

    def _inicializar(self):
        super()._inicializar()
        self.P = np.zeros_like(self.P)
        self.Q = self.G.copy()

    def _vuelta(self):
        resto = (self.R - self.mu - self.b_usuario[:, None] - self.P @ self.Q.T) * self.M
        self.b_pelicula = resto.sum(axis=0) / (self.M.sum(axis=0) + self.reg_sesgo)
        self.b_usuario, self.P = self._resolver(
            self.R - self.mu - self.b_pelicula, self.M, self.Q)

    def perfil(self, notas):
        """Cuánto sube o baja cada género la nota de un usuario nuevo: {género: estrellas}."""
        _, W, residuos = self._usuario_nuevo(notas)
        return dict(zip(GENEROS, (W @ residuos)[1:].tolist()))


class Hibrido(_ConGeneros):
    """ALS cuyas películas parten de sus géneros en vez de partir de cero.

    En ALS el castigo λ|q_i|² empuja los rasgos hacia 0. Aquí es λ|q_i - g_i·W|²: los empuja
    hacia lo que se espera de una película con esos géneros. W (género × rasgo) también se
    aprende. El efecto es automático:

        sin notas          q_i = g_i · W        (manda el contenido)
        con muchas notas   las notas pesan más que el castigo (manda lo colaborativo)

    El sesgo b_i se trata igual: es la primera columna de W.
    """

    tipo = "hibrido"
    parametros = ("mu", "b_usuario", "b_pelicula", "P", "Q", "G", "W")

    def __init__(self, generos, factores=15, regularizacion=8.0, reg_sesgo=5.0, vueltas=100,
                 paciencia=15, semilla=0, reg_generos=5.0):
        super().__init__(generos, factores, regularizacion, reg_sesgo, vueltas, paciencia,
                         semilla)
        if reg_generos <= 0:
            raise ValueError("La regularización debe ser mayor que 0")
        self.reg_generos = reg_generos

    def _inicializar(self):
        super()._inicializar()
        self.W = np.zeros((self.G.shape[1], 1 + self.factores))

    def _vuelta(self):
        self.b_pelicula, self.Q = self._resolver(
            (self.R - self.mu - self.b_usuario[:, None]).T, self.M.T, self.P, self.G @ self.W)
        # W: regresión ridge de los rasgos aprendidos sobre los géneros.
        rasgos = np.column_stack([self.b_pelicula, self.Q])
        A = self.G.T @ self.G + self.reg_generos * np.eye(self.G.shape[1])
        self.W = np.linalg.solve(A, self.G.T @ rasgos)
        self.b_usuario, self.P = self._resolver(
            self.R - self.mu - self.b_pelicula, self.M, self.Q)

    def objetivo(self):
        error = (self.R - self._puntuar())[self.M]
        castigo = np.array([self.reg_sesgo] + [self.regularizacion] * self.factores)
        desvio = np.column_stack([self.b_pelicula, self.Q]) - self.G @ self.W
        usuarios = np.column_stack([self.b_usuario, self.P])
        return float((error ** 2).sum() + (castigo * (desvio ** 2).sum(axis=0)).sum()
                     + (castigo * (usuarios ** 2).sum(axis=0)).sum()
                     + self.reg_generos * (castigo * (self.W ** 2).sum(axis=0)).sum())

    def estreno(self, generos):
        """Nota prevista de cada usuario para una película que aún no ha visto nadie."""
        desconocidos = set(generos) - set(GENEROS)
        if not generos or desconocidos:
            raise ValueError(f"Géneros no válidos: {', '.join(sorted(desconocidos)) or '(ninguno)'}"
                             f". Opciones: {', '.join(GENEROS)}")
        g = unitarios(np.array([[float(x in generos) for x in GENEROS]]))[0]
        rasgos = g @ self.W
        return self.mu + self.b_usuario + rasgos[0] + self.P @ rasgos[1:]


MODELOS = {m.tipo: m for m in (SGD, ALS, Contenido, Hibrido)}


def crear(tipo, generos, **opciones):
    """Crea un modelo por su nombre; los géneros solo se pasan a los que los usan."""
    clase = MODELOS[tipo]
    if clase is Contenido:
        opciones.pop("factores", None)  # tiene uno por género
    return clase(generos, **opciones) if issubclass(clase, _ConGeneros) else clase(**opciones)


def cargar(ruta):
    """Recupera un modelo guardado con `guardar`, listo para predecir y recomendar."""
    ruta = Path(ruta)
    if not ruta.is_file():
        raise ValueError(f"No existe el modelo {ruta}. Créalo con: python main.py entrenar")
    try:
        with np.load(ruta, allow_pickle=False) as datos:
            d = {clave: datos[clave] for clave in datos.files}
        modelo = crear(str(d["tipo"]), d.get("G"), factores=d["P"].shape[1],
                       regularizacion=float(d["regularizacion"]),
                       reg_sesgo=float(d["reg_sesgo"]), vueltas=int(d["vueltas"]))
        for p in modelo.parametros:
            setattr(modelo, p, d[p])
        modelo.mu = float(modelo.mu)
        modelo.train = Valoraciones(d["usuarios"], d["peliculas"], d["notas"].astype(float),
                                    len(d["P"]), len(d["Q"]))
    except (KeyError, OSError, ValueError, EOFError) as error:
        raise ValueError(f"{ruta} no es un modelo válido ({error})") from None
    modelo.R, modelo.M = modelo.train.matriz()
    modelo.puntuaciones = modelo._puntuar()
    return modelo
