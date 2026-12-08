"""Tests del motor de plantillas: variables, filtros, si, para, incluir y herencia."""

import datetime
import unittest

from minisitio.plantillas import Entorno, ErrorPlantilla, Seguro, compilar_expresion, slug


def r(texto, **contexto):
    """Atajo: renderiza un texto de plantilla con el contexto dado."""
    return Entorno().renderizar_texto(texto, contexto)


class TestExpresiones(unittest.TestCase):
    def test_literales_y_variables(self):
        ctx = {"a": {"b": [10, 20]}, "n": 3}
        self.assertEqual(compilar_expresion("a.b.1")(ctx), 20)
        self.assertEqual(compilar_expresion("'hola'")(ctx), "hola")
        self.assertEqual(compilar_expresion("-2.5")(ctx), -2.5)
        self.assertIsNone(compilar_expresion("a.x.y")(ctx))
        self.assertIsNone(compilar_expresion("a.b.9")(ctx))

    def test_logica_y_comparaciones(self):
        ctx = {"n": 3, "lista": ["x", "y"]}
        casos = {
            "n == 3": True, "n != 3": False, "n >= 3 and n < 4": True,
            "n > 5 or n < 1": False, "not n": False, "no n == 4": True,
            "'x' in lista": True, "'z' not in lista": True, "'z' en lista": False,
            "(n > 1 y n < 2) o verdadero": True, "n > nada": False,
        }
        for texto, esperado in casos.items():
            with self.subTest(texto=texto):
                self.assertEqual(compilar_expresion(texto)(ctx), esperado)

    def test_expresion_mal_escrita(self):
        for texto in ("n ==", "a b", "x | no_existe", "f(1"):
            with self.subTest(texto=texto), self.assertRaises(ValueError):
                compilar_expresion(texto)


class TestVariablesYFiltros(unittest.TestCase):
    def test_escape_y_seguro(self):
        self.assertEqual(r("{{ x }}", x="<b>&"), "&lt;b&gt;&amp;")
        self.assertEqual(r("{{ x | seguro }}", x="<b>"), "<b>")
        self.assertEqual(r("{{ x }}", x=Seguro("<b>")), "<b>")
        self.assertEqual(r("[{{ nada }}]"), "[]")

    def test_filtros_de_texto(self):
        self.assertEqual(r("{{ t | mayusculas }}", t="hola"), "HOLA")
        self.assertEqual(r("{{ t | capitalizar }}", t="hola"), "Hola")
        self.assertEqual(r("{{ l | unir(' / ') }}", l=["a", "b"]), "a / b")
        self.assertEqual(r("{{ l | longitud }}", l=[1, 2, 3]), "3")
        self.assertEqual(r("{{ x | por_defecto('—') }}"), "—")
        self.assertEqual(r("{{ t | recortar(10) }}", t="uno dos tres cuatro"), "uno dos…")
        self.assertEqual(r("{{ t | slug }}", t="¡Hola, Señor Árbol!"), "hola-senor-arbol")
        self.assertEqual(r("{{ t | sin_html }}", t="<p>a <b>b</b></p>"), "a b")
        self.assertEqual(r("{{ l | limite(2) | invertir | primero }}", l=[1, 2, 3]), "2")
        # Alias en inglés.
        self.assertEqual(r("{{ t | upper }}", t="x"), "X")

    def test_filtro_fecha(self):
        d = datetime.date(2026, 3, 5)
        self.assertEqual(r("{{ d | fecha }}", d=d), "5 de marzo de 2026")
        self.assertEqual(r('{{ d | fecha("corto") }}', d=d), "05/03/2026")
        self.assertEqual(r('{{ d | fecha("rfc822") }}', d=d), "Thu, 05 Mar 2026 00:00:00 +0000")
        self.assertEqual(r('{{ d | fecha("%Y") }}', d=d), "2026")
        self.assertEqual(r("{{ d | fecha }}", d=None), "")

    def test_slug_vacio(self):
        self.assertEqual(slug("¿?"), "sin-nombre")


