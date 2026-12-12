"""Árboles de decisión (algoritmo CART) implementados a mano: clasificación y regresión.

Idea: el árbol hace preguntas del tipo "¿x[j] <= umbral?". En cada nodo se
prueban TODAS las preguntas posibles (cada característica y cada punto de
corte entre dos valores distintos) y se elige la que más reduce la impureza.
Luego se repite en cada mitad (recursión) hasta que el nodo es puro o se
llega a algún límite (profundidad máxima, mínimo de muestras...).

- Clasificación: impureza = Gini / entropía / error; la hoja predice la clase
  mayoritaria (y las proporciones de clase como probabilidades).
- Regresión: impureza = error cuadrático medio (la varianza del nodo); la hoja
  predice la media de los valores que llegan a ella.

Además: importancia de variables, poda por coste-complejidad, guardar/cargar
en JSON, subconjunto aleatorio de características en cada nodo (la pieza que
necesita un random forest) y predicción vectorizada.
"""

import copy
import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .criterios import CRITERIOS


@dataclass
class Nodo:
    """Un nodo del árbol. Si `caracteristica` es None, es una hoja.

    `valor` es, en clasificación, el vector de conteos por clase y, en
    regresión, la media de los valores del nodo.
    """
    valor: "np.ndarray | float"
    impureza: float
    profundidad: int
    n_muestras: int
    caracteristica: int | None = None
    umbral: float | None = None
    ganancia: float = 0.0
    izquierda: "Nodo | None" = field(default=None, repr=False)   # x[j] <= umbral
    derecha: "Nodo | None" = field(default=None, repr=False)     # x[j] > umbral

    @property
    def es_hoja(self):
        return self.caracteristica is None

    @property
    def conteos(self):
        """Alias de `valor` para clasificación (conteos de cada clase)."""
        return self.valor

    @property
    def clase(self):
        """Índice de la clase mayoritaria (en empate, la de menor índice)."""
        return int(np.argmax(self.valor))

    def hacer_hoja(self):
        """Poda: el nodo se queda sin hijos y pasa a ser hoja."""
        self.caracteristica = self.umbral = self.izquierda = self.derecha = None
        self.ganancia = 0.0


# ---------------------------------------------------------------------------
# Búsqueda del mejor corte (vectorizada con cumsum)
# ---------------------------------------------------------------------------
def mejor_corte(X, y_onehot, criterio="gini", min_muestras_hoja=1, candidatas=None, m=None):
    """Mejor corte de CLASIFICACIÓN: (caracteristica, umbral, ganancia) o None.

    Para cada característica: se ordenan los ejemplos, se acumulan los conteos
    de clase de izquierda a derecha (cumsum) y así se evalúan de golpe todos los
    cortes posibles.
    """
    f = CRITERIOS[criterio]
    n = len(X)
    total = y_onehot.sum(axis=0)
    impureza_padre = f(total)

    def ganancias_de(orden):
        izq = np.cumsum(y_onehot[orden], axis=0)[:-1]   # corte tras la posición i
        der = total - izq
        n_izq = np.arange(1, n)
        return impureza_padre - (n_izq / n) * f(izq) - ((n - n_izq) / n) * f(der)

    return _recorrer_caracteristicas(X, ganancias_de, min_muestras_hoja, candidatas, m)


def mejor_corte_regresion(X, y, min_muestras_hoja=1, candidatas=None, m=None):
    """Mejor corte de REGRESIÓN según el error cuadrático medio.

    Con sumas acumuladas de y y de y² se obtiene la suma de errores cuadráticos
    (SSE) de cada lado sin recorrer los datos: SSE = Σy² - (Σy)²/n.
    """
    n = len(X)
    y = y - y.mean()              # centrar reduce errores de redondeo en Σy²
    total, total2 = y.sum(), (y * y).sum()
    var_padre = total2 / n - (total / n) ** 2

    def ganancias_de(orden):
        ys = y[orden]
        s = np.cumsum(ys)[:-1]
        s2 = np.cumsum(ys * ys)[:-1]
        n_izq = np.arange(1, n)
        n_der = n - n_izq
        sse_izq = s2 - s * s / n_izq
        sse_der = (total2 - s2) - (total - s) ** 2 / n_der
        return var_padre - (sse_izq + sse_der) / n

    return _recorrer_caracteristicas(X, ganancias_de, min_muestras_hoja, candidatas, m)


