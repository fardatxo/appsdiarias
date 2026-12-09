"""Servidor de desarrollo: sirve la salida y reconstruye el sitio al guardar cambios.

Cómo funciona:

1. `Vigilante` guarda una "huella" de los ficheros del sitio (fecha de modificación y
   tamaño de cada uno). Cada medio segundo calcula la huella otra vez; si cambia,
   alguien ha guardado, creado o borrado un fichero → se reconstruye.
2. Un `ThreadingHTTPServer` de la biblioteca estándar sirve la carpeta de salida en un
   hilo aparte, mientras el hilo principal vigila.
3. Recarga automática: a cada página HTML que se sirve se le inyecta un pequeño script
   (solo en memoria, no en el fichero) que pregunta cada segundo por
   `/__minisitio/estado`. Cuando el número de versión cambia, recarga la página; si la
   última construcción falló, muestra el error encima de la página.
"""

import json
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .constructor import ErrorSitio, cargar_config, construir

RUTA_ESTADO = "/__minisitio/estado"

# Script de recarga. Se mete justo antes de </body>.
SCRIPT_RECARGA = """<script>
/* Inyectado por `minisitio servir`: recarga la página al reconstruir el sitio. */
(function () {
  var version = null;
  function aviso(texto) {
    var caja = document.getElementById("__minisitio_error");
    if (!texto) { if (caja) caja.remove(); return; }
    if (!caja) {
      caja = document.createElement("pre");
      caja.id = "__minisitio_error";
      caja.style.cssText = "position:fixed;left:0;right:0;bottom:0;margin:0;padding:1rem;" +
        "background:#b00020;color:#fff;font:14px/1.4 monospace;white-space:pre-wrap;z-index:99999";
      document.body.appendChild(caja);
    }
    caja.textContent = "minisitio: " + texto;
  }
  function preguntar() {
    fetch("%s", {cache: "no-store"}).then(function (r) { return r.json(); }).then(function (e) {
      if (version !== null && e.version !== version && !e.error) { location.reload(); return; }
      version = e.version;
      aviso(e.error);
    }).catch(function () {}).then(function () { setTimeout(preguntar, 1000); });
  }
  preguntar();
})();
</script>
""" % RUTA_ESTADO


def huella(carpeta):
    """{ruta: (mtime, tamaño)} de todo lo que influye en la construcción."""
    carpeta = Path(carpeta)
    resultado = {}
    candidatos = [carpeta / "sitio.json"]
    for sub in ("contenido", "plantillas", "estaticos"):
        if (carpeta / sub).is_dir():
            candidatos.extend((carpeta / sub).rglob("*"))
    for ruta in candidatos:
        try:
            if ruta.is_file():
                info = ruta.stat()
                resultado[str(ruta)] = (info.st_mtime_ns, info.st_size)
        except OSError:
            pass  # el fichero se borró mientras mirábamos: ya lo veremos en la siguiente vuelta
    return resultado


class Vigilante:
    """Detecta cambios comparando huellas sucesivas."""

    def __init__(self, carpeta):
        self.carpeta = Path(carpeta)
        self.anterior = huella(self.carpeta)

    def hay_cambios(self):
        actual = huella(self.carpeta)
        if actual != self.anterior:
            self.anterior = actual
            return True
        return False


class EstadoServidor:
    """Lo que comparten el hilo que construye y los hilos que atienden peticiones."""

    def __init__(self, carpeta, incluir_borradores=False):
        self.carpeta = Path(carpeta)
        self.incluir_borradores = incluir_borradores
        self.version = 0
        self.error = None
        self.cerrojo = threading.Lock()

    def reconstruir(self):
        """Construye el sitio y devuelve el Resultado (o None si falló)."""
        try:
            resultado = construir(self.carpeta, incluir_borradores=self.incluir_borradores)
            error = None
        except ErrorSitio as e:
            resultado, error = None, str(e)
        with self.cerrojo:
            self.version += 1
            self.error = error
        return resultado

    def como_json(self):
        with self.cerrojo:
            return json.dumps({"version": self.version, "error": self.error})


class ManejadorDesarrollo(SimpleHTTPRequestHandler):
    """Sirve la carpeta de salida, añade el script de recarga y responde al estado."""

    estado = None  # se asigna al crear el servidor

    def do_GET(self):
        ruta = self.path.split("?", 1)[0]
        if ruta == RUTA_ESTADO:
            return self._responder(200, "application/json", self.estado.como_json().encode())
        fichero = Path(self.translate_path(ruta))
        if fichero.is_dir():
            fichero = fichero / "index.html"
        if fichero.suffix == ".html" and fichero.is_file():
            texto = fichero.read_text(encoding="utf-8", errors="replace")
            if "</body>" in texto:
                texto = texto.replace("</body>", SCRIPT_RECARGA + "</body>", 1)
            else:
                texto += SCRIPT_RECARGA
            return self._responder(200, "text/html; charset=utf-8", texto.encode("utf-8"))
        return super().do_GET()

    def _responder(self, codigo, tipo, cuerpo):
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def end_headers(self):
        # Sin caché: en desarrollo siempre queremos la última versión del CSS.
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, formato, *args):
        pass  # sin una línea por petición: el terminal se reserva para las reconstrucciones


def crear_servidor(carpeta, host="127.0.0.1", puerto=8000, incluir_borradores=False):
    """Crea (sin arrancar) el servidor. Puerto 0 = el sistema elige uno libre (tests)."""
    carpeta = Path(carpeta)
    estado = EstadoServidor(carpeta, incluir_borradores)
    salida = carpeta / cargar_config(carpeta)["salida"]
    salida.mkdir(parents=True, exist_ok=True)
    manejador = type("Manejador", (ManejadorDesarrollo,), {"estado": estado})
    servidor = ThreadingHTTPServer((host, puerto), partial(manejador, directory=str(salida)))
    servidor.daemon_threads = True
    return servidor, estado


def servir(carpeta, host="127.0.0.1", puerto=8000, incluir_borradores=False,
           intervalo=0.5, escribir=print):
    """Construye, sirve y reconstruye al detectar cambios hasta pulsar Ctrl+C."""
    servidor, estado = crear_servidor(carpeta, host, puerto, incluir_borradores)

    def construir_y_contar():
        resultado = estado.reconstruir()
        hora = time.strftime("%H:%M:%S")
        if resultado:
            escribir(f"[{hora}] ✓ construido: {len(resultado.paginas)} páginas "
                     f"en {resultado.segundos * 1000:.0f} ms")
        else:
            escribir(f"[{hora}] ✗ error: {estado.error}")

    construir_y_contar()
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    escribir(f"Sirviendo en http://{host}:{servidor.server_address[1]}/  (Ctrl+C para parar)")
    vigilante = Vigilante(carpeta)
    try:
        while True:
            time.sleep(intervalo)
            if vigilante.hay_cambios():
                construir_y_contar()
    except KeyboardInterrupt:
        escribir("\nParando el servidor.")
    finally:
        servidor.shutdown()
        servidor.server_close()
