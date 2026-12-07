# minisitio

> 🚧 Proyecto en curso (día 1 de 3). Ver [PLAN.md](PLAN.md).

**Generador de sitios estáticos** hecho en Python con la biblioteca estándar: conviertes
una carpeta de ficheros Markdown en un sitio web de HTML puro, listo para publicar en
cualquier hosting gratuito.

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
  borrador: no
  ---
  ```

- Mete cada página en la plantilla `plantillas/base.html`, que tiene huecos como
  `{{ pagina.titulo }}`, `{{ sitio.titulo }}`, `{{ contenido }}` y `{{ raiz }}` (prefijo
  para que los enlaces funcionen también desde subcarpetas).
- Se salta las páginas con `borrador: sí` (salvo con `--borradores`) y copia `estaticos/`.

## Cómo ejecutarlo

Solo necesitas Python 3.9 o superior. Desde esta carpeta:

```bash
python -m minisitio construir ejemplo      # genera ejemplo/salida/
python -m minisitio convertir fichero.md   # muestra el HTML de un solo fichero
python -m unittest discover -s tests -t .  # 30 tests
```

Después abre `ejemplo/salida/index.html` en el navegador.

## Estructura

```
minisitio/
├── minisitio/
│   ├── markdown.py      # Markdown → HTML (bloques + elementos en línea)
│   ├── frontmatter.py   # metadatos entre '---'
│   ├── constructor.py   # lee contenido/, aplica la plantilla, escribe salida/
│   └── cli.py           # subcomandos con argparse
├── ejemplo/             # sitio de ejemplo (contenido, plantillas, estáticos, sitio.json)
└── tests/
```
