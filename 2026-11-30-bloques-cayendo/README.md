# Bloques Cayendo

Juego de bloques que caen hecho con **HTML, CSS y JavaScript puro** (sin frameworks ni
build). Mueve y gira las piezas para completar líneas horizontales: cada línea completa
desaparece y suma puntos; cada 10 líneas subes de nivel y las piezas caen más rápido.

> 🚧 Proyecto en curso (día 2 de 3). Ver [PLAN.md](PLAN.md).

## Cómo jugar

Abre `index.html` en el navegador (doble clic vale, no hace falta servidor) y pulsa **Jugar**.
En el móvil aparecen botones táctiles debajo del tablero (se pueden mantener pulsados).

| Tecla | Acción |
|-------|--------|
| `←` `→` | Mover la pieza |
| `↑` o `X` | Girar en sentido horario |
| `Z` | Girar en sentido antihorario |
| `↓` | Bajar una fila (+1 punto) |
| `Espacio` | Caída instantánea (+2 puntos por fila) |
| `C` o `Shift` | Reservar la pieza (una vez por pieza) |
| `P` o `Esc` | Pausa |

Mantener `←` `→` `↓` repite el movimiento. La silueta transparente del fondo es la
**pieza fantasma**: muestra dónde caerá la pieza.

Puntuación por líneas hechas de golpe: 1 → 100, 2 → 300, 3 → 500, 4 → 800 (multiplicado por el nivel).
Extras: **combo** (+50 × combo × nivel si haces líneas con piezas seguidas) y **tablero
limpio** (+2000 × nivel si no queda ningún bloque).

## Tests

```bash
node --test
```

Prueban el motor sin navegador: rotaciones, bolsa de 7, colisiones con paredes, borrado
de líneas, puntuación, gravedad, subida de nivel, fin de partida, pieza fantasma, reserva,
lock delay, combos, tablero limpio y repetición de teclas (27 tests).

## Estructura

```
index.html        página del juego
css/estilos.css   aspecto (tema oscuro)
js/piezas.js      las 7 piezas, colores y rotaciones precalculadas
js/motor.js       lógica pura: tablero, movimientos, líneas, puntos, gravedad
js/repetidor.js   repetición al mantener pulsado (DAS), sin DOM
js/render.js      dibujo en <canvas>: tablero, fantasma, destello de líneas
js/main.js        bucle del juego, estados, teclado, pausa y botones táctiles
tests/            tests del motor con node:test
```

## Ideas clave del día 1

- **Separar lógica y vista**: `motor.js` no sabe nada del DOM, por eso se puede probar con Node.
- **Rotaciones como matrices**: girar 90º es `nueva[f][c] = vieja[n-1-c][f]`.
- **Bolsa de 7 con semilla**: un generador pseudoaleatorio reproducible + barajado Fisher-Yates.
- **Bucle con tiempo real**: `requestAnimationFrame` mide cuántos ms han pasado y el motor
  aplica la gravedad en función de ese tiempo, no de los fotogramas.

## Ideas clave del día 2

- **Lock delay**: la pieza apoyada tarda 500 ms en fijarse y moverla reinicia ese tiempo,
  pero solo 15 veces, para que no se pueda alargar infinitamente.
- **DAS con un módulo puro**: `repetidor.js` recibe "pulsado", "soltado" y "han pasado X ms"
  y devuelve qué acciones repetir. Al no tocar el DOM se prueba con Node.
- **Máquina de estados** en `main.js` (`portada`, `jugando`, `animando`, `pausa`, `fin`):
  cada evento solo hace algo en los estados donde tiene sentido.
- **Eventos del motor**: al borrar líneas el motor guarda `ultimoEvento` (filas, tablero de
  antes, combo, puntos) y la interfaz lo usa para animar sin que el motor sepa nada de ella.
- **Pointer events** para los botones táctiles: un solo código para ratón, dedo y lápiz.
