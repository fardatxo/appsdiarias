# hoja-calculo 🧮

Hoja de cálculo en la terminal escrita en **Java puro**, sin dependencias. Escribes valores y
fórmulas en celdas y la hoja calcula y recalcula los resultados.

> 🚧 Proyecto en curso (día 1 de 3). Mira el [PLAN.md](PLAN.md) para ver lo que falta.

```
   |       A       |   B    |    C     |   D    |
---+---------------+--------+----------+--------+
 1 | Concepto      | Precio | Unidades | Total  |
 2 | Vuelo         |  89.99 |        2 | 179.98 |
 3 | Hotel (noche) |   64.5 |        3 |  193.5 |
 4 | Comidas       |     25 |        6 |    150 |
 5 | Museos        |     12 |        4 |     48 |
 6 |               |        |          |        |
 7 | Total         |        |          | 571.48 |
 8 | Por persona   |        |          | 285.74 |
```

## Cómo ejecutarlo

Necesitas Java 17 o superior.

```bash
./probar.sh                          # compila y pasa los 40 tests
./hoja.sh                            # consola interactiva
./hoja.sh ejemplos/presupuesto.txt   # ejecuta un fichero de órdenes
```

En la consola:

```
> A1 10
A1 = 10
> A2 =A1*2+1
A2 = 21
> A3 =SI(A2 > 20; "grande"; "pequeño")
A3 = grande
> ver
> formulas
> celda A2
> calc SUMA(A1:A2) / 2
> funciones
> salir
```

## Qué sabe hacer (día 1)

- Celdas con números, textos (`'123` para forzar texto), `VERDADERO`/`FALSO` y fórmulas (`=...`).
- Operadores `+ - * / ^`, `&` para unir textos y comparaciones `= <> < > <= >=`.
  Como en Excel, `-2^2` vale 4 y `2^3^2` vale 64.
- Rangos `A1:B3` y funciones: SUMA, PROMEDIO, MIN, MAX, CONTAR, CONTARA, SI, ABS, RAIZ, REDONDEAR.
  Los argumentos se separan con `;` (también vale `,`).
- Errores que se propagan como en una hoja de cálculo: `#DIV/0!`, `#VALOR!`, `#NOMBRE?`, `#NUM!`
  y `#CICLO!` para las referencias circulares.
- Detalle de cada celda: qué escribiste, su valor, qué celdas usa y cuáles la usan.

## Estructura

```
src/hoja/
  Main.java                 punto de entrada (consola o fichero de órdenes)
  modelo/Referencia.java    "B3" ⇄ (columna 1, fila 2)
  modelo/Hoja.java          celdas, recálculo con caché y detección de ciclos
  formula/Lexer.java        texto → tokens
  formula/Parser.java       tokens → árbol (descenso recursivo)
  formula/Expr.java         nodos del árbol
  formula/Evaluador.java    árbol → valor
  formula/Valor.java        número, texto, lógico, error o vacío
  formula/Funciones.java    SUMA, SI, REDONDEAR...
  cli/Consola.java          órdenes de la consola
  cli/Tabla.java            dibujo de la hoja en texto
test/hoja/Pruebas.java      40 tests con un mini runner propio
ejemplos/presupuesto.txt    ejemplo listo para ejecutar
```
