# Bloques Cayendo

Juego de bloques que caen hecho con **HTML, CSS y JavaScript puro** (sin frameworks ni
build). Mueve y gira las piezas para completar líneas horizontales: cada línea completa
desaparece y suma puntos; cada 10 líneas subes de nivel y las piezas caen más rápido.

> 🚧 Proyecto en curso (día 1 de 3). Ver [PLAN.md](PLAN.md).

## Cómo jugar

Abre `index.html` en el navegador (doble clic vale, no hace falta servidor) y pulsa **Jugar**.

| Tecla | Acción |
|-------|--------|
| `←` `→` | Mover la pieza |
| `↑` o `X` | Girar en sentido horario |
| `Z` | Girar en sentido antihorario |
| `↓` | Bajar una fila (+1 punto) |
| `Espacio` | Caída instantánea (+2 puntos por fila) |

Puntuación por líneas hechas de golpe: 1 → 100, 2 → 300, 3 → 500, 4 → 800 (multiplicado por el nivel).

## Tests

```bash
node --test
```

Prueban el motor sin navegador: rotaciones, bolsa de 7, colisiones con paredes, borrado
de líneas, puntuación, gravedad, subida de nivel y fin de partida (14 tests).

## Estructura

```
index.html        página del juego
css/estilos.css   aspecto (tema oscuro)
js/piezas.js      las 7 piezas, colores y rotaciones precalculadas
js/motor.js       lógica pura: tablero, movimientos, líneas, puntos, gravedad
js/render.js      dibujo en <canvas>
js/main.js        bucle del juego, teclado y pantallas
tests/            tests del motor con node:test
```

## Ideas clave del día 1

- **Separar lógica y vista**: `motor.js` no sabe nada del DOM, por eso se puede probar con Node.
- **Rotaciones como matrices**: girar 90º es `nueva[f][c] = vieja[n-1-c][f]`.
- **Bolsa de 7 con semilla**: un generador pseudoaleatorio reproducible + barajado Fisher-Yates.
- **Bucle con tiempo real**: `requestAnimationFrame` mide cuántos ms han pasado y el motor
  aplica la gravedad en función de ese tiempo, no de los fotogramas.
