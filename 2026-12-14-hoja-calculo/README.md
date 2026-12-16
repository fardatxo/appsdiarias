# hoja-calculo 🧮

Hoja de cálculo en la terminal escrita en **Java puro**, sin dependencias. Escribes valores y
fórmulas en celdas y la hoja calcula y recalcula los resultados.

Es un proyecto terminado en 3 días; el [PLAN.md](PLAN.md) cuenta qué se hizo en cada uno.

```
  |    A     |    B     |    C     |     D      |      E      |
--+----------+----------+----------+------------+-------------+
1 | Producto | Unidades | Precio   | Valor      | % del total |
2 | Monitor  |       15 | 139.00 € | 2 085.00 € |      36.9 % |
3 | Altavoz  |       30 |  45.00 € | 1 350.00 € |      23.9 % |
4 | Ratón    |      120 |   9.95 € | 1 194.00 € |      21.1 % |
5 | Teclado  |       40 |  25.50 € | 1 020.00 € |      18.1 % |
6 | Total    |          |          | 5 649.00 € |             |
```

## Cómo ejecutarlo

Necesitas Java 21 o superior (se usan `switch` con patrones).

```bash
./probar.sh                          # compila y pasa los 99 tests
./hoja.sh                            # consola interactiva
./hoja.sh ejemplos/presupuesto.txt   # ejecuta un fichero de órdenes
./hoja.sh ejemplos/notas.txt         # importa un CSV, rellena fórmulas y resume
./hoja.sh ejemplos/inventario.txt    # formatos, ordenar, insertar filas y deshacer
./hoja.sh cuentas.hoja               # abre una hoja guardada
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
> rellenar A2:A6
> copiar A1:A2 D1
> formato A1:A6 2€ miles
> ordenar A2:D9 B desc A
> insertar fila 3
> eliminar columna B
> deshacer
> recalculo
> guardar cuentas.hoja
> exportar cuentas.csv ;
> funciones
> salir
```

## Qué sabe hacer

- Celdas con números, textos (`'123` para forzar texto), `VERDADERO`/`FALSO` y fórmulas (`=...`).
- Operadores `+ - * / ^`, `&` para unir textos y comparaciones `= <> < > <= >=`.
  Como en Excel, `-2^2` vale 4 y `2^3^2` vale 64.
- Rangos `A1:B3` y 23 funciones: SUMA, PROMEDIO, MIN, MAX, CONTAR, CONTARA, CONTAR.SI, SUMAR.SI,
  SI, SI.ERROR, Y, O, NO, ABS, RAIZ, POTENCIA, REDONDEAR, ENTERO, RESIDUO, CONCATENAR, LARGO,
  MAYUSC y MINUSC. Los argumentos se separan con `;` (también vale `,`).
- `copiar` y `rellenar` ajustan las fórmulas: `=A1*$B$1` una fila más abajo es `=A2*$B$1`.
- `deshacer` y `rehacer` (hasta 100 pasos) para cualquier cambio, también ordenar o abrir un fichero.
- `insertar` y `eliminar` filas o columnas: las fórmulas de toda la hoja se ajustan solas.
- `ordenar` por una o varias columnas, con orden alfabético español (tildes y ñ).
- `formato` de números: decimales fijos, `%`, `€` y separador de miles. Solo cambia lo que se ve.
- `guardar`/`abrir` en un formato propio de texto (`.hoja`) e `importar`/`exportar` CSV.
- Errores que se propagan como en una hoja de cálculo: `#DIV/0!`, `#VALOR!`, `#NOMBRE?`, `#NUM!`,
  `#REF!` y `#CICLO!` para las referencias circulares.
- Detalle de cada celda: qué escribiste, su valor, qué celdas usa y cuáles la usan.

## Cómo funciona el recálculo

Cada fórmula es un nodo de un grafo, con una flecha desde cada celda o rango que usa. Al cambiar
una celda:

1. Se siguen las flechas para encontrar las celdas **afectadas**. Las demás no se tocan.
2. Se ordenan para que cada una se calcule **después** de las que necesita (orden topológico).
   El algoritmo de Tarjan da ese orden y, de paso, encuentra los grupos que se usan en círculo.
3. Las celdas de un círculo valen `#CICLO!` y el resto se evalúa una sola vez.

En `ejemplos/notas.txt` se ve con la orden `recalculo`:

```
> B1 0.8
> recalculo
Último recálculo: 13 celdas: B1 → D4 → D5 → D6 → D7 → D8 → E4 → D11 → E5 → E6 → E7 → E8 → D10
```

Los ciclos se buscan en la fórmula escrita, sin mirar qué rama se usa: `=SI(VERDADERO; 1; A1)`
en A1 es `#CICLO!`.

