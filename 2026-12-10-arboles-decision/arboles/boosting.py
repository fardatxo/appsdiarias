"""Ensembles por boosting: gradient boosting y AdaBoost, hechos a mano.

Bagging/random forest entrena muchos árboles GRANDES en paralelo y los promedia
(reduce la varianza). Boosting hace lo contrario: entrena árboles PEQUEÑOS uno
detrás de otro, y cada uno se fija en lo que los anteriores hacen mal (reduce el
sesgo). Ningún árbol es bueno por sí solo; la suma sí.

Gradient boosting (regresión, error cuadrático):
    F0(x) = media de y
    para m = 1..M:
        r = y - F(x)                 ← residuos: lo que aún falta por explicar
        h = árbol pequeño ajustado a r
        F(x) = F(x) + tasa · h(x)    ← un pasito en esa dirección
Los residuos son el gradiente (con signo menos) del error cuadrático, de ahí el
nombre: es descenso por gradiente, pero en el espacio de funciones.

Gradient boosting (clasificación binaria, log-loss):
    F(x) es una puntuación (log-odds) y p = sigmoide(F). El gradiente de la
    log-loss es y - p, así que cada árbol se ajusta a y - p. El valor de cada
    hoja se recalcula con un paso de Newton: Σ(y - p) / Σ p(1 - p).

AdaBoost (SAMME, multiclase) con tocones (árboles de profundidad 1):
    todos los ejemplos empiezan con el mismo peso; tras cada tocón, los que ha
    fallado pesan más, así el siguiente tocón se concentra en ellos. Cada tocón
    vota con fuerza alfa = log((1 - err) / err) + log(K - 1).
"""

import numpy as np

from .arbol import ArbolRegresion
from .metricas import r2


def sigmoide(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -35, 35)))


def log_loss(y01, p):
    """Pérdida logarítmica media (entropía cruzada binaria)."""
    p = np.clip(p, 1e-12, 1 - 1e-12)
    return float(-np.mean(y01 * np.log(p) + (1 - y01) * np.log(1 - p)))


def hojas_de(arbol, X):
    """Índice (en el orden de `_nodos`) de la hoja a la que llega cada fila de X."""
    hoja, carac, umbral, izq, der, _ = arbol._aplanar()
    pos = np.zeros(len(X), dtype=int)
    filas = np.arange(len(X))
    activos = ~hoja[pos]
    while activos.any():
        p = pos[activos]
        va_izq = X[filas[activos], carac[p]] <= umbral[p]
        pos[activos] = np.where(va_izq, izq[p], der[p])
        activos = ~hoja[pos]
    return pos


