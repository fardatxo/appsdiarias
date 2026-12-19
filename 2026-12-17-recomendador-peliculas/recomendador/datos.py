"""Datos sintéticos de valoraciones y partición train/test.

Las películas y los usuarios son inventados. Cada usuario tiene unos gustos ocultos y
cada película unos rasgos ocultos; la nota sale de combinarlos y añadir ruido. Como el
mundo lo creamos nosotros, conocemos también la mejor predicción posible (el "oráculo").
"""

from dataclasses import dataclass
from math import erf, sqrt

import numpy as np

GENEROS = ["accion", "aventura", "comedia", "drama", "fantasia",
           "historica", "misterio", "romance", "terror", "scifi"]

# Trozos de título por género: "principio + final".
_TITULOS = {
    "accion": (["Persecución", "Fuego cruzado", "Golpe final", "Doble objetivo", "Contrarreloj"],
               ["en el puerto", "a medianoche", "bajo cero", "sin tregua", "en la autopista"]),
    "aventura": (["La expedición", "El mapa", "La brújula", "El tesoro", "La travesía"],
                 ["del desierto blanco", "de los siete ríos", "del capitán Robles",
                  "de la isla hueca", "del volcán dormido"]),
    "comedia": (["Mi vecino", "La boda", "El peor verano", "Un suegro", "La mudanza"],
                ["de Benidorm", "por accidente", "sin cobertura", "a plazos", "con goteras"]),
    "drama": (["Las cartas", "El silencio", "La casa", "Los inviernos", "La promesa"],
              ["de Amalia", "del astillero", "de mi padre", "de la colina", "de los olvidados"]),
    "fantasia": (["El dragón", "La hechicera", "El reino", "La espada", "El bosque"],
                 ["de cristal", "de las mareas", "de ceniza", "de los susurros", "de medialuna"]),
    "historica": (["La corte", "El cronista", "La batalla", "El último tercio", "La embajada"],
                  ["de Toledo", "de Flandes", "del rey niño", "de 1588", "del mar Jónico"]),
    "misterio": (["El caso", "La testigo", "La habitación", "El reloj", "La huella"],
                 ["del hotel Aurora", "de la calle Nueve", "del tren nocturno",
                  "del doctor Vega", "de la biblioteca"]),
    "romance": (["Un beso", "Dos cafés", "Una carta", "Otro otoño", "Un baile"],
                ["en Lisboa", "antes de partir", "bajo la lluvia", "para Clara", "junto al faro"]),
    "terror": (["El sótano", "La niebla", "El muñeco", "La ermita", "El pozo"],
               ["de los Larra", "que respira", "del internado", "sin fondo", "de la bruja"]),
    "scifi": (["Estación", "Protocolo", "Colonia", "Señal", "Órbita"],
              ["Kepler", "Andrómeda", "Cero", "Titán", "Nébula"]),
}

NOTA_MIN, NOTA_MAX = 1, 5


@dataclass
class Pelicula:
    id: int
    titulo: str
    generos: list
    anio: int


@dataclass
class Valoraciones:
    """Lista de valoraciones: la fila n dice que usuarios[n] puso notas[n] a peliculas[n]."""
    usuarios: np.ndarray
    peliculas: np.ndarray
    notas: np.ndarray
    n_usuarios: int
    n_peliculas: int

    def __len__(self):
        return len(self.notas)

    def filtrar(self, filas):
        return Valoraciones(self.usuarios[filas], self.peliculas[filas], self.notas[filas],
                            self.n_usuarios, self.n_peliculas)

    def matriz(self):
        """Devuelve (R, M): notas en una matriz usuario × película y máscara de conocidas."""
        R = np.zeros((self.n_usuarios, self.n_peliculas))
        M = np.zeros((self.n_usuarios, self.n_peliculas), dtype=bool)
        R[self.usuarios, self.peliculas] = self.notas
        M[self.usuarios, self.peliculas] = True
        return R, M

    def densidad(self):
        return len(self) / (self.n_usuarios * self.n_peliculas)


@dataclass
class Mundo:
    peliculas: list
    valoraciones: Valoraciones
    esperada: np.ndarray  # nota media esperada real de cada (usuario, película)
    interes: np.ndarray   # ganas reales de ver cada película (orden ideal de "qué verá")


