"""Demo web: edita un mapa, entrena un agente y míralo moverse paso a paso.

Uso (desde la carpeta del proyecto):
    python web/servidor.py [--puerto 8000]
y abre http://localhost:8000 en el navegador.

Solo usa la librería estándar (http.server) más el paquete `rl` del proyecto.
El entrenamiento se hace en el servidor (Python) y la página solo dibuja.

API:
    GET  /api/mapas     -> mapas de ejemplo {nombre: {filas, descripcion}}
    POST /api/entrenar  -> entrena con el mapa y los parámetros enviados (JSON)
"""

import argparse
import json
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np

CARPETA = Path(__file__).resolve().parent
sys.path.insert(0, str(CARPETA.parent))

from rl.agentes import AGENTES, crear_agente  # noqa: E402
from rl.entrenamiento import (camino_optimo_bfs, entrenar,  # noqa: E402
                              estados_alcanzables, media_movil)
from rl.exploracion import EpsilonExponencial  # noqa: E402
from rl.llave import CuadriculaLlave, SoloPosicion, crear_entorno  # noqa: E402
from rl.mapas import DESCRIPCIONES, MAPAS, obtener_mapa  # noqa: E402

# Límites para que nadie bloquee el servidor con un mapa o entrenamiento enorme.
MAX_LADO = 15
MAX_EPISODIOS = 5000
SIMBOLOS = set("SGT#.KD")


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


def validar_filas(filas):
    """Comprueba que el mapa enviado es correcto. Devuelve la lista de filas."""
    if not isinstance(filas, list) or not filas or not all(isinstance(f, str) for f in filas):
        raise ErrorPeticion("El mapa debe ser una lista de filas de texto")
    if len(filas) > MAX_LADO or any(len(f) > MAX_LADO for f in filas):
        raise ErrorPeticion(f"El mapa no puede tener más de {MAX_LADO}×{MAX_LADO} casillas")
    if len({len(f) for f in filas}) != 1 or not filas[0]:
        raise ErrorPeticion("Todas las filas deben tener el mismo ancho")
    raros = set("".join(filas)) - SIMBOLOS
    if raros:
        raise ErrorPeticion(f"Símbolos no válidos: {''.join(sorted(raros))}")
    texto = "".join(filas)
    if texto.count("S") != 1:
        raise ErrorPeticion("Tiene que haber exactamente una salida (S)")
    if "G" not in texto:
        raise ErrorPeticion("Tiene que haber al menos una meta (G)")
    if texto.count("K") > 1:
        raise ErrorPeticion("Solo puede haber una llave (K)")
    if ("K" in texto) != ("D" in texto):
        raise ErrorPeticion("La llave (K) y la puerta (D) van juntas: pon las dos o ninguna")
    return filas


