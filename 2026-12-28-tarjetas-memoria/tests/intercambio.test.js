// Tests de importar y exportar (CSV/TSV y copia de seguridad JSON).
const test = require('node:test');
const assert = require('node:assert/strict');
const Srs = require('../js/srs.js');
const Datos = require('../js/datos.js');
const I = require('../js/intercambio.js');

const T0 = new Date(2026, 11, 29, 12, 0, 0).getTime();

function estadoConMazo(nombre = 'Prueba') {
  const e = Datos.crearEstado();
  const m = Datos.crearMazo(e, { nombre }, T0);
  return { e, m };
}

// ---------- Parser ----------

test('detecta el separador: tabulador > punto y coma > coma', () => {
  assert.equal(I.detectarSeparador('a\tb, c\n'), '\t');
  assert.equal(I.detectarSeparador('\n\na;b, c'), ';');
  assert.equal(I.detectarSeparador('a,b'), ',');
  assert.equal(I.detectarSeparador(''), ',');
});

test('parsea comillas, comillas dobles, separador y saltos de línea dentro de campos', () => {
  const filas = I.parsearCsv('"a, b","dice ""hola"""\r\n"línea 1\nlínea 2",x\nfin,y', ',');
  assert.deepEqual(filas.map((f) => f.campos), [
    ['a, b', 'dice "hola"'],
    ['línea 1\nlínea 2', 'x'],
    ['fin', 'y'],
  ]);
  // El número de línea es donde empieza cada registro (el 2.º ocupa dos líneas).
  assert.deepEqual(filas.map((f) => f.linea), [1, 2, 4]);
});

test('quita el BOM de Excel y marca comillas sin cerrar', () => {
  assert.deepEqual(I.parsearCsv('\uFEFFa;b', ';')[0].campos, ['a', 'b']);
  const filas = I.parsearCsv('ok,1\n"sin cerrar,2\n', ',');
  assert.equal(filas[1].error, 'Comillas sin cerrar');
  assert.equal(filas[1].linea, 2);
});

// ---------- Importar CSV ----------

test('importa tarjetas, salta cabecera y líneas en blanco, en orden del fichero', () => {
  const { e, m } = estadoConMazo();
  const csv = 'pregunta;respuesta\n\n2+2;4\n  Capital de Italia ; Roma \n';
  const r = I.importarCsv(e, m.id, csv, T0);
  assert.deepEqual(r, { creadas: 2, duplicadas: 0, errores: [] });
  const ts = Datos.tarjetasDe(e, m.id);
  assert.deepEqual(ts.map((t) => [t.anverso, t.reverso]), [['2+2', '4'], ['Capital de Italia', 'Roma']]);
  // Las nuevas salen en el mismo orden que en el fichero.
  assert.deepEqual(Datos.colaDeEstudio(e, m.id, T0 + 1000).map((t) => t.anverso), ['2+2', 'Capital de Italia']);
});

test('informe de errores por línea, sin parar la importación', () => {
  const { e, m } = estadoConMazo();
  const csv = [
    'hola\tbuenos días',   // 1 ok
    'sin respuesta',        // 2 falta columna
    '\tvacía',              // 3 pregunta vacía
    'p\t',                  // 4 respuesta vacía
    'a\tb\tc',              // 5 sobran columnas
    'bien\tcon tab final\t', // 6 ok: columna extra vacía se tolera
  ].join('\n');
  const r = I.importarCsv(e, m.id, csv, T0);
  assert.equal(r.creadas, 2);
  assert.deepEqual(r.errores.map((x) => x.linea), [2, 3, 4, 5]);
  assert.match(r.errores[0].motivo, /Falta la respuesta/);
  assert.match(r.errores[1].motivo, /pregunta está vacía/);
  assert.match(r.errores[2].motivo, /respuesta está vacía/);
  assert.match(r.errores[3].motivo, /Sobran columnas/);
});

test('salta duplicados (también dentro del propio fichero) salvo que se pida lo contrario', () => {
  const { e, m } = estadoConMazo();
  Datos.crearTarjeta(e, m.id, 'Árbol', 'tree', T0);
  const csv = 'arbol,tree\ncasa,house\nCASA,home\n';
  const r = I.importarCsv(e, m.id, csv, T0);
  assert.equal(r.creadas, 1);
  assert.equal(r.duplicadas, 2);
  const r2 = I.importarCsv(e, m.id, csv, T0, { saltarDuplicadas: false });
  assert.equal(r2.creadas, 3);
});

