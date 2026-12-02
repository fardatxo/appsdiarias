# Bloques Cayendo

Juego de bloques que caen hecho con **HTML, CSS y JavaScript puro** (sin frameworks ni
build). Mueve y gira las piezas para completar líneas horizontales: cada línea completa
desaparece y suma puntos; cada 10 líneas subes de nivel y las piezas caen más rápido.

Incluye pieza fantasma, reserva, *lock delay*, combos, pausa, controles táctiles, menú con
ajustes, tabla de récords guardada en el navegador, efectos de sonido sintetizados y
estadísticas al final de cada partida.

> ✅ Proyecto terminado en 3 días (30 nov – 2 dic 2026). Ver [PLAN.md](PLAN.md).

## Tecnologías

- HTML5 + `<canvas>` 2D para el tablero y las miniaturas
- CSS plano (tema oscuro, diseño adaptable a móvil)
- JavaScript ES2020 en scripts clásicos (funciona abriendo el fichero con `file://`)
- `requestAnimationFrame` para el bucle del juego
- Web Audio API para los efectos de sonido (sin ficheros de audio)
- `localStorage` para récords y ajustes
- Tests con el runner integrado de Node (`node --test`), sin dependencias

## Cómo ejecutarlo

Abre `index.html` en el navegador (doble clic vale, no hace falta servidor). En el menú:

- **Jugar**: empieza una partida con los ajustes guardados.
- **Récords**: las 10 mejores puntuaciones (nombre, puntos, líneas y nivel).
- **Ajustes**: nivel inicial (1-15), pieza fantasma, sonido y volumen.

En el móvil aparecen botones táctiles debajo del tablero (se pueden mantener pulsados).

| Tecla | Acción |
|-------|--------|
| `←` `→` | Mover la pieza |
| `↑` o `X` | Girar en sentido horario |
| `Z` | Girar en sentido antihorario |
| `↓` | Bajar una fila (+1 punto) |
| `Espacio` | Caída instantánea (+2 puntos por fila) |
| `C` o `Shift` | Reservar la pieza (una vez por pieza) |
| `P` o `Esc` | Pausa (desde ahí se puede salir al menú) |

Mantener `←` `→` `↓` repite el movimiento. La silueta transparente del fondo es la
**pieza fantasma**: muestra dónde caerá la pieza.

### Puntuación

- Líneas de golpe: 1 → 100, 2 → 300, 3 → 500, 4 → 800 (multiplicado por el nivel).
- **Combo**: +50 × combo × nivel si haces líneas con piezas seguidas.
- **Tablero limpio**: +2000 × nivel si no queda ningún bloque.
- Si empiezas en un nivel alto, no bajas de ese nivel aunque lleves pocas líneas.

Al terminar se muestran las estadísticas (tiempo, piezas, piezas por minuto, "cuatros",
eficiencia = % de líneas hechas de 4 en 4, mejor combo) y, si entras en el top 10, se pide
tu nombre.

## Tests

```bash
node --test
```

45 tests que prueban sin navegador el motor (rotaciones, bolsa de 7, colisiones, líneas,
puntuación, gravedad, niveles, fin de partida, fantasma, reserva, lock delay, combos,
tablero limpio, nivel inicial y estadísticas), la repetición de teclas, los récords y
ajustes (con un almacén falso en lugar de `localStorage`, incluidos datos corruptos y un
almacén que lanza errores) y la definición de los sonidos.

Además, el juego se ha probado en Chromium con Playwright: navegar por el menú, guardar
ajustes, jugar, pausar, perder, apuntar un récord y verlo en la tabla, en escritorio y móvil.

## Estructura

```
index.html        página del juego con las pantallas (menú, récords, ajustes, pausa, fin)
css/estilos.css   aspecto (tema oscuro, adaptable)
js/piezas.js      las 7 piezas, colores y rotaciones precalculadas
js/motor.js       lógica pura: tablero, movimientos, líneas, puntos, gravedad, estadísticas
js/repetidor.js   repetición al mantener pulsado (DAS), sin DOM
js/records.js     récords y ajustes: lógica pura + almacenamiento inyectable
js/sonido.js      efectos de sonido sintetizados con Web Audio
js/render.js      dibujo en <canvas>: tablero, fantasma, destello de líneas
js/main.js        pantallas, bucle del juego, teclado, sonido y botones táctiles
tests/            tests con node:test (motor, día 2 y día 3)
```

## Qué se aprende

- **Separar lógica y vista**: `motor.js`, `repetidor.js` y `records.js` no tocan el DOM, así
  que se prueban con Node en milisegundos. La interfaz solo lee el estado y lo pinta.
- **Inyección de dependencias**: `records.js` recibe el almacén como parámetro. En el
  navegador es `localStorage`; en los tests, un objeto falso. Y todo acceso va en
  `try/catch`, porque `localStorage` puede no existir o fallar (modo privado, cuota llena).
- **Máquina de estados**: `menu`, `jugando`, `animando`, `pausa` y `fin`. Cada tecla o botón
  solo hace algo en los estados donde tiene sentido (por ejemplo, el teclado no se captura
  mientras escribes tu nombre).
- **Bucle con tiempo real**: `requestAnimationFrame` mide los ms transcurridos y el motor
  aplica gravedad y *lock delay* según ese tiempo, no según los fotogramas.
- **Sonido sin ficheros**: con Web Audio un efecto es solo una lista de notas (frecuencia,
  inicio, duración, forma de onda) más una envolvente de volumen; el contexto de audio se
  crea tras un clic porque los navegadores bloquean el sonido automático.

## Detalles por día

- **Día 1**: rotaciones como matrices (`nueva[f][c] = vieja[n-1-c][f]`), bolsa de 7 con un
  generador con semilla (mulberry32) y barajado Fisher-Yates, gravedad por niveles.
- **Día 2**: lock delay de 500 ms con 15 reinicios máximos, DAS en un módulo puro, eventos
  del motor (`ultimoEvento`) para animar el borrado de líneas, *pointer events* para los
  botones táctiles.
- **Día 3**: pantallas de menú, récords y ajustes, estadísticas, sonido y cierre.