def _nota_esperada(media, ruido):
    """Media de una nota redondeada y recortada a 1..5 cuando x ~ N(media, ruido).

    E[nota] = 1 + Σ P(nota >= k) para k = 2..5, y la nota llega a k si x >= k - 0.5.
    """
    phi = np.vectorize(lambda z: 0.5 * (1 + erf(z / sqrt(2))))
    return 1 + sum(phi((media - (k - 0.5)) / ruido) for k in range(NOTA_MIN + 1, NOTA_MAX + 1))


def _crear_peliculas(n, rng):
    combinaciones = {g: [f"{a} {b}" for a in _TITULOS[g][0] for b in _TITULOS[g][1]]
                     for g in GENEROS}
    maximo = sum(len(c) for c in combinaciones.values())
    if n > maximo:
        raise ValueError(f"Como mucho se pueden crear {maximo} películas distintas")
    for titulos in combinaciones.values():
        rng.shuffle(titulos)
    peliculas = []
    for i in range(n):
        principal = GENEROS[i % len(GENEROS)]
        otros = [g for g in GENEROS if g != principal]
        extra = rng.choice(otros, size=rng.integers(0, 3), replace=False)
        peliculas.append(Pelicula(i, combinaciones[principal].pop(),
                                  [principal] + [str(g) for g in extra],
                                  int(rng.integers(1970, 2026))))
    return peliculas


def generar_mundo(n_usuarios=600, n_peliculas=200, semilla=42, ruido=0.7, peso_gusto=0.5):
    """Crea películas, usuarios y valoraciones. Misma semilla = mismos datos.

    `peso_gusto`: cuánto influyen los gustos, frente a la popularidad, en lo que se ve.
    """
    rng = np.random.default_rng(semilla)
    peliculas = _crear_peliculas(n_peliculas, rng)

    # Rasgos de cada película: sus géneros (visibles) y 3 rasgos que nadie etiqueta.
    G = np.zeros((n_peliculas, len(GENEROS)))
    for p in peliculas:
        G[p.id, [GENEROS.index(g) for g in p.generos]] = 1
    G /= np.sqrt(G.sum(axis=1, keepdims=True))
    ocultos = rng.normal(0, 1, (n_peliculas, 3))

    gustos_genero = rng.normal(0, 0.75, (n_usuarios, len(GENEROS)))
    gustos_ocultos = rng.normal(0, 0.35, (n_usuarios, 3))
    afinidad = gustos_genero @ G.T + gustos_ocultos @ ocultos.T

    # Sesgos: hay usuarios generosos o exigentes, y películas mejores o peores.
    calidad = rng.normal(0, 0.45, n_peliculas)
    generosidad = rng.normal(0, 0.4, n_usuarios)
    media = 3.4 + generosidad[:, None] + calidad[None, :] + afinidad
    notas = np.clip(np.rint(media + rng.normal(0, ruido, media.shape)), NOTA_MIN, NOTA_MAX)

    # Qué ve cada uno: pocas películas acaparan el público (cola larga) y además
    # tendemos a ver lo que nos gusta. Truco de Gumbel para muestrear sin reemplazo.
    popularidad = -0.8 * np.log(rng.permutation(n_peliculas) + 5.0) + 0.5 * calidad
    interes = popularidad + peso_gusto * afinidad
    orden = np.argsort(-(interes + rng.gumbel(size=media.shape)), axis=1)
    cuantas = np.clip(rng.lognormal(np.log(28), 0.5, n_usuarios).astype(int),
                      10, n_peliculas // 2)
    usuarios = np.repeat(np.arange(n_usuarios), cuantas)
    vistas = np.concatenate([orden[u, :c] for u, c in enumerate(cuantas)])
    valoraciones = Valoraciones(usuarios, vistas, notas[usuarios, vistas],
                                n_usuarios, n_peliculas)
    return Mundo(peliculas, valoraciones, _nota_esperada(media, ruido), interes)


def partir(valoraciones, fraccion=0.2, semilla=0):
    """Aparta una fracción de las notas de CADA usuario. Devuelve (train, apartadas).

    Se parte por usuario para que todos tengan historial en train: no se puede
    recomendar nada personal a alguien de quien no se sabe nada.
    """
    if not 0 < fraccion < 1:
        raise ValueError("La fracción debe estar entre 0 y 1")
    rng = np.random.default_rng(semilla)
    apartada = np.zeros(len(valoraciones), dtype=bool)
    for u in range(valoraciones.n_usuarios):
        filas = np.flatnonzero(valoraciones.usuarios == u)
        n = int(round(len(filas) * fraccion))
        apartada[rng.permutation(filas)[:n]] = True
    return valoraciones.filtrar(~apartada), valoraciones.filtrar(apartada)
