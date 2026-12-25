"""Suavizado "de verdad": combinar n-gramas de varios tamaños.

La idea común: cuando el contexto largo no sabe nada (o sabe poco), se pregunta al contexto
más corto, que tiene muchos más ejemplos. Cuatro maneras de hacerlo:

- Interpolado (Jelinek-Mercer): mezcla fija de todos los órdenes,
      P(w | a b) = λ3·P(w | a b) + λ2·P(w | b) + λ1·P(w) + λ0·uniforme
  con los pesos λ aprendidos en validación con el algoritmo EM.
- Backoff (estilo Katz, con descuento absoluto): si el trigrama se ha visto se usa su
  cuenta (con un pequeño descuento D); si no, se "retrocede" al bigrama, repartiendo solo
  la probabilidad descontada entre las palabras no vistas.
- Descuento absoluto interpolado: a cada cuenta se le resta D y lo quitado se reparte
  siempre según el orden inferior.
- Kneser-Ney interpolado: igual que el anterior, pero los órdenes inferiores no cuentan
  "cuántas veces sale la palabra" sino "detrás de cuántas palabras distintas sale"
  (cuentas de continuación). Es el mejor suavizado clásico de n-gramas.

Todos los modelos se entrenan contando solo los n-gramas del orden mayor: las cuentas de
los órdenes menores se deducen de ellas (así guardar y cargar es sencillo).
"""

import math
from collections import Counter, defaultdict

import numpy as np

from .ngramas import INICIO, NGramas


class _VariosOrdenes(NGramas):
    """Base: cuentas de todos los órdenes 1..n a partir de las del orden n."""

    nombre = "?"

    def __init__(self, n=3, minimo=1):
        if n < 1:
            raise ValueError("n tiene que ser al menos 1")
        self.n, self.minimo, self.suavizado, self.k = n, minimo, self.nombre, 0.0

    def __repr__(self):
        return f"{type(self).__name__}(n={self.n})"

    def _preparar(self):
        super()._preparar()
        self.V = len(self.vocab)
        # crudas[m][contexto de m-1 símbolos] = Counter(siguiente → veces)
        self.crudas = {self.n: self.cuentas}
        for m in range(self.n - 1, 0, -1):
            orden = defaultdict(Counter)
            for contexto, siguientes in self.cuentas.items():
                orden[contexto[self.n - m:]].update(siguientes)
            self.crudas[m] = orden
        self.tot_crudas = {m: {c: sum(v.values()) for c, v in orden.items()}
                           for m, orden in self.crudas.items()}

    def _indices(self, siguientes):
        """Counter de símbolos → (array de índices, array de cuentas)."""
        idx = np.fromiter((self.vocab.indice[s] for s in siguientes), dtype=int,
                          count=len(siguientes))
        return idx, np.fromiter(siguientes.values(), dtype=float, count=len(siguientes))

    def prob(self, simbolo, contexto):
        if simbolo not in self.vocab:
            simbolo = self.vocab.simbolos[self.vocab.desconocido]
        return self._p(simbolo, tuple(contexto), self.n)

    def distribucion(self, contexto):
        return self._dist(tuple(contexto), self.n)


def _descuento(cuentas_por_contexto):
    """D = n1 / (n1 + 2·n2), con n1 y n2 = cuántos n-gramas salen 1 y 2 veces.

    Es la estimación de Ney et al. (1994): si hay muchos n-gramas vistos una sola vez, el
    modelo se fía poco de las cuentas pequeñas y descuenta más.
    """
    veces = Counter(c for siguientes in cuentas_por_contexto.values()
                    for c in siguientes.values())
    n1, n2 = veces[1], veces[2]
    if n1 == 0 or n2 == 0:
        return 0.75  # valor típico cuando no hay datos para estimarlo
    return min(max(n1 / (n1 + 2 * n2), 0.05), 0.95)


