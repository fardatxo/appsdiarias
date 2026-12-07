"""Tests del conversor de Markdown."""

import unittest

from minisitio.markdown import convertir, convertir_en_linea, extraer_titulo, generar_id


class TestEnLinea(unittest.TestCase):
    def test_negrita_y_cursiva(self):
        self.assertEqual(convertir_en_linea("**a** y *b*"), "<strong>a</strong> y <em>b</em>")
        self.assertEqual(convertir_en_linea("__a__ y _b_"), "<strong>a</strong> y <em>b</em>")

    def test_guion_bajo_dentro_de_palabra_no_es_cursiva(self):
        self.assertEqual(convertir_en_linea("mi_variable_larga"), "mi_variable_larga")

    def test_tachado(self):
        self.assertEqual(convertir_en_linea("~~no~~"), "<del>no</del>")

    def test_codigo_protege_su_contenido(self):
        self.assertEqual(convertir_en_linea("`a*b*c <x>`"), "<code>a*b*c &lt;x&gt;</code>")

    def test_enlace_e_imagen(self):
        self.assertEqual(convertir_en_linea("[web](https://a.es)"), '<a href="https://a.es">web</a>')
        self.assertEqual(convertir_en_linea("![gato](gato.png)"), '<img src="gato.png" alt="gato">')

    def test_enlace_con_formato_dentro(self):
        self.assertEqual(convertir_en_linea("[**hola**](x.html)"), '<a href="x.html"><strong>hola</strong></a>')

    def test_escapa_html(self):
        self.assertEqual(convertir_en_linea("1 < 2 & <b>"), "1 &lt; 2 &amp; &lt;b&gt;")


class TestBloques(unittest.TestCase):
    def test_encabezados_con_id(self):
        self.assertEqual(convertir("# Hola"), '<h1 id="hola">Hola</h1>')
        self.assertEqual(convertir("### Año ñu ###"), '<h3 id="ano-nu">Año ñu</h3>')

    def test_ids_repetidos_llevan_sufijo(self):
        html = convertir("## Uso\n\n## Uso")
        self.assertIn('id="uso"', html)
        self.assertIn('id="uso-2"', html)

    def test_parrafos_separados_por_linea_vacia(self):
        self.assertEqual(convertir("uno\ndos\n\ntres"), "<p>uno\ndos</p>\n<p>tres</p>")

    def test_lista_sin_numeros(self):
        self.assertEqual(convertir("- a\n* b\n+ c"), "<ul>\n<li>a</li>\n<li>b</li>\n<li>c</li>\n</ul>")

    def test_lista_numerada_y_continuacion(self):
        self.assertEqual(
            convertir("1. primero\n   sigue\n2. segundo"),
            "<ol>\n<li>primero sigue</li>\n<li>segundo</li>\n</ol>",
        )

    def test_lista_corta_el_parrafo(self):
        self.assertEqual(convertir("texto\n- a"), "<p>texto</p>\n<ul>\n<li>a</li>\n</ul>")

    def test_bloque_de_codigo(self):
        html = convertir("```python\nx = 1 < 2\n# no es encabezado\n```")
        self.assertEqual(
            html, '<pre><code class="lenguaje-python">x = 1 &lt; 2\n# no es encabezado</code></pre>'
        )

    def test_bloque_de_codigo_sin_cerrar_no_se_cuelga(self):
        self.assertIn("<pre><code>a", convertir("```\na"))

    def test_cita_con_markdown_dentro(self):
        self.assertEqual(
            convertir("> **ojo**\n> sigue"), "<blockquote>\n<p><strong>ojo</strong>\nsigue</p>\n</blockquote>"
        )

    def test_separador(self):
        self.assertEqual(convertir("a\n\n---\n\nb"), "<p>a</p>\n<hr>\n<p>b</p>")
        self.assertEqual(convertir("* * *"), "<hr>")

    def test_documento_vacio(self):
        self.assertEqual(convertir(""), "")
        self.assertEqual(convertir("\n\n  \n"), "")


class TestUtilidades(unittest.TestCase):
    def test_extraer_titulo(self):
        self.assertEqual(extraer_titulo("intro\n## sub\n# Principal\n"), "Principal")
        self.assertIsNone(extraer_titulo("sin título"))

    def test_generar_id(self):
        self.assertEqual(generar_id("¿Qué es <em>esto</em>?"), "que-es-esto")
        self.assertEqual(generar_id("!!!"), "seccion")


if __name__ == "__main__":
    unittest.main()
