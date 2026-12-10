"""Árbol de decisión para clasificación (algoritmo CART) implementado a mano.

Idea: el árbol hace preguntas del tipo "¿x[j] <= umbral?". En cada nodo se
prueban TODAS las preguntas posibles (cada característica y cada punto de
corte entre dos valores distintos) y se elige la que más reduce la impureza.
Luego se repite en cada mitad (recursión) hasta que el nodo es puro o se
llega a algún límite (profundidad máxima, mínimo de muestras...).
"""

from dataclasses import dataclass, field

import numpy as np

from .criterios import CRITERIOS


@dataclass
class Nodo:
    """Un nodo del árbol. Si `caracteristica` es None, es una hoja."""
    conteos: np.ndarray            # cuántos ejemplos de cada clase llegan aquí
    impureza: float
    profundidad: int
    caracteristica: int | None = None
    umbral: float | None = None
    ganancia: float = 0.0
    izquierda: "Nodo | None" = field(default=None, repr=False)   # x[j] <= umbral
    derecha: "Nodo | None" = field(default=None, repr=False)     # x[j] > umbral

    @property
    def es_hoja(self):
        return self.caracteristica is None

    @property
    def n_muestras(self):
        return int(self.conteos.sum())

    @property
    def clase(self):
        """Índice de la clase mayoritaria (en empate, la de menor índice)."""
        return int(np.argmax(self.conteos))


def mejor_corte(X, y_onehot, criterio="gini", min_muestras_hoja=1):
    """Busca el mejor corte (característica, umbral) de forma vectorizada.

    Para cada característica: se ordenan los ejemplos, se acumulan los conteos
    de clase de izquierda a derecha (cumsum) y así se evalúan de golpe todos los
    cortes posibles. Devuelve (caracteristica, umbral, ganancia) o None si no
    hay ningún corte válido.
    """
    f = CRITERIOS[criterio]
    n, d = X.shape
    total = y_onehot.sum(axis=0)
    impureza_padre = f(total)
    mejor = None
    mejor_ganancia = 0.0

    for j in range(d):
        orden = np.argsort(X[:, j], kind="stable")
        xs = X[orden, j]
        izq = np.cumsum(y_onehot[orden], axis=0)[:-1]   # corte tras la posición i
        der = total - izq
        n_izq = np.arange(1, n)
        n_der = n - n_izq
        # solo se puede cortar entre dos valores distintos y respetando el mínimo por hoja
        validos = (xs[:-1] < xs[1:]) & (n_izq >= min_muestras_hoja) & (n_der >= min_muestras_hoja)
        if not validos.any():
            continue
        ganancias = impureza_padre - (n_izq / n) * f(izq) - (n_der / n) * f(der)
        ganancias = np.where(validos, ganancias, -np.inf)
        i = int(np.argmax(ganancias))
        # pequeña tolerancia para que errores de redondeo no cambien el empate
        if ganancias[i] > mejor_ganancia + 1e-12:
            mejor_ganancia = float(ganancias[i])
            umbral = (xs[i] + xs[i + 1]) / 2.0      # punto medio entre los dos valores
            mejor = (j, float(umbral), mejor_ganancia)
    return mejor