# ---------------------------------------------------------------------------
# Gradient boosting
# ---------------------------------------------------------------------------
class _GradientBoostingBase:
    def __init__(self, n_iteraciones=100, tasa=0.1, profundidad_max=3, min_muestras_hoja=1,
                 submuestra=1.0, validacion=0.0, paciencia=10, semilla=0):
        if n_iteraciones < 1:
            raise ValueError("n_iteraciones debe ser >= 1")
        if not 0 < tasa <= 1:
            raise ValueError("la tasa de aprendizaje debe estar en (0, 1]")
        if not 0 < submuestra <= 1:
            raise ValueError("submuestra debe estar en (0, 1]")
        if not 0 <= validacion < 1 or paciencia < 1:
            raise ValueError("validacion debe estar en [0, 1) y paciencia ser >= 1")
        self.validacion = validacion
        self.paciencia = paciencia
        self.n_iteraciones = n_iteraciones
        self.tasa = tasa
        self.profundidad_max = profundidad_max
        self.min_muestras_hoja = min_muestras_hoja
        self.submuestra = submuestra
        self.semilla = semilla
        self.arboles_ = []
        self.inicial_ = None
        self.perdidas_ = []           # pérdida en entrenamiento tras cada iteración
        self.curva_validacion_ = []   # pérdida en validación (si hay parada temprana)

    def _comprobar(self, X):
        if not self.arboles_:
            raise RuntimeError("el modelo no está entrenado: llama antes a entrenar()")
        X = np.asarray(X, dtype=float)
        if X.ndim == 1:
            X = X.reshape(1, -1)
        if X.shape[1] != self.n_caracteristicas_:
            raise ValueError(f"se esperaban {self.n_caracteristicas_} características, "
                             f"llegaron {X.shape[1]}")
        return X

    def entrenar(self, X, y):
        X = np.asarray(X, dtype=float)
        if X.ndim != 2 or len(X) != len(y) or len(X) == 0:
            raise ValueError("X debe ser una matriz (n, d) y y un vector de n valores")
        y = self._preparar_y(np.asarray(y))
        self.n_caracteristicas_ = X.shape[1]
        rng = np.random.default_rng(self.semilla)
        # parada temprana: se aparta una parte del entrenamiento para validar
        Xval = yval = None
        if self.validacion > 0:
            perm = rng.permutation(len(X))
            n_val = max(1, int(round(self.validacion * len(X))))
            if len(X) - n_val < 2:
                raise ValueError("quedan muy pocos ejemplos tras apartar la validación")
            Xval, yval = X[perm[:n_val]], y[perm[:n_val]]
            X, y = X[perm[n_val:]], y[perm[n_val:]]
        n = len(X)
        self.inicial_ = self._valor_inicial(y)
        F = np.full(n, self.inicial_)
        if Xval is not None:
            Fval = np.full(len(Xval), self.inicial_)
        self.arboles_, self.perdidas_, self.curva_validacion_ = [], [], []
        self.mejor_iteracion_ = None
        for _ in range(self.n_iteraciones):
            residuo = self._gradiente(y, F)
            # gradient boosting estocástico: cada árbol ve solo una fracción de los datos
            if self.submuestra < 1:
                idx = rng.choice(n, size=max(2, int(round(self.submuestra * n))), replace=False)
            else:
                idx = np.arange(n)
            arbol = ArbolRegresion(profundidad_max=self.profundidad_max,
                                   min_muestras_hoja=self.min_muestras_hoja)
            arbol.entrenar(X[idx], residuo[idx])
            self._ajustar_hojas(arbol, X[idx], y[idx], F[idx])
            F += self.tasa * arbol.predecir(X)
            self.arboles_.append(arbol)
            self.perdidas_.append(self._perdida(y, F))
            if Xval is not None:
                Fval += self.tasa * arbol.predecir(Xval)
                # se vigila la PÉRDIDA (suave), no la exactitud (va a saltos y empata mucho)
                self.curva_validacion_.append(self._perdida(yval, Fval))
                mejor = int(np.argmin(self.curva_validacion_))
                if len(self.curva_validacion_) - 1 - mejor >= self.paciencia:
                    break                # lleva `paciencia` iteraciones sin mejorar
        if Xval is not None:
            # nos quedamos con los árboles hasta la mejor iteración en validación
            self.mejor_iteracion_ = int(np.argmin(self.curva_validacion_)) + 1
            self.arboles_ = self.arboles_[: self.mejor_iteracion_]
            self.perdidas_ = self.perdidas_[: self.mejor_iteracion_]
        imp = np.mean([a.importancias_ for a in self.arboles_], axis=0)
        self.importancias_ = imp / imp.sum() if imp.sum() > 0 else imp
        return self

    def _ajustar_hojas(self, arbol, X, y, F):
        """Por defecto la hoja ya es la media del residuo (lo correcto con MSE)."""

    def puntuacion_cruda(self, X, n_iteraciones=None):
        """F(x): la suma inicial + tasa · (salida de cada árbol)."""
        X = self._comprobar(X)
        arboles = self.arboles_[: n_iteraciones or len(self.arboles_)]
        return self.inicial_ + self.tasa * sum(a.predecir(X) for a in arboles)

    def puntuaciones_por_etapa(self, X):
        """Array (iteraciones, n) con F(x) tras cada iteración (para las curvas)."""
        X = self._comprobar(X)
        pasos = np.array([a.predecir(X) for a in self.arboles_])
        return self.inicial_ + self.tasa * np.cumsum(pasos, axis=0)

    def curva_iteraciones(self, X, y):
        """Puntuación (exactitud o R²) en (X, y) tras cada iteración."""
        y_int = self._y_a_interno(np.asarray(y))
        return np.array([self._puntuar_cruda(F, y_int) for F in self.puntuaciones_por_etapa(X)])

    def puntuar(self, X, y):
        return self._puntuar_cruda(self.puntuacion_cruda(X), self._y_a_interno(np.asarray(y)))


class GradientBoostingRegresion(_GradientBoostingBase):
    """Gradient boosting con error cuadrático. `puntuar` devuelve R²."""

    def _preparar_y(self, y):
        y = np.asarray(y, dtype=float)
        if not np.isfinite(y).all():
            raise ValueError("y contiene NaN o infinitos")
        return y

    def _y_a_interno(self, y):
        return np.asarray(y, dtype=float)

    def _valor_inicial(self, y):
        return float(y.mean())

    def _gradiente(self, y, F):
        return y - F

    def _perdida(self, y, F):
        return float(np.mean((y - F) ** 2))

    def _puntuar_cruda(self, F, y):
        return r2(y, F)

    def predecir(self, X, n_iteraciones=None):
        return self.puntuacion_cruda(X, n_iteraciones)