class TestEstructuras(unittest.TestCase):
    def test_si_sinosi_sino(self):
        plantilla = "{% si n > 10 %}grande{% sinosi n > 5 %}mediano{% sino %}pequeño{% fin %}"
        self.assertEqual(r(plantilla, n=20), "grande")
        self.assertEqual(r(plantilla, n=7), "mediano")
        self.assertEqual(r(plantilla, n=1), "pequeño")
        # Sintaxis en inglés.
        self.assertEqual(r("{% if x %}sí{% else %}no{% endif %}", x=0), "no")

    def test_para_con_bucle_y_vacio(self):
        plantilla = "{% para x en l %}{{ bucle.indice }}:{{ x }}{% si no bucle.ultimo %},{% fin %}{% sino %}vacía{% fin %}"
        self.assertEqual(r(plantilla, l=["a", "b", "c"]), "1:a,2:b,3:c")
        self.assertEqual(r(plantilla, l=[]), "vacía")
        self.assertEqual(r(plantilla), "vacía")
        # La variable del bucle no se escapa fuera.
        self.assertEqual(r("{% for x in l %}{% endfor %}[{{ x }}]", l=[1]), "[]")

    def test_etiquetas_solas_en_su_linea_no_dejan_huecos(self):
        plantilla = "<ul>\n{% para x en l %}\n  <li>{{ x }}</li>\n{% fin %}\n</ul>\n{# nota #}\nfin"
        self.assertEqual(r(plantilla, l=[1, 2]), "<ul>\n  <li>1</li>\n  <li>2</li>\n</ul>\nfin")

    def test_errores_con_linea(self):
        casos = {
            "a\n{% si x %}": "línea 2: falta cerrar el 'si'",
            "{% fin %}": "sin nada que cerrar",
            "{% para x %}{% fin %}": "para elemento en lista",
            "{% si x %}{% finpara %}": "cierra un 'si'",
            "{% repetir %}": "etiqueta desconocida",
            "\n\n{{ x | inventado }}": "línea 3: filtro desconocido",
            "{% sino %}": "fuera de un 'si'",
        }
        for texto, mensaje in casos.items():
            with self.subTest(texto=texto), self.assertRaisesRegex(ErrorPlantilla, mensaje):
                r(texto)


class TestIncluirYHerencia(unittest.TestCase):
    def setUp(self):
        self.entorno = Entorno(plantillas={
            "base.html": "<title>{% bloque titulo %}Base{% fin %}</title>"
                         "{% bloque cuerpo %}cuerpo base{% fin %}{% incluir 'pie.html' %}",
            "pie.html": "<footer>{{ autor }}</footer>",
            "hija.html": "{% extiende 'base.html' %}texto ignorado{% bloque cuerpo %}hija {{ autor }}{% fin %}",
            "nieta.html": "{% extiende \"hija.html\" %}{% bloque titulo %}Nieta{% fin %}",
            "ciclo.html": "{% extiende 'ciclo.html' %}",
        })

    def test_herencia_y_include(self):
        self.assertEqual(self.entorno.renderizar("hija.html", {"autor": "Adri"}),
                         "<title>Base</title>hija Adri<footer>Adri</footer>")

    def test_herencia_en_varios_niveles(self):
        self.assertEqual(self.entorno.renderizar("nieta.html", {"autor": "A"}),
                         "<title>Nieta</title>hija A<footer>A</footer>")

    def test_ciclos_y_plantillas_que_no_existen(self):
        with self.assertRaisesRegex(ErrorPlantilla, "ciclo"):
            self.entorno.renderizar("ciclo.html", {})
        with self.assertRaisesRegex(ErrorPlantilla, "no existe"):
            self.entorno.renderizar("otra.html", {})

    def test_bloque_repetido(self):
        with self.assertRaisesRegex(ErrorPlantilla, "repetido"):
            r("{% bloque a %}{% fin %}{% bloque a %}{% fin %}")


if __name__ == "__main__":
    unittest.main()