class Interpolado(_VariosOrdenes):
    """Mezcla lineal de todos los órdenes con pesos λ aprendidos por EM en validación.

    Componente m (m = 1..n): la estimación de máxima verosimilitud con m-1 palabras de
    contexto, o la del orden inferior si ese contexto no se vio nunca. Componente 0: la
    distribución uniforme, para que nada valga 0.
    """

    nombre = "interpolado"

    def __init__(self, n=3, lambdas=None, minimo=1):
        super().__init__(n, minimo)
        self.lambdas = None if lambdas is None else np.asarray(lambdas, dtype=float)

    def entrenar(self, frases, val=None, iteraciones=100):
        super().entrenar(frases)
        if self.lambdas is None:
            if val is not None:
                self.ajustar_lambdas(val, iteraciones)
            else:  # sin validación: más peso a los órdenes altos
                pesos = np.arange(1, self.n + 2, dtype=float)
                self.lambdas = pesos / pesos.sum()
        return self

    def _componentes(self, simbolo, contexto):
        """[P_0, P_1, ..., P_n] para un símbolo tras un contexto de n-1 símbolos."""
        comp = [1 / self.V]
        for m in range(1, self.n + 1):
            ctx = contexto[self.n - m:]
            siguientes = self.crudas[m].get(ctx)
            if siguientes:
                comp.append(siguientes[simbolo] / self.tot_crudas[m][ctx])
            else:
                comp.append(comp[-1])
        return comp

    def ajustar_lambdas(self, frases, iteraciones=100, tolerancia=1e-7):
        """Algoritmo EM: ¿qué componente "explica" mejor cada palabra de validación?

        Paso E: para cada palabra, la responsabilidad de cada componente es su parte de la
        probabilidad mezclada. Paso M: cada λ pasa a ser la responsabilidad media. Cada
        vuelta la verosimilitud en validación sube (o se queda igual).
        """
        filas = []
        for frase in frases:
            simbolos = self._rellenar(frase)
            for i in range(self.n - 1, len(simbolos)):
                filas.append(self._componentes(simbolos[i], tuple(simbolos[i - self.n + 1:i])))
        P = np.array(filas)
        lam = np.full(self.n + 1, 1 / (self.n + 1))
        self.historial_em = []
        for _ in range(iteraciones):
            mezcla = P @ lam
            self.historial_em.append(float(np.log(mezcla).mean()))
            nueva = (P * lam / mezcla[:, None]).mean(axis=0)
            cambio = np.abs(nueva - lam).max()
            lam = nueva
            if cambio < tolerancia:
                break
        self.lambdas = lam
        return lam

    def _p(self, simbolo, contexto, m):
        return float(np.dot(self.lambdas, self._componentes(simbolo, contexto)))

    def _dist(self, contexto, m):
        actual = np.full(self.V, 1 / self.V)
        p = self.lambdas[0] * actual
        for orden in range(1, self.n + 1):
            ctx = contexto[self.n - orden:]
            siguientes = self.crudas[orden].get(ctx)
            if siguientes:
                idx, c = self._indices(siguientes)
                actual = np.zeros(self.V)
                actual[idx] = c / c.sum()
            p = p + self.lambdas[orden] * actual
        return p / p.sum()


class Backoff(_VariosOrdenes):
    """Backoff con descuento absoluto (al estilo de Katz).

    Si (contexto, w) se ha visto:  P = (c - D) / c(contexto)
    Si no:                         P = α(contexto) · P_inferior(w) / (suma de P_inferior
                                       de las palabras NO vistas tras ese contexto)
    con α = D · (palabras distintas vistas) / c(contexto): justo lo que se ha descontado.
    """

    nombre = "backoff"

    def _preparar(self):
        super()._preparar()
        self.D = {m: _descuento(self.crudas[m]) for m in self.crudas}
        self._normalizador = {}

    def _alfa_y_resto(self, ctx, m):
        """(α, 1 - suma de P_inferior de lo visto), guardado en caché por contexto."""
        clave = (m, ctx)
        if clave not in self._normalizador:
            siguientes = self.crudas[m][ctx]
            total = self.tot_crudas[m][ctx]
            alfa = self.D[m] * len(siguientes) / total
            visto = sum(self._p(s, ctx[1:], m - 1) for s in siguientes)
            self._normalizador[clave] = (alfa, max(1.0 - visto, 1e-12))
        return self._normalizador[clave]

    def _p(self, simbolo, ctx, m):
        if m == 0:
            return 1 / self.V
        siguientes = self.crudas[m].get(ctx)
        if not siguientes:
            return self._p(simbolo, ctx[1:], m - 1)
        c = siguientes[simbolo]
        if c > 0:
            return (c - self.D[m]) / self.tot_crudas[m][ctx]
        alfa, resto = self._alfa_y_resto(ctx, m)
        return alfa * self._p(simbolo, ctx[1:], m - 1) / resto

    def _dist(self, ctx, m):
        if m == 0:
            return np.full(self.V, 1 / self.V)
        inferior = self._dist(ctx[1:], m - 1)
        siguientes = self.crudas[m].get(ctx)
        if not siguientes:
            return inferior
        idx, c = self._indices(siguientes)
        total = c.sum()
        visto = np.zeros(self.V, dtype=bool)
        visto[idx] = True
        p = np.zeros(self.V)
        p[idx] = (c - self.D[m]) / total
        resto = inferior[~visto].sum()
        if resto > 0:
            p[~visto] = self.D[m] * len(idx) / total * inferior[~visto] / resto
        return p / p.sum()