class GradientBoostingClasificacion(_GradientBoostingBase):
    """Gradient boosting para clasificación BINARIA con log-loss.

    `predecir_proba` devuelve dos columnas (clase 0, clase 1) como scikit-learn.
    """

    def _preparar_y(self, y):
        self.clases_, y_idx = np.unique(y, return_inverse=True)
        if len(self.clases_) != 2:
            raise ValueError(f"gradient boosting aquí es solo binario y hay "
                             f"{len(self.clases_)} clases (usa adaboost o el bosque)")
        return y_idx.astype(float)

    def _y_a_interno(self, y):
        idx = np.clip(np.searchsorted(self.clases_, y), 0, 1)
        return np.where(self.clases_[idx] == y, idx, -1)

    def _valor_inicial(self, y):
        p = np.clip(y.mean(), 1e-6, 1 - 1e-6)
        return float(np.log(p / (1 - p)))            # log-odds de la clase 1

    def _gradiente(self, y, F):
        return y - sigmoide(F)

    def _ajustar_hojas(self, arbol, X, y, F):
        """Paso de Newton en cada hoja: Σ(y - p) / Σ p(1 - p)."""
        p = sigmoide(F)
        num, den = y - p, p * (1 - p)
        nodos = list(arbol._nodos())
        pos = hojas_de(arbol, X)
        for h in np.unique(pos):
            m = pos == h
            nodos[h].valor = float(num[m].sum() / max(den[m].sum(), 1e-12))

    def _perdida(self, y, F):
        return log_loss(y, sigmoide(F))

    def _puntuar_cruda(self, F, y_idx):
        return float(np.mean((F > 0).astype(int) == y_idx))

    def predecir_proba(self, X, n_iteraciones=None):
        p1 = sigmoide(self.puntuacion_cruda(X, n_iteraciones))
        return np.column_stack([1 - p1, p1])

    def predecir(self, X, n_iteraciones=None):
        return self.clases_[(self.puntuacion_cruda(X, n_iteraciones) > 0).astype(int)]


# ---------------------------------------------------------------------------
# AdaBoost
# ---------------------------------------------------------------------------
class Tocon:
    """Árbol de profundidad 1 que minimiza el error PONDERADO (para AdaBoost).

    Para cada característica se ordenan los valores y se acumulan los pesos de
    cada clase con cumsum: el error de cada lado es el peso que no es de su
    clase mayoritaria. Todo vectorizado, igual que el árbol grande.
    """

    def entrenar(self, X, y_idx, pesos, n_clases):
        W = np.zeros((len(X), n_clases))
        W[np.arange(len(X)), y_idx] = pesos
        total = W.sum(axis=0)
        # por defecto: sin corte, se predice la clase de más peso
        self.caracteristica, self.umbral = None, None
        self.clase_izq = self.clase_der = int(np.argmax(total))
        mejor = total.sum() - total.max()
        for j in range(X.shape[1]):
            orden = np.argsort(X[:, j], kind="stable")
            xs = X[orden, j]
            izq = np.cumsum(W[orden], axis=0)[:-1]
            der = total - izq
            err = (izq.sum(1) - izq.max(1)) + (der.sum(1) - der.max(1))
            err[xs[1:] <= xs[:-1]] = np.inf                 # no se corta entre iguales
            i = int(np.argmin(err))
            if err[i] < mejor - 1e-12:
                mejor = err[i]
                self.caracteristica, self.umbral = j, (xs[i] + xs[i + 1]) / 2
                self.clase_izq, self.clase_der = int(np.argmax(izq[i])), int(np.argmax(der[i]))
        return self

    def predecir(self, X):
        if self.caracteristica is None:
            return np.full(len(X), self.clase_izq)
        return np.where(X[:, self.caracteristica] <= self.umbral, self.clase_izq, self.clase_der)

    def texto(self, nombres=None, clases=None):
        if self.caracteristica is None:
            return f"siempre {clases[self.clase_izq] if clases else self.clase_izq}"
        n = nombres[self.caracteristica] if nombres else f"x[{self.caracteristica}]"
        ci = clases[self.clase_izq] if clases else self.clase_izq
        cd = clases[self.clase_der] if clases else self.clase_der
        return f"¿{n} <= {self.umbral:.3g}? sí → {ci}, no → {cd}"


