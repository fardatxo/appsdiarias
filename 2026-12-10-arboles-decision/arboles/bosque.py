"""Ensembles por bagging: bagging de árboles y random forest, hechos a mano.

Idea: un árbol profundo tiene poco sesgo pero mucha VARIANZA (si cambias unos
pocos datos, cambia mucho). Si entrenas muchos árboles distintos y promedias
sus predicciones, los errores "al azar" de cada uno se compensan.

¿Cómo conseguir árboles distintos con los mismos datos?
1. **Bootstrap**: cada árbol se entrena con una muestra CON reemplazo del mismo
   tamaño que los datos. Unos ejemplos salen repetidos y otros (~36.8 %) no
   salen: son los "out-of-bag" (OOB) de ese árbol.
2. **Subconjunto aleatorio de características** (solo en random forest): en
   cada nodo se prueban únicamente `m` características al azar. Así los árboles
   no usan todos la misma variable dominante arriba y se parecen menos entre sí
   (promediar modelos poco correlacionados reduce más la varianza).

Bagging = 1 sin 2. Random forest = 1 + 2.

El error OOB evalúa el bosque sin conjunto de validación: cada ejemplo se
predice solo con los árboles que NO lo vieron al entrenar.
"""

import numpy as np

from .arbol import ArbolClasificacion, ArbolRegresion
from .metricas import r2


def muestra_bootstrap(n, rng):
    """Índices de una muestra bootstrap y máscara de los que se quedan fuera (OOB)."""
    idx = rng.integers(0, n, size=n)
    fuera = np.ones(n, dtype=bool)
    fuera[idx] = False
    return idx, fuera


class _BosqueBase:
    ArbolClase = None

    def __init__(self, n_arboles=100, max_caracteristicas="sqrt", bootstrap=True,
                 profundidad_max=None, min_muestras_hoja=1, criterio=None, semilla=0):
        if n_arboles < 1:
            raise ValueError("n_arboles debe ser >= 1")
        self.n_arboles = n_arboles
        self.max_caracteristicas = max_caracteristicas
        self.bootstrap = bootstrap
        self.profundidad_max = profundidad_max
        self.min_muestras_hoja = min_muestras_hoja
        self.criterio = criterio
        self.semilla = semilla
        self.arboles_ = []
        self.importancias_ = None

    def _nuevo_arbol(self, semilla):
        extra = {} if self.criterio is None else {"criterio": self.criterio}
        return self.ArbolClase(profundidad_max=self.profundidad_max,
                               min_muestras_hoja=self.min_muestras_hoja,
                               max_caracteristicas=self.max_caracteristicas,
                               semilla=semilla, **extra)

    def entrenar(self, X, y):
        X = np.asarray(X, dtype=float)
        y = self._preparar_y(np.asarray(y))
        n = len(X)
        rng = np.random.default_rng(self.semilla)
        self.arboles_, self._fuera = [], []
        self._pred_oob = []                    # predicción de cada árbol sobre sus OOB
        for _ in range(self.n_arboles):
            semilla_arbol = int(rng.integers(2**31))
            if self.bootstrap:
                idx, fuera = muestra_bootstrap(n, rng)
            else:
                idx, fuera = np.arange(n), np.zeros(n, dtype=bool)
            arbol = self._nuevo_arbol(semilla_arbol).entrenar(X[idx], y[idx])
            self.arboles_.append(arbol)
            self._fuera.append(fuera)
            self._pred_oob.append(self._salida_arbol(arbol, X[fuera]) if fuera.any() else None)
        self._y_entreno = y
        # importancia = media de la de cada árbol (reducción de impureza)
        imp = np.mean([a.importancias_ for a in self.arboles_], axis=0)
        self.importancias_ = imp / imp.sum() if imp.sum() > 0 else imp
        self.n_caracteristicas_ = X.shape[1]
        return self

    def _comprobar(self):
        if not self.arboles_:
            raise RuntimeError("el bosque no está entrenado: llama antes a entrenar()")

    def _media_salidas(self, X, n_arboles=None):
        """Media de las salidas de los primeros `n_arboles` árboles."""
        self._comprobar()
        X = np.asarray(X, dtype=float)
        if X.ndim == 1:
            X = X.reshape(1, -1)
        arboles = self.arboles_[: n_arboles or len(self.arboles_)]
        return np.mean([self._salida_arbol(a, X) for a in arboles], axis=0)

    def _oob_acumulado(self, n_arboles):
        """Suma de salidas OOB y nº de árboles que ha "votado" cada ejemplo."""
        forma = (len(self._y_entreno),) + np.shape(self._pred_oob_ejemplo())[1:]
        suma = np.zeros(forma)
        cuantos = np.zeros(len(self._y_entreno))
        for fuera, pred in zip(self._fuera[:n_arboles], self._pred_oob[:n_arboles]):
            if pred is not None:
                suma[fuera] += pred
                cuantos[fuera] += 1
        return suma, cuantos

    def _pred_oob_ejemplo(self):
        for p in self._pred_oob:
            if p is not None:
                return p
        raise ValueError("no hay ejemplos out-of-bag (¿bootstrap=False?)")

    def puntuacion_oob(self, n_arboles=None):
        """Puntuación out-of-bag usando los primeros `n_arboles` árboles.

        Solo cuentan los ejemplos que han quedado fuera de al menos un árbol.
        Devuelve (puntuación, fracción de ejemplos con predicción OOB).
        """
        self._comprobar()
        suma, cuantos = self._oob_acumulado(n_arboles or len(self.arboles_))
        con = cuantos > 0
        if not con.any():
            raise ValueError("ningún ejemplo ha quedado fuera todavía; usa más árboles")
        media = suma[con] / (cuantos[con].reshape(-1, *([1] * (suma.ndim - 1))))
        return self._puntuar_salida(media, self._y_entreno[con]), float(con.mean())

    def curva_n_arboles(self, X, y, pasos):
        """Puntuación en (X, y) y OOB al usar solo los primeros k árboles, para k en pasos."""
        y_int = self._y_a_interno(np.asarray(y))
        salidas = [self._salida_arbol(a, np.asarray(X, dtype=float)) for a in self.arboles_]
        acum = np.cumsum(salidas, axis=0)
        filas = []
        for k in pasos:
            test = self._puntuar_salida(acum[k - 1] / k, y_int)
            try:
                oob = self.puntuacion_oob(k)[0] if self.bootstrap else None
            except ValueError:
                oob = None
            filas.append((k, test, oob))
        return filas

    def puntuar(self, X, y):
        return self._puntuar_salida(self._media_salidas(X), self._y_a_interno(np.asarray(y)))