class DescuentoAbsoluto(_VariosOrdenes):
    """Interpolación con descuento absoluto. Kneser-Ney hereda de aquí y solo cambia
    qué cuentas se usan en los órdenes inferiores.

        P(w | ctx) = max(c(ctx w) - D, 0) / c(ctx)  +  γ(ctx) · P_inferior(w)
        γ(ctx) = D · (palabras distintas tras ctx) / c(ctx)
    """

    nombre = "absoluto"

    def _cuentas_orden(self, m):
        return self.crudas[m]

    def _preparar(self):
        super()._preparar()
        self.usadas = {m: self._cuentas_orden(m) for m in range(1, self.n + 1)}
        self.tot_usadas = {m: {c: sum(v.values()) for c, v in orden.items()}
                           for m, orden in self.usadas.items()}
        self.D = {m: _descuento(self.usadas[m]) for m in self.usadas}

    def _p(self, simbolo, ctx, m):
        if m == 0:
            return 1 / self.V
        inferior = self._p(simbolo, ctx[1:], m - 1)
        siguientes = self.usadas[m].get(ctx)
        if not siguientes:
            return inferior
        total, D = self.tot_usadas[m][ctx], self.D[m]
        return max(siguientes[simbolo] - D, 0) / total + D * len(siguientes) / total * inferior

    def _dist(self, ctx, m):
        if m == 0:
            return np.full(self.V, 1 / self.V)
        inferior = self._dist(ctx[1:], m - 1)
        siguientes = self.usadas[m].get(ctx)
        if not siguientes:
            return inferior
        idx, c = self._indices(siguientes)
        total, D = c.sum(), self.D[m]
        p = D * len(idx) / total * inferior
        p[idx] += np.maximum(c - D, 0) / total
        return p / p.sum()


class KneserNey(DescuentoAbsoluto):
    """Kneser-Ney interpolado.

    La intuición, con el ejemplo clásico: "Francisco" sale muchas veces, pero casi siempre
    detrás de "San". Como unigrama tiene mucha probabilidad, pero cuando el modelo tiene
    que recurrir al unigrama es precisamente porque el contexto NO era "San"... y ahí
    "Francisco" es rara. Kneser-Ney usa en los órdenes inferiores la cuenta de
    continuación: ¿detrás de cuántas palabras distintas aparece?

        N1+(• w) = número de palabras distintas x con c(x w) > 0

    Los n-gramas que empiezan por <s> no pueden tener nada delante, así que esos
    conservan sus cuentas normales (como hace KenLM).
    """

    nombre = "kn"

    def _cuentas_orden(self, m):
        if m == self.n:
            return self.crudas[m]
        continuacion = defaultdict(Counter)
        # Cada n-grama distinto de orden m+1 "x ctx w" suma 1 a la continuación de "ctx w"
        for ctx_largo, siguientes in self.crudas[m + 1].items():
            ctx = ctx_largo[1:]
            if ctx and ctx[0] == INICIO:
                continue  # se rellena abajo con las cuentas normales
            for simbolo in siguientes:
                continuacion[ctx][simbolo] += 1
        for ctx, siguientes in self.crudas[m].items():
            if ctx and ctx[0] == INICIO:
                continuacion[ctx] = Counter(siguientes)
        return continuacion


MODELOS = {"interpolado": Interpolado, "backoff": Backoff, "absoluto": DescuentoAbsoluto,
           "kn": KneserNey}


def entropia_cruzada_bits(modelo, frases):
    """log2 de la perplejidad: bits por símbolo que haría falta para comprimir el texto."""
    return math.log2(modelo.perplejidad(frases))