class ArbolClasificacion:
    """Árbol de clasificación estilo scikit-learn: `entrenar` / `predecir`.

    Parámetros:
        criterio: "gini", "entropia" o "error".
        profundidad_max: None = sin límite.
        min_muestras_division: un nodo con menos ejemplos no se divide.
        min_muestras_hoja: cada hija debe quedarse con al menos estos ejemplos.
        min_ganancia: no se divide si la mejor ganancia es menor que esto.
    """

    def __init__(self, criterio="gini", profundidad_max=None, min_muestras_division=2,
                 min_muestras_hoja=1, min_ganancia=0.0):
        if criterio not in CRITERIOS:
            raise ValueError(f"criterio desconocido: {criterio!r} (usa {', '.join(CRITERIOS)})")
        if profundidad_max is not None and profundidad_max < 0:
            raise ValueError("profundidad_max debe ser >= 0 o None")
        if min_muestras_division < 2 or min_muestras_hoja < 1:
            raise ValueError("min_muestras_division >= 2 y min_muestras_hoja >= 1")
        self.criterio = criterio
        self.profundidad_max = profundidad_max
        self.min_muestras_division = min_muestras_division
        self.min_muestras_hoja = min_muestras_hoja
        self.min_ganancia = min_ganancia
        self.raiz = None
        self.clases_ = None
        self.n_caracteristicas_ = None

    # ---------- entrenamiento ----------
    def entrenar(self, X, y):
        X = np.asarray(X, dtype=float)
        y = np.asarray(y)
        if X.ndim != 2 or len(X) != len(y) or len(X) == 0:
            raise ValueError("X debe ser una matriz (n, d) y y un vector de n etiquetas, n > 0")
        if not np.isfinite(X).all():
            raise ValueError("X contiene NaN o infinitos")
        self.clases_, y_idx = np.unique(y, return_inverse=True)
        self.n_caracteristicas_ = X.shape[1]
        y_onehot = np.eye(len(self.clases_))[y_idx]
        self.raiz = self._construir(X, y_onehot, profundidad=0)
        return self

    def _construir(self, X, y_onehot, profundidad):
        conteos = y_onehot.sum(axis=0)
        nodo = Nodo(conteos=conteos, impureza=float(CRITERIOS[self.criterio](conteos)),
                    profundidad=profundidad)
        # condiciones de parada: nodo puro, profundidad, pocas muestras
        if (nodo.impureza == 0.0
                or (self.profundidad_max is not None and profundidad >= self.profundidad_max)
                or len(X) < self.min_muestras_division):
            return nodo
        corte = mejor_corte(X, y_onehot, self.criterio, self.min_muestras_hoja)
        if corte is None or corte[2] < self.min_ganancia:
            return nodo
        j, umbral, gan = corte
        mascara = X[:, j] <= umbral
        nodo.caracteristica, nodo.umbral, nodo.ganancia = j, umbral, gan
        nodo.izquierda = self._construir(X[mascara], y_onehot[mascara], profundidad + 1)
        nodo.derecha = self._construir(X[~mascara], y_onehot[~mascara], profundidad + 1)
        return nodo

    # ---------- predicción ----------
    def _comprobar(self, X):
        if self.raiz is None:
            raise RuntimeError("el árbol no está entrenado: llama antes a entrenar()")
        X = np.asarray(X, dtype=float)
        if X.ndim == 1:
            X = X.reshape(1, -1)
        if X.shape[1] != self.n_caracteristicas_:
            raise ValueError(f"se esperaban {self.n_caracteristicas_} características, "
                             f"llegaron {X.shape[1]}")
        return X

    def hoja_de(self, x):
        """Baja por el árbol con un solo ejemplo y devuelve la hoja donde acaba."""
        nodo = self.raiz
        while not nodo.es_hoja:
            nodo = nodo.izquierda if x[nodo.caracteristica] <= nodo.umbral else nodo.derecha
        return nodo

    def predecir_proba(self, X):
        """Probabilidad de cada clase = proporción de clases en la hoja."""
        X = self._comprobar(X)
        conteos = np.array([self.hoja_de(x).conteos for x in X])
        return conteos / conteos.sum(axis=1, keepdims=True)

    def predecir(self, X):
        return self.clases_[np.argmax(self.predecir_proba(X), axis=1)]

    def puntuar(self, X, y):
        """Exactitud (accuracy) sobre X, y."""
        return float(np.mean(self.predecir(X) == np.asarray(y)))

    def camino(self, x, nombres=None):
        """Lista de preguntas que se hacen para clasificar `x` (para explicar)."""
        x = self._comprobar(x)[0]
        pasos, nodo = [], self.raiz
        while not nodo.es_hoja:
            nombre = nombres[nodo.caracteristica] if nombres else f"x[{nodo.caracteristica}]"
            va_izq = x[nodo.caracteristica] <= nodo.umbral
            signo = "<=" if va_izq else ">"
            pasos.append(f"{nombre} = {x[nodo.caracteristica]:.4g} {signo} {nodo.umbral:.4g}")
            nodo = nodo.izquierda if va_izq else nodo.derecha
        return pasos

    # ---------- inspección ----------
    def _nodos(self):
        pila = [self.raiz] if self.raiz else []
        while pila:
            nodo = pila.pop()
            yield nodo
            if not nodo.es_hoja:
                pila += [nodo.derecha, nodo.izquierda]

    @property
    def profundidad(self):
        return max((n.profundidad for n in self._nodos()), default=0)

    @property
    def n_hojas(self):
        return sum(1 for n in self._nodos() if n.es_hoja)

    @property
    def n_nodos(self):
        return sum(1 for _ in self._nodos())

    def texto(self, nombres=None, nombres_clases=None, decimales=3):
        """Dibuja el árbol en texto con ramas tipo `tree` de la terminal."""
        if self.raiz is None:
            return "(árbol sin entrenar)"
        clases = nombres_clases if nombres_clases is not None else [str(c) for c in self.clases_]
        lineas = []

        def etiqueta(nodo):
            info = f"{self.criterio}={nodo.impureza:.{decimales}f} n={nodo.n_muestras}"
            if nodo.es_hoja:
                c = nodo.clase
                return f"→ {clases[c]} ({int(nodo.conteos[c])}/{nodo.n_muestras})  [{info}]"
            nombre = nombres[nodo.caracteristica] if nombres else f"x[{nodo.caracteristica}]"
            return f"¿{nombre} <= {nodo.umbral:.{decimales}g}?  [{info}]"

        def recorrer(nodo, prefijo, rotulo, ultimo):
            conector = "" if rotulo is None else ("└─ " if ultimo else "├─ ")
            lineas.append(f"{prefijo}{conector}{'' if rotulo is None else rotulo + ': '}{etiqueta(nodo)}")
            if nodo.es_hoja:
                return
            nuevo = prefijo if rotulo is None else prefijo + ("   " if ultimo else "│  ")
            recorrer(nodo.izquierda, nuevo, "sí", False)
            recorrer(nodo.derecha, nuevo, "no", True)

        recorrer(self.raiz, "", None, True)
        return "\n".join(lineas)
