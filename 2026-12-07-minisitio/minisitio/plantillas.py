"""Motor de plantillas propio, inspirado en Jinja2 pero mucho más pequeño.

Sintaxis (se aceptan las palabras en español y en inglés):

    {{ pagina.titulo }}                     variable (se escapa el HTML)
    {{ pagina.fecha | fecha("corto") }}     filtros encadenables con '|'
    {# comentario #}                        no aparece en la salida
    {% si x %}...{% sinosi y %}...{% sino %}...{% fin %}       (if / elif / else / endif)
    {% para e en sitio.entradas %}...{% sino %}vacío{% fin %}  (for ... in ... / endfor)
    {% incluir "pie.html" %}                (include)
    {% extiende "base.html" %}              (extends) + {% bloque nombre %}...{% fin %}

Cómo funciona por dentro, en tres pasos:
  1. Tokenizar: se parte el texto en trozos de texto, variables y etiquetas.
  2. Analizar: los trozos se convierten en un árbol de nodos (Si, Para, Bloque...).
     Las expresiones se "compilan" a funciones de Python que reciben el contexto.
  3. Renderizar: se recorre el árbol con un contexto (diccionario de variables).
"""

import datetime
import email.utils
import html
import re
import unicodedata
from pathlib import Path


class ErrorPlantilla(Exception):
    """Error en una plantilla, con su nombre y línea."""


class Seguro(str):
    """Texto que ya es HTML válido y NO debe escaparse (p. ej. el contenido convertido)."""


# --- 1. Tokenizar ----------------------------------------------------------

# Una etiqueta {% %} o un comentario solos en su línea se comen la línea entera,
# así las plantillas no llenan la salida de líneas en blanco.
_RE_TOKEN = re.compile(
    r"^[ \t]*\{%((?:(?!%\}).)*)%\}[ \t]*\n"   # etiqueta sola en su línea
    r"|^[ \t]*\{#(?:(?!#\}).)*#\}[ \t]*\n"    # comentario solo en su línea
    r"|\{%((?:(?!%\}).)*)%\}"                 # etiqueta en mitad de una línea
    r"|\{\{((?:(?!\}\}).)*)\}\}"              # variable
    r"|\{#(?:(?!#\}).)*#\}",                  # comentario
    re.S | re.M,
)


def _tokenizar(texto):
    """Devuelve una lista de (tipo, contenido, línea) con tipo 'texto', 'etiqueta' o 'var'."""
    tokens, pos, linea = [], 0, 1
    for m in _RE_TOKEN.finditer(texto):
        if m.start() > pos:
            tokens.append(("texto", texto[pos:m.start()], linea))
        linea_token = linea + texto.count("\n", pos, m.start())
        etiqueta = m.group(1) if m.group(1) is not None else m.group(2)
        if etiqueta is not None:
            tokens.append(("etiqueta", etiqueta.strip(), linea_token))
        elif m.group(3) is not None:
            tokens.append(("var", m.group(3).strip(), linea_token))
        linea = linea + texto.count("\n", pos, m.end())
        pos = m.end()
    if pos < len(texto):
        tokens.append(("texto", texto[pos:], linea))
    return tokens


# --- Filtros ---------------------------------------------------------------

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


def slug(texto):
    """'Primeros Pasos ñ' → 'primeros-pasos-n' (para URLs)."""
    texto = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", texto.lower()).strip("-") or "sin-nombre"


def filtro_fecha(valor, formato="largo"):
    """Formatea una fecha: 'largo' (7 de diciembre de 2026), 'corto', 'iso', 'rfc822' o strftime."""
    if not isinstance(valor, datetime.date):
        return "" if valor is None else valor
    if formato == "largo":
        return f"{valor.day} de {MESES[valor.month - 1]} de {valor.year}"
    if formato == "corto":
        return valor.strftime("%d/%m/%Y")
    if formato == "iso":
        return valor.isoformat()
    if formato == "rfc822":  # el formato que exige RSS
        momento = datetime.datetime(valor.year, valor.month, valor.day, tzinfo=datetime.timezone.utc)
        return email.utils.format_datetime(momento)
    return valor.strftime(formato)


def filtro_recortar(valor, longitud=150, final="…"):
    """Corta el texto en la última palabra completa antes de `longitud` caracteres."""
    texto = str(valor)
    if len(texto) <= longitud:
        return texto
    return texto[:longitud].rsplit(" ", 1)[0].rstrip(",.;:") + final


