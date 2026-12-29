// Tests del modelo de datos, la cola de estudio y el guardado: node --test tests/
const test = require('node:test');
const assert = require('node:assert/strict');
const Srs = require('../js/srs.js');
const Datos = require('../js/datos.js');
const Demo = require('../js/demo.js');

const { MINUTO, DIA, NOTAS } = Srs;
// Mediodía en hora local para no cruzar la hora de corte (4:00) sin querer.
const T0 = new Date(2026, 11, 28, 12, 0, 0).getTime();

// Almacén falso con la misma interfaz que localStorage.
function almacenFalso(inicial = {}) {
  const datos = Object.assign({}, inicial);
  return {
    getItem: (k) => (k in datos ? datos[k] : null),
    setItem: (k, v) => { datos[k] = String(v); },
    datos,
  };
}

function estadoConMazo(nTarjetas = 3, limiteNuevas = 20) {
  const e = Datos.crearEstado();
  const m = Datos.crearMazo(e, { nombre: 'Prueba', limiteNuevas }, T0);
  for (let i = 0; i < nTarjetas; i++) Datos.crearTarjeta(e, m.id, 'P' + i, 'R' + i, T0 + i);
  return { e, m };
}

test('crear mazo: nombre obligatorio, recortado y sin duplicados', () => {
  const e = Datos.crearEstado();
  assert.throws(() => Datos.crearMazo(e, { nombre: '   ' }, T0), /nombre/);
  const m = Datos.crearMazo(e, { nombre: '  Inglés  ' }, T0);
  assert.equal(m.nombre, 'Inglés');
  assert.equal(m.limiteNuevas, 20);
  assert.throws(() => Datos.crearMazo(e, { nombre: 'inglés' }, T0), /Ya existe/);
});

test('el límite de nuevas se acota entre 0 y 999', () => {
  const e = Datos.crearEstado();
  assert.equal(Datos.crearMazo(e, { nombre: 'a', limiteNuevas: -5 }, T0).limiteNuevas, 0);
  assert.equal(Datos.crearMazo(e, { nombre: 'b', limiteNuevas: 5000 }, T0).limiteNuevas, 999);
  assert.equal(Datos.crearMazo(e, { nombre: 'c', limiteNuevas: NaN }, T0).limiteNuevas, 20);
});

test('los ids son únicos y crecientes', () => {
  const { e } = estadoConMazo(5);
  const ids = e.mazos.map((m) => m.id).concat(e.tarjetas.map((t) => t.id));
  assert.equal(new Set(ids).size, ids.length);
  assert.deepEqual(ids, [1, 2, 3, 4, 5, 6]);
});

test('crear tarjeta: exige mazo existente, pregunta y respuesta', () => {
  const { e, m } = estadoConMazo(0);
  assert.throws(() => Datos.crearTarjeta(e, 999, 'a', 'b', T0), /no existe/);
  assert.throws(() => Datos.crearTarjeta(e, m.id, 'a', '  ', T0), /pregunta y respuesta/);
  const t = Datos.crearTarjeta(e, m.id, ' ¿2+2? ', ' 4 ', T0);
  assert.equal(t.anverso, '¿2+2?');
  assert.equal(t.srs.estado, 'nueva');
});

test('borrar mazo borra sus tarjetas y su historial, no los de otros', () => {
  const { e, m } = estadoConMazo(2);
  const otro = Datos.crearMazo(e, { nombre: 'Otro' }, T0);
  const t = Datos.crearTarjeta(e, otro.id, 'x', 'y', T0);
  Datos.responder(e, e.tarjetas[0].id, NOTAS.BIEN, T0);
  Datos.responder(e, t.id, NOTAS.BIEN, T0);
  assert.equal(Datos.borrarMazo(e, m.id), true);
  assert.equal(e.mazos.length, 1);
  assert.deepEqual(e.tarjetas.map((x) => x.id), [t.id]);
  assert.equal(e.registro.length, 1);
  assert.equal(Datos.borrarMazo(e, 12345), false);
});

