// Tests de lo añadido el día 3: nivel inicial, estadísticas, récords, ajustes y sonido.
const test = require('node:test');
const assert = require('node:assert/strict');
const Motor = require('../js/motor.js');
const Records = require('../js/records.js');
const Sonido = require('../js/sonido.js');

// Almacén falso con la misma interfaz que localStorage.
function almacenFalso(datos = {}) {
  return {
    datos,
    getItem: (k) => (k in datos ? datos[k] : null),
    setItem: (k, v) => { datos[k] = String(v); },
  };
}

function filaConHuecos(p, fila, huecos) {
  for (let c = 0; c < Motor.ANCHO; c++) p.tablero[fila][c] = huecos.includes(c) ? null : 'Z';
}

// ---------- Motor ----------

test('el nivel inicial se respeta y se limita entre 1 y 15', () => {
  assert.equal(Motor.crearPartida({ semilla: 1, nivelInicial: 5 }).nivel, 5);
  assert.equal(Motor.crearPartida({ semilla: 1, nivelInicial: 99 }).nivel, 15);
  assert.equal(Motor.crearPartida({ semilla: 1, nivelInicial: -3 }).nivel, 1);
  assert.equal(Motor.crearPartida({ semilla: 1 }).nivel, 1);
});

test('con nivel inicial no se baja de nivel al hacer pocas líneas', () => {
  assert.equal(Motor.nivelPorLineas(3, 5), 5);
  assert.equal(Motor.nivelPorLineas(45, 5), 5);
  assert.equal(Motor.nivelPorLineas(50, 5), 6);
  assert.equal(Motor.nivelPorLineas(12), 2);
});

test('una partida con nivel inicial alto puntúa por ese nivel', () => {
  const p = Motor.crearPartida({ semilla: 3, nivelInicial: 4 });
  filaConHuecos(p, Motor.ALTO - 1, [0, 1, 2, 3]);
  p.tablero[Motor.ALTO - 2][9] = 'Z'; // un bloque suelto: así no hay bonus de tablero limpio
  p.pieza = { tipo: 'I', rotacion: 0, fila: Motor.ALTO - 2, col: 0 };
  Motor.fijar(p);
  assert.equal(p.puntos, 100 * 4);
  assert.equal(p.nivel, 4);
});

test('las estadísticas cuentan piezas, tipos, líneas de golpe y reservas', () => {
  const p = Motor.crearPartida({ semilla: 7 });
  const tipo1 = p.pieza.tipo;
  Motor.caer(p);
  Motor.reservar(p);
  Motor.caer(p);
  const est = p.estadisticas;
  assert.equal(est.piezas, 2);
  assert.equal(est.reservas, 1);
  assert.ok(est.porTipo[tipo1] >= 1);
  assert.equal(Object.values(est.porTipo).reduce((a, b) => a + b, 0), 2);

  // Un "cuatro": cuatro filas completas de golpe
  const q = Motor.crearPartida({ semilla: 7 });
  for (let f = Motor.ALTO - 4; f < Motor.ALTO; f++) filaConHuecos(q, f, [9]);
  q.pieza = { tipo: 'I', rotacion: 1, fila: Motor.ALTO - 4, col: 7 };
  assert.ok(Motor.cabe(q.tablero, q.pieza));
  assert.equal(Motor.fijar(q), 4);
  assert.equal(q.estadisticas.porLineas[4], 1);
  assert.equal(q.estadisticas.limpios, 1);
});

test('el combo máximo se guarda aunque luego se corte', () => {
  const p = Motor.crearPartida({ semilla: 9 });
  for (let i = 0; i < 3; i++) {
    filaConHuecos(p, Motor.ALTO - 1, [0, 1]);
    p.tablero[Motor.ALTO - 2][5] = 'Z'; // evita el tablero limpio
    p.pieza = { tipo: 'O', rotacion: 0, fila: Motor.ALTO - 2, col: 0 };
    Motor.fijar(p);
  }
  assert.equal(p.estadisticas.maxCombo, 2);
  p.pieza = { tipo: 'O', rotacion: 0, fila: 0, col: 0 };
  Motor.caer(p); // no hace línea: corta el combo
  assert.equal(p.combo, -1);
  assert.equal(p.estadisticas.maxCombo, 2);
});

test('el tiempo de partida avanza con la gravedad y el resumen lo usa', () => {
  const p = Motor.crearPartida({ semilla: 2 });
  Motor.avanzar(p, 30000);
  assert.equal(p.tiempo, 30000);
  p.estadisticas.piezas = 10;
  p.estadisticas.porLineas = [0, 2, 0, 0, 1]; // 2 simples + 1 cuatro = 6 líneas
  const r = Motor.resumen(p);
  assert.equal(r.piezasPorMinuto, 20);
  assert.equal(r.eficiencia, 67); // 4 de 6 líneas fueron de un cuatro
  assert.equal(r.cuatros, 1);
});

test('el resumen de una partida vacía no divide entre cero', () => {
  const r = Motor.resumen(Motor.crearPartida({ semilla: 2 }));
  assert.equal(r.piezasPorMinuto, 0);
  assert.equal(r.eficiencia, 0);
});

// ---------- Récords ----------

test('los récords se ordenan por puntos y se guardan como máximo 10', () => {
  const almacen = almacenFalso();
  for (let i = 1; i <= 12; i++) Records.guardarRecord(almacen, { nombre: `J${i}`, puntos: i * 100, lineas: i, nivel: 1 });
  const lista = Records.cargarRecords(almacen);
  assert.equal(lista.length, Records.MAX_RECORDS);
  assert.equal(lista[0].puntos, 1200);
  assert.equal(lista[9].puntos, 300);
  assert.deepEqual(lista.map((r) => r.puntos), lista.map((r) => r.puntos).slice().sort((a, b) => b - a));
});

