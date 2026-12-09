# minisitio

> ✅ Proyecto terminado en 3 días (7–9 de diciembre de 2026). Ver [PLAN.md](PLAN.md).

**Generador de sitios estáticos** hecho en Python con la biblioteca estándar: conviertes
una carpeta de ficheros Markdown en un sitio web de HTML puro (con blog, etiquetas y feed
RSS), listo para publicar en cualquier hosting gratuito. Incluye un **servidor de
desarrollo** que reconstruye y recarga el navegador al guardar, y un **comprobador de
enlaces rotos**. Sin dependencias: solo Python 3.

## Qué hace

- Convierte Markdown a HTML con un **parser propio**: encabezados (con `id` para enlazarlos),
  párrafos, listas, citas, bloques de código, separadores, **negrita**, *cursiva*,
  ~~tachado~~, `código`, enlaces e imágenes. El HTML que escribas se escapa.
- **Tablas** al estilo GitHub, con alineación por columna (`:---`, `:---:`, `---:`) y `\|`
  para escribir una barra dentro de una celda.
- **Tabla de contenidos**: escribe una línea con `[indice]` (o `[TOC]`) y se sustituye
  por una lista anidada con los `##` y `###` de la página. Las plantillas también la tienen
  en `pagina.indice` (lista) y `pagina.indice_html` (HTML ya hecho).
- Lee los **metadatos** del principio de cada página (*frontmatter*):

  ```markdown
  ---
  titulo: Hola, mundo
  fecha: 2026-12-07
  etiquetas: blog, primeros pasos
  resumen: Texto corto para la portada y el RSS (opcional)
  plantilla: entrada.html        # opcional
  borrador: no
  ---
  ```

- **Blog automático**: toda página con `fecha` es una entrada. Aparece en `sitio.entradas`
  (de la más nueva a la más antigua), con enlaces a la anterior y la siguiente, en una página
  por etiqueta (`etiquetas/<slug>.html`) y en `feed.xml` (RSS 2.0, si `sitio.json` tiene `url`).
- **Motor de plantillas propio** (estilo Jinja2, con palabras en español o en inglés):

  ```html
  {% extiende "base.html" %}
  {% bloque principal %}
    {% para entrada en sitio.entradas | limite(5) %}
      <a href="{{ raiz }}{{ entrada.url }}">{{ entrada.titulo }}</a>
      {{ entrada.fecha | fecha }}           {# → 7 de diciembre de 2026 #}
      {% si bucle.ultimo %}fin{% fin %}
    {% sino %}
      Todavía no hay entradas.
    {% fin %}
  {% fin %}
  ```

  | Etiqueta | Para qué |
  |---|---|
  | `{{ expr \| filtro(arg) }}` | mostrar un valor (se escapa el HTML salvo con `\| seguro`) |
  | `{% si %}` `{% sinosi %}` `{% sino %}` `{% fin %}` | condiciones (`and/or/not/in`, `==`, `<`...) |
  | `{% para x en lista %}` … `{% sino %}` … `{% fin %}` | bucles, con `bucle.indice`, `bucle.primero`, `bucle.ultimo` |
  | `{% incluir "pie.html" %}` | meter otra plantilla |
  | `{% extiende "base.html" %}` + `{% bloque nombre %}` | herencia (en varios niveles) |
  | `{# ... #}` | comentario |

  Filtros: `fecha` (`largo`, `corto`, `iso`, `rfc822` o formato `strftime`), `mayusculas`,
  `minusculas`, `capitalizar`, `longitud`, `unir`, `recortar`, `por_defecto`, `primero`,
  `ultimo`, `limite`, `invertir`, `slug`, `seguro`, `escapar`, `sin_html`.
  Los errores dicen la plantilla y la línea: `inicio.html, línea 12: falta cerrar el 'para'`.
- Cada página elige su plantilla: la de `plantilla:` o, si no hay, `entrada.html` (entradas),
  `pagina.html` o `base.html`.
- Se salta las páginas con `borrador: sí` (salvo con `--borradores`) y copia `estaticos/`.
- **Servidor de desarrollo** (`servir`): construye, sirve la salida con `http.server` y
  vigila `contenido/`, `plantillas/`, `estaticos/` y `sitio.json`. Al guardar un cambio
  reconstruye y el navegador se recarga solo; si algo falla, el error aparece en una franja
  roja encima de la página (y se sigue viendo la última versión buena).
- **Comprobador de enlaces** (`comprobar`): revisa cada `href`/`src` interno del HTML
  generado — que el fichero exista y que el ancla `#id` exista en la página destino — y
  dice la página y la línea de cada enlace roto. Termina con código 1 si hay alguno, así
  que sirve para scripts y CI.
