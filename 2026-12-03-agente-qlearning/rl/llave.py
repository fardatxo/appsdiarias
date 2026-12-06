"""Mundo con llave y puerta: el estado NO es solo la posición.

En el mapa hay una llave (K) y una puerta (D). La puerta es un muro hasta que
el agente pisa la casilla de la llave; a partir de ahí se puede cruzar.

La misma casilla pide acciones distintas según lleves la llave o no: sin ella
hay que ir a buscarla; con ella, ir a la puerta. Por eso el estado tiene que
incluir las dos cosas:

    estado = posición + n_posiciones * tiene_llave

y la tabla Q tiene el doble de filas: una "capa" sin llave y otra con llave.
Si se le esconde la llave al agente (SoloPosicion), dos situaciones distintas
se ven iguales (aliasing de estados) y no puede aprender una política buena:
es la propiedad de Markov que el estado debe cumplir.
"""

from .entorno import Cuadricula, MOVIMIENTOS


class CuadriculaLlave(Cuadricula):
    """Cuadrícula con K (llave) y D (puerta). El resto de casillas, como en Cuadricula."""

    def __init__(self, filas, **kwargs):
        super().__init__(filas, **kwargs)
        llaves = self._buscar("K")
        if len(llaves) != 1 or not self._buscar("D"):
            raise ValueError("El mapa con llave necesita exactamente una 'K' y al menos una 'D'")
        self.n_posiciones = self.alto * self.ancho
        self.n_estados = 2 * self.n_posiciones
        self.llave = False

    # --- codificación del estado -------------------------------------------
    def a_estado(self, posicion, llave=False):
        return posicion[0] * self.ancho + posicion[1] + self.n_posiciones * int(bool(llave))

    def a_posicion(self, estado):
        return divmod(int(estado) % self.n_posiciones, self.ancho)

    def tiene_llave(self, estado):
        return int(estado) >= self.n_posiciones

    # --- dinámica ------------------------------------------------------------
    def destino(self, posicion, accion, llave=False):
        """Como en Cuadricula, pero la puerta solo se cruza con la llave."""
        df, dc = MOVIMIENTOS[accion]
        f, c = posicion[0] + df, posicion[1] + dc
        if not (0 <= f < self.alto and 0 <= c < self.ancho):
            return posicion
        ch = self.filas[f][c]
        if ch == "#" or (ch == "D" and not llave):
            return posicion
        return (f, c)

    def transicion(self, estado, accion):
        llave = self.tiene_llave(estado)
        nueva = self.destino(self.a_posicion(estado), accion, llave)
        if self.casilla(nueva) == "K":
            llave = True  # se recoge al pisarla y ya no se suelta
        recompensa, terminado = self.recompensa_de(nueva)
        return self.a_estado(nueva, llave), recompensa, terminado

    def estado_actual(self):
        return self.a_estado(self.posicion, self.llave)

    def _fijar_estado(self, estado):
        self.posicion = self.a_posicion(estado)
        self.llave = self.tiene_llave(estado)

    def reiniciar(self):
        self.llave = False
        return super().reiniciar()


class SoloPosicion:
    """Envoltorio que le esconde la llave al agente: solo ve la casilla.

    El mundo sigue funcionando igual por dentro (la puerta se abre con la
    llave), pero el agente recibe `estado % n_posiciones`. Sirve para ver
    que, sin la información de la llave, la tabla Q no basta.
    """

    def __init__(self, entorno):
        self.entorno = entorno
        self.n_estados = entorno.n_posiciones

    def reiniciar(self):
        return self.entorno.reiniciar() % self.n_estados

    def paso(self, accion):
        estado, recompensa, terminado, truncado = self.entorno.paso(accion)
        return estado % self.n_estados, recompensa, terminado, truncado

    def __getattr__(self, nombre):
        # Todo lo demás (casilla, a_posicion, pasos, dibujar...) se delega.
        return getattr(self.entorno, nombre)


def es_mapa_con_llave(filas):
    return any("K" in fila for fila in filas)


def crear_entorno(mapa, **kwargs):
    """Crea el entorno adecuado: CuadriculaLlave si el mapa tiene llave, si no
    Cuadricula. `mapa` puede ser un nombre de mapas.py o una lista de filas."""
    from .mapas import obtener_mapa
    filas = obtener_mapa(mapa) if isinstance(mapa, str) else mapa
    clase = CuadriculaLlave if es_mapa_con_llave(filas) else Cuadricula
    return clase(mapa, **kwargs)