def _recorrer_caracteristicas(X, ganancias_de, min_muestras_hoja, candidatas=None, m=None):
    """Parte común: prueba características y se queda con el mejor corte.

    candidatas: orden en que se prueban las características (por defecto todas,
    en orden). m: se para tras encontrar `m` características que admiten algún
    corte (como scikit-learn con `max_features`: si las primeras m elegidas al
    azar son constantes en el nodo, se sigue buscando entre las demás).
    """
    n, d = X.shape
    candidatas = range(d) if candidatas is None else candidatas
    m = d if m is None else m
    mejor, mejor_ganancia, utiles = None, 0.0, 0
    n_izq = np.arange(1, n)
    for j in candidatas:
        if utiles >= m:
            break
        orden = np.argsort(X[:, j], kind="stable")
        xs = X[orden, j]
        # solo se puede cortar entre dos valores distintos y respetando el mínimo por hoja
        validos = (xs[:-1] < xs[1:]) & (n_izq >= min_muestras_hoja) & (n - n_izq >= min_muestras_hoja)
        if not validos.any():
            continue
        utiles += 1
        ganancias = np.where(validos, ganancias_de(orden), -np.inf)
        i = int(np.argmax(ganancias))
        # pequeña tolerancia para que errores de redondeo no cambien el empate
        if ganancias[i] > mejor_ganancia + 1e-12:
            mejor_ganancia = float(ganancias[i])
            umbral = (xs[i] + xs[i + 1]) / 2.0      # punto medio entre los dos valores
            mejor = (j, float(umbral), mejor_ganancia)
    return mejor


def resolver_max_caracteristicas(valor, d):
    """Cuántas características se prueban en cada nodo.

    None → todas (árbol normal); "sqrt" → √d; "log2" → log2(d); un entero → ese
    número; un decimal en (0, 1] → esa fracción de d. Siempre al menos 1.
    """
    if valor is None:
        return d
    if valor == "sqrt":
        return max(1, int(np.sqrt(d)))
    if valor == "log2":
        return max(1, int(np.log2(d))) if d > 1 else 1
    if isinstance(valor, (bool, np.bool_)):
        raise ValueError(f"max_caracteristicas no válido: {valor!r}")
    if isinstance(valor, (int, np.integer)):
        if valor < 1:
            raise ValueError("max_caracteristicas entero debe ser >= 1")
        return min(int(valor), d)
    if isinstance(valor, float):
        if not 0 < valor <= 1:
            raise ValueError("max_caracteristicas decimal debe estar en (0, 1]")
        return max(1, int(valor * d))
    raise ValueError(f"max_caracteristicas no válido: {valor!r} (usa None, 'sqrt', 'log2', "
                     "un entero o una fracción)")