def _texto(valor):
    """Convierte un valor a texto como lo mostraría {{ }}."""
    if valor is None:
        return ""
    if isinstance(valor, (list, tuple)):
        return ", ".join(_texto(v) for v in valor)
    return str(valor)


FILTROS = {
    "fecha": filtro_fecha,
    "mayusculas": lambda v: _texto(v).upper(),
    "minusculas": lambda v: _texto(v).lower(),
    "capitalizar": lambda v: _texto(v)[:1].upper() + _texto(v)[1:],
    "longitud": lambda v: len(v) if v is not None else 0,
    "unir": lambda v, sep=", ": sep.join(_texto(x) for x in (v or [])),
    "recortar": filtro_recortar,
    "por_defecto": lambda v, defecto="": v if v not in (None, "", []) else defecto,
    "primero": lambda v: v[0] if v else None,
    "ultimo": lambda v: v[-1] if v else None,
    "limite": lambda v, n: list(v or [])[:n],
    "invertir": lambda v: list(reversed(v or [])),
    "slug": slug,
    "seguro": lambda v: Seguro(_texto(v)),
    "escapar": lambda v: Seguro(html.escape(_texto(v))),
    "sin_html": lambda v: re.sub(r"<[^>]+>", "", _texto(v)),
}
# Alias en inglés para quien venga de Jinja2.
for _ingles, _espanol in {"date": "fecha", "upper": "mayusculas", "lower": "minusculas",
                          "length": "longitud", "join": "unir", "truncate": "recortar",
                          "default": "por_defecto", "safe": "seguro", "first": "primero",
                          "last": "ultimo", "escape": "escapar", "striptags": "sin_html"}.items():
    FILTROS[_ingles] = FILTROS[_espanol]


# --- 2a. Expresiones -------------------------------------------------------

_RE_EXPR = re.compile(
    r"\s*(?:(\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*')"  # cadena
    r"|(-?\d+(?:\.\d+)?)"                             # número
    r"|(==|!=|<=|>=|<|>|\||\(|\)|,)"                  # operador
    r"|([A-Za-z_áéíóúñ][\w.]*))"                      # nombre (con puntos)
)
_Y, _O, _NO, _EN = {"and", "y"}, {"or", "o"}, {"not", "no"}, {"in", "en"}
_CONSTANTES = {"true": True, "verdadero": True, "false": False, "falso": False,
               "none": None, "nada": None}


def _tokenizar_expr(texto):
    tokens, pos = [], 0
    texto = texto.strip()
    while pos < len(texto):
        m = _RE_EXPR.match(texto, pos)
        if not m or m.end() == pos:
            raise ValueError(f"no entiendo la expresión cerca de {texto[pos:]!r}")
        if m.group(1):
            cadena = m.group(1)
            tokens.append(("cad", cadena[1:-1].replace("\\" + cadena[0], cadena[0])))
        elif m.group(2):
            num = m.group(2)
            tokens.append(("num", float(num) if "." in num else int(num)))
        elif m.group(3):
            tokens.append(("op", m.group(3)))
        else:
            tokens.append(("nombre", m.group(4)))
        pos = m.end()
        while pos < len(texto) and texto[pos].isspace():
            pos += 1
    return tokens


def buscar(contexto, nombre):
    """Busca 'a.b.0.c' en diccionarios, listas y atributos. None si no existe."""
    partes = nombre.split(".")
    valor = contexto.get(partes[0])
    for parte in partes[1:]:
        if isinstance(valor, dict):
            valor = valor.get(parte)
        elif isinstance(valor, (list, tuple)) and parte.lstrip("-").isdigit():
            indice = int(parte)
            valor = valor[indice] if -len(valor) <= indice < len(valor) else None
        else:
            valor = getattr(valor, parte, None) if valor is not None else None
    return valor


