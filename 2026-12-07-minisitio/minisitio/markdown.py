"""Conversor de Markdown a HTML hecho a mano (un subconjunto práctico).

Funciona en dos fases, como la mayoría de parsers de Markdown:
1. Bloques: se recorre el texto línea a línea y se agrupan las líneas en
   encabezados, párrafos, listas, citas, tablas, bloques de código y separadores.
2. En línea: dentro de cada bloque se transforman negritas, cursivas,
   código, enlaces e imágenes.
"""

import html
import re

# --- Fase 2: elementos en línea -------------------------------------------

_RE_CODIGO = re.compile(r"`([^`]+)`")
_RE_IMAGEN = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)\)")
_RE_ENLACE = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
# re.S: un párrafo puede partir una negrita en dos líneas ("**muy\nimportante**").
_RE_NEGRITA = re.compile(r"\*\*(.+?)\*\*|__(.+?)__", re.S)
_RE_CURSIVA = re.compile(r"\*(.+?)\*|(?<!\w)_(.+?)_(?!\w)", re.S)
_RE_TACHADO = re.compile(r"~~(.+?)~~", re.S)


def convertir_en_linea(texto):
    """Convierte los elementos en línea de un fragmento de texto a HTML."""
    # Los fragmentos de código se apartan primero para que nada de lo que
    # tengan dentro (asteriscos, corchetes...) se interprete como Markdown.
    apartados = []

    def apartar(fragmento_html):
        apartados.append(fragmento_html)
        return f"\x00{len(apartados) - 1}\x00"

    texto = _RE_CODIGO.sub(lambda m: apartar(f"<code>{html.escape(m.group(1))}</code>"), texto)

    # Después se escapa el HTML del autor (< > & ") para que sea texto seguro.
    texto = html.escape(texto, quote=False)

    # Imágenes antes que enlaces: ![alt](src) también encaja con [alt](src).
    texto = _RE_IMAGEN.sub(
        lambda m: apartar(f'<img src="{html.escape(m.group(2))}" alt="{html.escape(m.group(1))}">'),
        texto,
    )
    texto = _RE_ENLACE.sub(
        lambda m: f'<a href="{html.escape(m.group(2))}">{m.group(1)}</a>', texto
    )
    texto = _RE_NEGRITA.sub(lambda m: f"<strong>{m.group(1) or m.group(2)}</strong>", texto)
    texto = _RE_CURSIVA.sub(lambda m: f"<em>{m.group(1) or m.group(2)}</em>", texto)
    texto = _RE_TACHADO.sub(r"<del>\1</del>", texto)

    # Se devuelven a su sitio los fragmentos apartados.
    return re.sub(r"\x00(\d+)\x00", lambda m: apartados[int(m.group(1))], texto)


# --- Fase 1: bloques -------------------------------------------------------

_RE_ENCABEZADO = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_RE_LISTA_NUM = re.compile(r"^\s*\d+[.)]\s+(.*)$")
_RE_LISTA = re.compile(r"^\s*[-*+]\s+(.*)$")
_RE_SEPARADOR = re.compile(r"^\s*([-*_])(\s*\1){2,}\s*$")
_RE_VALLA = re.compile(r"^\s*```\s*([\w+-]*)\s*$")
# Fila separadora de una tabla: | :--- | :---: | ---: |
_RE_TABLA_SEP = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")
# Marcador que se sustituye por la tabla de contenidos de la página.
MARCADORES_INDICE = ("[indice]", "[índice]", "[toc]")
_HUECO_INDICE = "\x01indice\x01"


def generar_id(texto):
    """Crea un id para anclas a partir del texto de un encabezado."""
    texto = html.unescape(re.sub(r"<[^>]+>", "", texto)).lower()
    sustituciones = str.maketrans("áéíóúüñ", "aeiouun")
    texto = texto.translate(sustituciones)
    texto = re.sub(r"[^a-z0-9]+", "-", texto).strip("-")
    return texto or "seccion"


def _celdas(linea):
    """Parte una fila de tabla en celdas. Admite '\\|' para escribir una barra dentro."""
    linea = linea.strip()
    if linea.startswith("|"):
        linea = linea[1:]
    if linea.endswith("|") and not linea.endswith("\\|"):
        linea = linea[:-1]
    celdas = re.split(r"(?<!\\)\|", linea)
    return [c.strip().replace("\\|", "|") for c in celdas]


