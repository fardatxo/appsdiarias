"""Tests del frontmatter, las plantillas y la construcción de un sitio completo."""

import datetime
import tempfile
import unittest
from pathlib import Path

from minisitio import frontmatter
from minisitio.cli import main
from minisitio.constructor import ErrorSitio, construir, rellenar_plantilla


class TestFrontmatter(unittest.TestCase):
    def test_sin_metadatos(self):
        self.assertEqual(frontmatter.separar("# Hola"), ({}, "# Hola"))

    def test_tipos(self):
        meta, cuerpo = frontmatter.separar(
            "---\ntitulo: \"Hola: mundo\"\nfecha: 2026-12-07\netiquetas: a, b ,\n"
            "borrador: sí\norden: 3\n# comentario\n---\ntexto"
        )
        self.assertEqual(meta["titulo"], "Hola: mundo")
        self.assertEqual(meta["fecha"], datetime.date(2026, 12, 7))
        self.assertEqual(meta["etiquetas"], ["a", "b"])
        self.assertIs(meta["borrador"], True)
        self.assertEqual(meta["orden"], 3)
        self.assertEqual(cuerpo, "texto")

    def test_errores(self):
        with self.assertRaisesRegex(frontmatter.ErrorFrontmatter, "no se cierra"):
            frontmatter.separar("---\ntitulo: x\n")
        with self.assertRaisesRegex(frontmatter.ErrorFrontmatter, "línea 2"):
            frontmatter.separar("---\nsin dos puntos\n---\n")
        with self.assertRaisesRegex(frontmatter.ErrorFrontmatter, "fecha no válida"):
            frontmatter.separar("---\nfecha: 7/12/2026\n---\n")


class TestPlantilla(unittest.TestCase):
    def test_variables_anidadas_y_escape(self):
        ctx = {"pagina": {"titulo": "<A & B>"}, "contenido": "<p>hola</p>"}
        self.assertEqual(
            rellenar_plantilla("{{ pagina.titulo }}|{{contenido}}|{{ nada.de.nada }}", ctx),
            "&lt;A &amp; B&gt;|<p>hola</p>|",
        )

    def test_listas_se_unen_con_comas(self):
        self.assertEqual(rellenar_plantilla("{{ x }}", {"x": ["a", "b"]}), "a, b")


class TestConstruir(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.sitio = Path(self.tmp.name)
        (self.sitio / "contenido" / "blog").mkdir(parents=True)
        (self.sitio / "plantillas").mkdir()
        (self.sitio / "estaticos" / "img").mkdir(parents=True)
        (self.sitio / "sitio.json").write_text('{"titulo": "Prueba"}', encoding="utf-8")
        (self.sitio / "plantillas" / "base.html").write_text(
            "<title>{{ pagina.titulo }} - {{ sitio.titulo }}</title><a href='{{ raiz }}index.html'></a>{{ contenido }}",
            encoding="utf-8",
        )
        (self.sitio / "estaticos" / "img" / "logo.txt").write_text("logo", encoding="utf-8")
        (self.sitio / "contenido" / "index.md").write_text("# Portada\n\nHola", encoding="utf-8")
        (self.sitio / "contenido" / "blog" / "post.md").write_text(
            "---\ntitulo: Mi post\n---\nTexto", encoding="utf-8"
        )
        (self.sitio / "contenido" / "blog" / "oculto.md").write_text(
            "---\nborrador: sí\n---\nNo", encoding="utf-8"
        )

    def tearDown(self):
        self.tmp.cleanup()

    def leer(self, ruta):
        return (self.sitio / "salida" / ruta).read_text(encoding="utf-8")

    def test_construye_paginas_y_copia_estaticos(self):
        resultado = construir(self.sitio)
        self.assertEqual(len(resultado.paginas), 2)
        self.assertEqual(resultado.borradores, 1)
        self.assertEqual(resultado.estaticos, 1)
        # Título sacado del primer encabezado y enlace a la raíz sin prefijo.
        self.assertIn("<title>Portada - Prueba</title><a href='index.html'>", self.leer("index.html"))
        # En una subcarpeta, la raíz es '../'.
        self.assertIn("<a href='../index.html'>", self.leer("blog/post.html"))
        self.assertIn("<p>Texto</p>", self.leer("blog/post.html"))
        self.assertFalse((self.sitio / "salida" / "blog" / "oculto.html").exists())
        self.assertEqual(self.leer("img/logo.txt"), "logo")

    def test_borradores_opcionales(self):
        construir(self.sitio, incluir_borradores=True)
        self.assertTrue((self.sitio / "salida" / "blog" / "oculto.html").exists())

    def test_limpia_la_salida_anterior(self):
        (self.sitio / "salida").mkdir()
        (self.sitio / "salida" / "vieja.html").write_text("x", encoding="utf-8")
        construir(self.sitio)
        self.assertFalse((self.sitio / "salida" / "vieja.html").exists())

    def test_errores_claros(self):
        (self.sitio / "contenido" / "malo.md").write_text("---\nfecha: ayer\n---\n", encoding="utf-8")
        with self.assertRaisesRegex(ErrorSitio, "malo.md: fecha no válida"):
            construir(self.sitio)
        with self.assertRaisesRegex(ErrorSitio, "no encuentro la carpeta"):
            construir(self.sitio / "no-existe")

    def test_cli_devuelve_codigo_de_error(self):
        self.assertEqual(main(["construir", str(self.sitio / "no-existe")]), 1)


if __name__ == "__main__":
    unittest.main()
