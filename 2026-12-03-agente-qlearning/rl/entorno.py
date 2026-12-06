"""Entorno de cuadrícula (gridworld) escrito desde cero.

La interfaz imita a la de Gymnasium para que luego sea fácil reconocerla:
    estado = entorno.reiniciar()
    estado, recompensa, terminado, truncado = entorno.paso(accion)

El estado es un entero: fila * ancho + columna. Así la tabla Q puede ser
una simple matriz numpy de (n_estados × n_acciones).
"""

import numpy as np

from .mapas import RECOMPENSAS_MAPA, obtener_mapa

# Acciones: índice -> (desplazamiento de fila, desplazamiento de columna)
ARRIBA, DERECHA, ABAJO, IZQUIERDA = 0, 1, 2, 3
MOVIMIENTOS = {ARRIBA: (-1, 0), DERECHA: (0, 1), ABAJO: (1, 0), IZQUIERDA: (0, -1)}
NOMBRES_ACCIONES = ["arriba", "derecha", "abajo", "izquierda"]
FLECHAS = ["↑", "→", "↓", "←"]

# Recompensas por defecto: cada paso cuesta, la meta premia y la trampa castiga.
RECOMPENSAS = {"paso": -1.0, "meta": 20.0, "trampa": -20.0}


class Cuadricula:
    """Mundo de casillas con muros, trampas y una meta.

    prob_resbalar: probabilidad de que el agente se mueva en una dirección
    perpendicular a la elegida (suelo resbaladizo). Con 0 el entorno es
    determinista, que es lo más sencillo para empezar.
    """

    n_acciones = 4

    def __init__(self, filas, max_pasos=100, prob_resbalar=0.0, recompensas=None, semilla=None):
        if isinstance(filas, str):
            # Por nombre: el mapa puede traer sus propias recompensas.
            recompensas = dict(RECOMPENSAS_MAPA.get(filas, {}), **(recompensas or {}))
            filas = obtener_mapa(filas)
        anchos = {len(f) for f in filas}
        if len(anchos) != 1:
            raise ValueError("Todas las filas del mapa deben tener el mismo ancho")
        self.filas = filas
        self.alto = len(filas)
        self.ancho = anchos.pop()
        self.n_estados = self.alto * self.ancho
        self.max_pasos = max_pasos
        self.prob_resbalar = prob_resbalar
        self.recompensas = dict(RECOMPENSAS, **(recompensas or {}))
        self.rng = np.random.default_rng(semilla)

        inicios = self._buscar("S")
        metas = self._buscar("G")
        if len(inicios) != 1 or not metas:
            raise ValueError("El mapa necesita exactamente una 'S' y al menos una 'G'")
        self.inicio = inicios[0]
        self.posicion = self.inicio
        self.pasos = 0

    # --- utilidades -------------------------------------------------------
    def _buscar(self, simbolo):
        return [(f, c) for f, fila in enumerate(self.filas)
                for c, ch in enumerate(fila) if ch == simbolo]

    def casilla(self, posicion):
        f, c = posicion
        return self.filas[f][c]

    def a_estado(self, posicion, llave=False):
        # `llave` no se usa aquí; existe para que CuadriculaLlave tenga la misma firma.
        return posicion[0] * self.ancho + posicion[1]

    def a_posicion(self, estado):
        return divmod(int(estado), self.ancho)

    def es_terminal(self, estado):
        return self.casilla(self.a_posicion(estado)) in "GT"

    def es_muro(self, estado):
        return self.casilla(self.a_posicion(estado)) == "#"

    def destino(self, posicion, accion):
        """Casilla a la que se llega al moverse; si hay muro o borde, no se mueve."""
        df, dc = MOVIMIENTOS[accion]
        f, c = posicion[0] + df, posicion[1] + dc
        if 0 <= f < self.alto and 0 <= c < self.ancho and self.filas[f][c] != "#":
            return (f, c)
        return posicion

    def recompensa_de(self, posicion):
        """(recompensa, terminado) por llegar a `posicion`."""
        tipo = self.casilla(posicion)
        if tipo == "G":
            return self.recompensas["meta"], True
        if tipo == "T":
            return self.recompensas["trampa"], True
        return self.recompensas["paso"], False

    def transicion(self, estado, accion):
        """Dinámica SIN azar: (siguiente_estado, recompensa, terminado) si la acción
        sale tal cual. La usan paso(), el modelo de planificacion.py y el BFS."""
        nueva = self.destino(self.a_posicion(estado), accion)
        recompensa, terminado = self.recompensa_de(nueva)
        return self.a_estado(nueva), recompensa, terminado

    def estado_actual(self):
        return self.a_estado(self.posicion)

    def _fijar_estado(self, estado):
        self.posicion = self.a_posicion(estado)

    # --- interfaz tipo Gym ------------------------------------------------
    def reiniciar(self):
        self.posicion = self.inicio
        self.pasos = 0
        return self.estado_actual()

    def paso(self, accion):
        if accion not in MOVIMIENTOS:
            raise ValueError(f"Acción no válida: {accion}")
        # Suelo resbaladizo: a veces el movimiento sale torcido 90 grados.
        if self.prob_resbalar > 0 and self.rng.random() < self.prob_resbalar:
            accion = (accion + self.rng.choice([1, 3])) % 4

        siguiente, recompensa, terminado = self.transicion(self.estado_actual(), accion)
        self._fijar_estado(siguiente)
        self.pasos += 1
        # Truncado: se acaba el tiempo sin haber llegado a un estado terminal.
        truncado = not terminado and self.pasos >= self.max_pasos
        return siguiente, recompensa, terminado, truncado

    # --- dibujo en texto --------------------------------------------------
    def dibujar(self, posicion_agente=None, politica=None, recorrido=None, llave=False):
        """Devuelve el mapa como texto. Con `politica` (array de acciones por
        estado) dibuja una flecha en cada casilla libre; con `recorrido` (lista
        de posiciones) marca con * las casillas por las que pasa el agente.
        `llave` elige qué "capa" de la política se dibuja en CuadriculaLlave."""
        pisadas = set(recorrido or [])
        lineas = []
        for f, fila in enumerate(self.filas):
            celdas = []
            for c, ch in enumerate(fila):
                if posicion_agente == (f, c):
                    celdas.append("@")
                elif (f, c) in pisadas and ch == ".":
                    celdas.append("*")
                elif politica is not None and ch in ".S":
                    celdas.append(FLECHAS[int(politica[self.a_estado((f, c), llave)])])
                else:
                    celdas.append(ch)
            lineas.append(" ".join(celdas))
        return "\n".join(lineas)
