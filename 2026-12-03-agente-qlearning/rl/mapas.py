"""Mapas de ejemplo para el entorno de cuadrícula.

Leyenda:
    S  casilla de salida
    G  meta (+recompensa grande, termina el episodio)
    T  trampa (castigo grande, termina el episodio)
    #  muro (no se puede pasar; chocar cuesta un paso)
    .  casilla libre
    K  llave (se recoge al pisarla)
    D  puerta (muro hasta que se lleva la llave)
"""

MAPAS = {
    # Pequeño y sin sorpresas: sirve para entender el algoritmo y para los tests.
    "pequeno": """
S....
.##..
...#.
.#...
...#G
""",
    # Laberinto con un pasillo largo: hay que explorar bastante antes de dar con la meta.
    "laberinto": """
S.#.......
..#.####..
..#....#..
..####.#.#
.......#..
####.###..
.....#....
.###...##G
""",
    # Camino corto pegado a las trampas contra camino largo y seguro.
    "trampas": """
S.........
.TTTTTTTT.
..........
.TTTTTTTT.
.........G
""",
    # El "acantilado" (cliff walking) del libro de Sutton y Barto: el camino más corto
    # va pegado al borde; un paso en falso cuesta -100. Aquí se ve la diferencia
    # entre Q-learning (camino arriesgado) y SARSA (camino seguro).
    "acantilado": """
............
............
............
STTTTTTTTTTG
""",
    # Llave y puerta: la meta está encerrada y la puerta solo se abre con la llave,
    # que está en un rincón apartado. El estado tiene que incluir si llevas la llave.
    "llave": """
S....#...
.###.#.G.
.#K#.#...
.#.#.##D#
...#.....
""",
}

# Recompensas especiales de algunos mapas (el resto usa las de entorno.RECOMPENSAS).
RECOMPENSAS_MAPA = {
    "acantilado": {"trampa": -100.0},
}

DESCRIPCIONES = {
    "pequeno": "5×5 con algunos muros; el camino óptimo son 8 pasos",
    "laberinto": "8×10 con pasillos y callejones sin salida",
    "trampas": "5×10 con filas de trampas; hay que no caerse",
    "acantilado": "4×12, camino corto al borde del acantilado (-100) o largo y seguro",
    "llave": "5×9, la meta está tras una puerta (D) que solo abre la llave (K)",
}


def obtener_mapa(nombre):
    """Devuelve las filas del mapa (lista de strings) sin líneas vacías."""
    if nombre not in MAPAS:
        disponibles = ", ".join(sorted(MAPAS))
        raise KeyError(f"Mapa desconocido '{nombre}'. Disponibles: {disponibles}")
    return [fila for fila in MAPAS[nombre].strip("\n").splitlines() if fila.strip()]
