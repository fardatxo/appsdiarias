"""Demo web: dibuja puntos con el ratón y mira la frontera de cada modelo.

Uso (desde la carpeta del proyecto):
    python web/servidor.py [--puerto 8000]
y abre http://localhost:8000 en el navegador.

Solo usa la librería estándar (http.server) más el paquete `arboles` del
proyecto. El entrenamiento se hace en el servidor (Python) y la página solo
dibuja.

API:
    GET  /api/ejemplo?nombre=lunas   -> puntos de ejemplo [[x, y, clase], ...] en [0, 1]
    POST /api/entrenar               -> entrena con los puntos y parámetros (JSON) y
                                        devuelve la clase predicha en una rejilla
"""

import argparse
import json
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import numpy as np

CARPETA = Path(__file__).resolve().parent
sys.path.insert(0, str(CARPETA.parent))

from arboles.arbol import ArbolClasificacion  # noqa: E402
from arboles.boosting import AdaBoost, GradientBoostingClasificacion  # noqa: E402
from arboles.bosque import BosqueClasificacion  # noqa: E402

# Límites para que nadie bloquee el servidor con una petición enorme.
MAX_PUNTOS = 600
MAX_N = 300
MAX_RESOLUCION = 100
MODELOS = ("arbol", "bosque", "boosting", "adaboost")
EJEMPLOS = ("lunas", "circulos", "xor", "espiral")


class ErrorPeticion(ValueError):
    """Error del usuario (se devuelve como 400 con el mensaje)."""


def _numero(datos, clave, defecto, minimo, maximo, tipo=float):
    try:
        valor = tipo(datos.get(clave, defecto))
    except (TypeError, ValueError):
        raise ErrorPeticion(f"'{clave}' debe ser un número") from None
    if not minimo <= valor <= maximo:
        raise ErrorPeticion(f"'{clave}' debe estar entre {minimo} y {maximo}")
    return valor


def validar_puntos(puntos):
    """Convierte la lista [[x, y, clase], ...] en (X, y) comprobando cada valor."""
    if not isinstance(puntos, list) or len(puntos) < 2:
        raise ErrorPeticion("Hacen falta al menos 2 puntos")
    if len(puntos) > MAX_PUNTOS:
        raise ErrorPeticion(f"Como mucho {MAX_PUNTOS} puntos")
    try:
        arr = np.array(puntos, dtype=float)
    except (TypeError, ValueError):
        raise ErrorPeticion("Cada punto debe ser [x, y, clase] con números") from None
    if arr.ndim != 2 or arr.shape[1] != 3 or not np.isfinite(arr).all():
        raise ErrorPeticion("Cada punto debe ser [x, y, clase] con números")
    if (arr[:, :2] < 0).any() or (arr[:, :2] > 1).any():
        raise ErrorPeticion("Las coordenadas deben estar entre 0 y 1")
    if not np.isin(arr[:, 2], (0, 1, 2)).all():
        raise ErrorPeticion("La clase debe ser 0, 1 o 2")
    y = arr[:, 2].astype(int)
    if len(np.unique(y)) < 2:
        raise ErrorPeticion("Pon puntos de al menos 2 clases")
    return arr[:, :2], y


def crear_modelo(datos, n_clases):
    nombre = datos.get("modelo", "arbol")
    if nombre not in MODELOS:
        raise ErrorPeticion(f"modelo desconocido: {nombre!r} (opciones: {', '.join(MODELOS)})")
    prof = _numero(datos, "profundidad", 3, 0, 20, int) or None      # 0 = sin límite
    n = _numero(datos, "n", 50, 1, MAX_N, int)
    tasa = _numero(datos, "tasa", 0.1, 0.001, 1, float)
    if nombre == "arbol":
        return ArbolClasificacion(profundidad_max=prof)
    if nombre == "bosque":
        return BosqueClasificacion(n_arboles=n, profundidad_max=prof, semilla=0)
    if nombre == "boosting":
        if n_clases != 2:
            raise ErrorPeticion("Gradient boosting aquí es solo para 2 clases; "
                                "quita la tercera clase o usa otro modelo")
        return GradientBoostingClasificacion(n_iteraciones=n, tasa=tasa,
                                             profundidad_max=prof or 3)
    return AdaBoost(n_iteraciones=n, tasa=tasa)


def describir(modelo):
    """Texto corto que explica el modelo entrenado."""
    nombres = ["ABC"[int(c)] for c in modelo.clases_]     # solo las clases presentes
    if isinstance(modelo, ArbolClasificacion):
        return (f"Árbol de profundidad {modelo.profundidad} con {modelo.n_hojas} hojas:\n"
                + modelo.texto(nombres=["x", "y"], nombres_clases=nombres,
                               decimales=2)[:3000])
    if isinstance(modelo, BosqueClasificacion):
        hojas = np.mean([a.n_hojas for a in modelo.arboles_])
        oob = modelo.puntuacion_oob()[0]
        return (f"Random forest de {modelo.n_arboles} árboles ({hojas:.0f} hojas de media).\n"
                f"Exactitud out-of-bag: {oob:.3f}")
    if isinstance(modelo, GradientBoostingClasificacion):
        return (f"Gradient boosting: {len(modelo.arboles_)} árboles de profundidad "
                f"{modelo.profundidad_max}, tasa {modelo.tasa}.\n"
                f"Log-loss en entrenamiento: {modelo.perdidas_[0]:.3f} (1.er árbol) → "
                f"{modelo.perdidas_[-1]:.3f} (último)")
    lineas = [f"AdaBoost: {len(modelo.tocones_)} tocones. Los primeros:"]
    for t, a in zip(modelo.tocones_[:8], modelo.alfas_):
        lineas.append(f"  alfa {a:5.2f}  {t.texto(['x', 'y'], nombres)}")
    return "\n".join(lineas)


