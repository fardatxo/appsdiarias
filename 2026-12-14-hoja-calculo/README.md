# hoja-calculo 🧮

Hoja de cálculo en la terminal escrita en **Java puro**, sin dependencias. Escribes valores y
fórmulas en celdas y la hoja calcula y recalcula los resultados.

> 🚧 Proyecto en curso (día 2 de 3). Mira el [PLAN.md](PLAN.md) para ver lo que falta.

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

Necesitas Java 21 o superior (se usan `switch` con patrones).

```bash
./probar.sh                          # compila y pasa los 73 tests
./hoja.sh                            # consola interactiva
./hoja.sh ejemplos/presupuesto.txt   # ejecuta un fichero de órdenes
./hoja.sh ejemplos/notas.txt         # importa un CSV, rellena fórmulas y resume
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

## Detalles del CSV

- Al importar se detecta si el separador es `,` o `;`. Con `;` se entiende la coma decimal (`3,5`).
- Se exportan los **valores**, no las fórmulas. Para conservar las fórmulas, usa `guardar`.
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
  formula/Lexer.java        texto → tokens
  formula/Parser.java       tokens → árbol (descenso recursivo)
  formula/Expr.java         nodos del árbol
  formula/Evaluador.java    árbol → valor
  formula/Valor.java        número, texto, lógico, error o vacío
  formula/Funciones.java    SUMA, SI, REDONDEAR...
  formula/Criterio.java     condiciones de CONTAR.SI y SUMAR.SI
  formula/Desplazador.java  ajusta A1, $A$1... al copiar
  datos/FicheroHoja.java    formato .hoja
  datos/Csv.java            importar y exportar CSV
  cli/Consola.java          órdenes de la consola
  cli/Tabla.java            dibujo de la hoja en texto
test/hoja/                  73 tests con un mini runner propio
ejemplos/                   presupuesto.txt y notas.txt (con notas.csv)
```