test('esRecord decide si una puntuación entra en la tabla', () => {
  assert.equal(Records.esRecord([], 0), false, '0 puntos no es récord');
  assert.equal(Records.esRecord([], 10), true);
  const llena = Array.from({ length: 10 }, (_, i) => ({ nombre: 'x', puntos: 1000 - i * 10, lineas: 0, nivel: 1 }));
  assert.equal(Records.esRecord(llena, 905), false);
  assert.equal(Records.esRecord(llena, 911), true);
});

test('insertarRecord devuelve la posición y desempata por líneas', () => {
  const lista = [{ nombre: 'A', puntos: 500, lineas: 5, nivel: 1, fecha: '2026-01-01' }];
  const r1 = Records.insertarRecord(lista, { nombre: 'B', puntos: 900, lineas: 1, nivel: 1 });
  assert.equal(r1.posicion, 0);
  const r2 = Records.insertarRecord(lista, { nombre: 'C', puntos: 500, lineas: 9, nivel: 1 });
  assert.equal(r2.posicion, 0, 'a igualdad de puntos gana quien hizo más líneas');
  assert.equal(lista.length, 1, 'no modifica la lista original');
});

test('los nombres se limpian y se recortan', () => {
  assert.equal(Records.limpiarNombre('   Ana  '), 'Ana');
  assert.equal(Records.limpiarNombre(''), 'Anónimo');
  assert.equal(Records.limpiarNombre(null), 'Anónimo');
  assert.equal(Records.limpiarNombre('<b>Hola</b>'), 'bHola/b');
  assert.equal(Records.limpiarNombre('x'.repeat(40)).length, Records.MAX_NOMBRE);
});

test('datos corruptos o inválidos en el almacén no rompen la carga', () => {
  assert.deepEqual(Records.cargarRecords(almacenFalso({ [Records.CLAVE_RECORDS]: '{no es json' })), []);
  assert.deepEqual(Records.cargarRecords(almacenFalso({ [Records.CLAVE_RECORDS]: '{"a":1}' })), []);
  const mezcla = JSON.stringify([{ nombre: 'ok', puntos: 50, lineas: 1, nivel: 1 }, { nombre: 'mal', puntos: 'mucho' }, null]);
  assert.equal(Records.cargarRecords(almacenFalso({ [Records.CLAVE_RECORDS]: mezcla })).length, 1);
  assert.deepEqual(Records.cargarRecords(null), [], 'sin localStorage devuelve lista vacía');
});

test('si el almacén lanza error al guardar, no se rompe el juego', () => {
  const roto = { getItem: () => { throw new Error('bloqueado'); }, setItem: () => { throw new Error('lleno'); } };
  const { posicion } = Records.guardarRecord(roto, { nombre: 'A', puntos: 10, lineas: 0, nivel: 1 });
  assert.equal(posicion, 0);
  assert.deepEqual(Records.cargarAjustes(roto), { ...Records.AJUSTES_POR_DEFECTO });
});

test('borrarRecords deja la tabla vacía', () => {
  const almacen = almacenFalso();
  Records.guardarRecord(almacen, { nombre: 'A', puntos: 10, lineas: 0, nivel: 1 });
  Records.borrarRecords(almacen);
  assert.deepEqual(Records.cargarRecords(almacen), []);
});

// ---------- Ajustes ----------

test('los ajustes tienen valores por defecto y se corrigen los raros', () => {
  assert.deepEqual(Records.cargarAjustes(almacenFalso()), { nivelInicial: 1, fantasma: true, sonido: true, volumen: 0.5 });
  assert.deepEqual(
    Records.validarAjustes({ nivelInicial: '40', fantasma: false, sonido: 0, volumen: 7 }),
    { nivelInicial: 15, fantasma: false, sonido: true, volumen: 1 },
  );
  assert.equal(Records.validarAjustes({ nivelInicial: 'abc' }).nivelInicial, 1);
  assert.equal(Records.validarAjustes({ volumen: -1 }).volumen, 0);
});

test('los ajustes guardados se recuperan', () => {
  const almacen = almacenFalso();
  Records.guardarAjustes(almacen, { nivelInicial: 7, fantasma: false, sonido: false, volumen: 0.2 });
  assert.deepEqual(Records.cargarAjustes(almacen), { nivelInicial: 7, fantasma: false, sonido: false, volumen: 0.2 });
});

test('formatearTiempo pasa milisegundos a m:ss', () => {
  assert.equal(Records.formatearTiempo(0), '0:00');
  assert.equal(Records.formatearTiempo(83500), '1:23');
  assert.equal(Records.formatearTiempo(600000), '10:00');
  assert.equal(Records.formatearTiempo(undefined), '0:00');
});

// ---------- Sonido ----------

test('los efectos de sonido están bien definidos y sin AudioContext no fallan', () => {
  for (const [nombre, notas] of Object.entries(Sonido.EFECTOS)) {
    assert.ok(notas.length > 0, nombre);
    for (const [freq, inicio, dur, forma] of notas) {
      assert.ok(freq > 20 && freq < 20000, `${nombre}: frecuencia audible`);
      assert.ok(inicio >= 0 && dur > 0, `${nombre}: tiempos válidos`);
      assert.ok(['sine', 'square', 'triangle', 'sawtooth'].includes(forma), `${nombre}: forma de onda`);
    }
  }
  const s = Sonido.crearSonido();
  s.configurar({ sonido: true, volumen: 1 });
  assert.doesNotThrow(() => s.tocar('linea')); // en Node no hay AudioContext
  assert.doesNotThrow(() => s.tocar('no-existe'));
});