def entrenar_demo(datos):
    """Entrena el modelo pedido y devuelve la rejilla de predicciones (dict JSON)."""
    if not isinstance(datos, dict):
        raise ErrorPeticion("El cuerpo debe ser un objeto JSON")
    X, y = validar_puntos(datos.get("puntos"))
    res = _numero(datos, "resolucion", 60, 10, MAX_RESOLUCION, int)
    inicio = time.perf_counter()
    modelo = crear_modelo(datos, len(np.unique(y))).entrenar(X, y)
    # centro de cada celda de la rejilla (fila = coordenada y)
    centros = (np.arange(res) + 0.5) / res
    xx, yy = np.meshgrid(centros, centros)
    malla = np.c_[xx.ravel(), yy.ravel()]
    proba = modelo.predecir_proba(malla)
    clases = modelo.clases_[np.argmax(proba, axis=1)]
    ms = (time.perf_counter() - inicio) * 1000
    return {
        "resolucion": res,
        "clase": clases.reshape(res, res).astype(int).tolist(),
        "confianza": np.round(proba.max(axis=1).reshape(res, res), 3).tolist(),
        "exactitud": round(modelo.puntuar(X, y), 4),
        "descripcion": describir(modelo),
        "ms": round(ms, 1),
    }


def ejemplo(nombre, n=160, semilla=0):
    """Puntos de ejemplo normalizados a [0.05, 0.95]."""
    from sklearn import datasets
    rng = np.random.default_rng(semilla)
    if nombre == "lunas":
        X, y = datasets.make_moons(n, noise=0.2, random_state=semilla)
    elif nombre == "circulos":
        X, y = datasets.make_circles(n, noise=0.08, factor=0.5, random_state=semilla)
    elif nombre == "xor":
        X = rng.uniform(-1, 1, (n, 2))
        y = ((X[:, 0] > 0) ^ (X[:, 1] > 0)).astype(int)
        X += rng.normal(0, 0.08, X.shape)
    elif nombre == "espiral":
        t = np.sqrt(rng.uniform(0.05, 1, n)) * 3 * np.pi
        y = np.arange(n) % 2
        X = np.c_[t * np.cos(t + np.pi * y), t * np.sin(t + np.pi * y)]
        X += rng.normal(0, 0.3, X.shape)
    else:
        raise ErrorPeticion(f"ejemplo desconocido: {nombre!r} (opciones: {', '.join(EJEMPLOS)})")
    X = (X - X.min(axis=0)) / (X.max(axis=0) - X.min(axis=0))
    X = 0.05 + 0.9 * X
    return [[round(float(a), 4), round(float(b), 4), int(c)] for (a, b), c in zip(X, y)]


class Manejador(BaseHTTPRequestHandler):
    def _responder(self, codigo, cuerpo, tipo="application/json; charset=utf-8"):
        datos = cuerpo if isinstance(cuerpo, bytes) else json.dumps(cuerpo).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)

    def do_GET(self):
        url = urlparse(self.path)
        if url.path in ("/", "/index.html"):
            self._responder(200, (CARPETA / "index.html").read_bytes(), "text/html; charset=utf-8")
        elif url.path == "/api/ejemplo":
            nombre = parse_qs(url.query).get("nombre", ["lunas"])[0]
            try:
                self._responder(200, {"puntos": ejemplo(nombre)})
            except ErrorPeticion as e:
                self._responder(400, {"error": str(e)})
        else:
            self._responder(404, {"error": "no encontrado"})

    def do_POST(self):
        if urlparse(self.path).path != "/api/entrenar":
            self._responder(404, {"error": "no encontrado"})
            return
        try:
            largo = int(self.headers.get("Content-Length", 0))
            if largo > 200_000:
                raise ErrorPeticion("Petición demasiado grande")
            datos = json.loads(self.rfile.read(largo) or b"null")
            self._responder(200, entrenar_demo(datos))
        except json.JSONDecodeError:
            self._responder(400, {"error": "JSON no válido"})
        except ErrorPeticion as e:
            self._responder(400, {"error": str(e)})
        except ValueError as e:                     # errores de los propios modelos
            self._responder(400, {"error": str(e)})

    def log_message(self, formato, *args):          # consola más limpia
        sys.stderr.write(f"[demo] {self.command} {self.path}\n")


def crear_servidor(puerto=8000, host="127.0.0.1"):
    return ThreadingHTTPServer((host, puerto), Manejador)


def main():
    p = argparse.ArgumentParser(description="Demo web de árboles, bosques y boosting")
    p.add_argument("--puerto", type=int, default=8000)
    args = p.parse_args()
    servidor = crear_servidor(args.puerto)
    print(f"Demo en http://localhost:{args.puerto}  (Ctrl+C para salir)")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nAdiós")
    finally:
        servidor.server_close()


if __name__ == "__main__":
    main()