- **Errores claros** en vez de trazas de Python: plantilla con fallo (con línea), metadatos
  mal escritos, `sitio.json` no válido, ficheros que no están en UTF-8, una carpeta de
  `salida` peligrosa (`.`, `contenido`, `../algo`) o un puerto ocupado.

## Cómo ejecutarlo

Solo necesitas Python 3.9 o superior. Desde esta carpeta:

```bash
python -m minisitio construir ejemplo                 # genera ejemplo/salida/
python -m minisitio servir ejemplo                    # http://127.0.0.1:8000 con recarga automática
python -m minisitio comprobar ejemplo                 # construye y busca enlaces rotos
python -m minisitio construir ejemplo --comprobar     # lo mismo, mostrando cada página
python -m minisitio nuevo sitio mi-blog --titulo "Mi blog"   # sitio nuevo listo para construir
python -m minisitio nuevo entrada "Mi segunda entrada" --sitio mi-blog --etiquetas "python, web"
python -m minisitio convertir fichero.md              # muestra el HTML de un solo fichero
python -m unittest discover -s tests -t .             # 87 tests
```

Con `servir`, abre <http://127.0.0.1:8000> y edita cualquier `.md` del ejemplo: la página
se actualiza sola. `servir` admite `--puerto 8080`, `--host 0.0.0.0` (para verlo desde el
móvil en la misma red) y `--borradores`. Sin servidor, abre `ejemplo/salida/index.html`
directamente: todos los enlaces son relativos. Las entradas nuevas nacen como
borrador: quita la línea `borrador: sí` cuando estén listas.

## Estructura

```
minisitio/
├── minisitio/
│   ├── markdown.py      # Markdown → HTML (bloques + elementos en línea)
│   ├── frontmatter.py   # metadatos entre '---'
│   ├── plantillas.py    # motor de plantillas: tokenizar → árbol → renderizar
│   ├── constructor.py   # páginas, entradas, etiquetas, feed RSS → salida/
│   ├── enlaces.py       # comprobador de enlaces rotos (html.parser)
│   ├── servidor.py      # servidor de desarrollo: vigilante + http.server + recarga
│   ├── nuevo.py         # comando `nuevo` (sitio y entrada)
│   ├── esqueleto/       # el sitio que copia `nuevo sitio`
│   └── cli.py           # subcomandos con argparse
├── ejemplo/             # sitio de ejemplo (contenido, plantillas, estáticos, sitio.json)
└── tests/               # markdown, frontmatter, plantillas, blog, enlaces, servidor y CLI
```

Unas 2 550 líneas de Python (unas 1 700 de código y 850 de tests).

## Cómo funciona por dentro

```
contenido/*.md ──► frontmatter ──► Markdown → HTML ──┐
                                   (+ encabezados)   ├──► plantillas ──► salida/*.html ──► comprobar enlaces
sitio.json ─────────────────► datos del sitio ───────┘    (extiende,      feed.xml
                              (entradas, etiquetas)        bloques…)       etiquetas/*.html
```

1. **Leer**: cada `.md` se separa en metadatos y cuerpo; el cuerpo pasa por el conversor de
   Markdown, que además apunta los encabezados para el índice.
2. **Reunir**: con todas las páginas se calculan las entradas ordenadas por fecha, sus
   vecinas, las etiquetas y la variable `sitio` que ven las plantillas.
3. **Renderizar en memoria**: si una plantilla falla, no se toca la salida anterior.
4. **Escribir**: se vacía `salida/`, se escriben las páginas generadas y se copian los estáticos.

## Qué se aprende

- **Cómo funciona un parser**: el Markdown se procesa en dos fases (bloques y elementos en
  línea) y el motor de plantillas en tres (tokenizar → árbol → renderizar), igual que
  Jinja2 o un compilador de juguete. Las expresiones (`a and not b`, `x | filtro(1)`) se
  analizan con **descenso recursivo**, una función por nivel de precedencia.
- **Expresiones regulares con cuidado**: apartar el código en línea antes de aplicar el
  resto de reglas, `re.S` para negritas que cruzan líneas, *lookbehind* para no confundir
  `snake_case` con cursiva.
- **Seguridad básica en web**: escapar todo el HTML por defecto y marcar como `Seguro`
  solo lo que ya es HTML generado por nosotros; no dejar que `salida` apunte a una carpeta
  que se borraría.
- **Servidores HTTP y concurrencia**: `ThreadingHTTPServer` en un hilo, el vigilante en
  otro y un `Lock` para el estado compartido; *polling* de fechas de modificación como
  alternativa sencilla a las APIs de cada sistema operativo, y recarga del navegador con
  un `fetch` periódico.
- **Diseñar una CLI de verdad**: subcomandos con `argparse`, códigos de salida (0 bien,
  1 error) útiles para scripts y errores pensados para el usuario en vez de trazas.