class AdaBoost:
    """AdaBoost multiclase (algoritmo SAMME) con tocones.

    Atributos tras entrenar: `tocones_`, `alfas_` (fuerza de cada voto),
    `errores_` (error ponderado de cada tocón) y `pesos_` (peso final de cada
    ejemplo de entrenamiento: los "difíciles" acaban pesando mucho).
    """

    def __init__(self, n_iteraciones=100, tasa=1.0):
        if n_iteraciones < 1:
            raise ValueError("n_iteraciones debe ser >= 1")
        if not 0 < tasa <= 2:
            raise ValueError("la tasa de aprendizaje debe estar en (0, 2]")
        self.n_iteraciones = n_iteraciones
        self.tasa = tasa
        self.tocones_, self.alfas_, self.errores_ = [], [], []

    def entrenar(self, X, y):
        X = np.asarray(X, dtype=float)
        if X.ndim != 2 or len(X) != len(y) or len(X) == 0:
            raise ValueError("X debe ser una matriz (n, d) y y un vector de n etiquetas")
        self.clases_, y_idx = np.unique(np.asarray(y), return_inverse=True)
        K = len(self.clases_)
        if K < 2:
            raise ValueError("hacen falta al menos 2 clases")
        self.n_caracteristicas_ = X.shape[1]
        n = len(X)
        w = np.full(n, 1.0 / n)
        self.tocones_, self.alfas_, self.errores_ = [], [], []
        for _ in range(self.n_iteraciones):
            tocon = Tocon().entrenar(X, y_idx, w, K)
            fallo = tocon.predecir(X) != y_idx
            err = float(np.sum(w[fallo]) / np.sum(w))
            if err >= 1 - 1 / K:
                break                       # no mejora al azar: parar
            err_c = max(err, 1e-10)
            alfa = self.tasa * (np.log((1 - err_c) / err_c) + np.log(K - 1))
            self.tocones_.append(tocon)
            self.alfas_.append(float(alfa))
            self.errores_.append(err)
            if err == 0:
                break                       # clasifica todo bien: no hay nada que corregir
            w = w * np.exp(alfa * fallo)    # los fallados pesan más
            w /= w.sum()
        if not self.tocones_:
            raise ValueError("ningún tocón mejora al azar con estos datos")
        self.pesos_ = w
        imp = np.zeros(X.shape[1])
        for t, a in zip(self.tocones_, self.alfas_):
            if t.caracteristica is not None:
                imp[t.caracteristica] += a
        self.importancias_ = imp / imp.sum() if imp.sum() > 0 else imp
        return self

    def _comprobar(self, X):
        if not self.tocones_:
            raise RuntimeError("el modelo no está entrenado: llama antes a entrenar()")
        X = np.asarray(X, dtype=float)
        if X.ndim == 1:
            X = X.reshape(1, -1)
        if X.shape[1] != self.n_caracteristicas_:
            raise ValueError(f"se esperaban {self.n_caracteristicas_} características, "
                             f"llegaron {X.shape[1]}")
        return X

    def votos(self, X, n_iteraciones=None):
        """Suma de alfas que recibe cada clase (matriz n × K)."""
        X = self._comprobar(X)
        V = np.zeros((len(X), len(self.clases_)))
        k = n_iteraciones or len(self.tocones_)
        for t, a in zip(self.tocones_[:k], self.alfas_[:k]):
            V[np.arange(len(X)), t.predecir(X)] += a
        return V

    def predecir_proba(self, X, n_iteraciones=None):
        """Fracción del voto ponderado que recibe cada clase (no es una probabilidad calibrada)."""
        V = self.votos(X, n_iteraciones)
        return V / V.sum(axis=1, keepdims=True)

    def predecir(self, X, n_iteraciones=None):
        V = self.votos(X, n_iteraciones)            # comprueba antes que está entrenado
        return self.clases_[np.argmax(V, axis=1)]

    def curva_iteraciones(self, X, y):
        """Exactitud en (X, y) tras cada iteración (votos acumulados)."""
        X = self._comprobar(X)
        y = np.asarray(y)
        V = np.zeros((len(X), len(self.clases_)))
        res = []
        for t, a in zip(self.tocones_, self.alfas_):
            V[np.arange(len(X)), t.predecir(X)] += a
            res.append(float(np.mean(self.clases_[np.argmax(V, axis=1)] == y)))
        return np.array(res)

    def puntuar(self, X, y):
        return float(np.mean(self.predecir(X) == np.asarray(y)))
