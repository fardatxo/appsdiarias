"""Tests del día 3: tablas, tabla de contenidos, comprobador de enlaces, servidor y errores."""

import io
import json
import os
import shutil
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from minisitio import enlaces, markdown
from minisitio.cli import main
from minisitio.constructor import ErrorSitio, cargar_config, construir
from minisitio.nuevo import crear_sitio
from minisitio.servidor import RUTA_ESTADO, Vigilante, crear_servidor, huella


def escribir(ruta, texto):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto, encoding="utf-8")


def ejecutar(argv):
    """Ejecuta la CLI y devuelve (código, salida, errores)."""
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        codigo = main(argv)
    return codigo, out.getvalue(), err.getvalue()


class TestTablas(unittest.TestCase):
    def test_tabla_con_alineaciones(self):
        h = markdown.convertir("| A | B | C |\n|:--|--:|:-:|\n| 1 | **2** | 3 |")
        self.assertIn("<thead>", h)
        self.assertIn('<th style="text-align: left">A</th>', h)
        self.assertIn('<td style="text-align: right"><strong>2</strong></td>', h)
        self.assertIn('<td style="text-align: center">3</td>', h)

    def test_sin_barras_en_los_bordes_y_barra_escapada(self):
        h = markdown.convertir("a | b\n--- | ---\nx \\| y | z")
        self.assertIn("<th>a</th><th>b</th>", h)
        self.assertIn("<td>x | y</td><td>z</td>", h)

    def test_filas_cortas_se_rellenan_y_largas_se_recortan(self):
        h = markdown.convertir("| a | b |\n|---|---|\n| 1 |\n| 1 | 2 | 3 |")
        self.assertIn("<tr><td>1</td><td></td></tr>", h)
        self.assertNotIn("<td>3</td>", h)

    def test_tabla_solo_cabecera(self):
        h = markdown.convertir("| a |\n|---|")
        self.assertIn("<table>", h)
        self.assertNotIn("<tbody>", h)

    def test_tabla_justo_despues_de_un_parrafo(self):
        h = markdown.convertir("Texto previo\n| a | b |\n|---|---|\n| 1 | 2 |\n\nFin")
        self.assertTrue(h.startswith("<p>Texto previo</p>\n<table>"))
        self.assertTrue(h.endswith("<p>Fin</p>"))

    def test_barra_suelta_no_es_tabla(self):
        h = markdown.convertir("uno | dos\nsigue el párrafo")
        self.assertEqual(h, "<p>uno | dos\nsigue el párrafo</p>")

    def test_escapa_html_en_celdas(self):
        self.assertIn("<td>&lt;b&gt;</td>", markdown.convertir("|x|\n|-|\n|<b>|"))


class TestIndice(unittest.TestCase):
    DOC = "# T\n\n[indice]\n\n## Uno\n### Uno.a\n### Uno.b\n## Dos & tres\n#### Hondo\n## Uno\n"

    def test_encabezados_recogidos(self):
        _, encabezados = markdown.convertir_con_indice(self.DOC)
        self.assertEqual([e["nivel"] for e in encabezados], [1, 2, 3, 3, 2, 4, 2])
        self.assertEqual(encabezados[4], {"nivel": 2, "id": "dos-tres", "texto": "Dos & tres"})
        self.assertEqual(encabezados[-1]["id"], "uno-2")  # repetido → sufijo

    def test_marcador_sustituido_por_listas_anidadas(self):
        h = markdown.convertir(self.DOC)
        self.assertNotIn("[indice]", h)
        self.assertIn('<nav class="indice"><ul><li><a href="#uno">Uno</a><ul>'
                      '<li><a href="#uno-a">Uno.a</a></li><li><a href="#uno-b">Uno.b</a></li>'
                      '</ul></li><li><a href="#dos-tres">Dos &amp; tres</a></li>'
                      '<li><a href="#uno-2">Uno</a></li></ul></nav>', h)
        self.assertNotIn("#hondo", h.split("</nav>")[0])  # nivel 4 fuera del índice

    def test_marcador_toc_y_sin_encabezados(self):
        self.assertEqual(markdown.convertir("[TOC]\n\ntexto"), "\n<p>texto</p>")
        self.assertIn('class="indice"', markdown.convertir("[TOC]\n## a"))

    def test_indice_vacio(self):
        self.assertEqual(markdown.indice_html([]), "")

    def test_encabezados_dentro_de_citas_tambien_cuentan(self):
        _, encabezados = markdown.convertir_con_indice("## a\n> ## a")
        self.assertEqual([e["id"] for e in encabezados], ["a", "a-2"])

    def test_negrita_en_dos_lineas(self):
        self.assertEqual(markdown.convertir("**muy\nimportante**"),
                         "<p><strong>muy\nimportante</strong></p>")

    def test_indice_en_las_plantillas(self):
        with tempfile.TemporaryDirectory() as tmp:
            sitio = Path(tmp)
            escribir(sitio / "plantillas/base.html",
                     "{{ pagina.indice | longitud }}|{{ pagina.indice_html }}|{{ pagina.indice.0.texto }}")
            escribir(sitio / "contenido/a.md", "# T\n## Uno\n### Dos\n#### Tres")
            construir(sitio)
            html = (sitio / "salida/a.html").read_text(encoding="utf-8")
            self.assertTrue(html.startswith('2|<ul><li><a href="#uno">Uno</a><ul>'))
            self.assertTrue(html.endswith("|Uno"))