# ---------------------------------------------------------------------------
# Clase base: todo lo que comparten clasificación y regresión
# ---------------------------------------------------------------------------
class _ArbolBase:
    CRITERIOS_VALIDOS = ()
    TIPO = ""

    def __init__(self, criterio, profundidad_max=None, min_muestras_division=2,
                 min_muestras_hoja=1, min_ganancia=0.0, max_caracteristicas=None, semilla=None):
        if criterio not in self.CRITERIOS_VALIDOS:
            raise ValueError(f"criterio desconocido: {criterio!r} "
                             f"(usa {', '.join(self.CRITERIOS_VALIDOS)})")
        if profundidad_max is not None and profundidad_max < 0:
            raise ValueError("profundidad_max debe ser >= 0 o None")
        if min_muestras_division < 2 or min_muestras_hoja < 1:
            raise ValueError("min_muestras_division >= 2 y min_muestras_hoja >= 1")
        self.criterio = criterio
        self.profundidad_max = profundidad_max
        self.min_muestras_division = min_muestras_division
        self.min_muestras_hoja = min_muestras_hoja
        self.min_ganancia = min_ganancia
        self.max_caracteristicas = max_caracteristicas
        self.semilla = semilla
        resolver_max_caracteristicas(max_caracteristicas, 1)     # valida el valor ya
        self.raiz = None
        self.n_caracteristicas_ = None
        self.importancias_ = None

    def parametros(self):
        return {"criterio": self.criterio, "profundidad_max": self.profundidad_max,
                "min_muestras_division": self.min_muestras_division,
                "min_muestras_hoja": self.min_muestras_hoja, "min_ganancia": self.min_ganancia,
                "max_caracteristicas": self.max_caracteristicas, "semilla": self.semilla}

    # ---------- entrenamiento ----------
    def entrenar(self, X, y):
        X = np.asarray(X, dtype=float)
        y = np.asarray(y)
        if X.ndim != 2 or len(X) != len(y) or len(X) == 0:
            raise ValueError("X debe ser una matriz (n, d) y y un vector de n etiquetas, n > 0")
        if not np.isfinite(X).all():
            raise ValueError("X contiene NaN o infinitos")
        self.n_caracteristicas_ = X.shape[1]
        self._m = resolver_max_caracteristicas(self.max_caracteristicas, X.shape[1])
        self._rng = np.random.default_rng(self.semilla)
        y_interno = self._preparar_y(y)
        self.raiz = self._construir(X, y_interno, profundidad=0)
        self._calcular_importancias()
        return self

    def _construir(self, X, y, profundidad):
        valor, impureza = self._resumen(y)
        nodo = Nodo(valor=valor, impureza=impureza, profundidad=profundidad, n_muestras=len(X))
        # condiciones de parada: nodo puro, profundidad, pocas muestras
        if (impureza <= 1e-14
                or (self.profundidad_max is not None and profundidad >= self.profundidad_max)
                or len(X) < self.min_muestras_division):
            return nodo
        if self._m < self.n_caracteristicas_:
            # random forest: en cada nodo se prueban solo m características al azar
            corte = self._mejor_corte(X, y, self._rng.permutation(self.n_caracteristicas_), self._m)
        else:
            corte = self._mejor_corte(X, y)
        if corte is None or corte[2] < self.min_ganancia:
            return nodo
        j, umbral, gan = corte
        mascara = X[:, j] <= umbral
        nodo.caracteristica, nodo.umbral, nodo.ganancia = j, umbral, gan
        nodo.izquierda = self._construir(X[mascara], y[mascara], profundidad + 1)
        nodo.derecha = self._construir(X[~mascara], y[~mascara], profundidad + 1)
        return nodo

    # Métodos que concreta cada subclase
    def _preparar_y(self, y):
        raise NotImplementedError

    def _resumen(self, y):
        """Devuelve (valor del nodo, impureza)."""
        raise NotImplementedError

    def _mejor_corte(self, X, y, candidatas=None, m=None):
        raise NotImplementedError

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

    def _aplanar(self):
        """Convierte el árbol en arrays (característica, umbral, hijos, valor).

        Se recalcula en cada llamada (es O(nodos)), así una copia podada nunca
        usa los arrays viejos.
        """
        nodos = list(self._nodos())
        ids = {id(n): i for i, n in enumerate(nodos)}
        hoja = np.array([n.es_hoja for n in nodos])
        carac = np.array([0 if n.es_hoja else n.caracteristica for n in nodos])
        umbral = np.array([0.0 if n.es_hoja else n.umbral for n in nodos])
        izq = np.array([-1 if n.es_hoja else ids[id(n.izquierda)] for n in nodos])
        der = np.array([-1 if n.es_hoja else ids[id(n.derecha)] for n in nodos])
        valores = np.array([np.asarray(n.valor, dtype=float) for n in nodos])
        return hoja, carac, umbral, izq, der, valores

    def _valores_hoja(self, X):
        """Valor de la hoja a la que llega cada fila de X, todas a la vez.

        En vez de bajar ejemplo a ejemplo con un bucle de Python, todos los
        ejemplos avanzan un nivel por iteración: el bucle da tantas vueltas como
        profundidad tiene el árbol, no tantas como ejemplos.
        """
        hoja, carac, umbral, izq, der, valores = self._aplanar()
        pos = np.zeros(len(X), dtype=int)          # nodo en el que está cada ejemplo
        filas = np.arange(len(X))
        activos = ~hoja[pos]
        while activos.any():
            p = pos[activos]
            va_izq = X[filas[activos], carac[p]] <= umbral[p]
            pos[activos] = np.where(va_izq, izq[p], der[p])
            activos = ~hoja[pos]
        return valores[pos]

    def camino(self, x, nombres=None):
        """Lista de preguntas que se hacen para predecir `x` (para explicar)."""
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
        """Recorre los nodos en preorden (raíz, izquierda, derecha)."""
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

    def _calcular_importancias(self):
        """Importancia de cada variable = reducción total de impureza que aporta.

        Cada corte reduce la impureza en (n_nodo / n_total) · ganancia; se suma
        por característica y se normaliza para que todo sume 1 (igual que
        `feature_importances_` de scikit-learn).
        """
        imp = np.zeros(self.n_caracteristicas_)
        n_total = self.raiz.n_muestras
        for nodo in self._nodos():
            if not nodo.es_hoja:
                imp[nodo.caracteristica] += nodo.n_muestras / n_total * nodo.ganancia
        total = imp.sum()
        self.importancias_ = imp / total if total > 0 else imp

    def _texto_hoja(self, nodo, nombres_clases, decimales):
        raise NotImplementedError

    def texto(self, nombres=None, nombres_clases=None, decimales=3):
        """Dibuja el árbol en texto con ramas tipo `tree` de la terminal."""
        if self.raiz is None:
            return "(árbol sin entrenar)"
        lineas = []

        def etiqueta(nodo):
            info = f"{self.criterio}={nodo.impureza:.{decimales}f} n={nodo.n_muestras}"
            if nodo.es_hoja:
                return f"{self._texto_hoja(nodo, nombres_clases, decimales)}  [{info}]"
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

    # ---------- poda por coste-complejidad ----------
    def _riesgo(self, nodo):
        """R(t): impureza del nodo ponderada por la fracción de ejemplos que llegan."""
        return nodo.impureza * nodo.n_muestras / self.raiz.n_muestras

    def _eslabon_mas_debil(self):
        """Nodo interno cuya poda cuesta menos por cada hoja que se ahorra.

        Para un nodo interno t con subárbol T_t:
            alfa_efectivo(t) = (R(t) - R(T_t)) / (hojas(T_t) - 1)
        es cuánto empeora el riesgo por cada hoja eliminada al convertir t en hoja.
        Devuelve (alfa, nodo) con el alfa más pequeño, o None si el árbol es una hoja.
        """
        mejor = [np.inf, None]

        def visitar(nodo):          # devuelve (R del subárbol, nº de hojas)
            if nodo.es_hoja:
                return self._riesgo(nodo), 1
            r_i, h_i = visitar(nodo.izquierda)
            r_d, h_d = visitar(nodo.derecha)
            r_sub, hojas = r_i + r_d, h_i + h_d
            alfa = (self._riesgo(nodo) - r_sub) / (hojas - 1)
            if alfa < mejor[0]:
                mejor[0], mejor[1] = alfa, nodo
            return r_sub, hojas

        visitar(self.raiz)
        return None if mejor[1] is None else (float(mejor[0]), mejor[1])

    def riesgo_total(self):
        """Suma de R(hoja) en todas las hojas: la impureza media del árbol."""
        return float(sum(self._riesgo(n) for n in self._nodos() if n.es_hoja))

    def ruta_poda(self):
        """Secuencia de poda por coste-complejidad (como `cost_complexity_pruning_path`).

        Empieza con el árbol completo (alfa = 0) y va podando el eslabón más débil
        hasta quedarse solo con la raíz. Devuelve una lista de diccionarios con
        alfa, riesgo total y número de hojas de cada subárbol de la secuencia.
        """
        if self.raiz is None:
            raise RuntimeError("el árbol no está entrenado")
        arbol = copy.deepcopy(self)
        ruta = [{"alfa": 0.0, "riesgo": arbol.riesgo_total(), "hojas": arbol.n_hojas}]
        while (eslabon := arbol._eslabon_mas_debil()) is not None:
            alfa, nodo = eslabon
            nodo.hacer_hoja()
            ruta.append({"alfa": max(alfa, 0.0), "riesgo": arbol.riesgo_total(),
                         "hojas": arbol.n_hojas})
        return ruta

    def podar(self, alfa):
        """Devuelve una COPIA podada: se poda mientras el eslabón más débil tenga
        alfa efectivo <= `alfa`. Con alfa = 0 solo se quitan cortes que no mejoran
        nada; con alfa grande queda solo la raíz."""
        if alfa < 0:
            raise ValueError("alfa debe ser >= 0")
        if self.raiz is None:
            raise RuntimeError("el árbol no está entrenado")
        arbol = copy.deepcopy(self)
        while (eslabon := arbol._eslabon_mas_debil()) is not None and eslabon[0] <= alfa + 1e-15:
            eslabon[1].hacer_hoja()
        arbol._calcular_importancias()
        return arbol

    # ---------- guardar / cargar ----------
    def a_dict(self):
        if self.raiz is None:
            raise RuntimeError("el árbol no está entrenado")

        def nodo_a_dict(nodo):
            d = {"valor": np.asarray(nodo.valor).tolist(), "impureza": nodo.impureza,
                 "profundidad": nodo.profundidad, "n": nodo.n_muestras}
            if not nodo.es_hoja:
                d.update(caracteristica=nodo.caracteristica, umbral=nodo.umbral,
                         ganancia=nodo.ganancia, izquierda=nodo_a_dict(nodo.izquierda),
                         derecha=nodo_a_dict(nodo.derecha))
            return d

        extra = {"clases": self.clases_.tolist()} if self.TIPO == "clasificacion" else {}
        return {"tipo": self.TIPO, "parametros": self.parametros(),
                "n_caracteristicas": self.n_caracteristicas_, **extra,
                "raiz": nodo_a_dict(self.raiz)}

    def guardar(self, ruta):
        Path(ruta).write_text(json.dumps(self.a_dict(), ensure_ascii=False), encoding="utf-8")