test('inicioDelDia: el día de estudio empieza a las 4:00', () => {
  const a = new Date(2026, 11, 28, 12, 0).getTime();
  assert.equal(Datos.inicioDelDia(a), new Date(2026, 11, 28, 4, 0).getTime());
  const madrugada = new Date(2026, 11, 29, 2, 30).getTime();
  assert.equal(Datos.inicioDelDia(madrugada), new Date(2026, 11, 28, 4, 0).getTime());
  assert.equal(Datos.inicioDelDia(a, 0), new Date(2026, 11, 28, 0, 0).getTime());
});

test('cola: las nuevas salen en orden de creación', () => {
  const { e, m } = estadoConMazo(3);
  const cola = Datos.colaDeEstudio(e, m.id, T0);
  assert.deepEqual(cola.map((t) => t.anverso), ['P0', 'P1', 'P2']);
});

test('cola: respeta el límite diario de nuevas', () => {
  const { e, m } = estadoConMazo(5, 2);
  assert.equal(Datos.colaDeEstudio(e, m.id, T0).length, 2);
  // Empezar una consume cupo: queda 1 nueva (más la que está aprendiendo cuando venza).
  Datos.responder(e, e.tarjetas[0].id, NOTAS.BIEN, T0);
  assert.equal(Datos.nuevasEmpezadasHoy(e, m.id, T0), 1);
  const cola = Datos.colaDeEstudio(e, m.id, T0);
  assert.deepEqual(cola.map((t) => t.anverso), ['P1']);
});

test('cola: al día siguiente se renueva el cupo de nuevas', () => {
  const { e, m } = estadoConMazo(5, 2);
  Datos.responder(e, e.tarjetas[0].id, NOTAS.FACIL, T0);
  Datos.responder(e, e.tarjetas[1].id, NOTAS.FACIL, T0);
  assert.equal(Datos.colaDeEstudio(e, m.id, T0).length, 0);
  const manana = T0 + DIA;
  assert.deepEqual(Datos.colaDeEstudio(e, m.id, manana).map((t) => t.anverso), ['P2', 'P3']);
});

test('cola: aprendiendo vencidas primero, luego repasos y luego nuevas', () => {
  const { e, m } = estadoConMazo(4);
  const [a, b] = e.tarjetas;
  Datos.responder(e, a.id, NOTAS.FACIL, T0);   // repaso, vence en 4 días
  const tarde = T0 + 4 * DIA;
  Datos.responder(e, b.id, NOTAS.BIEN, tarde); // aprendiendo, vence en 10 min
  const cola = Datos.colaDeEstudio(e, m.id, tarde + 10 * MINUTO);
  assert.deepEqual(cola.map((t) => t.anverso), ['P1', 'P0', 'P2', 'P3']);
});

test('cola: los repasos más atrasados van antes', () => {
  const { e, m } = estadoConMazo(2, 0);
  Datos.responder(e, e.tarjetas[1].id, NOTAS.FACIL, T0);        // vence T0+4d
  Datos.responder(e, e.tarjetas[0].id, NOTAS.FACIL, T0 + DIA);  // vence T0+5d
  const cola = Datos.colaDeEstudio(e, m.id, T0 + 10 * DIA);
  assert.deepEqual(cola.map((t) => t.anverso), ['P1', 'P0']);
});

test('cola: si no queda nada, adelanta las de aprendizaje que vencen pronto', () => {
  const { e, m } = estadoConMazo(1);
  Datos.responder(e, e.tarjetas[0].id, NOTAS.BIEN, T0); // vence en 10 min
  assert.equal(Datos.colaDeEstudio(e, m.id, T0).length, 1);
  // Pero una de repaso a 4 días no se adelanta.
  Datos.responder(e, e.tarjetas[0].id, NOTAS.FACIL, T0);
  assert.equal(Datos.colaDeEstudio(e, m.id, T0).length, 0);
});

test('cola de un mazo inexistente está vacía', () => {
  assert.deepEqual(Datos.colaDeEstudio(Datos.crearEstado(), 7, T0), []);
});

