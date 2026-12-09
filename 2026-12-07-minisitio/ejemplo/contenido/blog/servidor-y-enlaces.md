---
titulo: Un servidor que reconstruye solo y un buscador de enlaces rotos
fecha: 2026-12-09
etiquetas: python, web
resumen: Cómo minisitio vigila los ficheros para reconstruir al guardar, recarga el navegador sin extensiones y encuentra enlaces rotos antes de publicar.
---
# Un servidor que reconstruye solo y un buscador de enlaces rotos

[indice]

## Vigilar ficheros sin dependencias

Las herramientas profesionales usan avisos del sistema operativo (*inotify* en Linux),
pero hay una forma mucho más sencilla: mirar cada medio segundo la **fecha de
modificación** y el **tamaño** de cada fichero. Si algo cambia, se reconstruye.

| Forma de vigilar | Ventaja | Inconveniente |
|:-----------------|:--------|:--------------|
| Sondeo (*polling*) | Funciona igual en todos los sistemas | Gasta un poco de CPU |
| Avisos del sistema | Instantáneo | Cada sistema tiene su API |

### Recargar el navegador

Al servir cada página se le añade un pequeño `<script>` que pregunta al servidor por un
número de versión. Cuando cambia, `location.reload()`. Si la construcción falla, el error
aparece en una franja roja encima de la página.

## Enlaces rotos

El comprobador lee el HTML generado con `html.parser`, apunta los `id` de cada página y
revisa cada `href` y `src` interno:

| Enlace | Qué se comprueba |
|--------|------------------|
| `blog/hola.html` | que el fichero exista |
| `#ventajas` | que la página tenga `id="ventajas"` |
| `otra.html#seccion` | las dos cosas |
| `https://...` | nada: es externo |

Vuelve a la [explicación de los generadores estáticos](generadores-estaticos.html#ventajas)
o lee [cómo funciona el motor de plantillas](motor-de-plantillas.html).