## Cómo se ajustan las fórmulas

La misma fórmula se reescribe de forma distinta según lo que pase:

| Operación | Regla | Ejemplo |
|-----------|-------|---------|
| Copiar una fila abajo | Se mueve todo lo que no lleva `$` | `=A1*$B$1` → `=A2*$B$1` |
| Insertar en la fila 3 | Se mueve lo que está de la 3 en adelante, con o sin `$` | `=SUMA($A$1:A5)` → `=SUMA($A$1:A6)` |
| Eliminar la fila 3 | Los rangos encogen; lo que apuntaba a ella es `#REF!` | `=SUMA(A1:A5)+A3` → `=SUMA(A1:A4)+#REF!` |
| Ordenar (fila 2 → 5) | Solo se ajusta lo que apunta a su propia fila | `=B2*C2+D1` → `=B5*C5+D1` |

Al ordenar no se incluye la fila de cabecera en el rango. Los errores y las celdas vacías quedan
siempre al final. Las fórmulas de **fuera** del rango no cambian: `=A2` sigue mirando a A2, aunque
ahora haya otra cosa ahí.

Insertar justo debajo de un rango no lo amplía: con `=SUMA(A1:A5)`, una fila nueva en la 6 queda fuera.

## Mensajes de error

```
> A1 =SUMA(B1;)
Error de sintaxis: Se esperaba un valor y se encontró ')'
  =SUMA(B1;)
           ^
> A1 =SUMMA(B1:B3)
A1 = #NOMBRE?
Aviso: no existe la función SUMMA. ¿Querías decir SUMA?
```

La sugerencia es la función con menor **distancia de Levenshtein**: cuántas letras hay que añadir,
quitar o cambiar para pasar de un nombre a otro.

## Detalles del CSV

- Al importar se detecta si el separador es `,` o `;`. Con `;` se entiende la coma decimal (`3,5`).
- Se exportan los **valores** completos, sin fórmulas ni formatos. Para conservarlo todo, usa `guardar`.
- Un CSV no distingue el texto `'007` del número 7: al volver a importarlo será un número.

## Estructura

```
src/hoja/
  Main.java                 punto de entrada (consola o fichero de órdenes)
  modelo/Referencia.java    "B3" ⇄ (columna 1, fila 2)
  modelo/Area.java          rectángulo de celdas "A1:B3"
  modelo/Hoja.java          celdas, valores y recálculo
  modelo/Grafo.java         dependencias, orden de cálculo y ciclos (Tarjan)
  modelo/Copiador.java      copiar y rellenar
  modelo/Historial.java     deshacer y rehacer (dos pilas de cambios)
  modelo/Estructura.java    insertar y eliminar filas y columnas
  modelo/Ordenador.java     ordenar filas por varias columnas
  modelo/Formato.java       decimales, %, € y miles
  formula/Lexer.java        texto → tokens
  formula/Parser.java       tokens → árbol (descenso recursivo)
  formula/Expr.java         nodos del árbol
  formula/Evaluador.java    árbol → valor
  formula/Valor.java        número, texto, lógico, error o vacío
  formula/Funciones.java    SUMA, SI, REDONDEAR...
  formula/Criterio.java     condiciones de CONTAR.SI y SUMAR.SI
  formula/Desplazador.java  ajusta A1, $A$1... al copiar, insertar, eliminar y ordenar
  formula/Sugerencias.java  "¿Querías decir SUMA?"
  datos/FicheroHoja.java    formato .hoja
  datos/Csv.java            importar y exportar CSV
  cli/Consola.java          órdenes de la consola
  cli/Tabla.java            dibujo de la hoja en texto
test/hoja/                  99 tests con un mini runner propio
ejemplos/                   presupuesto.txt, notas.txt (con notas.csv) e inventario.txt
```

## Qué se aprende

- **Lexer, parser y evaluador**: las tres piezas de cualquier lenguaje de programación. La
  precedencia de los operadores sale sola de qué método llama a cuál.
- **Grafos en un problema real**: orden topológico para recalcular lo justo y componentes de Tarjan
  para encontrar ciclos.
- **Java moderno**: `sealed`, `record` y `switch` con patrones. Si añades un tipo de valor nuevo, el
  compilador te señala los `switch` que no lo tratan.
- **Deshacer/rehacer**: con todos los cambios pasando por un único método (`Hoja.cambiar`), basta
  con guardar el antes y el después de cada celda en dos pilas.
- **Tests de propiedades**: además de ejemplos sueltos, 200 hojas aleatorias comprueban que insertar
  filas no cambia ningún resultado y que eliminarlas después deja la hoja idéntica.