test('contadores: nuevas (con cupo), aprendiendo y por repasar', () => {
  const { e, m } = estadoConMazo(5, 3);
  let c = Datos.contadores(e, m.id, T0);
  assert.deepEqual(c, { total: 5, nuevas: 3, aprendiendo: 0, repasar: 0, nuevasSinVer: 5, suspendidas: 0 });
  Datos.responder(e, e.tarjetas[0].id, NOTAS.OTRA_VEZ, T0);
  Datos.responder(e, e.tarjetas[1].id, NOTAS.FACIL, T0);
  c = Datos.contadores(e, m.id, T0 + MINUTO);
  assert.equal(c.nuevas, 1);
  assert.equal(c.aprendiendo, 1);
  assert.equal(c.repasar, 0);
  c = Datos.contadores(e, m.id, T0 + 4 * DIA);
  assert.equal(c.repasar, 1);
  assert.equal(c.nuevas, 3); // otro día: cupo renovado
});

test('proximoVencimiento ignora las nuevas', () => {
  const { e, m } = estadoConMazo(2);
  assert.equal(Datos.proximoVencimiento(e, m.id), null);
  Datos.responder(e, e.tarjetas[1].id, NOTAS.BIEN, T0);
  assert.equal(Datos.proximoVencimiento(e, m.id), T0 + 10 * MINUTO);
});

test('responder guarda el historial y actualiza la tarjeta', () => {
  const { e } = estadoConMazo(1);
  const id = e.tarjetas[0].id;
  Datos.responder(e, id, NOTAS.BIEN, T0);
  Datos.responder(e, id, NOTAS.BIEN, T0 + 10 * MINUTO);
  assert.equal(e.registro.length, 2);
  assert.deepEqual(e.registro.map((r) => r.estadoPrevio), ['nueva', 'aprendiendo']);
  assert.equal(e.tarjetas[0].srs.estado, 'repaso');
  assert.throws(() => Datos.responder(e, 999, NOTAS.BIEN, T0), /no existe/);
});

test('un ciclo completo de estudio vacía la cola', () => {
  const { e, m } = estadoConMazo(4);
  let ahora = T0;
  let vueltas = 0;
  for (;;) {
    const cola = Datos.colaDeEstudio(e, m.id, ahora);
    if (cola.length === 0) break;
    Datos.responder(e, cola[0].id, NOTAS.BIEN, ahora);
    ahora += 11 * MINUTO;
    assert.ok(++vueltas < 50, 'la cola debería acabar');
  }
  assert.equal(vueltas, 8); // cada nueva necesita 2 Bien para graduarse
  assert.ok(e.tarjetas.every((t) => t.srs.estado === 'repaso'));
});

test('guardar y cargar conservan el estado', () => {
  const alm = almacenFalso();
  const { e } = estadoConMazo(2);
  Datos.responder(e, e.tarjetas[0].id, NOTAS.BIEN, T0);
  assert.equal(Datos.guardar(alm, e), true);
  const r = Datos.cargar(alm);
  assert.equal(r.aviso, null);
  assert.equal(r.nuevo, false);
  assert.deepEqual(r.estado, e);
});

test('cargar sin datos o sin almacén da un estado vacío', () => {
  assert.deepEqual(Datos.cargar(almacenFalso()).estado, Datos.crearEstado());
  assert.equal(Datos.cargar(null).nuevo, true);
});

test('cargar datos corruptos no rompe: estado vacío y aviso', () => {
  for (const malo of ['{no es json', '[]', '{"version":99}', JSON.stringify({
    version: 1, siguienteId: 3, mazos: [{ id: 'x', nombre: 1 }], tarjetas: [], registro: [],
  })]) {
    const r = Datos.cargar(almacenFalso({ [Datos.CLAVE]: malo }));
    assert.deepEqual(r.estado, Datos.crearEstado(), malo);
    assert.ok(r.aviso);
  }
});

test('guardar devuelve false si el almacén falla', () => {
  const roto = { getItem: () => null, setItem: () => { throw new Error('cuota'); } };
  assert.equal(Datos.guardar(roto, Datos.crearEstado()), false);
  const lecturaRota = { getItem: () => { throw new Error('denegado'); } };
  assert.equal(Datos.cargar(lecturaRota).nuevo, true);
});

test('la demo crea dos mazos con tarjetas y no se duplica', () => {
  const e = Datos.crearEstado();
  const n = Demo.cargarDemo(e, T0);
  assert.equal(e.mazos.length, 2);
  assert.equal(n, e.tarjetas.length);
  assert.ok(n >= 16);
  assert.equal(Demo.cargarDemo(e, T0), 0);
  assert.ok(Datos.esEstadoValido(e));
});