class TestEnlaces(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.salida = Path(self.tmp.name)
        escribir(self.salida / "index.html",
                 '<h1 id="arriba">x</h1>\n<a href="blog/a.html">a</a>\n<a href="#arriba">ok</a>\n'
                 '<a href="#nada">mal</a>\n<a href="https://ejemplo.com/x">ext</a>\n'
                 '<a href="mailto:a@b.c">m</a>\n<img src="falta.png">\n<a href="blog/">carpeta</a>\n'
                 '<a href="../fuera.html">fuera</a>\n<a href="/blog/a.html#sec">abs</a>\n<a href="">vacío</a>')
        escribir(self.salida / "blog/index.html", "<p>índice del blog</p>")
        escribir(self.salida / "blog/a.html",
                 '<h2 id="sec">s</h2><a name="viejo"></a><link href="../estilo.css">'
                 '<a href="../index.html#arriba">i</a><a href="a.html#viejo">n</a>'
                 '<a href="../index.html#zzz">roto</a><a href="mi%20foto.png?v=2">foto</a>')
        escribir(self.salida / "estilo.css", "")
        escribir(self.salida / "blog/mi foto.png", "")

    def tearDown(self):
        self.tmp.cleanup()

    def test_encuentra_los_rotos(self):
        rotos, total = enlaces.comprobar(self.salida)
        self.assertEqual(total, 12)
        resumen = sorted((r.origen, r.enlace) for r in rotos)
        self.assertEqual(resumen, [
            ("blog/a.html", "../index.html#zzz"),
            ("index.html", "#nada"),
            ("index.html", "../fuera.html"),
            ("index.html", "falta.png"),
        ])

    def test_mensaje_con_linea(self):
        rotos, _ = enlaces.comprobar(self.salida)
        nada = next(r for r in rotos if r.enlace == "#nada")
        self.assertEqual(nada.linea, 4)
        self.assertIn("index.html:4: #nada", str(nada))

    def test_externos(self):
        for enlace in ("http://a", "https://a", "mailto:x", "data:image/png;base64,x", "//cdn.x/y.js"):
            self.assertTrue(enlaces.es_externo(enlace), enlace)
        for enlace in ("a.html", "../b.html", "#c", "/d.html"):
            self.assertFalse(enlaces.es_externo(enlace), enlace)

    def test_sitio_de_ejemplo_sin_enlaces_rotos(self):
        ejemplo = Path(__file__).resolve().parent.parent / "ejemplo"
        with tempfile.TemporaryDirectory() as tmp:
            copia = Path(tmp) / "ejemplo"
            shutil.copytree(ejemplo, copia, ignore=shutil.ignore_patterns("salida"))
            construir(copia)
            rotos, total = enlaces.comprobar(copia / "salida")
            self.assertEqual(rotos, [])
            self.assertGreater(total, 50)


class TestCliDia3(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.sitio = Path(self.tmp.name) / "s"
        escribir(self.sitio / "plantillas/base.html", "{{ contenido }}")
        escribir(self.sitio / "contenido/index.md", "[otra](otra.html)")

    def tearDown(self):
        self.tmp.cleanup()

    def test_comprobar_devuelve_1_con_rotos_y_0_sin_ellos(self):
        codigo, salida, _ = ejecutar(["comprobar", str(self.sitio)])
        self.assertEqual(codigo, 1)
        self.assertIn("index.html:1: otra.html → no existe otra.html", salida)
        escribir(self.sitio / "contenido/otra.md", "hola")
        codigo, salida, _ = ejecutar(["comprobar", str(self.sitio)])
        self.assertEqual(codigo, 0)
        self.assertIn("los 1 enlaces internos funcionan", salida)

    def test_construir_con_comprobar(self):
        codigo, salida, _ = ejecutar(["construir", str(self.sitio), "--comprobar"])
        self.assertEqual(codigo, 1)
        self.assertIn("1 enlaces rotos", salida)

    def test_comprobar_sin_construir_sin_salida(self):
        codigo, _, err = ejecutar(["comprobar", str(self.sitio), "--sin-construir"])
        self.assertEqual(codigo, 1)
        self.assertIn("construye el sitio primero", err)

    def test_fichero_que_no_es_utf8(self):
        (self.sitio / "contenido/latin.md").write_bytes("canción".encode("latin-1"))
        codigo, _, err = ejecutar(["construir", str(self.sitio)])
        self.assertEqual(codigo, 1)
        self.assertIn("latin.md: no está guardado en UTF-8", err)

    def test_convertir_fichero_inexistente(self):
        codigo, _, err = ejecutar(["convertir", str(self.sitio / "no.md")])
        self.assertEqual(codigo, 1)
        self.assertIn("no.md", err)

    def test_salida_peligrosa_rechazada(self):
        for valor in (".", "contenido", "../fuera", "/tmp/x", ""):
            escribir(self.sitio / "sitio.json", json.dumps({"salida": valor}))
            if valor == "":
                self.assertEqual(cargar_config(self.sitio)["salida"], "salida")  # vacío → por defecto
                continue
            with self.assertRaisesRegex(ErrorSitio, "salida' no válida"):
                cargar_config(self.sitio)
        escribir(self.sitio / "sitio.json", json.dumps({"salida": "publico/web"}))
        self.assertEqual(cargar_config(self.sitio)["salida"], "publico/web")

    def test_sitio_json_que_no_es_objeto(self):
        escribir(self.sitio / "sitio.json", "[1, 2]")
        with self.assertRaisesRegex(ErrorSitio, "debe ser un objeto"):
            cargar_config(self.sitio)

    def test_servir_carpeta_que_no_es_un_sitio(self):
        codigo, _, err = ejecutar(["servir", str(Path(self.tmp.name) / "nada")])
        self.assertEqual(codigo, 1)
        self.assertIn("no encuentro", err)

    def test_sitio_nuevo_pasa_la_comprobacion(self):
        nuevo = Path(self.tmp.name) / "nuevo"
        with redirect_stdout(io.StringIO()):
            crear_sitio(nuevo, titulo="Prueba")
        codigo, salida, _ = ejecutar(["comprobar", str(nuevo)])
        self.assertEqual(codigo, 0, salida)


class TestServidor(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.sitio = Path(self.tmp.name)
        escribir(self.sitio / "plantillas/base.html", "<html><body>{{ contenido }}</body></html>")
        escribir(self.sitio / "contenido/index.md", "hola")
        escribir(self.sitio / "estaticos/estilo.css", "body{}")

    def tearDown(self):
        self.tmp.cleanup()

    def test_huella_y_vigilante(self):
        vigilante = Vigilante(self.sitio)
        self.assertEqual(len(huella(self.sitio)), 3)
        self.assertFalse(vigilante.hay_cambios())
        escribir(self.sitio / "contenido/nueva.md", "x")
        self.assertTrue(vigilante.hay_cambios())
        self.assertFalse(vigilante.hay_cambios())  # ya está al día
        (self.sitio / "contenido/nueva.md").unlink()
        self.assertTrue(vigilante.hay_cambios())
        # Lo que se genera en salida/ no cuenta como cambio (si no, bucle infinito).
        construir(self.sitio)
        self.assertFalse(vigilante.hay_cambios())

    def test_detecta_cambio_de_contenido_con_el_mismo_tamano(self):
        vigilante = Vigilante(self.sitio)
        ruta = self.sitio / "contenido/index.md"
        info = ruta.stat()
        ruta.write_text("hole", encoding="utf-8")  # mismo tamaño que "hola": cuenta la fecha
        os.utime(ruta, ns=(info.st_atime_ns, info.st_mtime_ns + 1_000_000))
        self.assertTrue(vigilante.hay_cambios())

    def _get(self, url):
        with urllib.request.urlopen(url, timeout=5) as r:
            return r.status, r.headers, r.read().decode("utf-8")

    def test_sirve_inyecta_script_y_estado(self):
        servidor, estado = crear_servidor(self.sitio, puerto=0)
        hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
        hilo.start()
        try:
            self.assertIsNotNone(estado.reconstruir())
            base = f"http://127.0.0.1:{servidor.server_address[1]}"
            codigo, cabeceras, cuerpo = self._get(base + "/")
            self.assertEqual(codigo, 200)
            self.assertIn("<p>hola</p>", cuerpo)
            self.assertIn(RUTA_ESTADO, cuerpo)
            self.assertLess(cuerpo.index(RUTA_ESTADO), cuerpo.index("</body>"))
            self.assertEqual(cabeceras["Cache-Control"], "no-store")
            # Los ficheros en disco no llevan el script: solo lo que se sirve.
            self.assertNotIn(RUTA_ESTADO, (self.sitio / "salida/index.html").read_text(encoding="utf-8"))
            # El CSS se sirve tal cual.
            _, cabeceras, css = self._get(base + "/estilo.css")
            self.assertEqual(css, "body{}")
            self.assertIn("css", cabeceras["Content-Type"])

            self.assertEqual(json.loads(self._get(base + RUTA_ESTADO)[2]), {"version": 1, "error": None})
            # Una plantilla rota: la versión sube, se guarda el error y la salida anterior se queda.
            escribir(self.sitio / "plantillas/base.html", "{% si x %}sin cerrar")
            self.assertIsNone(estado.reconstruir())
            datos = json.loads(self._get(base + RUTA_ESTADO)[2])
            self.assertEqual(datos["version"], 2)
            self.assertIn("falta cerrar el 'si'", datos["error"])
            self.assertIn("<p>hola</p>", self._get(base + "/index.html")[2])
            # Al arreglarla, el error desaparece.
            escribir(self.sitio / "plantillas/base.html", "<body>{{ contenido }}</body>")
            estado.reconstruir()
            self.assertEqual(json.loads(self._get(base + RUTA_ESTADO)[2]), {"version": 3, "error": None})
            # 404 para lo que no existe.
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                self._get(base + "/no-existe.html")
            self.assertEqual(ctx.exception.code, 404)
        finally:
            servidor.shutdown()
            servidor.server_close()

    def test_bucle_servir_reconstruye_al_cambiar(self):
        from minisitio import servidor as modulo
        mensajes = []

        # Se para el bucle lanzando KeyboardInterrupt (como Ctrl+C) tras la 2ª construcción.
        def escribir_y_parar(texto):
            mensajes.append(texto)
            if sum("construido" in m for m in mensajes) == 2:
                raise KeyboardInterrupt

        # Un poco después de arrancar (con el vigilante ya creado), alguien guarda un cambio.
        cambio = threading.Timer(0.4, escribir, (self.sitio / "contenido/index.md", "cambiado"))
        cambio.start()
        self.addCleanup(cambio.cancel)
        # Red de seguridad: si no se detectara el cambio, otro cambio desbloquea el bucle
        # (y el test falla porque el contenido no es "cambiado").
        seguridad = threading.Timer(4, escribir, (self.sitio / "contenido/index.md", "otro"))
        seguridad.start()
        self.addCleanup(seguridad.cancel)
        inicio = time.time()
        try:
            modulo.servir(self.sitio, puerto=0, intervalo=0.05, escribir=escribir_y_parar)
        except KeyboardInterrupt:
            pass
        self.assertLess(time.time() - inicio, 5)
        self.assertEqual(sum("construido" in m for m in mensajes), 2)
        self.assertIn("cambiado", (self.sitio / "salida/index.html").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