def entrenar_peticion(datos):
    """Entrena según la petición y devuelve todo lo que la página necesita dibujar."""
    filas = validar_filas(datos.get("filas"))
    agente_nombre = datos.get("agente", "q-learning")
    if agente_nombre not in AGENTES:
        raise ErrorPeticion(f"Agente desconocido. Opciones: {', '.join(AGENTES)}")
    episodios = _numero(datos, "episodios", 500, 1, MAX_EPISODIOS, int)
    alfa = _numero(datos, "alfa", 0.5, 0.01, 1)
    gamma = _numero(datos, "gamma", 0.95, 0, 0.999)
    resbalar = _numero(datos, "resbalar", 0.0, 0, 0.9)
    semilla = _numero(datos, "semilla", 42, 0, 2**31 - 1, int)
    max_pasos = max(100, 4 * len(filas) * len(filas[0]))

    mundo = crear_entorno(filas, prob_resbalar=resbalar, semilla=semilla, max_pasos=max_pasos)
    con_llave = isinstance(mundo, CuadriculaLlave)
    solo_posicion = bool(datos.get("solo_posicion")) and con_llave
    entorno = SoloPosicion(mundo) if solo_posicion else mundo

    agente = crear_agente(agente_nombre, entorno.n_estados, entorno.n_acciones, alfa=alfa,
                          gamma=gamma, semilla=semilla,
                          exploracion=EpsilonExponencial(1.0, 0.05, 0.99))
    inicio = time.perf_counter()
    historial = entrenar(entorno, agente, episodios)
    segundos = time.perf_counter() - inicio

    # Un episodio sin explorar, guardando también si lleva la llave en cada paso.
    estado = entorno.reiniciar()
    recorrido = [_paso_json(mundo, None, 0.0)]
    total = 0.0
    while True:
        accion = agente.elegir_accion(estado, explorar=False)
        estado, recompensa, terminado, truncado = entorno.paso(accion)
        total += recompensa
        recorrido.append(_paso_json(mundo, accion, recompensa))
        if terminado or truncado:
            break
    exito = terminado and mundo.casilla(mundo.posicion) == "G"

    # Tabla Q en "capas" (sin llave / con llave) para dibujar valores y flechas.
    n_pos = mundo.alto * mundo.ancho
    q = agente.q
    if solo_posicion:
        q = np.vstack([q, q])  # el agente no distingue: las dos capas son la misma
    n_capas = 2 if con_llave else 1
    alcanzables = estados_alcanzables(mundo)
    capas = []
    for capa in range(n_capas):
        bloque = q[capa * n_pos:(capa + 1) * n_pos]
        valores = []
        for s in range(n_pos):
            pos = divmod(s, mundo.ancho)
            visible = (mundo.casilla(pos) not in "#GT"
                       and mundo.a_estado(pos, bool(capa)) in alcanzables)
            valores.append(round(float(bloque[s].max()), 3) if visible else None)
        capas.append({"valores": valores,
                      "politica": [int(a) for a in np.argmax(bloque, axis=1)]})

    ventana = max(1, min(50, episodios // 10))
    curva = media_movil(historial["recompensa"], ventana)
    salto = max(1, len(curva) // 200)  # como mucho ~200 puntos para la gráfica
    ultimos = slice(-min(100, episodios), None)
    return {
        "filas": filas,
        "con_llave": con_llave,
        "solo_posicion": solo_posicion,
        "capas": capas,
        "recorrido": recorrido,
        "exito": bool(exito),
        "recompensa": total,
        "pasos": len(recorrido) - 1,
        "camino_bfs": camino_optimo_bfs(mundo),
        "curva": [round(float(x), 2) for x in curva[::salto]],
        "curva_ventana": ventana,
        "exito_final": float(historial["exito"][ultimos].mean()),
        "segundos": round(segundos, 3),
    }


def _paso_json(mundo, accion, recompensa):
    f, c = mundo.posicion
    return {"f": f, "c": c, "llave": bool(getattr(mundo, "llave", False)),
            "accion": accion, "recompensa": recompensa}


def mapas_json():
    return {n: {"filas": obtener_mapa(n), "descripcion": DESCRIPCIONES.get(n, "")} for n in MAPAS}


class Manejador(BaseHTTPRequestHandler):
    def _responder(self, codigo, cuerpo, tipo="application/json; charset=utf-8"):
        datos = cuerpo if isinstance(cuerpo, bytes) else json.dumps(cuerpo).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            html = (CARPETA / "index.html").read_bytes()
            self._responder(200, html, "text/html; charset=utf-8")
        elif self.path == "/api/mapas":
            self._responder(200, mapas_json())
        else:
            self._responder(404, {"error": "No encontrado"})

    def do_POST(self):
        if self.path != "/api/entrenar":
            self._responder(404, {"error": "No encontrado"})
            return
        try:
            longitud = int(self.headers.get("Content-Length", 0))
            if longitud > 100_000:
                raise ErrorPeticion("Petición demasiado grande")
            datos = json.loads(self.rfile.read(longitud) or b"{}")
            if not isinstance(datos, dict):
                raise ErrorPeticion("Se esperaba un objeto JSON")
            self._responder(200, entrenar_peticion(datos))
        except json.JSONDecodeError:
            self._responder(400, {"error": "JSON no válido"})
        except ValueError as error:  # incluye ErrorPeticion y errores del entorno
            self._responder(400, {"error": str(error)})

    def log_message(self, formato, *args):
        print(f"[{self.log_date_time_string()}] {formato % args}")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Demo web del agente de aprendizaje por refuerzo")
    parser.add_argument("--puerto", type=int, default=8000)
    args = parser.parse_args(argv)
    servidor = ThreadingHTTPServer(("127.0.0.1", args.puerto), Manejador)
    print(f"Demo en http://localhost:{args.puerto}  (Ctrl+C para parar)")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nAdiós")
    finally:
        servidor.server_close()


if __name__ == "__main__":
    main()
