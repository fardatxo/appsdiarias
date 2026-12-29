// Tests de la gestión de tarjetas (día 2): editar, borrar, suspender, buscar y deshacer.
const test = require('node:test');
const assert = require('node:assert/strict');
const Srs = require('../js/srs.js');
const Datos = require('../js/datos.js');

const { MINUTO, DIA, NOTAS } = Srs;
const T0 = new Date(2026, 11, 29, 12, 0, 0).getTime();

function estadoConMazo(nTarjetas = 3, limiteNuevas = 20) {
  const e = Datos.crearEstado();
  const m = Datos.crearMazo(e, { nombre: 'Prueba', limiteNuevas }, T0);
  for (let i = 0; i < nTarjetas; i++) Datos.crearTarjeta(e, m.id, 'P' + i, 'R' + i, T0 + i);
  return { e, m };
}

// ---------- Mazos ----------

test('editar mazo: cambia solo los campos indicados', () => {
  const { e, m } = estadoConMazo(0);
  Datos.editarMazo(e, m.id, { descripcion: '  hola  ' });
  assert.equal(m.nombre, 'Prueba');
  assert.equal(m.descripcion, 'hola');
  Datos.editarMazo(e, m.id, { nombre: 'Otro', limiteNuevas: 5000 });
  assert.equal(m.nombre, 'Otro');
  assert.equal(m.limiteNuevas, 999);
});

test('editar mazo: valida nombre vacío, duplicado y límite no entero', () => {
  const { e, m } = estadoConMazo(0);
  Datos.crearMazo(e, { nombre: 'Inglés' }, T0);
  assert.throws(() => Datos.editarMazo(e, m.id, { nombre: ' ' }), /nombre/);
  assert.throws(() => Datos.editarMazo(e, m.id, { nombre: 'INGLÉS' }), /Ya existe/);
  assert.throws(() => Datos.editarMazo(e, m.id, { limiteNuevas: NaN }), /entero/);
  assert.throws(() => Datos.editarMazo(e, 999, { nombre: 'x' }), /no existe/);
  // Renombrar a sí mismo cambiando mayúsculas sí se permite.
  Datos.editarMazo(e, m.id, { nombre: 'PRUEBA' });
  assert.equal(m.nombre, 'PRUEBA');
});

// ---------- Tarjetas ----------

test('editar tarjeta conserva el progreso y puede moverla de mazo', () => {
  const { e, m } = estadoConMazo(1);
  const otro = Datos.crearMazo(e, { nombre: 'Otro' }, T0);
  const t = e.tarjetas[0];
  Datos.responder(e, t.id, NOTAS.FACIL, T0);
  const srsAntes = t.srs;
  Datos.editarTarjeta(e, t.id, { anverso: ' Nueva pregunta ', mazoId: otro.id });
  assert.equal(t.anverso, 'Nueva pregunta');
  assert.equal(t.reverso, 'R0');
  assert.equal(t.mazoId, otro.id);
  assert.equal(t.srs, srsAntes);
  assert.equal(Datos.tarjetasDe(e, m.id).length, 0);
});

test('editar tarjeta: errores claros', () => {
  const { e } = estadoConMazo(1);
  const t = e.tarjetas[0];
  assert.throws(() => Datos.editarTarjeta(e, t.id, { reverso: '' }), /pregunta y respuesta/);
  assert.throws(() => Datos.editarTarjeta(e, t.id, { mazoId: 77 }), /no existe/);
  assert.throws(() => Datos.editarTarjeta(e, 77, { anverso: 'a' }), /no existe/);
  assert.equal(t.reverso, 'R0'); // un error no deja cambios a medias
});

test('borrar tarjeta elimina también su historial', () => {
  const { e } = estadoConMazo(2);
  const [a, b] = e.tarjetas;
  Datos.responder(e, a.id, NOTAS.BIEN, T0);
  Datos.responder(e, b.id, NOTAS.BIEN, T0);
  assert.equal(Datos.borrarTarjeta(e, a.id), true);
  assert.equal(Datos.borrarTarjeta(e, a.id), false);
  assert.deepEqual(e.registro.map((r) => r.tarjetaId), [b.id]);
});

test('suspender: no sale en la cola ni en los contadores, pero conserva el progreso', () => {
  const { e, m } = estadoConMazo(2);
  const [a, b] = e.tarjetas;
  Datos.responder(e, a.id, NOTAS.OTRA_VEZ, T0);
  assert.equal(Datos.suspender(e, a.id), true);
  assert.equal(Datos.suspender(e, b.id, true), true);
  assert.deepEqual(Datos.colaDeEstudio(e, m.id, T0 + 5 * MINUTO), []);
  const c = Datos.contadores(e, m.id, T0 + 5 * MINUTO);
  assert.equal(c.suspendidas, 2);
  assert.equal(c.aprendiendo, 0);
  assert.equal(c.nuevas, 0);
  assert.equal(Datos.proximoVencimiento(e, m.id), null);
  // Al reactivarla vuelve tal cual estaba.
  assert.equal(Datos.suspender(e, a.id), false);
  assert.equal('suspendida' in a, false);
  assert.equal(a.srs.estado, 'aprendiendo');
  assert.deepEqual(Datos.colaDeEstudio(e, m.id, T0 + 5 * MINUTO).map((t) => t.id), [a.id]);
});

test('reiniciar devuelve la tarjeta a nueva', () => {
  const { e } = estadoConMazo(1);
  const t = e.tarjetas[0];
  Datos.responder(e, t.id, NOTAS.FACIL, T0);
  Datos.reiniciarTarjeta(e, t.id);
  assert.equal(t.srs.estado, 'nueva');
  assert.equal(t.srs.repeticiones, 0);
});