def _es_tabla(lineas, i):
    """Una tabla empieza con una fila con '|' seguida de la fila separadora."""
    return (
        i + 1 < len(lineas)
        and "|" in lineas[i]
        and "|" in lineas[i + 1] + lineas[i]
        and "-" in lineas[i + 1]
        and bool(_RE_TABLA_SEP.match(lineas[i + 1]))
    )


def _alineaciones(separador):
    """Lee la alineación de cada columna a partir de los ':' de la fila separadora."""
    resultado = []
    for celda in _celdas(separador):
        if celda.startswith(":") and celda.endswith(":"):
            resultado.append("center")
        elif celda.endswith(":"):
            resultado.append("right")
        elif celda.startswith(":"):
            resultado.append("left")
        else:
            resultado.append(None)
    return resultado


def _tabla_html(cabecera, alineaciones, filas):
    """Construye el <table>. Las filas con menos celdas se rellenan con celdas vacías."""
    columnas = len(cabecera)

    def fila(celdas, etiqueta):
        celdas = (celdas + [""] * columnas)[:columnas]
        partes = []
        for celda, alinear in zip(celdas, alineaciones + [None] * columnas):
            estilo = f' style="text-align: {alinear}"' if alinear else ""
            partes.append(f"<{etiqueta}{estilo}>{convertir_en_linea(celda)}</{etiqueta}>")
        return "<tr>" + "".join(partes) + "</tr>"

    cuerpo = "\n".join(fila(f, "td") for f in filas)
    html_tabla = f"<table>\n<thead>\n{fila(cabecera, 'th')}\n</thead>\n"
    if filas:
        html_tabla += f"<tbody>\n{cuerpo}\n</tbody>\n"
    return html_tabla + "</table>"


def indice_html(encabezados, minimo=2, maximo=3):
    """Tabla de contenidos como listas <ul> anidadas a partir de los encabezados.

    Por defecto usa los niveles 2 y 3 (el h1 suele ser el título de la página).
    """
    elegidos = [e for e in encabezados if minimo <= e["nivel"] <= maximo]
    if not elegidos:
        return ""
    partes, pila = [], []  # la pila guarda el nivel de cada <ul> abierto
    for e in elegidos:
        if not pila or e["nivel"] > pila[-1]:
            partes.append("<ul>")
            pila.append(e["nivel"])
        else:
            # Se cierran las listas más profundas que este encabezado.
            while len(pila) > 1 and e["nivel"] < pila[-1]:
                partes.append("</li></ul>")
                pila.pop()
            partes.append("</li>")
        partes.append(f'<li><a href="#{e["id"]}">{html.escape(e["texto"])}</a>')
    partes.append("</li></ul>" * len(pila))
    return "".join(partes)


def _es_inicio_de_bloque(linea):
    """Indica si una línea empieza un bloque nuevo (y por tanto corta un párrafo)."""
    return bool(
        _RE_ENCABEZADO.match(linea)
        or _RE_VALLA.match(linea)
        or _RE_SEPARADOR.match(linea)
        or _RE_LISTA.match(linea)
        or _RE_LISTA_NUM.match(linea)
        or linea.lstrip().startswith(">")
    )


def convertir(texto):
    """Convierte un documento Markdown completo a HTML."""
    return convertir_con_indice(texto)[0]


def convertir_con_indice(texto):
    """Convierte el documento y devuelve (html, encabezados).

    `encabezados` es una lista de {"nivel", "id", "texto"} en orden de aparición:
    sirve para construir la tabla de contenidos. Si el texto tiene una línea con
    `[indice]` (o `[TOC]`), se sustituye por esa tabla.
    """
    encabezados = []
    resultado = _convertir(texto, encabezados, {})
    if _HUECO_INDICE in resultado:
        indice = indice_html(encabezados)
        resultado = resultado.replace(
            _HUECO_INDICE, f'<nav class="indice">{indice}</nav>' if indice else ""
        )
    return resultado, encabezados


