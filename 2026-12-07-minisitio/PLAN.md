# PLAN — minisitio

## Descripción

Un **generador de sitios estáticos** en Python, al estilo de Jekyll o Hugo pero en
pequeño y sin dependencias: escribes páginas en **Markdown** con unos metadatos al
principio (título, fecha, etiquetas...), ejecutas `python -m minisitio construir` y sale
una carpeta con HTML listo para subir a cualquier hosting (por ejemplo GitHub Pages).

Todo está hecho a mano para entender cómo funciona por dentro: el conversor de Markdown,
el lector de metadatos, el motor de plantillas, el feed RSS y el servidor de desarrollo.

Proyecto del bloque A (lunes a miércoles): 3 hitos, uno por día.

## Tecnologías

- Python 3 (solo biblioteca estándar: `re`, `pathlib`, `argparse`, `http.server`, `html`...)
- `unittest` para los tests
- HTML + CSS para el sitio de ejemplo (comprobado en Chromium con Playwright)

## Hitos

- [x] **Día 1 (lun 2026-12-07)** — Estructura base y primera construcción que funciona:
  conversor de Markdown propio (encabezados con id, párrafos, listas, citas, código con
  vallas, separadores, negrita, cursiva, tachado, código en línea, enlaces e imágenes, con
  el HTML escapado), lector de frontmatter (texto, fechas, etiquetas, sí/no, números),
  plantilla con variables `{{ pagina.titulo }}`, páginas en borrador, copia de estáticos,
  CLI con `construir` y `convertir`, sitio de ejemplo y 30 tests.
- [x] **Día 2 (mar 2026-12-08)** — Motor de plantillas de verdad y blog: `{% si %}` /
  `{% sinosi %}` / `{% sino %}`, `{% para %}` con variable `bucle` y caso vacío, expresiones
  con `and/or/not/in` y comparaciones, 17 filtros (`fecha`, `mayusculas`, `recortar`, `slug`...),
  `{% incluir %}` y herencia en varios niveles (`{% extiende %}` / `{% bloque %}`), errores con
  nombre de plantilla y línea; plantilla distinta por página (`plantilla:` o
  `entrada.html`/`pagina.html`/`base.html`); listado automático de entradas por fecha con
  anterior/siguiente y resumen, páginas por etiqueta, feed RSS 2.0 y comando `nuevo sitio` /
  `nuevo entrada`. Si una plantilla falla, la salida anterior no se borra. 26 tests nuevos (56).
- [x] **Día 3 (mié 2026-12-09)** — Servidor y cierre: comando `servir` con `http.server`
  que vigila los ficheros (fecha y tamaño), reconstruye al guardar y recarga el navegador
  con un script inyectado (y muestra el error si la construcción falla); tablas en Markdown
  con alineación; tabla de contenidos con `[indice]` y `pagina.indice`/`pagina.indice_html`;
  comando `comprobar` y `construir --comprobar` (ficheros y anclas, con línea, código 1 si
  hay rotos); errores claros (UTF-8, `sitio.json` que no es objeto, `salida` peligrosa,
  ficheros y puertos); arreglos de ids con entidades (`&`) y negritas en dos líneas;
  entrada de ejemplo nueva, 31 tests nuevos (87) y README final.