class _AnalizadorExpr:
    """Descenso recursivo. Cada método devuelve una función contexto → valor.

    Precedencia (de menor a mayor): or, and, not, comparación, filtros, valor simple.
    """

    COMPARADORES = {
        "==": lambda a, b: a == b, "!=": lambda a, b: a != b,
        "<": lambda a, b: a < b, ">": lambda a, b: a > b,
        "<=": lambda a, b: a <= b, ">=": lambda a, b: a >= b,
    }

    def __init__(self, texto):
        self.tokens = _tokenizar_expr(texto)
        self.i = 0

    def mirar(self):
        return self.tokens[self.i] if self.i < len(self.tokens) else (None, None)

    def tomar(self):
        token = self.mirar()
        self.i += 1
        return token

    def es_palabra(self, palabras):
        tipo, valor = self.mirar()
        return tipo == "nombre" and valor.lower() in palabras

    def analizar(self):
        funcion = self.o_logico()
        if self.i < len(self.tokens):
            raise ValueError(f"sobra {self.mirar()[1]!r} en la expresión")
        return funcion

    def o_logico(self):
        izq = self.y_logico()
        while self.es_palabra(_O):
            self.tomar()
            der = self.y_logico()
            izq = (lambda a, b: lambda c: a(c) or b(c))(izq, der)
        return izq

    def y_logico(self):
        izq = self.negacion()
        while self.es_palabra(_Y):
            self.tomar()
            der = self.negacion()
            izq = (lambda a, b: lambda c: a(c) and b(c))(izq, der)
        return izq

    def negacion(self):
        if self.es_palabra(_NO):
            self.tomar()
            interior = self.negacion()
            return lambda c: not interior(c)
        return self.comparacion()

    def comparacion(self):
        izq = self.filtrado()
        tipo, valor = self.mirar()
        if tipo == "op" and valor in self.COMPARADORES:
            self.tomar()
            der, operar = self.filtrado(), self.COMPARADORES[valor]

            def comparar(c):
                try:
                    return operar(izq(c), der(c))
                except TypeError:  # p. ej. comparar None con un número
                    return False
            return comparar
        negado = False
        if self.es_palabra(_NO) and self.i + 1 < len(self.tokens) \
                and self.tokens[self.i + 1][0] == "nombre" and self.tokens[self.i + 1][1].lower() in _EN:
            self.tomar()
            negado = True
        if self.es_palabra(_EN):
            self.tomar()
            der = self.filtrado()

            def contiene(c):
                contenedor = der(c)
                resultado = contenedor is not None and izq(c) in contenedor
                return not resultado if negado else resultado
            return contiene
        return izq

    def filtrado(self):
        valor = self.primario()
        while self.mirar() == ("op", "|"):
            self.tomar()
            tipo, nombre = self.tomar()
            if tipo != "nombre" or nombre not in FILTROS:
                raise ValueError(f"filtro desconocido: {nombre!r}")
            argumentos = []
            if self.mirar() == ("op", "("):
                self.tomar()
                while self.mirar() != ("op", ")"):
                    argumentos.append(self.o_logico())
                    if self.mirar() == ("op", ","):
                        self.tomar()
                    elif self.mirar() != ("op", ")"):
                        raise ValueError("falta ')' en los argumentos del filtro")
                self.tomar()
            valor = (lambda v, f, args: lambda c: f(v(c), *(a(c) for a in args)))(
                valor, FILTROS[nombre], argumentos)
        return valor

    def primario(self):
        tipo, valor = self.tomar()
        if tipo in ("cad", "num"):
            return lambda c: valor
        if tipo == "op" and valor == "(":
            interior = self.o_logico()
            if self.tomar() != ("op", ")"):
                raise ValueError("falta ')'")
            return interior
        if tipo == "nombre":
            if valor.lower() in _CONSTANTES:
                constante = _CONSTANTES[valor.lower()]
                return lambda c: constante
            return lambda c: buscar(c, valor)
        raise ValueError("expresión incompleta" if tipo is None else f"no esperaba {valor!r}")


def compilar_expresion(texto):
    """Convierte el texto de una expresión en una función contexto → valor."""
    return _AnalizadorExpr(texto).analizar()


# --- 2b. Árbol de nodos ----------------------------------------------------

class Texto:
    def __init__(self, texto):
        self.texto = texto


class Variable:
    def __init__(self, expr):
        self.expr = expr


class Si:
    def __init__(self):
        self.ramas = []      # lista de (condición, nodos)
        self.sino = []


class Para:
    def __init__(self, variable, expr):
        self.variable, self.expr = variable, expr
        self.cuerpo, self.vacio = [], []


class Bloque:
    def __init__(self, nombre):
        self.nombre, self.cuerpo = nombre, []


class Incluir:
    def __init__(self, expr):
        self.expr = expr