def _convertir(texto, encabezados, ids_usados):
    """Fase de bloques. Va apuntando los encabezados que encuentra en `encabezados`."""
    lineas = texto.replace("\r\n", "\n").split("\n")
    salida = []
    i = 0

    while i < len(lineas):
        linea = lineas[i]

        # Líneas vacías: solo separan bloques.
        if not linea.strip():
            i += 1
            continue

        # Bloque de código con vallas ```
        valla = _RE_VALLA.match(linea)
        if valla:
            lenguaje = valla.group(1)
            i += 1
            codigo = []
            while i < len(lineas) and not _RE_VALLA.match(lineas[i]):
                codigo.append(lineas[i])
                i += 1
            i += 1  # se salta la valla de cierre
            clase = f' class="lenguaje-{lenguaje}"' if lenguaje else ""
            salida.append(f"<pre><code{clase}>{html.escape(chr(10).join(codigo))}</code></pre>")
            continue

        # Encabezados # a ######, con id para poder enlazarlos.
        enc = _RE_ENCABEZADO.match(linea)
        if enc:
            nivel = len(enc.group(1))
            contenido = convertir_en_linea(enc.group(2))
            ident = generar_id(contenido)
            # Si dos encabezados se llaman igual, el segundo lleva sufijo -2, -3...
            ids_usados[ident] = ids_usados.get(ident, 0) + 1
            if ids_usados[ident] > 1:
                ident = f"{ident}-{ids_usados[ident]}"
            salida.append(f'<h{nivel} id="{ident}">{contenido}</h{nivel}>')
            texto_plano = html.unescape(re.sub(r"<[^>]+>", "", contenido))
            encabezados.append({"nivel": nivel, "id": ident, "texto": texto_plano})
            i += 1
            continue

        # Marcador de la tabla de contenidos: se rellena al final.
        if linea.strip().lower() in MARCADORES_INDICE:
            salida.append(_HUECO_INDICE)
            i += 1
            continue

        # Tabla: cabecera | separador con guiones | filas hasta una línea sin '|'.
        if _es_tabla(lineas, i):
            cabecera = _celdas(linea)
            alineaciones = _alineaciones(lineas[i + 1])
            i += 2
            filas = []
            while i < len(lineas) and lineas[i].strip() and "|" in lineas[i]:
                filas.append(_celdas(lineas[i]))
                i += 1
            salida.append(_tabla_html(cabecera, alineaciones, filas))
            continue

        # Separador horizontal: ---, ***, ___
        if _RE_SEPARADOR.match(linea):
            salida.append("<hr>")
            i += 1
            continue

        # Cita: líneas que empiezan por >. Su contenido es Markdown otra vez.
        if linea.lstrip().startswith(">"):
            citadas = []
            while i < len(lineas) and lineas[i].lstrip().startswith(">"):
                citadas.append(re.sub(r"^\s*>\s?", "", lineas[i]))
                i += 1
            interior = _convertir(chr(10).join(citadas), encabezados, ids_usados)
            salida.append(f"<blockquote>\n{interior}\n</blockquote>")
            continue

        # Listas (con o sin número). Cada elemento puede ocupar varias líneas.
        for patron, etiqueta in ((_RE_LISTA, "ul"), (_RE_LISTA_NUM, "ol")):
            if patron.match(linea):
                elementos = []
                while i < len(lineas) and lineas[i].strip():
                    m = patron.match(lineas[i])
                    if m:
                        elementos.append(m.group(1))
                    elif elementos and not _es_inicio_de_bloque(lineas[i]):
                        elementos[-1] += " " + lineas[i].strip()  # continuación
                    else:
                        break
                    i += 1
                items = "\n".join(f"<li>{convertir_en_linea(e)}</li>" for e in elementos)
                salida.append(f"<{etiqueta}>\n{items}\n</{etiqueta}>")
                break
        else:
            # Párrafo: líneas seguidas hasta una vacía o un bloque nuevo.
            parrafo = [linea.strip()]
            i += 1
            while (i < len(lineas) and lineas[i].strip() and not _es_inicio_de_bloque(lineas[i])
                   and not _es_tabla(lineas, i)):
                parrafo.append(lineas[i].strip())
                i += 1
            salida.append(f"<p>{convertir_en_linea(chr(10).join(parrafo))}</p>")
            continue

    return "\n".join(salida)


def extraer_titulo(texto):
    """Devuelve el texto del primer encabezado # del documento, o None."""
    for linea in texto.split("\n"):
        m = _RE_ENCABEZADO.match(linea)
        if m and len(m.group(1)) == 1:
            return m.group(2)
    return None
