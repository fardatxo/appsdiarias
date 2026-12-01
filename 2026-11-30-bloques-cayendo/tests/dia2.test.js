// Tests de lo añadido el día 2: fantasma, reserva, lock delay, combos, tablero limpio y DAS.
const test = require('node:test');
const assert = require('node:assert/strict');
const Piezas = require('../js/piezas.js');
const Motor = require('../js/motor.js');
const { crearRepetidor } = require('../js/repetidor.js');

function partidaCon(tipo, semilla = 42) {
  const p = Motor.crearPartida({ semilla });
  p.pieza = Motor.nuevaPieza(tipo);
  return p;
}

// Rellena una fila entera salvo las columnas indicadas.
function filaConHuecos(p, fila, huecos, tipo = 'Z') {
  for (let c = 0; c < Motor.ANCHO; c++) p.tablero[fila][c] = huecos.includes(c) ? null : tipo;
}

test('la pieza fantasma está donde caería la pieza', () => {
  const p = partidaCon('O');
  const fantasma = Motor.posicionFantasma(p);
  assert.equal(fantasma.fila, Motor.ALTO - 2);
  assert.equal(fantasma.col, p.pieza.col);
  assert.equal(p.pieza.fila, 0, 'calcular el fantasma no mueve la pieza');
  Motor.caer(p);
  assert.equal(p.tablero[Motor.ALTO - 1].filter((c) => c === 'O').length, 2);
});

test('la pieza fantasma se apoya sobre los bloques', () => {
  const p = partidaCon('O');
  p.tablero[10][p.pieza.col] = 'Z';
  assert.equal(Motor.posicionFantasma(p).fila, 8);
});

test('reservar guarda la pieza y saca la próxima la primera vez', () => {
  const p = partidaCon('T');
  const proxima = p.proxima;
  assert.ok(Motor.reservar(p));
  assert.equal(p.reserva, 'T');
  assert.equal(p.pieza.tipo, proxima);
});

test('solo se puede reservar una vez por pieza', () => {
  const p = partidaCon('T');
  Motor.reservar(p);
  assert.equal(Motor.reservar(p), false);
  Motor.caer(p); // al fijar se vuelve a poder
  assert.ok(p.puedeReservar);
  const actual = p.pieza.tipo;
  assert.ok(Motor.reservar(p));
  assert.equal(p.pieza.tipo, 'T', 'sale la pieza que estaba reservada');
  assert.equal(p.reserva, actual);
  assert.equal(p.pieza.fila, 0, 'la pieza reservada vuelve a salir arriba');
});

test('lock delay: la pieza apoyada no se fija hasta que pasa el retraso', () => {
  const p = partidaCon('O');
  while (Motor.mover(p, 1, 0));
  assert.ok(Motor.enSuelo(p));
  Motor.avanzar(p, Motor.RETRASO_FIJAR - 100);
  assert.equal(p.pieza.tipo, 'O', 'todavía no se ha fijado');
  assert.ok(p.tablero[Motor.ALTO - 1].every((c) => c === null));
  Motor.avanzar(p, 100);
  assert.equal(p.tablero[Motor.ALTO - 1].filter((c) => c === 'O').length, 2);
});

test('lock delay: mover la pieza apoyada reinicia el tiempo, con límite', () => {
  const p = partidaCon('T');
  while (Motor.mover(p, 1, 0));
  Motor.avanzar(p, 400);
  Motor.izquierda(p);
  assert.equal(p.bloqueo, 0);
  // Tras muchos reinicios ya no se reinicia más
  for (let i = 0; i < Motor.MAX_REINICIOS + 5; i++) {
    if (!Motor.izquierda(p)) Motor.derecha(p);
  }
  assert.equal(p.reinicios, Motor.MAX_REINICIOS);
  Motor.avanzar(p, 300);
  Motor.derecha(p) || Motor.izquierda(p);
  assert.equal(p.bloqueo, 300, 'ya no se reinicia');
});

