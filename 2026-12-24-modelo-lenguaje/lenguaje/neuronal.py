"""Modelo de lenguaje neuronal (estilo Bengio et al., 2003) hecho con numpy.

En vez de contar, se aprende una función:

    contexto (las c palabras anteriores)
      → cada palabra se cambia por su *embedding* (un vector de d números, aprendido)
      → se concatenan los c vectores
      → capa oculta: h = tanh(x·W1 + b1)
      → salida: una puntuación por palabra del vocabulario, z = h·W2 + b2
      → softmax: P(siguiente = w) = exp(z_w) / Σ exp(z)

Se entrena minimizando la entropía cruzada (−log de la probabilidad de la palabra que de
verdad viene después) con backpropagation y Adam en mini-lotes. La validación decide cuándo
parar (parada temprana) y se quedan los pesos de la mejor época.

La gran diferencia con los n-gramas: las palabras parecidas ("gato" y "perro") acaban con
embeddings parecidos, así que lo aprendido de una sirve para la otra. Y el número de
parámetros crece *linealmente* con el tamaño del contexto, no exponencialmente: se puede
mirar 8 palabras atrás sin que todo esté "sin ver".

La interfaz es la misma que la de los n-gramas (contexto_de, distribucion, prob,
perplejidad, siguientes), así que generar, el autocompletado y las métricas funcionan igual.
"""

import json
import math
from pathlib import Path

import numpy as np

from .ngramas import INICIO, Vocabulario

FORMATO = 1


class Adam:
    """Optimizador Adam: descenso por gradiente con momento y un paso adaptado a cada peso."""

    def __init__(self, params, lr=0.003, b1=0.9, b2=0.999, eps=1e-8):
        self.lr, self.b1, self.b2, self.eps = lr, b1, b2, eps
        self.m = {k: np.zeros_like(v) for k, v in params.items()}
        self.v = {k: np.zeros_like(v) for k, v in params.items()}
        self.t = 0

    def paso(self, params, grads):
        self.t += 1
        for k in params:
            self.m[k] = self.b1 * self.m[k] + (1 - self.b1) * grads[k]
            self.v[k] = self.b2 * self.v[k] + (1 - self.b2) * grads[k] ** 2
            m = self.m[k] / (1 - self.b1 ** self.t)   # corrección del sesgo inicial
            v = self.v[k] / (1 - self.b2 ** self.t)
            params[k] -= self.lr * m / (np.sqrt(v) + self.eps)


def softmax(z):
    z = z - z.max(axis=1, keepdims=True)   # restar el máximo no cambia nada y evita overflow
    e = np.exp(z)
    return e / e.sum(axis=1, keepdims=True)