test('importar a un mazo que no existe lanza error; demasiadas líneas se rechaza', () => {
  const { e, m } = estadoConMazo();
  assert.throws(() => I.importarCsv(e, 99, 'a,b', T0), /no existe/);
  const enorme = Array.from({ length: I.MAX_LINEAS + 1 }, (_, i) => 'p' + i + ',r').join('\n');
  const r = I.importarCsv(e, m.id, enorme, T0);
  assert.equal(r.creadas, 0);
  assert.match(r.errores[0].motivo, /Demasiadas/);
});

// ---------- Exportar CSV ----------

test('exportar y volver a importar da las mismas tarjetas', () => {
  const { e, m } = estadoConMazo();
  const pares = [['con\ttab', 'y "comillas"'], ['multi\nlínea', '-1'], ['=SUMA(A1)', 'normal; con , cosas']];
  pares.forEach(([a, r]) => Datos.crearTarjeta(e, m.id, a, r, T0));
  for (const sep of ['\t', ';', ',']) {
    const texto = I.exportarCsv(e, m.id, sep);
    const { e: e2, m: m2 } = estadoConMazo();
    const res = I.importarCsv(e2, m2.id, texto, T0, { separador: sep });
    assert.deepEqual(res.errores, [], 'separador ' + JSON.stringify(sep));
    assert.deepEqual(Datos.tarjetasDe(e2, m2.id).map((t) => [t.anverso, t.reverso]), pares);
  }
});

test('escaparCampo solo pone comillas cuando hace falta', () => {
  assert.equal(I.escaparCampo('normal', ','), 'normal');
  assert.equal(I.escaparCampo('a,b', ','), '"a,b"');
  assert.equal(I.escaparCampo('a,b', '\t'), 'a,b');
  assert.equal(I.escaparCampo('di "no"', '\t'), '"di ""no"""');
});

// ---------- Copia de seguridad ----------

function estadoCompleto() {
  const { e, m } = estadoConMazo('Inglés');
  const t = Datos.crearTarjeta(e, m.id, 'dog', 'perro', T0);
  Datos.crearTarjeta(e, m.id, 'cat', 'gato', T0);
  Datos.responder(e, t.id, Srs.NOTAS.FACIL, T0);
  return e;
}

test('restaurar copia sustituye todo el estado (mismo objeto)', () => {
  const original = estadoCompleto();
  const texto = I.exportarJson(original, T0);
  const destino = Datos.crearEstado();
  Datos.crearMazo(destino, { nombre: 'Se perderá' }, T0);
  const ref = destino;
  const r = I.restaurarCopia(destino, texto);
  assert.equal(destino, ref);
  assert.deepEqual(r, { mazos: 1, tarjetas: 2 });
  assert.deepEqual(destino, JSON.parse(JSON.stringify(original)));
});

test('leerCopia acepta el estado sin envoltorio y rechaza ficheros que no sirven', () => {
  const e = estadoCompleto();
  assert.equal(I.leerCopia(JSON.stringify(e)).mazos.length, 1);
  assert.throws(() => I.leerCopia('{roto'), /no es JSON válido/);
  assert.throws(() => I.leerCopia('{"app":"tarjetas-memoria","datos":{}}'), /no es una copia/);
  assert.throws(() => I.leerCopia('[1,2,3]'), /no es una copia/);
});

test('una copia mala no toca el estado actual', () => {
  const e = estadoCompleto();
  const antes = JSON.stringify(e);
  assert.throws(() => I.restaurarCopia(e, '{"version":1}'));
  assert.equal(JSON.stringify(e), antes);
});

test('combinar copia: ids nuevos, nombres sin chocar e historial reasignado', () => {
  const e = estadoCompleto();
  const texto = I.exportarJson(estadoCompleto(), T0);
  const r1 = I.combinarCopia(e, texto);
  const r2 = I.combinarCopia(e, texto);
  assert.deepEqual(r1, { mazos: 1, tarjetas: 2 });
  assert.deepEqual(e.mazos.map((m) => m.nombre), ['Inglés', 'Inglés (importado)', 'Inglés (importado 2)']);
  const ids = e.mazos.map((m) => m.id).concat(e.tarjetas.map((t) => t.id));
  assert.equal(new Set(ids).size, ids.length);
  for (const t of e.tarjetas) assert.ok(Datos.buscarMazo(e, t.mazoId));
  assert.equal(e.registro.length, 3);
  for (const reg of e.registro) assert.ok(Datos.buscarTarjeta(e, reg.tarjetaId));
  // Lo importado no se puede "deshacer" y el estado sigue siendo válido.
  assert.ok(Datos.esEstadoValido(e));
  const nuevo = Datos.crearTarjeta(e, e.mazos[0].id, 'x', 'y', T0);
  assert.ok(nuevo.id > Math.max(...ids));
});
