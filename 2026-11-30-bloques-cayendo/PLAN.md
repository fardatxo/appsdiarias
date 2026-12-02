# PLAN — bloques-cayendo

## Descripción

Un **juego de bloques que caen** (al estilo de los clásicos de encajar piezas) hecho con
**HTML, CSS y JavaScript puro**, sin frameworks ni herramientas de build: se abre
`index.html` y se juega. Siete piezas de 4 bloques caen en un tablero de 10×20; hay que
moverlas y girarlas para completar líneas, que desaparecen y dan puntos.

La idea es separar bien las capas, como en un proyecto real: un **motor** con la lógica pura
(sin DOM, probado con Node), un módulo de **dibujo** en `<canvas>` y un **controlador** que
une teclado, bucle de juego y pantallas.

Proyecto del bloque A (lunes a miércoles): 3 hitos, uno por día.

## Tecnologías

- HTML5 + `<canvas>` 2D
- CSS plano (tema oscuro, diseño adaptable)
- JavaScript (ES2020) en scripts clásicos, para que funcione con `file://`
- `requestAnimationFrame` para el bucle del juego
- Tests con el runner integrado de Node (`node --test`), sin dependencias
- Prueba en navegador con Playwright + Chromium

## Hitos

- [x] **Día 1 (lun 2026-11-30)** — Estructura base y juego ya jugable: las 7 piezas con sus
  rotaciones precalculadas, generador con semilla y "bolsa de 7", colisiones, mover, girar
  con empujes contra la pared, bajada suave y caída instantánea, borrado de líneas con
  puntuación por nivel, gravedad que acelera, fin de partida, dibujo en canvas con vista de
  la siguiente pieza, controles de teclado, 14 tests y README inicial.
- [x] **Día 2 (mar 2026-12-01)** — Jugabilidad completa: pieza fantasma (dónde caerá),
  reserva de pieza (*hold*), retraso antes de fijar (*lock delay*), pausa con `P`/`Esc`,
  repetición de teclas al mantener pulsado (DAS), combos y bonus por limpiar el tablero,
  animación al borrar líneas y controles táctiles para móvil.
  *Hecho:* fantasma, reserva con `C`/`Shift`, lock delay de 500 ms con máximo 15 reinicios,
  bajada suave que ya no fija al instante, pausa (también al cambiar de pestaña), módulo
  `repetidor.js` para el DAS, combos (+50 × combo × nivel), bonus de tablero limpio
  (+2000 × nivel), destello de líneas con aviso flotante y botones táctiles. 27 tests.
- [x] **Día 3 (mié 2026-12-02)** — Pulido y cierre: pantallas de menú, récords y ajustes
  (nivel inicial, fantasma on/off, sonido), tabla de mejores puntuaciones en `localStorage`,
  efectos de sonido con Web Audio API, estadísticas de la partida, más tests y README final.
  *Hecho:* menú con vistas (menú, récords, ajustes, pausa, fin), módulo `records.js` puro con
  almacén inyectable (top 10, desempates, nombres saneados, datos corruptos tolerados),
  ajustes guardados (nivel inicial 1-15, fantasma, sonido y volumen), `sonido.js` con 9
  efectos sintetizados, estadísticas (tiempo, piezas/min, cuatros, eficiencia, mejor combo),
  opción de salir al menú desde la pausa, 18 tests nuevos (45 en total) y README final.