test('la bajada suave no fija la pieza al llegar al suelo', () => {
  const p = partidaCon('O');
  while (Motor.bajar(p));
  assert.ok(Motor.enSuelo(p));
  assert.equal(p.pieza.tipo, 'O');
  assert.ok(p.tablero[Motor.ALTO - 1].every((c) => c === null));
});

test('líneas seguidas suman combo', () => {
  const p = Motor.crearPartida({ semilla: 3 });
  p.tablero[Motor.ALTO - 3][0] = 'S'; // bloque suelto: evita el bonus de tablero limpio
  filaConHuecos(p, Motor.ALTO - 1, [3, 4, 5, 6]);
  filaConHuecos(p, Motor.ALTO - 2, [3, 4, 5, 6]);
  // Primera I: limpia una línea (combo 0, sin extra)
  p.pieza = Motor.nuevaPieza('I');
  Motor.caer(p);
  assert.equal(p.combo, 0);
  assert.equal(p.ultimoEvento.puntos, 100);
  // Segunda I: otra línea seguida → combo 1, +50
  p.pieza = Motor.nuevaPieza('I');
  Motor.caer(p);
  assert.equal(p.combo, 1);
  assert.equal(p.ultimoEvento.puntos, 100 + Motor.PUNTOS_COMBO);
  // Una pieza que no limpia rompe el combo
  p.pieza = Motor.nuevaPieza('O');
  Motor.caer(p);
  assert.equal(p.combo, -1);
});

test('dejar el tablero vacío da el bonus de tablero limpio', () => {
  const p = Motor.crearPartida({ semilla: 3 });
  filaConHuecos(p, Motor.ALTO - 1, [3, 4, 5, 6]);
  p.pieza = Motor.nuevaPieza('I');
  Motor.caer(p);
  assert.ok(p.ultimoEvento.limpio);
  assert.equal(p.ultimoEvento.puntos, 100 + Motor.PUNTOS_LIMPIO);
});

test('el evento de líneas guarda las filas y el tablero de antes para animar', () => {
  const p = Motor.crearPartida({ semilla: 3 });
  filaConHuecos(p, Motor.ALTO - 1, [3, 4, 5, 6]);
  p.tablero[Motor.ALTO - 2][0] = 'S';
  p.pieza = Motor.nuevaPieza('I');
  Motor.caer(p);
  const ev = p.ultimoEvento;
  assert.deepEqual(ev.filas, [Motor.ALTO - 1]);
  assert.ok(ev.tableroAntes[Motor.ALTO - 1].every((c) => c !== null), 'la fila estaba completa');
});

test('repetidor: una pulsación, retraso y luego repeticiones', () => {
  const r = crearRepetidor({ izquierda: { retraso: 170, intervalo: 50 } });
  assert.ok(r.pulsar('izquierda'));
  assert.equal(r.pulsar('izquierda'), false, 'mantener pulsado no cuenta como nueva');
  assert.deepEqual(r.actualizar(169), []);
  assert.deepEqual(r.actualizar(1), ['izquierda']);
  assert.deepEqual(r.actualizar(120), ['izquierda', 'izquierda']);
  r.soltar('izquierda');
  assert.deepEqual(r.actualizar(1000), []);
});

test('repetidor: izquierda y derecha se anulan, manda la última', () => {
  const r = crearRepetidor({
    izquierda: { retraso: 100, intervalo: 50 },
    derecha: { retraso: 100, intervalo: 50 },
  });
  r.pulsar('izquierda');
  r.pulsar('derecha');
  assert.deepEqual(r.pulsadas(), ['derecha']);
  assert.equal(r.pulsar('girar'), false, 'acciones sin configurar se ignoran');
});

test('todas las piezas tienen su fantasma dentro del tablero', () => {
  for (const tipo of Piezas.TIPOS) {
    const p = partidaCon(tipo);
    const f = Motor.posicionFantasma(p);
    assert.ok(Motor.cabe(p.tablero, f));
    assert.ok(!Motor.cabe(p.tablero, { ...f, fila: f.fila + 1 }));
  }
});
