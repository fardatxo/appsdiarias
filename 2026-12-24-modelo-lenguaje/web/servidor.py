"""Demo web del modelo de lenguaje: autocompletar, generar, puntuar y búsqueda en haz.

Solo usa http.server de la librería estándar. Los modelos se entrenan una vez al arrancar
(unos segundos) y luego cada petición es instantánea. No se guarda nada en el servidor.

    python web/servidor.py            (o  python main.py web)   →  http://localhost:8000
"""

import json
import math
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lenguaje.corpus import a_simbolos, cargar, unir          # noqa: E402
from lenguaje.evaluar import crear_modelo                     # noqa: E402
from lenguaje.generar import generar_con_probs                # noqa: E402
from lenguaje.gramatica import es_gramatical                  # noqa: E402
from lenguaje.haz import busqueda_haz                         # noqa: E402
from lenguaje.neuronal import Neuronal                        # noqa: E402
from lenguaje.ngramas import DESCONOCIDO, FIN                 # noqa: E402

PAGINA = Path(__file__).resolve().parent / "index.html"
TAMANO_MAXIMO = 10_000      # bytes por petición
TEXTO_MAXIMO = 300          # caracteres de texto de entrada


class Demo:
    """La lógica de la demo, sin nada de HTTP, para poder probarla aparte.

    `modelos` es {nombre: (modelo, nivel, es_gramatica, descripción)}.
    """

    def __init__(self, modelos):
        self.modelos = modelos

    @classmethod
    def entrenar(cls, semilla=0, informar=print):
        """Los tres modelos de la demo: la red y Kneser-Ney en la gramática, y Kneser-Ney
        de caracteres con los README del repo."""
        gramatica = cargar("gramatica", "palabras", semilla)
        readmes = cargar("readmes", "caracteres", semilla)
        modelos = {}
        informar("Entrenando la red neuronal (contexto 8)...")
        red = Neuronal(contexto=8, semilla=semilla).entrenar(gramatica.train, gramatica.val)
        modelos["red"] = (red, "palabras", True,
                          "Red neuronal con embeddings (8 palabras de contexto), gramática")
        modelos["kn"] = (crear_modelo(3, "kn", gramatica.train, gramatica.val), "palabras",
                         True, "Kneser-Ney de trigramas, gramática")
        informar("Entrenando Kneser-Ney de caracteres...")
        modelos["caracteres"] = (crear_modelo(7, "kn", readmes.train, readmes.val),
                                 "caracteres", False,
                                 "Kneser-Ney de 7-gramas de caracteres, README del repo")
        demo = cls(modelos)
        demo.perplejidades = {"red": red.perplejidad(gramatica.test),
                              "kn": modelos["kn"][0].perplejidad(gramatica.test),
                              "caracteres": modelos["caracteres"][0].perplejidad(readmes.test)}
        return demo

    # --- Comprobación de la entrada -----------------------------------------------------------

    def _modelo(self, peticion):
        if not isinstance(peticion, dict):
            raise ValueError("La petición tiene que ser un objeto JSON")
        nombre = peticion.get("modelo", "red")
        if not isinstance(nombre, str) or nombre not in self.modelos:
            raise ValueError(f"Modelo desconocido. Opciones: {', '.join(self.modelos)}")
        return self.modelos[nombre]

    @staticmethod
    def _texto(peticion, clave):
        texto = peticion.get(clave, "")
        if not isinstance(texto, str):
            raise ValueError(f"'{clave}' tiene que ser un texto")
        if len(texto) > TEXTO_MAXIMO:
            raise ValueError(f"El texto no puede pasar de {TEXTO_MAXIMO} caracteres")
        return texto

    @staticmethod
    def _numero(peticion, clave, defecto, minimo, maximo, entero=False):
        valor = peticion.get(clave, defecto)
        if valor is None:
            return None
        if isinstance(valor, bool) or not isinstance(valor, (int, float)) or \
                (entero and valor != int(valor)) or not minimo <= valor <= maximo:
            tipo = "un entero" if entero else "un número"
            raise ValueError(f"'{clave}' tiene que ser {tipo} entre {minimo} y {maximo}")
        return int(valor) if entero else float(valor)

    @staticmethod
    def _gramatical(simbolos, es_gramatica):
        return es_gramatical(simbolos) if es_gramatica else None

    # --- Operaciones -------------------------------------------------------------------------

    def lista_modelos(self):
        return [{"nombre": n, "nivel": nivel, "gramatica": g, "descripcion": d,
                 "perplejidad": round(getattr(self, "perplejidades", {}).get(n, math.nan), 2)}
                for n, (_, nivel, g, d) in self.modelos.items()]

    def siguiente(self, peticion):
        """Autocompletar: {"modelo", "texto", "cuantas"} → símbolos más probables.

        A nivel de palabras, si el texto acaba a mitad de palabra ("los ga"), se completa
        esa palabra: se quedan solo las que empiezan así y se reparte la probabilidad
        entre ellas (P(w | contexto, empieza por "ga")).
        """
        modelo, nivel, _, _ = self._modelo(peticion)
        texto = self._texto(peticion, "texto")
        cuantas = self._numero(peticion, "cuantas", 8, 1, 30, entero=True)
        simbolos, parcial = a_simbolos(texto, nivel), ""
        if nivel == "palabras" and simbolos and texto and not texto[-1].isspace() \
                and re.fullmatch(r"\w+", simbolos[-1]):
            parcial, simbolos = simbolos[-1], simbolos[:-1]
        p = modelo.distribucion(modelo.contexto_de(simbolos))
        vocab = modelo.vocab.simbolos
        validos = [i for i, s in enumerate(vocab) if s != DESCONOCIDO and s.startswith(parcial)]
        total = float(p[validos].sum()) if validos else 0.0
        orden = sorted(validos, key=lambda i: -p[i])[:cuantas]
        return {"contexto": list(modelo.contexto_de(simbolos)), "parcial": parcial,
                "opciones": [{"simbolo": vocab[i], "p": float(p[i]),
                              "p_condicionada": float(p[i] / total) if total else 0.0}
                             for i in orden]}

    def generar(self, peticion):
        """{"modelo", "inicio", "temperatura", "top_k", "semilla"} → frase con la
        probabilidad que el modelo daba a cada símbolo elegido."""
        modelo, nivel, es_gramatica, _ = self._modelo(peticion)
        inicio = a_simbolos(self._texto(peticion, "inicio"), nivel)
        temperatura = self._numero(peticion, "temperatura", 1.0, 0, 3)
        top_k = self._numero(peticion, "top_k", None, 1, 1000, entero=True)
        semilla = self._numero(peticion, "semilla", 0, 0, 2 ** 31, entero=True)
        maximo = 300 if nivel == "caracteres" else 40
        rng = np.random.default_rng(semilla)
        frase, probs = generar_con_probs(modelo, rng, inicio, temperatura, top_k, maximo)
        nuevos = frase[len(inicio):]
        return {"inicio": inicio, "nivel": nivel,
                "pasos": [{"simbolo": s, "p": p} for s, p in zip(nuevos, probs)],
                "p_fin": probs[-1], "texto": unir(frase, nivel),
                "gramatical": self._gramatical(frase, es_gramatica)}

    def puntuar(self, peticion):
        """{"modelo", "texto"} → probabilidad de cada símbolo, perplejidad y lo que el
        modelo esperaba en cada posición."""
        modelo, nivel, es_gramatica, _ = self._modelo(peticion)
        simbolos = a_simbolos(self._texto(peticion, "texto"), nivel)
        if not simbolos:
            raise ValueError("Escribe algo para puntuar")
        pasos, logp = [], 0.0
        for i, s in enumerate(simbolos + [FIN]):
            p = modelo.distribucion(modelo.contexto_de(simbolos[:i]))
            j = modelo.vocab.indice.get(s, modelo.vocab.desconocido)
            esperado = int(np.argmax(p))
            pasos.append({"simbolo": s, "p": float(p[j]), "conocido": s in modelo.vocab,
                          "esperado": modelo.vocab.simbolos[esperado],
                          "p_esperado": float(p[esperado])})
            logp += math.log(max(float(p[j]), 1e-300))
        return {"pasos": pasos, "logp": logp, "perplejidad": math.exp(-logp / len(pasos)),
                "gramatical": self._gramatical(simbolos, es_gramatica)}

    def haz(self, peticion):
        """{"modelo", "inicio", "ancho", "alfa"} → las continuaciones más probables."""
        modelo, nivel, es_gramatica, _ = self._modelo(peticion)
        inicio = a_simbolos(self._texto(peticion, "inicio"), nivel)
        ancho = self._numero(peticion, "ancho", 5, 1, 20, entero=True)
        alfa = self._numero(peticion, "alfa", 0.0, 0, 2)
        maximo = 80 if nivel == "caracteres" else 30
        return {"resultados": [
            {"texto": unir(r["frase"], nivel), "logp": r["logp"],
             "puntuacion": r["puntuacion"], "terminada": r["terminada"],
             "gramatical": self._gramatical(r["frase"], es_gramatica)}
            for r in busqueda_haz(modelo, inicio, ancho, maximo, alfa)]}


