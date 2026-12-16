# PLAN — hoja-calculo

## Descripción

Una **hoja de cálculo en la terminal hecha en Java puro**, sin librerías: escribes números,
textos y fórmulas en celdas (`A1`, `B3`...) y la hoja calcula los resultados y los recalcula
cuando algo cambia. Por dentro tiene lo mismo que un pequeño lenguaje de programación:
un **lexer** que parte la fórmula en tokens, un **parser** de descenso recursivo que construye
el árbol de la expresión y un **evaluador** que lo recorre, además de un grafo de dependencias
entre celdas con detección de referencias circulares.

Proyecto del bloque A (lunes a miércoles): 3 hitos, uno por día.

## Tecnologías

- Java 21 o superior: records, interfaces selladas, `switch` con patrones
- Scripts bash con `javac`/`java` (sin Maven ni Gradle)
- Tests con un mini runner propio (sin JUnit)

## Hitos

- [x] **Día 1 (lun 2026-12-14)** — Base que ya funciona: referencias (`A1`..`ZZ9999`), lexer,
  parser con precedencia de operadores (+ - * / ^ &, comparaciones, menos unario), árbol de
  expresiones, evaluador con tipos (número, texto, lógico, error, vacío) y errores que se
  propagan (`#DIV/0!`, `#VALOR!`, `#NOMBRE?`, `#NUM!`, `#CICLO!`), funciones SUMA, PROMEDIO,
  MIN, MAX, CONTAR, CONTARA, SI, ABS, RAIZ y REDONDEAR, rangos, hoja con recálculo completo y
  detección de ciclos, tabla de texto (valores y fórmulas), consola interactiva y modo script,
  ejemplo de presupuesto y 40 tests.
- [x] **Día 2 (mar 2026-12-15)** — Grafo de dependencias de verdad: recálculo incremental en
  orden topológico (algoritmo de Tarjan iterativo, rangos sin expandir) y aviso de ciclos con el
  camino (`A1 → B1 → A1`); `copiar` y `rellenar` ajustando referencias relativas, absolutas y
  mixtas (`$A$1`), con `#REF!` si se salen; funciones Y, O, NO, SI.ERROR, CONTAR.SI, SUMAR.SI,
  CONCATENAR, LARGO, MAYUSC, MINUSC, ENTERO, RESIDUO y POTENCIA; `guardar`/`abrir` (`.hoja`
  propio) e `importar`/`exportar` CSV (también con `;` y coma decimal); borrar rangos; ejemplo de
  notas y 33 tests nuevos (73 en total).
- [x] **Día 3 (mié 2026-12-16)** — Pulido y cierre: deshacer/rehacer (100 pasos, guardando solo las
  celdas cambiadas), insertar y eliminar filas y también columnas ajustando todas las fórmulas,
  ordenar un rango por varias columnas con orden alfabético español, formato de números
  (decimales, %, €, miles) que se guarda en el `.hoja`, errores de sintaxis con una flecha en la
  posición y sugerencia de función parecida, ejemplo de inventario, 26 tests nuevos (99 en total) y
  README final.
