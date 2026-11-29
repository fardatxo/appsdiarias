"""Demo web mínima con la librería estándar (http.server), sin frameworks.

    GET  /                 -> la página (web/index.html)
    GET  /api/info         -> qué modelos hay cargados y sus métricas de test
    POST /api/analizar     -> {"tarea": "spam"|"sentimiento", "texto": "..."}
                              devuelve la probabilidad, la etiqueta y la explicación

Los modelos se cargan UNA vez al arrancar (de modelos/*.json o entrenándolos si no
existen), así cada petición solo tiene que vectorizar un texto y hacer un producto
escalar: milisegundos.
"""

import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .explicacion import explicar
from .tareas import CARPETA_MODELOS, TAREAS, cargar_o_entrenar

RUTA_HTML = Path(__file__).resolve().parent.parent / "web" / "index.html"
MAX_CARACTERES = 2000      # textos más largos se rechazan (es una demo, no un servicio)
MAX_CUERPO = 16 * 1024     # bytes máximos del cuerpo de la petición


def analizar(modelos: dict, tarea: str, texto: str, umbral: float = 0.5) -> dict:
    """Lógica de /api/analizar separada del servidor para poder probarla sin red."""
    if tarea not in modelos:
        raise ValueError(f"Tarea desconocida: {tarea!r}")
    texto = (texto or "").strip()
    if not texto:
        raise ValueError("El texto está vacío")
    if len(texto) > MAX_CARACTERES:
        raise ValueError(f"El texto es demasiado largo (máximo {MAX_CARACTERES} caracteres)")
    vec, modelo, meta = modelos[tarea]
    exp = explicar(vec, modelo, texto)
    etiquetas = meta.get("etiquetas", ["0", "1"])
    return {
        "tarea": tarea,
        "proba": exp["proba"],
        "etiqueta": etiquetas[int(exp["proba"] >= umbral)],
        "etiquetas": etiquetas,
        "constante": exp["constante"],
        "log_odds": exp["log_odds"],
        "contribuciones": [{"termino": t, "valor": v} for t, v in exp["contribuciones"][:15]],
        "desconocidos": exp["desconocidos"][:15],
    }


def crear_manejador(modelos: dict):
    """Crea la clase manejadora con los modelos ya cargados (cierre/closure)."""

    class Manejador(BaseHTTPRequestHandler):
        server_version = "DetectorSpam/1.0"

        def _responder(self, estado, cuerpo: bytes, tipo: str):
            self.send_response(estado)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)

        def _json(self, estado, datos):
            self._responder(estado, json.dumps(datos, ensure_ascii=False).encode("utf-8"),
                            "application/json; charset=utf-8")

        def do_GET(self):
            if self.path in ("/", "/index.html"):
                self._responder(HTTPStatus.OK, RUTA_HTML.read_bytes(), "text/html; charset=utf-8")
            elif self.path == "/api/info":
                self._json(HTTPStatus.OK, {t: {"descripcion": TAREAS[t]["descripcion"], **m[2]}
                                           for t, m in modelos.items()})
            else:
                self._json(HTTPStatus.NOT_FOUND, {"error": "No encontrado"})

        def do_POST(self):
            if self.path != "/api/analizar":
                self._json(HTTPStatus.NOT_FOUND, {"error": "No encontrado"})
                return
            try:
                largo = int(self.headers.get("Content-Length", 0))
            except ValueError:
                largo = -1
            if not 0 < largo <= MAX_CUERPO:
                self._json(HTTPStatus.BAD_REQUEST, {"error": "Cuerpo vacío o demasiado grande"})
                return
            try:
                datos = json.loads(self.rfile.read(largo).decode("utf-8"))
                if not isinstance(datos, dict):
                    raise ValueError("Se esperaba un objeto JSON")
                umbral = float(datos.get("umbral", 0.5))
                if not 0 < umbral < 1:
                    raise ValueError("El umbral debe estar entre 0 y 1")
                respuesta = analizar(modelos, datos.get("tarea", "spam"),
                                     str(datos.get("texto", "")), umbral)
            except (ValueError, UnicodeDecodeError) as error:  # JSONDecodeError es ValueError
                self._json(HTTPStatus.BAD_REQUEST, {"error": str(error)})
                return
            self._json(HTTPStatus.OK, respuesta)

        def log_message(self, formato, *args):  # una línea corta por petición
            print(f"  {self.command} {self.path} -> {args[1] if len(args) > 1 else ''}")

    return Manejador


def cargar_modelos(carpeta: Path = CARPETA_MODELOS) -> dict:
    return {tarea: cargar_o_entrenar(tarea, carpeta) for tarea in TAREAS}


def crear_servidor(host: str = "127.0.0.1", puerto: int = 8000, modelos: dict | None = None,
                   silencioso: bool = False) -> ThreadingHTTPServer:
    modelos = modelos if modelos is not None else cargar_modelos()
    manejador = crear_manejador(modelos)
    if silencioso:
        manejador.log_message = lambda *a: None
    return ThreadingHTTPServer((host, puerto), manejador)