# ---------------------------------------------------------------------------
# Clasificación
# ---------------------------------------------------------------------------
class ArbolClasificacion(_ArbolBase):
    """Árbol de clasificación estilo scikit-learn: `entrenar` / `predecir`.

    Parámetros:
        criterio: "gini", "entropia" o "error".
        profundidad_max: None = sin límite.
        min_muestras_division: un nodo con menos ejemplos no se divide.
        min_muestras_hoja: cada hija debe quedarse con al menos estos ejemplos.
        min_ganancia: no se divide si la mejor ganancia es menor que esto.
    """
    CRITERIOS_VALIDOS = tuple(CRITERIOS)
    TIPO = "clasificacion"

    def __init__(self, criterio="gini", profundidad_max=None, min_muestras_division=2,
                 min_muestras_hoja=1, min_ganancia=0.0, max_caracteristicas=None, semilla=None):
        super().__init__(criterio, profundidad_max, min_muestras_division,
                         min_muestras_hoja, min_ganancia, max_caracteristicas, semilla)
        self.clases_ = None

    def _preparar_y(self, y):
        self.clases_, y_idx = np.unique(y, return_inverse=True)
        return np.eye(len(self.clases_))[y_idx]          # one-hot

    def _resumen(self, y_onehot):
        conteos = y_onehot.sum(axis=0)
        return conteos, float(CRITERIOS[self.criterio](conteos))

    def _mejor_corte(self, X, y_onehot, candidatas=None, m=None):
        return mejor_corte(X, y_onehot, self.criterio, self.min_muestras_hoja, candidatas, m)

    def predecir_proba(self, X):
        """Probabilidad de cada clase = proporción de clases en la hoja."""
        conteos = self._valores_hoja(self._comprobar(X))
        return conteos / conteos.sum(axis=1, keepdims=True)

    def predecir(self, X):
        return self.clases_[np.argmax(self.predecir_proba(X), axis=1)]

    def puntuar(self, X, y):
        """Exactitud (accuracy) sobre X, y."""
        return float(np.mean(self.predecir(X) == np.asarray(y)))

    def _texto_hoja(self, nodo, nombres_clases, decimales):
        clases = nombres_clases if nombres_clases is not None else [str(c) for c in self.clases_]
        c = nodo.clase
        return f"→ {clases[c]} ({int(nodo.valor[c])}/{nodo.n_muestras})"


