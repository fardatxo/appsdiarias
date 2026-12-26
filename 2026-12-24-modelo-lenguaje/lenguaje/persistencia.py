"""Guardar y cargar modelos de n-gramas en JSON (los neuronales van en .npz, ver neuronal.py).

Solo hace falta guardar el vocabulario, los parámetros y las cuentas del orden mayor: todo
lo demás (cuentas de órdenes menores, continuaciones, descuentos D) se vuelve a calcular
al cargar. Los pesos λ del interpolado sí se guardan, porque salen de la validación.
"""

import json
from collections import Counter, defaultdict
from pathlib import Path

from .ngramas import NGramas, Vocabulario
from .suavizado import MODELOS, Interpolado

FORMATO = 1


def a_dict(modelo):
    datos = {
        "formato": FORMATO,
        "suavizado": modelo.suavizado,
        "n": modelo.n,
        "minimo": modelo.minimo,
        "vocabulario": modelo.vocab.simbolos,
        # [[contexto], {siguiente: veces}], ordenado para que el fichero sea estable
        "cuentas": [[list(ctx), dict(sorted(sig.items()))]
                    for ctx, sig in sorted(modelo.cuentas.items())],
    }
    if isinstance(modelo, NGramas) and modelo.suavizado == "addk":
        datos["k"] = modelo.k
    if isinstance(modelo, Interpolado):
        datos["lambdas"] = [float(x) for x in modelo.lambdas]
    return datos


def desde_dict(datos):
    if datos.get("formato") != FORMATO:
        raise ValueError("Fichero de modelo con un formato que no se reconoce")
    suavizado, n, minimo = datos["suavizado"], int(datos["n"]), int(datos.get("minimo", 1))
    if suavizado in ("mle", "laplace", "addk"):
        modelo = NGramas(n, suavizado, datos.get("k", 0.01), minimo)
    elif suavizado == "interpolado":
        modelo = Interpolado(n, datos["lambdas"], minimo)
    elif suavizado in MODELOS:
        modelo = MODELOS[suavizado](n, minimo)
    else:
        raise ValueError(f"Suavizado desconocido en el fichero: {suavizado!r}")
    modelo.vocab = Vocabulario.desde_simbolos(datos["vocabulario"])
    modelo.cuentas = defaultdict(Counter)
    for ctx, siguientes in datos["cuentas"]:
        if len(ctx) != n - 1:
            raise ValueError("Fichero de modelo dañado: contexto de longitud incorrecta")
        modelo.cuentas[tuple(ctx)] = Counter(siguientes)
    modelo._preparar()
    return modelo


def guardar(modelo, ruta, extra=None):
    """Escribe el modelo en un JSON. `extra` (dict) permite apuntar corpus, nivel..."""
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    datos = a_dict(modelo)
    if extra:
        datos["extra"] = extra
    ruta.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    return ruta


def cargar_modelo(ruta):
    """Devuelve (modelo, extra). Los .npz son modelos neuronales; el resto, JSON."""
    ruta = Path(ruta)
    if ruta.suffix == ".npz":
        from .neuronal import cargar_neuronal
        return cargar_neuronal(ruta)
    if not ruta.is_file():
        raise ValueError(f"No existe el fichero de modelo: {ruta}")
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError(f"El fichero no es un JSON válido: {error}") from None
    try:
        return desde_dict(datos), datos.get("extra", {})
    except (KeyError, TypeError, AttributeError) as error:
        raise ValueError(f"Fichero de modelo incompleto o dañado ({error!r})") from None