# Palabras clave aceptadas → nombre interno.
_PALABRAS = {
    "si": "si", "if": "si", "sinosi": "sinosi", "elif": "sinosi", "sino": "sino", "else": "sino",
    "para": "para", "for": "para", "bloque": "bloque", "block": "bloque",
    "incluir": "incluir", "include": "incluir", "extiende": "extiende", "extends": "extiende",
    "fin": "fin", "finsi": "fin:si", "endif": "fin:si", "finpara": "fin:para",
    "endfor": "fin:para", "finbloque": "fin:bloque", "endblock": "fin:bloque",
}
_RE_PARA = re.compile(r"^(\w+)\s+(?:en|in)\s+(.+)$")


class Plantilla:
    """Una plantilla ya analizada: árbol de nodos + plantilla padre + bloques."""

    def __init__(self, texto, nombre="<texto>"):
        self.nombre = nombre
        self.padre = None
        self.bloques = {}
        self.nodos = self._analizar(_tokenizar(texto))

    def _error(self, linea, mensaje):
        return ErrorPlantilla(f"{self.nombre}, línea {linea}: {mensaje}")

    def _expr(self, texto, linea):
        try:
            return compilar_expresion(texto)
        except ValueError as e:
            raise self._error(linea, str(e)) from None

    def _analizar(self, tokens):
        raiz = []
        # Pila de (nodo, lista donde se están añadiendo hijos, línea de apertura).
        pila = [(None, raiz, 0)]
        for tipo, contenido, linea in tokens:
            destino = pila[-1][1]
            if tipo == "texto":
                destino.append(Texto(contenido))
                continue
            if tipo == "var":
                destino.append(Variable(self._expr(contenido, linea)))
                continue
            palabra, _, resto = contenido.partition(" ")
            clave = _PALABRAS.get(palabra.lower())
            resto = resto.strip()
            abierto = pila[-1][0]
            if clave is None:
                raise self._error(linea, f"etiqueta desconocida {{% {palabra} %}}")
            if clave == "si":
                nodo = Si()
                nodo.ramas.append((self._expr(resto, linea), []))
                destino.append(nodo)
                pila.append((nodo, nodo.ramas[0][1], linea))
            elif clave == "sinosi":
                if not isinstance(abierto, Si) or pila[-1][1] is abierto.sino:
                    raise self._error(linea, "'sinosi' sin un 'si' abierto")
                abierto.ramas.append((self._expr(resto, linea), []))
                pila[-1] = (abierto, abierto.ramas[-1][1], pila[-1][2])
            elif clave == "sino":
                if isinstance(abierto, Si):
                    pila[-1] = (abierto, abierto.sino, pila[-1][2])
                elif isinstance(abierto, Para):
                    pila[-1] = (abierto, abierto.vacio, pila[-1][2])
                else:
                    raise self._error(linea, "'sino' fuera de un 'si' o un 'para'")
            elif clave == "para":
                m = _RE_PARA.match(resto)
                if not m:
                    raise self._error(linea, "usa {% para elemento en lista %}")
                nodo = Para(m.group(1), self._expr(m.group(2), linea))
                destino.append(nodo)
                pila.append((nodo, nodo.cuerpo, linea))
            elif clave == "bloque":
                if not re.fullmatch(r"\w+", resto):
                    raise self._error(linea, "el bloque necesita un nombre: {% bloque nombre %}")
                if resto in self.bloques:
                    raise self._error(linea, f"bloque {resto!r} repetido")
                nodo = Bloque(resto)
                self.bloques[resto] = nodo
                destino.append(nodo)
                pila.append((nodo, nodo.cuerpo, linea))
            elif clave == "incluir":
                destino.append(Incluir(self._expr(resto, linea)))
            elif clave == "extiende":
                m = re.fullmatch(r"([\"'])(.+)\1", resto)
                if not m:
                    raise self._error(linea, 'usa {% extiende "base.html" %}')
                if self.padre or len(pila) > 1:
                    raise self._error(linea, "'extiende' solo puede ir una vez y fuera de otras etiquetas")
                self.padre = m.group(2)
            else:  # fin / finsi / finpara / finbloque
                if abierto is None:
                    raise self._error(linea, f"'{palabra}' sin nada que cerrar")
                esperado = {Si: "si", Para: "para", Bloque: "bloque"}[type(abierto)]
                if ":" in clave and clave.split(":")[1] != esperado:
                    raise self._error(linea, f"'{palabra}' cierra un '{esperado}' (abierto en la línea {pila[-1][2]})")
                pila.pop()
        if len(pila) > 1:
            nodo, _, linea = pila[-1]
            nombre = {Si: "si", Para: "para", Bloque: "bloque"}[type(nodo)]
            raise self._error(linea, f"falta cerrar el '{nombre}' con {{% fin %}}")
        return raiz