# ---------------------------------------------------------------------------
# Regresión
# ---------------------------------------------------------------------------
class ArbolRegresion(_ArbolBase):
    """Árbol de regresión: cada hoja predice la media de sus ejemplos.

    El único criterio es "mse" (error cuadrático medio): la impureza de un nodo
    es la varianza de sus valores, y un buen corte es el que deja dos grupos con
    valores parecidos entre sí.
    """
    CRITERIOS_VALIDOS = ("mse",)
    TIPO = "regresion"

    def __init__(self, criterio="mse", profundidad_max=None, min_muestras_division=2,
                 min_muestras_hoja=1, min_ganancia=0.0, max_caracteristicas=None, semilla=None):
        super().__init__(criterio, profundidad_max, min_muestras_division,
                         min_muestras_hoja, min_ganancia, max_caracteristicas, semilla)

    def _preparar_y(self, y):
        y = np.asarray(y, dtype=float)
        if not np.isfinite(y).all():
            raise ValueError("y contiene NaN o infinitos")
        return y

    def _resumen(self, y):
        media = float(y.mean())
        return media, float(np.mean((y - media) ** 2))

    def _mejor_corte(self, X, y, candidatas=None, m=None):
        return mejor_corte_regresion(X, y, self.min_muestras_hoja, candidatas, m)

    def predecir(self, X):
        return self._valores_hoja(self._comprobar(X)).astype(float)

    def puntuar(self, X, y):
        """Coeficiente de determinación R² (1 = perfecto, 0 = como predecir la media)."""
        y = np.asarray(y, dtype=float)
        sse = np.sum((y - self.predecir(X)) ** 2)
        sst = np.sum((y - y.mean()) ** 2)
        return float(1 - sse / sst) if sst > 0 else 0.0

    def _texto_hoja(self, nodo, nombres_clases, decimales):
        return f"→ {nodo.valor:.{decimales}g}"