RUTAS_POST = {"/api/siguiente": "siguiente", "/api/generar": "generar",
              "/api/puntuar": "puntuar", "/api/haz": "haz"}


def crear_manejador(demo):
    class Manejador(BaseHTTPRequestHandler):
        def _responder(self, codigo, cuerpo, tipo="application/json; charset=utf-8"):
            datos = cuerpo if isinstance(cuerpo, bytes) else \
                json.dumps(cuerpo, ensure_ascii=False).encode("utf-8")
            self.send_response(codigo)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(datos)))
            self.end_headers()
            self.wfile.write(datos)

        def do_GET(self):
            if self.path in ("/", "/index.html"):
                self._responder(200, PAGINA.read_bytes(), "text/html; charset=utf-8")
            elif self.path == "/api/modelos":
                self._responder(200, {"modelos": demo.lista_modelos()})
            else:
                self._responder(404, {"error": "No encontrado"})

        def do_POST(self):
            if self.path not in RUTAS_POST:
                return self._responder(404, {"error": "No encontrado"})
            try:
                largo = int(self.headers.get("Content-Length", 0))
            except ValueError:
                largo = -1
            if not 0 <= largo <= TAMANO_MAXIMO:
                return self._responder(413, {"error": "Petición demasiado grande"})
            try:
                peticion = json.loads(self.rfile.read(largo) or b"{}")
            except (json.JSONDecodeError, UnicodeDecodeError):
                return self._responder(400, {"error": "El cuerpo no es JSON válido"})
            try:
                self._responder(200, getattr(demo, RUTAS_POST[self.path])(peticion))
            except ValueError as error:
                self._responder(400, {"error": str(error)})

        def log_message(self, formato, *args):   # sin una línea por petición
            pass

    return Manejador


def servir(puerto=8000, semilla=0):
    demo = Demo.entrenar(semilla)
    servidor = ThreadingHTTPServer(("127.0.0.1", puerto), crear_manejador(demo))
    print(f"Demo en http://localhost:{puerto}  (Ctrl+C para parar)")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Demo web del modelo de lenguaje")
    parser.add_argument("--puerto", type=int, default=8000)
    parser.add_argument("--semilla", type=int, default=0)
    args = parser.parse_args()
    servir(args.puerto, args.semilla)