class Neuronal:
    """Red con embeddings, una capa oculta tanh y softmax."""

    suavizado = "neuronal"

    def __init__(self, contexto=4, dim=16, oculta=64, lr=0.001, lote=128, epocas=30,
                 paciencia=3, l2=0.0, minimo=1, semilla=0):
        if contexto < 1:
            raise ValueError("El contexto tiene que ser de al menos 1 símbolo")
        if dim < 1 or oculta < 1:
            raise ValueError("dim y oculta tienen que ser positivos")
        self.c, self.dim, self.oculta = contexto, dim, oculta
        self.n = contexto + 1          # para que contexto_de funcione como en los n-gramas
        self.lr, self.lote, self.epocas, self.paciencia = lr, lote, epocas, paciencia
        self.l2, self.minimo, self.semilla = l2, minimo, semilla
        self.historial = []            # [(época, perplejidad train, perplejidad val)]

    def __repr__(self):
        return f"Neuronal(contexto={self.c}, d={self.dim}, oculta={self.oculta})"

    # --- Datos -----------------------------------------------------------------------------

    def _preparar_vocab(self, vocab):
        self.vocab = vocab
        # Entrada: lo que se puede predecir más <s> (que solo aparece como contexto)
        self.entrada = {s: i for i, s in enumerate(vocab.simbolos)}
        self.inicio = len(vocab.simbolos)
        self.entrada[INICIO] = self.inicio

    def _indices_contexto(self, contexto):
        return [self.entrada.get(s, self.vocab.desconocido) for s in contexto]

    def ejemplos(self, frases):
        """Todas las posiciones a predecir: X (contextos, N×c) e y (siguiente, N)."""
        X, y = [], []
        for frase in frases:
            idx = ([self.inicio] * self.c
                   + [self.vocab.indice[s] for s in self.vocab.normalizar(frase)]
                   + [self.vocab.fin])
            for i in range(self.c, len(idx)):
                X.append(idx[i - self.c:i])
                y.append(idx[i])
        return np.array(X, dtype=np.int64).reshape(-1, self.c), np.array(y, dtype=np.int64)

    # --- Red ---------------------------------------------------------------------------------

    def _iniciar(self, y):
        rng = np.random.default_rng(self.semilla)
        V, Ve, d, H = len(self.vocab), len(self.entrada), self.dim, self.oculta
        # Frecuencia de cada símbolo: el sesgo de salida empieza en log P(w), así la red
        # arranca sabiendo ya lo que sabe un unigrama y no pierde épocas en aprenderlo
        frec = np.bincount(y, minlength=V) + 0.1
        self.params = {
            "C": rng.normal(0, 0.1, (Ve, d)),
            "W1": rng.normal(0, 1 / math.sqrt(self.c * d), (self.c * d, H)),
            "b1": np.zeros(H),
            "W2": rng.normal(0, 1 / math.sqrt(H), (H, V)) * 0.1,
            "b2": np.log(frec / frec.sum()),
        }

    def _adelante(self, X):
        p = self.params
        x = p["C"][X].reshape(len(X), -1)          # (B, c·d): embeddings concatenados
        h = np.tanh(x @ p["W1"] + p["b1"])          # (B, H)
        z = h @ p["W2"] + p["b2"]                   # (B, V)
        return x, h, z

    def perdida_y_gradientes(self, X, y):
        """Entropía cruzada media del lote y su gradiente respecto a cada parámetro."""
        p = self.params
        x, h, z = self._adelante(X)
        prob = softmax(z)
        B = len(X)
        perdida = -np.log(prob[np.arange(B), y] + 1e-300).mean()
        # Hacia atrás (regla de la cadena, de la salida a la entrada)
        dz = prob
        dz[np.arange(B), y] -= 1                    # d(−log softmax)/dz = p − one_hot
        dz /= B
        g = {"W2": h.T @ dz, "b2": dz.sum(axis=0)}
        da = (dz @ p["W2"].T) * (1 - h ** 2)        # derivada de tanh
        g["W1"], g["b1"] = x.T @ da, da.sum(axis=0)
        dx = (da @ p["W1"].T).reshape(B, self.c, self.dim)
        g["C"] = np.zeros_like(p["C"])
        np.add.at(g["C"], X, dx)                    # cada embedding recibe lo de sus usos
        if self.l2:
            for k in ("W1", "W2"):
                perdida += 0.5 * self.l2 * float((p[k] ** 2).sum())
                g[k] += self.l2 * p[k]
        return float(perdida), g

    def _nll_media(self, X, y, bloque=4096):
        """−log P media sobre muchos ejemplos (por bloques para no gastar memoria)."""
        total = 0.0
        for i in range(0, len(X), bloque):
            _, _, z = self._adelante(X[i:i + bloque])
            z = z - z.max(axis=1, keepdims=True)
            logp = z - np.log(np.exp(z).sum(axis=1, keepdims=True))
            total -= logp[np.arange(len(z)), y[i:i + bloque]].sum()
        return total / len(X)

    # --- Entrenamiento ---------------------------------------------------------------------

    def entrenar(self, frases, val=None, informar=None):
        """Entrena con Adam en mini-lotes. Con `val`, para cuando deja de mejorar."""
        self._preparar_vocab(Vocabulario(frases, self.minimo))
        X, y = self.ejemplos(frases)
        if len(X) == 0:
            raise ValueError("No hay nada con lo que entrenar")
        Xv, yv = self.ejemplos(val) if val else (None, None)
        self._iniciar(y)
        opt = Adam(self.params, self.lr)
        rng = np.random.default_rng(self.semilla + 1)
        mejor, mejores_params, sin_mejorar = math.inf, None, 0
        self.historial = []
        for epoca in range(1, self.epocas + 1):
            orden = rng.permutation(len(X))
            for i in range(0, len(X), self.lote):
                lote = orden[i:i + self.lote]
                _, g = self.perdida_y_gradientes(X[lote], y[lote])
                opt.paso(self.params, g)
            pp_train = math.exp(self._nll_media(X, y))
            pp_val = math.exp(self._nll_media(Xv, yv)) if Xv is not None else None
            self.historial.append((epoca, pp_train, pp_val))
            if informar:
                informar(epoca, pp_train, pp_val)
            if pp_val is None:
                continue
            if pp_val < mejor - 1e-4:
                mejor, sin_mejorar = pp_val, 0
                mejores_params = {k: v.copy() for k, v in self.params.items()}
            else:
                sin_mejorar += 1
                if sin_mejorar >= self.paciencia:
                    break   # parada temprana: la validación ya no mejora
        if mejores_params is not None:
            self.params = mejores_params
            self.mejor_epoca = min(self.historial, key=lambda f: f[2])[0]
        else:
            self.mejor_epoca = len(self.historial)
        return self

    def n_parametros(self):
        return sum(v.size for v in self.params.values())

    # --- Interfaz de modelo de lenguaje (igual que NGramas) ----------------------------------

    def contexto_de(self, previos):
        previos = [INICIO] * self.c + self.vocab.normalizar(list(previos))
        return tuple(previos[-self.c:])

    def distribucion(self, contexto):
        X = np.array([self._indices_contexto(contexto)], dtype=np.int64)
        return softmax(self._adelante(X)[2])[0]

    def prob(self, simbolo, contexto):
        if simbolo not in self.vocab:
            simbolo = self.vocab.simbolos[self.vocab.desconocido]
        return float(self.distribucion(contexto)[self.vocab.indice[simbolo]])

    def logprob_frase(self, frase):
        X, y = self.ejemplos([frase])
        return -self._nll_media(X, y) * len(X), len(X)

    def perplejidad(self, frases):
        X, y = self.ejemplos(frases)
        if len(X) == 0:
            raise ValueError("No hay frases para evaluar")
        return math.exp(self._nll_media(X, y))

    def siguientes(self, previos, cuantos=5):
        p = self.distribucion(self.contexto_de(previos))
        mejores = np.argsort(-p, kind="stable")[:cuantos]
        return [(self.vocab.simbolos[i], float(p[i])) for i in mejores]

    # --- Embeddings --------------------------------------------------------------------------

    def embedding(self, simbolo):
        if simbolo not in self.entrada:
            raise ValueError(f"{simbolo!r} no está en el vocabulario")
        return self.params["C"][self.entrada[simbolo]]

    def vecinos(self, simbolo, cuantos=5):
        """Los símbolos con el embedding más parecido (similitud del coseno)."""
        C = self.params["C"]
        normas = np.linalg.norm(C, axis=1) + 1e-12
        sim = (C @ self.embedding(simbolo)) / (normas * normas[self.entrada[simbolo]])
        nombres = self.vocab.simbolos + [INICIO]
        orden = [i for i in np.argsort(-sim, kind="stable") if nombres[i] != simbolo]
        return [(nombres[i], float(sim[i])) for i in orden[:cuantos]]

    # --- Guardar y cargar (.npz) -------------------------------------------------------------

    def guardar(self, ruta, extra=None):
        ruta = Path(ruta)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        config = np.array([FORMATO, self.c, self.dim, self.oculta, self.minimo])
        np.savez_compressed(ruta, config=config, vocab=np.array(self.vocab.simbolos),
                            extra=np.array([json.dumps(extra or {})]), **self.params)
        return ruta