# --- 3. Renderizar ---------------------------------------------------------

class Entorno:
    """Carga plantillas de una carpeta (con caché) y las renderiza."""

    PROFUNDIDAD_MAXIMA = 20  # evita bucles infinitos de incluir/extiende

    def __init__(self, carpeta=None, plantillas=None):
        self.carpeta = Path(carpeta) if carpeta else None
        self._cache = {}
        # Plantillas en memoria (útil para tests y para plantillas internas).
        for nombre, texto in (plantillas or {}).items():
            self._cache[nombre] = Plantilla(texto, nombre)

    def existe(self, nombre):
        return nombre in self._cache or bool(self.carpeta and (self.carpeta / nombre).is_file())

    def cargar(self, nombre):
        if nombre not in self._cache:
            if not self.existe(nombre):
                raise ErrorPlantilla(f"no existe la plantilla {nombre!r}")
            texto = (self.carpeta / nombre).read_text(encoding="utf-8")
            self._cache[nombre] = Plantilla(texto, nombre)
        return self._cache[nombre]

    def renderizar(self, nombre, contexto):
        return self._renderizar_plantilla(self.cargar(nombre), dict(contexto), 0)

    def renderizar_texto(self, texto, contexto):
        return self._renderizar_plantilla(Plantilla(texto), dict(contexto), 0)

    def _renderizar_plantilla(self, plantilla, contexto, profundidad):
        # Herencia: se sube de hija a padre y gana el primer bloque encontrado (el de la hija).
        bloques = {}
        while True:
            if profundidad > self.PROFUNDIDAD_MAXIMA:
                raise ErrorPlantilla(f"{plantilla.nombre}: demasiados niveles de extiende/incluir (¿un ciclo?)")
            for nombre, bloque in plantilla.bloques.items():
                bloques.setdefault(nombre, bloque)
            if not plantilla.padre:
                break
            plantilla = self.cargar(plantilla.padre)
            profundidad += 1
        salida = []
        self._renderizar_nodos(plantilla.nodos, contexto, bloques, salida, profundidad)
        return "".join(salida)

    def _renderizar_nodos(self, nodos, contexto, bloques, salida, profundidad):
        for nodo in nodos:
            if isinstance(nodo, Texto):
                salida.append(nodo.texto)
            elif isinstance(nodo, Variable):
                valor = nodo.expr(contexto)
                salida.append(valor if isinstance(valor, Seguro) else html.escape(_texto(valor)))
            elif isinstance(nodo, Si):
                for condicion, cuerpo in nodo.ramas:
                    if condicion(contexto):
                        self._renderizar_nodos(cuerpo, contexto, bloques, salida, profundidad)
                        break
                else:
                    self._renderizar_nodos(nodo.sino, contexto, bloques, salida, profundidad)
            elif isinstance(nodo, Para):
                elementos = list(nodo.expr(contexto) or [])
                if not elementos:
                    self._renderizar_nodos(nodo.vacio, contexto, bloques, salida, profundidad)
                for i, elemento in enumerate(elementos):
                    interior = dict(contexto)  # las variables del bucle no se escapan fuera
                    interior[nodo.variable] = elemento
                    interior["bucle"] = {"indice": i + 1, "indice0": i, "primero": i == 0,
                                         "ultimo": i == len(elementos) - 1, "longitud": len(elementos)}
                    self._renderizar_nodos(nodo.cuerpo, interior, bloques, salida, profundidad)
            elif isinstance(nodo, Bloque):
                cuerpo = bloques.get(nodo.nombre, nodo).cuerpo
                self._renderizar_nodos(cuerpo, contexto, bloques, salida, profundidad)
            elif isinstance(nodo, Incluir):
                incluida = self.cargar(str(nodo.expr(contexto)))
                salida.append(self._renderizar_plantilla(incluida, contexto, profundidad + 1))
