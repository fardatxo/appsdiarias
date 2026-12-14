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

- Java 17 o superior (probado con Java 21): records, interfaces selladas, `switch` con patrones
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
- [ ] **Día 2 (mar 2026-12-15)** — Grafo de dependencias de verdad: recálculo incremental en
  orden topológico (solo lo que cambia) e informe de ciclos con las celdas implicadas; copiar
  y rellenar celdas ajustando referencias relativas y absolutas (`$A$1`); más funciones (Y, O,
  NO, CONTAR.SI, SUMAR.SI, CONCATENAR, LARGO, MAYUSC, ENTERO, RESIDUO, POTENCIA); guardar y
  cargar la hoja (`.hoja` propio) e importar/exportar CSV; tests nuevos.
- [ ] **Día 3 (mié 2026-12-16)** — Pulido y cierre: deshacer/rehacer, insertar y borrar filas
  ajustando fórmulas, ordenar un rango, formato de números (decimales, %), mensajes de error
  más claros con la posición marcada, más tests y README final.
