// Tests del motor con el runner integrado de Node: node --test tests/
const test = require('node:test');
const assert = require('node:assert/strict');
const Piezas = require('../js/piezas.js');
const Motor = require('../js/motor.js');

// Ayuda: partida con tablero vacío y la pieza indicada colocada a mano.
function partidaCon(tipo, semilla = 42) {
  const p = Motor.crearPartida({ semilla });
  p.pieza = Motor.nuevaPieza(tipo);
  return p;
}

test('cada pieza tiene 4 celdas en todas sus rotaciones', () => {
  for (const tipo of Piezas.TIPOS) {
    for (let r = 0; r < 4; r++) assert.equal(Piezas.celdas(tipo, r).length, 4, `${tipo} rot ${r}`);
  }
});

test('girar 4 veces deja la matriz como estaba', () => {
  for (const tipo of Piezas.TIPOS) {
    let m = Piezas.FORMAS[tipo];
    for (let i = 0; i < 4; i++) m = Piezas.girarHorario(m);
    assert.deepEqual(m, Piezas.FORMAS[tipo]);
  }
});

test('la bolsa de 7 reparte las 7 piezas sin repetir en cada tanda', () => {
  const siguiente = Motor.crearBolsa(Motor.crearAleatorio(123));
  for (let tanda = 0; tanda < 5; tanda++) {
    const vistas = new Set();
    for (let i = 0; i < 7; i++) vistas.add(siguiente());
    assert.equal(vistas.size, 7);
  }
});

test('la misma semilla produce la misma secuencia', () => {
  const a = Motor.crearBolsa(Motor.crearAleatorio(7));
  const b = Motor.crearBolsa(Motor.crearAleatorio(7));
  for (let i = 0; i < 21; i++) assert.equal(a(), b());
});

test('la pieza no puede salir por los lados', () => {
  const p = partidaCon('O');
  for (let i = 0; i < 20; i++) Motor.izquierda(p);
  const minCol = Math.min(...Piezas.celdas('O', 0).map(([, c]) => p.pieza.col + c));
  assert.equal(minCol, 0);
  for (let i = 0; i < 20; i++) Motor.derecha(p);
  const maxCol = Math.max(...Piezas.celdas('O', 0).map(([, c]) => p.pieza.col + c));
  assert.equal(maxCol, Motor.ANCHO - 1);
});

test('caer lleva la pieza al fondo y la fija en el tablero', () => {
  const p = partidaCon('O');
  const filas = Motor.caer(p);
  assert.equal(filas, Motor.ALTO - 2);
  assert.equal(p.puntos, filas * 2);
  const ultima = p.tablero[Motor.ALTO - 1];
  assert.equal(ultima.filter((c) => c === 'O').length, 2);
});

test('completar una línea la borra y suma 100 puntos en nivel 1', () => {
  const p = partidaCon('I');
  // Rellenamos la última fila salvo 4 huecos donde encaja la I horizontal
  const fila = Motor.ALTO - 1;
  for (let c = 0; c < Motor.ANCHO; c++) p.tablero[fila][c] = (c >= 3 && c <= 6) ? null : 'Z';
  p.tablero[fila - 1][0] = 'Z'; // un bloque suelto para que no cuente como tablero limpio
  const antes = p.puntos;
  Motor.caer(p);
  assert.equal(p.lineas, 1);
  // La fila se ha borrado y el bloque suelto de encima ha bajado a su sitio
  assert.deepEqual(p.tablero[fila], ['Z', ...Array(Motor.ANCHO - 1).fill(null)]);
  assert.equal(p.puntos - antes - (Motor.ALTO - 2) * 2, 100);
});

test('cuatro líneas de golpe dan 800 puntos', () => {
  const p = Motor.crearPartida({ semilla: 1 });
  for (let f = Motor.ALTO - 4; f < Motor.ALTO; f++) {
    for (let c = 0; c < Motor.ANCHO; c++) p.tablero[f][c] = c === 0 ? null : 'J';
  }
  p.tablero[Motor.ALTO - 5][9] = 'J'; // bloque suelto: no es tablero limpio
  p.pieza = Motor.nuevaPieza('I');
  Motor.girar(p, 1); // vertical
  while (Motor.izquierda(p));
  const antes = p.puntos;
  const filas = Motor.caer(p);
  assert.equal(p.lineas, 4);
  assert.equal(p.puntos - antes - filas * 2, 800);
});

test('las filas de arriba bajan al borrar una línea', () => {
  const p = Motor.crearPartida({ semilla: 1 });
  p.tablero[Motor.ALTO - 2][4] = 'T';
  p.tablero[Motor.ALTO - 1] = Array(Motor.ANCHO).fill('S');
  Motor.borrarLineas(p);
  assert.equal(p.tablero[Motor.ALTO - 1][4], 'T');
});

test('el giro usa empujes para separarse de la pared', () => {
  const p = partidaCon('I');
  Motor.girar(p, 1); // vertical
  while (Motor.izquierda(p));
  assert.ok(Motor.girar(p, 1), 'debería poder girar pegada a la pared');
  assert.ok(Motor.cabe(p.tablero, p.pieza));
});

test('la pieza O no gira', () => {
  const p = partidaCon('O');
  assert.equal(Motor.girar(p, 1), false);
});

test('la gravedad baja la pieza según el tiempo', () => {
  const p = partidaCon('T');
  const fila = p.pieza.fila;
  Motor.avanzar(p, Motor.intervaloGravedad(1) * 3);
  assert.equal(p.pieza.fila, fila + 3);
});

test('el nivel sube cada 10 líneas y la gravedad se acelera', () => {
  const p = Motor.crearPartida({ semilla: 1 });
  p.lineas = 9;
  p.tablero[Motor.ALTO - 1] = Array(Motor.ANCHO).fill('L');
  Motor.borrarLineas(p);
  assert.equal(p.nivel, 2);
  assert.ok(Motor.intervaloGravedad(2) < Motor.intervaloGravedad(1));
});

test('la partida termina cuando las piezas llegan arriba', () => {
  const p = Motor.crearPartida({ semilla: 5 });
  let seguridad = 0;
  while (!p.terminada && seguridad++ < 500) Motor.caer(p);
  assert.ok(p.terminada);
  assert.equal(Motor.caer(p), 0, 'tras terminar no se mueve nada');
});