// ---------- Búsqueda ----------

test('normalizar quita acentos y mayúsculas', () => {
  assert.equal(Datos.normalizar('Árbol PEQUEÑO'), 'arbol pequeno');
});

test('buscar: todas las palabras, en pregunta o respuesta, sin acentos', () => {
  const e = Datos.crearEstado();
  const m1 = Datos.crearMazo(e, { nombre: 'A' }, T0);
  const m2 = Datos.crearMazo(e, { nombre: 'B' }, T0);
  const t1 = Datos.crearTarjeta(e, m1.id, '¿Qué es un árbol de decisión?', 'Un modelo con preguntas sí/no', T0);
  const t2 = Datos.crearTarjeta(e, m2.id, '¿Qué es una lista?', 'Secuencia mutable', T0);
  Datos.crearTarjeta(e, m2.id, 'Capital de Francia', 'París', T0);
  const ids = (r) => r.map((t) => t.id);
  assert.deepEqual(ids(Datos.buscarTarjetas(e, { texto: 'ARBOL' }, T0)), [t1.id]);
  assert.deepEqual(ids(Datos.buscarTarjetas(e, { texto: 'qué es' }, T0)), [t1.id, t2.id]);
  assert.deepEqual(ids(Datos.buscarTarjetas(e, { texto: 'modelo decision' }, T0)), [t1.id]);
  assert.deepEqual(ids(Datos.buscarTarjetas(e, { texto: 'modelo lista' }, T0)), []);
  assert.deepEqual(ids(Datos.buscarTarjetas(e, { texto: 'qué', mazoId: m2.id }, T0)), [t2.id]);
  assert.equal(Datos.buscarTarjetas(e, { texto: '   ' }, T0).length, 3);
  assert.equal(Datos.buscarTarjetas(e, {}, T0).length, 3);
});

test('buscar por estado, suspendidas y vencidas', () => {
  const { e } = estadoConMazo(3);
  const [a, b, c] = e.tarjetas;
  Datos.responder(e, a.id, NOTAS.FACIL, T0);   // repaso, vence en 4 días
  Datos.responder(e, b.id, NOTAS.OTRA_VEZ, T0); // aprendiendo, vence en 1 min
  Datos.suspender(e, c.id, true);
  const ids = (f, t) => Datos.buscarTarjetas(e, f, t).map((x) => x.id);
  assert.deepEqual(ids({ estado: 'repaso' }, T0), [a.id]);
  assert.deepEqual(ids({ estado: 'nueva' }, T0), [c.id]);
  assert.deepEqual(ids({ estado: 'suspendida' }, T0), [c.id]);
  assert.deepEqual(ids({ estado: 'vencida' }, T0 + 2 * MINUTO), [b.id]);
  assert.deepEqual(ids({ estado: 'vencida' }, T0 + 5 * DIA), [a.id, b.id]);
});

// ---------- Deshacer ----------

test('deshacer devuelve la tarjeta a su estado anterior y borra la entrada', () => {
  const { e, m } = estadoConMazo(1);
  const t = e.tarjetas[0];
  assert.equal(Datos.puedeDeshacer(e), false);
  assert.equal(Datos.deshacer(e), null);
  Datos.responder(e, t.id, NOTAS.BIEN, T0);
  Datos.responder(e, t.id, NOTAS.BIEN, T0 + 10 * MINUTO);
  assert.equal(t.srs.estado, 'repaso');
  assert.equal(Datos.deshacer(e).id, t.id);
  assert.equal(t.srs.estado, 'aprendiendo');
  assert.equal(t.srs.paso, 1);
  assert.equal(e.registro.length, 1);
  Datos.deshacer(e);
  assert.equal(t.srs.estado, 'nueva');
  assert.equal(e.registro.length, 0);
  // Y el cupo de nuevas de hoy se recupera.
  assert.equal(Datos.nuevasEmpezadasHoy(e, m.id, T0), 0);
});

test('deshacer se puede limitar al mazo que se está estudiando', () => {
  const { e, m } = estadoConMazo(1);
  const otro = Datos.crearMazo(e, { nombre: 'Otro' }, T0);
  const t2 = Datos.crearTarjeta(e, otro.id, 'x', 'y', T0);
  Datos.responder(e, t2.id, NOTAS.BIEN, T0);
  assert.equal(Datos.puedeDeshacer(e, m.id), false);
  assert.equal(Datos.deshacer(e, m.id), null);
  assert.equal(Datos.puedeDeshacer(e, otro.id), true);
});

test('solo las últimas MAX_DESHACER respuestas guardan el estado previo', () => {
  const { e } = estadoConMazo(1);
  const t = e.tarjetas[0];
  for (let i = 0; i < Datos.MAX_DESHACER + 10; i++) Datos.responder(e, t.id, NOTAS.OTRA_VEZ, T0 + i);
  const conPrevio = e.registro.filter((r) => r.srsPrevio).length;
  assert.equal(conPrevio, Datos.MAX_DESHACER);
  for (let i = 0; i < Datos.MAX_DESHACER; i++) assert.ok(Datos.deshacer(e));
  assert.equal(Datos.deshacer(e), null);
  assert.equal(e.registro.length, 10);
});

test('deshacer una tarjeta borrada no es posible', () => {
  const { e } = estadoConMazo(2);
  const [a, b] = e.tarjetas;
  Datos.responder(e, b.id, NOTAS.BIEN, T0);
  Datos.responder(e, a.id, NOTAS.BIEN, T0);
  Datos.borrarTarjeta(e, a.id);
  // La última entrada que queda es la de b, que sí existe.
  assert.equal(Datos.deshacer(e).id, b.id);
});