# ---------------------------------------------------------------------------
# Cargar un árbol guardado
# ---------------------------------------------------------------------------
def cargar_arbol(ruta_o_dict):
    """Reconstruye un árbol guardado con `guardar` (ruta a un JSON o el dict)."""
    if isinstance(ruta_o_dict, dict):
        d = ruta_o_dict
    else:
        try:
            d = json.loads(Path(ruta_o_dict).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            raise ValueError(f"no se pudo leer el árbol de {ruta_o_dict}: {e}") from e
    clases = {"clasificacion": ArbolClasificacion, "regresion": ArbolRegresion}
    if d.get("tipo") not in clases:
        raise ValueError(f"tipo de árbol desconocido: {d.get('tipo')!r}")
    arbol = clases[d["tipo"]](**d["parametros"])
    arbol.n_caracteristicas_ = d["n_caracteristicas"]
    es_clasif = d["tipo"] == "clasificacion"
    if es_clasif:
        arbol.clases_ = np.array(d["clases"])

    def dict_a_nodo(nd):
        valor = np.array(nd["valor"], dtype=float) if es_clasif else float(nd["valor"])
        nodo = Nodo(valor=valor, impureza=nd["impureza"], profundidad=nd["profundidad"],
                    n_muestras=nd["n"])
        if "caracteristica" in nd:
            nodo.caracteristica, nodo.umbral = nd["caracteristica"], nd["umbral"]
            nodo.ganancia = nd["ganancia"]
            nodo.izquierda = dict_a_nodo(nd["izquierda"])
            nodo.derecha = dict_a_nodo(nd["derecha"])
        return nodo

    arbol.raiz = dict_a_nodo(d["raiz"])
    arbol._calcular_importancias()
    return arbol