def cargar_neuronal(ruta):
    """Devuelve (modelo, extra) de un .npz guardado con Neuronal.guardar."""
    ruta = Path(ruta)
    if not ruta.is_file():
        raise ValueError(f"No existe el fichero de modelo: {ruta}")
    try:
        datos = np.load(ruta, allow_pickle=False)
        formato, c, dim, oculta, minimo = (int(x) for x in datos["config"])
        if formato != FORMATO:
            raise ValueError("Fichero de modelo con un formato que no se reconoce")
        modelo = Neuronal(c, dim, oculta, minimo=minimo)
        modelo._preparar_vocab(Vocabulario.desde_simbolos(datos["vocab"].tolist()))
        modelo.params = {k: datos[k].astype(float) for k in ("C", "W1", "b1", "W2", "b2")}
        extra = json.loads(str(datos["extra"][0]))
    except (KeyError, OSError, json.JSONDecodeError) as error:
        raise ValueError(f"Fichero de modelo incompleto o dañado ({error!r})") from None
    if modelo.params["C"].shape != (len(modelo.entrada), dim):
        raise ValueError("Fichero de modelo dañado: tamaños que no cuadran")
    return modelo, extra


def gradiente_numerico(modelo, X, y, clave, posiciones, h=1e-5):
    """Gradiente por diferencias finitas en unas pocas posiciones (para comprobar backprop)."""
    resultado = []
    for pos in posiciones:
        original = modelo.params[clave][pos]
        modelo.params[clave][pos] = original + h
        mas, _ = modelo.perdida_y_gradientes(X, y)
        modelo.params[clave][pos] = original - h
        menos, _ = modelo.perdida_y_gradientes(X, y)
        modelo.params[clave][pos] = original
        resultado.append((mas - menos) / (2 * h))
    return np.array(resultado)
