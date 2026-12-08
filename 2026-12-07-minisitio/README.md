# minisitio

> 🚧 Proyecto en curso (día 2 de 3). Ver [PLAN.md](PLAN.md).

**Generador de sitios estáticos** hecho en Python con la biblioteca estándar: conviertes
una carpeta de ficheros Markdown en un sitio web de HTML puro (con blog, etiquetas y feed
RSS), listo para publicar en cualquier hosting gratuito.

## Qué hace (de momento)

- Convierte Markdown a HTML con un **parser propio**: encabezados (con `id` para enlazarlos),
  párrafos, listas, citas, bloques de código, separadores, **negrita**, *cursiva*,
  ~~tachado~~, `código`, enlaces e imágenes. El HTML que escribas se escapa.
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

## Cómo ejecutarlo

Solo necesitas Python 3.9 o superior. Desde esta carpeta:

```bash
python -m minisitio construir ejemplo                 # genera ejemplo/salida/
python -m minisitio nuevo sitio mi-blog --titulo "Mi blog"   # sitio nuevo listo para construir
python -m minisitio nuevo entrada "Mi segunda entrada" --sitio mi-blog --etiquetas "python, web"
python -m minisitio convertir fichero.md              # muestra el HTML de un solo fichero
python -m unittest discover -s tests -t .             # 56 tests
```

Después abre `ejemplo/salida/index.html` en el navegador. Las entradas nuevas nacen como
borrador: quita la línea `borrador: sí` cuando estén listas.

## Estructura

```
minisitio/
├── minisitio/
│   ├── markdown.py      # Markdown → HTML (bloques + elementos en línea)
│   ├── frontmatter.py   # metadatos entre '---'
│   ├── plantillas.py    # motor de plantillas: tokenizar → árbol → renderizar
│   ├── constructor.py   # páginas, entradas, etiquetas, feed RSS → salida/
│   ├── nuevo.py         # comando `nuevo` (sitio y entrada)
│   ├── esqueleto/       # el sitio que copia `nuevo sitio`
│   └── cli.py           # subcomandos con argparse
├── ejemplo/             # sitio de ejemplo (contenido, plantillas, estáticos, sitio.json)
└── tests/               # markdown, frontmatter, plantillas, blog y CLI
```
