---
titulo: Cómo funciona un motor de plantillas
fecha: 2026-12-08
etiquetas: python, teoría
resumen: Tokenizar, construir un árbol y recorrerlo con un contexto: las tres fases de cualquier motor de plantillas, de Jinja2 a la de este sitio.
---
# Cómo funciona un motor de plantillas

Un motor de plantillas mezcla un texto fijo con datos. Por dentro hace tres cosas:

1. **Tokenizar**: partir el texto en trozos de texto normal, variables y etiquetas.
2. **Analizar**: convertir esos trozos en un *árbol*, porque un `si` puede tener dentro
   un `para`, que a su vez tiene texto y variables.
3. **Renderizar**: recorrer el árbol con un diccionario de variables (el *contexto*).

## Herencia

Con `extiende`, una plantilla hija solo rellena los **bloques** que quiere cambiar y el
resto lo pone la plantilla base. Así la cabecera y el pie se escriben una sola vez.