class BosqueClasificacion(_BosqueBase):
    """Random forest de clasificación (o bagging con max_caracteristicas=None).

    La predicción es el "voto suave": la media de las probabilidades de los
    árboles (igual que scikit-learn), y gana la clase con mayor media.
    """
    ArbolClase = ArbolClasificacion

    def _preparar_y(self, y):
        self.clases_, y_idx = np.unique(y, return_inverse=True)
        return y_idx

    def _y_a_interno(self, y):
        idx = np.searchsorted(self.clases_, y)
        idx = np.clip(idx, 0, len(self.clases_) - 1)
        # una etiqueta que no estaba en entrenamiento cuenta como fallo (índice -1)
        return np.where(self.clases_[idx] == y, idx, -1)

    def _salida_arbol(self, arbol, X):
        """Probabilidades del árbol colocadas en las columnas de TODAS las clases.

        Una muestra bootstrap puede no tener alguna clase; ese árbol le da 0.
        """
        proba = np.zeros((len(X), len(self.clases_)))
        proba[:, arbol.clases_] = arbol.predecir_proba(X)
        return proba

    def _puntuar_salida(self, proba, y_idx):
        return float(np.mean(np.argmax(proba, axis=1) == y_idx))

    def predecir_proba(self, X, n_arboles=None):
        return self._media_salidas(X, n_arboles)

    def predecir(self, X, n_arboles=None):
        proba = self.predecir_proba(X, n_arboles)       # comprueba que está entrenado
        return self.clases_[np.argmax(proba, axis=1)]

    def votos(self, x):
        """Cuántos árboles votan cada clase para un ejemplo (voto duro)."""
        self._comprobar()
        x = np.asarray(x, dtype=float).reshape(1, -1)
        elegidas = [int(np.argmax(self._salida_arbol(a, x)[0])) for a in self.arboles_]
        return np.bincount(elegidas, minlength=len(self.clases_))


class BosqueRegresion(_BosqueBase):
    """Random forest de regresión: la predicción es la media de los árboles.

    Por defecto prueba 1/3 de las características en cada nodo (la recomendación
    original de Breiman para regresión).
    """
    ArbolClase = ArbolRegresion

    def __init__(self, n_arboles=100, max_caracteristicas=1 / 3, **kwargs):
        super().__init__(n_arboles, max_caracteristicas, **kwargs)

    def _preparar_y(self, y):
        return np.asarray(y, dtype=float)

    def _y_a_interno(self, y):
        return np.asarray(y, dtype=float)

    def _salida_arbol(self, arbol, X):
        return arbol.predecir(X)

    def _puntuar_salida(self, pred, y):
        return r2(y, pred)

    def predecir(self, X, n_arboles=None):
        return self._media_salidas(X, n_arboles)

    def dispersion(self, X):
        """Desviación típica entre árboles: cuánto discrepan (una medida de duda)."""
        self._comprobar()
        X = np.asarray(X, dtype=float).reshape(-1, self.n_caracteristicas_)
        return np.std([a.predecir(X) for a in self.arboles_], axis=0)


def importancia_permutacion(modelo, X, y, n_repeticiones=5, semilla=0):
    """Importancia por permutación: cuánto empeora la puntuación al desordenar
    una columna (se rompe su relación con y pero se mantiene su distribución).

    Se mide sobre datos que el modelo no ha visto (test), así que no premia a
    las variables que solo sirven para memorizar. Funciona con cualquier modelo
    que tenga `puntuar(X, y)`. Devuelve (medias, desviaciones) por característica.
    """
    X = np.asarray(X, dtype=float)
    rng = np.random.default_rng(semilla)
    base = modelo.puntuar(X, y)
    caidas = np.zeros((X.shape[1], n_repeticiones))
    for j in range(X.shape[1]):
        for r in range(n_repeticiones):
            Xp = X.copy()
            Xp[:, j] = rng.permutation(Xp[:, j])
            caidas[j, r] = base - modelo.puntuar(Xp, y)
    return caidas.mean(axis=1), caidas.std(axis=1)


def comparar_modelos(fabricas, cargar_datos, dividir, semillas, proporcion_test=0.25):
    """Entrena varios modelos con varias semillas (particiones distintas).

    fabricas: dict nombre → función(semilla) que devuelve un modelo sin entrenar.
    Devuelve dict nombre → array de puntuaciones en test (una por semilla).
    """
    resultados = {nombre: [] for nombre in fabricas}
    for s in semillas:
        datos = cargar_datos(s)
        Xtr, Xte, ytr, yte = dividir(datos.X, datos.y, proporcion_test, s)
        for nombre, fabrica in fabricas.items():
            resultados[nombre].append(fabrica(s).entrenar(Xtr, ytr).puntuar(Xte, yte))
    return {k: np.array(v) for k, v in resultados.items()}
