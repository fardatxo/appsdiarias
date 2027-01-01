"""Análisis de componentes principales (PCA) desde cero con la SVD.

Idea: con muchos rasgos (64 píxeles, 13 análisis químicos), buscar unas pocas
DIRECCIONES que resuman casi toda la variación de los datos.

- La 1ª componente es la dirección en la que los datos (centrados) varían más.
- La 2ª es la de mayor varianza entre las perpendiculares a la 1ª, y así sucesivamente.

Cómo se calcula: se centra X (se resta la media de cada rasgo) y se hace la
descomposición en valores singulares Xc = U · S · Vᵀ.
  - Las filas de Vᵀ son las componentes (direcciones, vectores de longitud 1).
  - La varianza a lo largo de la componente i es S_i² / (n - 1).
  - Proyectar = Xc · Vᵀ[:q]ᵀ  (las coordenadas de cada punto en las q primeras direcciones).
  - Reconstruir = proyección · Vᵀ[:q] + media  (volver a los rasgos originales perdiendo
    lo que no cabe en q dimensiones).

Es equivalente a los vectores propios de la matriz de covarianza, pero la SVD es más
estable numéricamente y no necesita formar esa matriz.
"""

import numpy as np


class PCA:
    def __init__(self, n_componentes=None, blanquear=False):
        """n_componentes: int (cuántas quedarse), float entre 0 y 1 (las necesarias para
        explicar esa fracción de la varianza) o None (todas)."""
        if isinstance(n_componentes, float) and not 0 < n_componentes <= 1:
            raise ValueError("una fracción de varianza debe estar entre 0 y 1")
        if isinstance(n_componentes, int) and n_componentes < 1:
            raise ValueError("n_componentes debe ser al menos 1")
        self.n_componentes = n_componentes
        self.blanquear = blanquear

    def ajustar(self, X):
        X = np.asarray(X, dtype=float)
        n, d = X.shape
        if n < 2:
            raise ValueError("PCA necesita al menos 2 muestras")
        self.media_ = X.mean(axis=0)
        Xc = X - self.media_
        # full_matrices=False: solo min(n, d) componentes, que son todas las que hay.
        _, S, Vt = np.linalg.svd(Xc, full_matrices=False)
        # Convenio de signo (el mismo que scikit-learn): el signo de una dirección es
        # arbitrario, así que se elige el que hace positiva la entrada de mayor valor
        # absoluto de cada componente. Sin esto, dos librerías darían proyecciones "volteadas".
        signos = np.sign(Vt[np.arange(Vt.shape[0]), np.abs(Vt).argmax(axis=1)])
        signos[signos == 0] = 1
        Vt = Vt * signos[:, None]
        varianza = S ** 2 / (n - 1)
        total = varianza.sum()
        ratio_todas = varianza / total if total > 0 else np.zeros_like(varianza)
        q = self._cuantas(ratio_todas, len(S))
        self.componentes_ = Vt[:q]
        self.valores_singulares_ = S[:q]
        self.varianza_ = varianza[:q]
        self.ratio_varianza_ = ratio_todas[:q]
        self.ratio_todas_ = ratio_todas  # útil para dibujar la curva completa
        return self

    def _cuantas(self, ratio, maximo):
        q = self.n_componentes
        if q is None:
            return maximo
        if isinstance(q, float):
            # La primera q cuya varianza acumulada llega a la fracción pedida.
            acumulada = np.cumsum(ratio)
            return int(min(np.searchsorted(acumulada, q - 1e-12) + 1, maximo))
        if q > maximo:
            raise ValueError(f"se piden {q} componentes y solo hay {maximo}")
        return q

    @property
    def n_componentes_(self):
        return len(self.componentes_)

    def transformar(self, X):
        Z = (np.asarray(X, dtype=float) - self.media_) @ self.componentes_.T
        if self.blanquear:
            # Blanqueo: cada componente pasa a tener varianza 1 (y siguen sin correlación).
            Z = Z / np.sqrt(np.where(self.varianza_ > 0, self.varianza_, 1.0))
        return Z

    def ajustar_transformar(self, X):
        return self.ajustar(X).transformar(X)

    def reconstruir(self, Z):
        """De las coordenadas en q componentes a los rasgos originales."""
        Z = np.asarray(Z, dtype=float)
        if self.blanquear:
            Z = Z * np.sqrt(self.varianza_)
        return Z @ self.componentes_ + self.media_


def error_reconstruccion(X, X_rec):
    """Error cuadrático medio por rasgo entre los datos y su reconstrucción."""
    return float(((np.asarray(X) - np.asarray(X_rec)) ** 2).mean())


def curva_reconstruccion(X, qs):
    """Error de reconstrucción y varianza explicada acumulada para cada nº de componentes.
    Una sola SVD sirve para todas las q (las componentes son las mismas, solo se cortan)."""
    completa = PCA().ajustar(X)
    Xc = X - completa.media_
    filas = []
    for q in qs:
        V = completa.componentes_[:q]
        rec = (Xc @ V.T) @ V + completa.media_
        filas.append({"q": q, "error": error_reconstruccion(X, rec),
                      "varianza": float(completa.ratio_todas_[:q].sum())})
    return filas


def componentes_para(X, fraccion):
    """Cuántas componentes hacen falta para explicar `fraccion` de la varianza."""
    return PCA(float(fraccion)).ajustar(X).n_componentes_
