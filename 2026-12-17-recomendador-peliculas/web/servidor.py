"""Demo web: puntúa películas y mira cómo cambian tus recomendaciones.

Solo usa http.server. Los modelos se entrenan una vez al arrancar; para cada visitante basta
con calcular su vector de gustos, que es instantáneo. No se guarda nada en el servidor: el
navegador manda todas las notas en cada petición.
"""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np

from recomendador.basicos import mejores_no_vistas
from recomendador.contenido import Contenido, Hibrido, rasgos_de_genero
from recomendador.factorizacion import ALS, entrenar_con_parada

PAGINA = Path(__file__).resolve().parent / "index.html"
TAMANO_MAXIMO = 100_000  # bytes por petición


class Demo:
    """La lógica de la demo, sin nada de HTTP para poder probarla aparte."""

    def __init__(self, mundo):
        G = rasgos_de_genero(mundo.peliculas)
        v = mundo.valoraciones
        self.peliculas = mundo.peliculas
        self.veces = np.bincount(v.peliculas, minlength=v.n_peliculas)
        self.modelos = {nombre: entrenar_con_parada(modelo, v)[0] for nombre, modelo in
                        (("hibrido", Hibrido(G)), ("als", ALS()), ("contenido", Contenido(G)))}

    def catalogo(self):
        """Todas las películas, de más a menos vista."""
        return [{"id": int(i), "titulo": self.peliculas[i].titulo,
                 "anio": self.peliculas[i].anio, "generos": self.peliculas[i].generos}
                for i in np.argsort(-self.veces, kind="stable")]

    def recomendar(self, peticion):
        """{"notas": {"4": 5}, "modelo": "hibrido", "n": 10} → recomendaciones y perfil."""
        if not isinstance(peticion, dict) or not isinstance(peticion.get("notas", {}), dict):
            raise ValueError("Petición no válida")
        nombre, n = peticion.get("modelo", "hibrido"), peticion.get("n", 10)
        if not isinstance(nombre, str) or nombre not in self.modelos:
            raise ValueError(f"Modelo desconocido. Opciones: {', '.join(self.modelos)}")
        if type(n) is not int or not 1 <= n <= 50:
            raise ValueError("n debe ser un entero entre 1 y 50")
        try:
            notas = {int(i): float(nota) for i, nota in peticion.get("notas", {}).items()}
        except (TypeError, ValueError):
            raise ValueError("Las notas deben tener la forma {id: nota}") from None
        if len(notas) == len(self.peliculas):
            raise ValueError("Ya has puntuado todo el catálogo")
        if not notas:  # de alguien sin notas no se sabe nada: lo más visto
            orden = mejores_no_vistas(self.veces, np.zeros(len(self.veces), bool), n)
            return {"personal": False, "perfil": {},
                    "lista": [{"id": i, "nota": None, "motivos": []} for i, _ in orden]}
        modelo = self.modelos[nombre]
        lista = [{"id": i, "nota": round(nota, 2),
                  "motivos": [j for j, r, _ in modelo.explicar_nuevo(notas, i) if r >= 4]}
                 for i, nota in modelo.recomendar_nuevo(notas, n)]
        perfil = self.modelos["contenido"].perfil(notas)
        return {"personal": True, "lista": lista,
                "perfil": {g: round(x, 3) for g, x in perfil.items()}}


def crear_servidor(demo, puerto=8000):
    class Manejador(BaseHTTPRequestHandler):
        def _enviar(self, codigo, cuerpo, tipo="application/json"):
            if not isinstance(cuerpo, bytes):
                cuerpo = json.dumps(cuerpo, ensure_ascii=False).encode()
            self.send_response(codigo)
            self.send_header("Content-Type", f"{tipo}; charset=utf-8")
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)

        def do_GET(self):
            if self.path == "/":
                self._enviar(200, PAGINA.read_bytes(), "text/html")
            elif self.path == "/api/peliculas":
                self._enviar(200, demo.catalogo())
            else:
                self._enviar(404, {"error": "No existe"})

        def do_POST(self):
            if self.path != "/api/recomendar":
                return self._enviar(404, {"error": "No existe"})
            try:
                largo = int(self.headers.get("Content-Length", 0))
                if not 0 <= largo <= TAMANO_MAXIMO:
                    raise ValueError("Petición demasiado grande")
                respuesta = demo.recomendar(json.loads(self.rfile.read(largo)))
            except ValueError as error:  # incluye el JSON mal formado
                return self._enviar(400, {"error": str(error)})
            self._enviar(200, respuesta)

        def log_message(self, *_):
            pass  # sin una línea en la terminal por petición

    return ThreadingHTTPServer(("127.0.0.1", puerto), Manejador)


def servir(mundo, puerto=8000):
    print("Entrenando los modelos...")
    demo = Demo(mundo)
    try:
        servidor = crear_servidor(demo, puerto)
    except (OSError, OverflowError) as error:
        raise ValueError(f"No se puede usar el puerto {puerto} ({error})") from None
    print(f"Demo en http://localhost:{servidor.server_port}  (Ctrl+C para salir)")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nHasta luego")
    finally:
        servidor.server_close()
