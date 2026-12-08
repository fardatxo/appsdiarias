"""Tests del blog (entradas, etiquetas, feed RSS, plantillas por página) y del comando `nuevo`."""

import datetime
import io
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stdout
from pathlib import Path

from minisitio.cli import main
from minisitio.constructor import ErrorSitio, construir
from minisitio.nuevo import crear_entrada, crear_sitio


def escribir(ruta, texto):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto, encoding="utf-8")


class TestBlog(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.sitio = Path(self.tmp.name)
        escribir(self.sitio / "sitio.json", json.dumps({"titulo": "Blog <de> prueba", "url": "https://x.com/"}))
        p = self.sitio / "plantillas"
        escribir(p / "base.html", "[{% bloque cuerpo %}{{ contenido }}{% fin %}]")
        escribir(p / "entrada.html", "{% extiende 'base.html' %}{% bloque cuerpo %}E:{{ pagina.titulo }}"
                 "|ant={{ pagina.anterior.titulo }}|sig={{ pagina.siguiente.titulo }}{% fin %}")
        escribir(p / "lista.html", "{% para e en sitio.entradas %}{{ e.url }};{% fin %}")
        escribir(p / "etiqueta.html", "{{ etiqueta.nombre }}={% para e en etiqueta.entradas %}{{ e.titulo }},{% fin %}")
        c = self.sitio / "contenido"
        escribir(c / "index.md", "---\nplantilla: lista.html\n---\nPortada")
        escribir(c / "blog" / "a.md", "---\ntitulo: A\nfecha: 2026-01-01\netiquetas: Python, web, python\n---\nPrimer *párrafo* largo.")
        escribir(c / "blog" / "b.md", "---\ntitulo: B & C\nfecha: 2026-02-01\netiquetas: python\nresumen: Resumen propio\n---\nTexto")
        escribir(c / "blog" / "c.md", "---\ntitulo: Z\nfecha: 2026-03-01\nborrador: sí\n---\nOculta")

    def tearDown(self):
        self.tmp.cleanup()

    def leer(self, ruta):
        return (self.sitio / "salida" / ruta).read_text(encoding="utf-8")

    def test_entradas_ordenadas_y_plantilla_por_pagina(self):
        construir(self.sitio)
        self.assertEqual(self.leer("index.html"), "blog/b.html;blog/a.html;")

    def test_entrada_usa_su_plantilla_y_enlaza_vecinas(self):
        construir(self.sitio)
        self.assertEqual(self.leer("blog/a.html"), "[E:A|ant=|sig=B &amp; C]")
        self.assertEqual(self.leer("blog/b.html"), "[E:B &amp; C|ant=A|sig=]")

    def test_paginas_de_etiquetas(self):
        resultado = construir(self.sitio)
        self.assertEqual(sorted(resultado.extras), ["etiquetas/python.html", "etiquetas/web.html", "feed.xml"])
        # 'Python' y 'python' se agrupan (se muestra el nombre de la entrada más nueva) y A no se repite.
        self.assertEqual(self.leer("etiquetas/python.html"), "python=B &amp; C,A,")

    def test_feed_rss_valido(self):
        construir(self.sitio)
        canal = ET.fromstring(self.leer("feed.xml")).find("channel")
        self.assertEqual(canal.findtext("title"), "Blog <de> prueba")
        items = canal.findall("item")
        self.assertEqual([i.findtext("link") for i in items], ["https://x.com/blog/b.html", "https://x.com/blog/a.html"])
        self.assertEqual(items[0].findtext("description"), "Resumen propio")
        self.assertEqual(items[1].findtext("description"), "Primer párrafo largo.")
        self.assertEqual(items[0].findtext("pubDate"), "Sun, 01 Feb 2026 00:00:00 +0000")

    def test_sin_url_no_hay_feed_y_borradores_opcionales(self):
        escribir(self.sitio / "sitio.json", "{}")
        resultado = construir(self.sitio, incluir_borradores=True)
        self.assertNotIn("feed.xml", resultado.extras)
        self.assertTrue(self.leer("index.html").startswith("blog/c.html;"))

    def test_error_de_plantilla_no_borra_la_salida_anterior(self):
        construir(self.sitio)
        escribir(self.sitio / "plantillas" / "lista.html", "{% si x %}sin cerrar")
        with self.assertRaisesRegex(ErrorSitio, "lista.html, línea 1: falta cerrar"):
            construir(self.sitio)
        self.assertTrue((self.sitio / "salida" / "index.html").exists())

    def test_plantilla_pedida_que_no_existe(self):
        escribir(self.sitio / "contenido" / "rara.md", "---\nplantilla: no-hay.html\n---\nx")
        with self.assertRaisesRegex(ErrorSitio, "no existe la plantilla 'no-hay.html'"):
            construir(self.sitio)


class TestNuevo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_sitio_nuevo_se_construye(self):
        carpeta = self.base / "mi-blog"
        creados = crear_sitio(carpeta, titulo='El "blog"', hoy=datetime.date(2026, 12, 8))
        self.assertIn("plantillas/base.html", creados)
        self.assertEqual(json.loads((carpeta / "sitio.json").read_text(encoding="utf-8"))["titulo"], 'El "blog"')
        resultado = construir(carpeta)
        self.assertEqual(len(resultado.paginas), 3)
        portada = (carpeta / "salida" / "index.html").read_text(encoding="utf-8")
        self.assertIn("Mi primera entrada", portada)
        self.assertIn('href="etiquetas/general.html"', portada)
        self.assertIn('aria-current="page">Inicio', portada)
        entrada = (carpeta / "salida" / "blog" / "primera-entrada.html").read_text(encoding="utf-8")
        self.assertIn("8 de diciembre de 2026", entrada)
        self.assertIn('href="../estilo.css"', entrada)

    def test_no_pisa_una_carpeta_con_cosas(self):
        (self.base / "lleno").mkdir()
        (self.base / "lleno" / "x.txt").write_text("x")
        with self.assertRaisesRegex(ErrorSitio, "no está vacía"):
            crear_sitio(self.base / "lleno")

    def test_entrada_nueva_es_borrador(self):
        crear_sitio(self.base / "s")
        ruta = crear_entrada(self.base / "s", "¡Mi Segunda Entrada!", ["python", "web"],
                             hoy=datetime.date(2026, 12, 9))
        self.assertEqual(ruta.name, "mi-segunda-entrada.md")
        texto = ruta.read_text(encoding="utf-8")
        self.assertIn("fecha: 2026-12-09\netiquetas: python, web\nborrador: sí", texto)
        self.assertEqual(construir(self.base / "s").borradores, 1)
        with self.assertRaisesRegex(ErrorSitio, "ya existe"):
            crear_entrada(self.base / "s", "Mi segunda entrada")

    def test_cli_nuevo(self):
        carpeta = self.base / "cli"
        with redirect_stdout(io.StringIO()) as salida:
            self.assertEqual(main(["nuevo", "sitio", str(carpeta), "--titulo", "Desde la CLI"]), 0)
            self.assertEqual(main(["nuevo", "entrada", "Otra", "--sitio", str(carpeta), "--etiquetas", "a, b"]), 0)
            self.assertEqual(main(["construir", str(carpeta), "--borradores"]), 0)
        self.assertIn("4 páginas", salida.getvalue())
        self.assertTrue((carpeta / "salida" / "etiquetas" / "b.html").exists())


if __name__ == "__main__":
    unittest.main()
