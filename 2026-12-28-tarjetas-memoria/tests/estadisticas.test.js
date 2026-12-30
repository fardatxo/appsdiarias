// Tests de las estadísticas, las gráficas SVG y los ajustes (día 3).
const test = require('node:test');
const assert = require('node:assert/strict');
const Srs = require('../js/srs.js');
const Datos = require('../js/datos.js');
const Est = require('../js/estadisticas.js');
const Graficas = require('../js/graficas.js');
const Intercambio = require('../js/intercambio.js');

const { MINUTO, HORA, DIA, NOTAS } = Srs;
// Miércoles 30/12/2026 a las 12:00 (hora local).
const T0 = new Date(2026, 11, 30, 12, 0, 0).getTime();

// Fecha local "hace n días" a una hora concreta (con setDate, sin líos de horario).
function hace(dias, hora = 12, minuto = 0) {
  const d = new Date(2026, 11, 30, hora, minuto, 0);
  d.setDate(d.getDate() - dias);
  return d.getTime();
}

function estadoConMazo(n = 3, nombre = 'Prueba') {
  const e = Datos.crearEstado();
  const m = Datos.crearMazo(e, { nombre, limiteNuevas: 100 }, hace(40));
  for (let i = 0; i < n; i++) Datos.crearTarjeta(e, m.id, 'P' + i, 'R' + i, hace(40) + i);
  return { e, m };
}

// ---------- Repasos por día ----------

test('repasosPorDia: 30 días, el último es hoy, cuenta aciertos, fallos y nuevas', () => {
  const { e } = estadoConMazo(2);
  Datos.responder(e, e.tarjetas[0].id, NOTAS.BIEN, hace(2));     // nueva, acierto
  Datos.responder(e, e.tarjetas[0].id, NOTAS.OTRA_VEZ, hace(2, 13)); // fallo
  Datos.responder(e, e.tarjetas[1].id, NOTAS.FACIL, hace(0, 9));  // hoy
  Datos.responder(e, e.tarjetas[1].id, NOTAS.BIEN, hace(45));     // fuera de la ventana
  const dias = Est.repasosPorDia(e, T0);
  assert.equal(dias.length, 30);
  assert.equal(dias[29].inicio, Datos.inicioDelDia(T0));
  assert.deepEqual(
    { total: dias[29].total, aciertos: dias[29].aciertos, nuevas: dias[29].nuevas },
    { total: 1, aciertos: 1, nuevas: 1 });
  assert.deepEqual(
    { total: dias[27].total, aciertos: dias[27].aciertos, fallos: dias[27].fallos, nuevas: dias[27].nuevas },
    { total: 2, aciertos: 1, fallos: 1, nuevas: 1 });
  assert.equal(dias.reduce((s, d) => s + d.total, 0), 3);
});

test('repasosPorDia: a la 1:00 cuenta como el día anterior (corte a las 4:00) y respeta el ajuste', () => {
  const { e } = estadoConMazo(1);
  Datos.responder(e, e.tarjetas[0].id, NOTAS.BIEN, hace(0, 1)); // 30/12 a la 1:00 → día 29
  let dias = Est.repasosPorDia(e, T0, { dias: 2 });
  assert.equal(dias[0].total, 1);
  assert.equal(dias[1].total, 0);
  Datos.cambiarAjustes(e, { horaCorte: 0 }); // ahora el día empieza a medianoche
  dias = Est.repasosPorDia(e, T0, { dias: 2 });
  assert.equal(dias[1].total, 1);
});

test('repasosPorDia: filtra por mazo', () => {
  const { e, m } = estadoConMazo(1);
  const otro = Datos.crearMazo(e, { nombre: 'Otro' }, hace(40));
  const t2 = Datos.crearTarjeta(e, otro.id, 'x', 'y', hace(40));
  Datos.responder(e, e.tarjetas[0].id, NOTAS.BIEN, T0 - HORA);
  Datos.responder(e, t2.id, NOTAS.BIEN, T0 - HORA);
  assert.equal(Est.repasosPorDia(e, T0, { mazoId: m.id })[29].total, 1);
  assert.equal(Est.repasosPorDia(e, T0, { mazoId: otro.id })[29].total, 1);
  assert.equal(Est.repasosPorDia(e, T0)[29].total, 2);
});

test('repasosPorDia: los días no se descuadran al cruzar un cambio de hora', () => {
  const { e } = estadoConMazo(0);
  const fin = new Date(2026, 3, 5, 12).getTime(); // abril: la ventana cruza el cambio de marzo
  const dias = Est.repasosPorDia(e, fin, { dias: 30 });
  for (const d of dias) assert.equal(new Date(d.inicio).getHours(), 4);
  const fechas = new Set(dias.map((d) => new Date(d.inicio).toDateString()));
  assert.equal(fechas.size, 30);
});

// ---------- Previsión ----------

test('prevision: hoy incluye atrasadas; ignora nuevas y suspendidas; separa repaso y aprendiendo', () => {
  const { e } = estadoConMazo(6);
  const [a, b, c, d, f] = e.tarjetas;
  a.srs = Object.assign(Srs.nuevaTarjetaSrs(), { estado: 'repaso', intervalo: 5, vence: T0 - 3 * DIA }); // atrasada
  b.srs = Object.assign(Srs.nuevaTarjetaSrs(), { estado: 'aprendiendo', vence: T0 + 10 * MINUTO });     // hoy
  c.srs = Object.assign(Srs.nuevaTarjetaSrs(), { estado: 'repaso', intervalo: 1, vence: hace(-1, 9) });  // mañana
  d.srs = Object.assign(Srs.nuevaTarjetaSrs(), { estado: 'repaso', intervalo: 6, vence: hace(-6, 23) }); // día 6
  f.srs = Object.assign(Srs.nuevaTarjetaSrs(), { estado: 'repaso', intervalo: 9, vence: hace(-9) });     // fuera
  Datos.suspender(e, c.id, true);
  const p = Est.prevision(e, T0);
  assert.equal(p.length, 7);
  assert.deepEqual(p.map((x) => x.total), [2, 0, 0, 0, 0, 0, 1]);
  assert.equal(p[0].repaso, 1);
  assert.equal(p[0].aprendiendo, 1);
  Datos.suspender(e, c.id, false);
  assert.equal(Est.prevision(e, T0)[1].total, 1);
});

test('prevision: una tarjeta que vence a las 2:00 de mañana cuenta para hoy (corte 4:00)', () => {
  const { e } = estadoConMazo(1);
  e.tarjetas[0].srs = Object.assign(Srs.nuevaTarjetaSrs(), { estado: 'repaso', intervalo: 1, vence: hace(-1, 2) });
  assert.equal(Est.prevision(e, T0)[0].total, 1);
});

// ---------- Aciertos y retención ----------

test('aciertos: general cuenta todo; retención solo respuestas a tarjetas en repaso', () => {
  const { e } = estadoConMazo(1);
  const id = e.tarjetas[0].id;
  let t = hace(5);
  Datos.responder(e, id, NOTAS.OTRA_VEZ, t);          // aprendiendo: fallo
  Datos.responder(e, id, NOTAS.FACIL, t += MINUTO);   // se gradúa a 4 días
  t = e.tarjetas[0].srs.vence;
  Datos.responder(e, id, NOTAS.BIEN, t);              // repaso: acierto
  t = e.tarjetas[0].srs.vence;
  if (t > T0) t = T0 - HORA;
  Datos.responder(e, id, NOTAS.OTRA_VEZ, t);          // repaso: fallo
  const a = Est.aciertos(e, T0);
  assert.equal(a.total, 4);
  assert.equal(a.aciertos, 2);
  assert.equal(a.general, 0.5);
  assert.equal(a.repasos, 2);
  assert.equal(a.retencion, 0.5);
  assert.deepEqual(a.porNota, { 1: 2, 2: 0, 3: 1, 4: 1 });
});

test('aciertos: sin respuestas da null (no 0 % ni NaN)', () => {
  const { e } = estadoConMazo(1);
  const a = Est.aciertos(e, T0);
  assert.equal(a.general, null);
  assert.equal(a.retencion, null);
});

// ---------- Intervalos ----------

test('distribucionIntervalos: reparte por tramos y calcula la media', () => {
  const { e } = estadoConMazo(5);
  const ivs = [1, 3, 3, 40, 400];
  e.tarjetas.forEach((t, i) => { t.srs = Object.assign(Srs.nuevaTarjetaSrs(), { estado: 'repaso', intervalo: ivs[i], vence: T0 }); });
  Datos.crearTarjeta(e, e.mazos[0].id, 'nueva', 'x', T0); // las nuevas no cuentan
  const d = Est.distribucionIntervalos(e);
  const porEtiqueta = Object.fromEntries(d.tramos.map((x) => [x.etiqueta, x.total]));
  assert.equal(porEtiqueta['1 d'], 1);
  assert.equal(porEtiqueta['2-3 d'], 2);
  assert.equal(porEtiqueta['1-3 meses'], 1);
  assert.equal(porEtiqueta['> 1 año'], 1);
  assert.equal(d.tarjetas, 5);
  assert.equal(d.media, (1 + 3 + 3 + 40 + 400) / 5);
  assert.equal(Est.distribucionIntervalos(Datos.crearEstado()).media, null);
});

test('los tramos de intervalo cubren todos los días sin huecos ni solapes', () => {
  const tramos = Est.TRAMOS_INTERVALO;
  assert.equal(tramos[0][0], 1);
  for (let i = 1; i < tramos.length; i++) assert.equal(tramos[i][0], tramos[i - 1][1] + 1);
  assert.equal(tramos[tramos.length - 1][1], Infinity);
});

// ---------- Racha ----------

function estadoConDias(diasAtras) {
  const { e } = estadoConMazo(1);
  for (const d of diasAtras) Datos.responder(e, e.tarjetas[0].id, NOTAS.BIEN, hace(d, 10));
  e.registro.sort((a, b) => a.fecha - b.fecha);
  return e;
}

test('racha: días seguidos hasta hoy y mejor racha', () => {
  const e = estadoConDias([0, 1, 2, 5, 6, 7, 8, 20]);
  const r = Est.racha(e, T0);
  assert.equal(r.actual, 3);
  assert.equal(r.mejor, 4);
  assert.equal(r.estudiadoHoy, true);
  assert.equal(r.diasEstudiados, 8);
});

test('racha: si hoy no has estudiado, la de ayer sigue viva; si fue anteayer, es 0', () => {
  let r = Est.racha(estadoConDias([1, 2]), T0);
  assert.equal(r.actual, 2);
  assert.equal(r.estudiadoHoy, false);
  r = Est.racha(estadoConDias([2, 3]), T0);
  assert.equal(r.actual, 0);
  assert.equal(r.mejor, 2);
  assert.deepEqual(Est.racha(Datos.crearEstado(), T0), { actual: 0, mejor: 0, estudiadoHoy: false, diasEstudiados: 0 });
});

test('racha: varias respuestas el mismo día cuentan una vez', () => {
  const e = estadoConDias([0, 0, 0, 1]);
  const r = Est.racha(e, T0);
  assert.equal(r.actual, 2);
  assert.equal(r.diasEstudiados, 2);
});

// ---------- Estados y tarjetas difíciles ----------

test('porEstado y tarjetasDificiles', () => {
  const { e } = estadoConMazo(4);
  const [a, b, c, d] = e.tarjetas;
  a.srs = Object.assign(Srs.nuevaTarjetaSrs(), { estado: 'repaso', fallos: 3, facilidad: 1.9 });
  b.srs = Object.assign(Srs.nuevaTarjetaSrs(), { estado: 'reaprendiendo', fallos: 3, facilidad: 1.5 });
  c.srs = Object.assign(Srs.nuevaTarjetaSrs(), { estado: 'repaso', fallos: 1, facilidad: 2.3 });
  Datos.suspender(e, d.id, true);
  assert.deepEqual(Est.porEstado(e), { nueva: 0, aprendiendo: 0, repaso: 2, reaprendiendo: 1, suspendida: 1, total: 4 });
  assert.deepEqual(Est.tarjetasDificiles(e).map((t) => t.id), [b.id, a.id, c.id]);
  assert.equal(Est.tarjetasDificiles(e, { max: 1 }).length, 1);
});

test('resumen junta todo y funciona con un estado vacío', () => {
  const r = Est.resumen(Datos.crearEstado(), T0);
  assert.equal(r.porDia.length, 30);
  assert.equal(r.prevision.length, 7);
  assert.equal(r.racha.actual, 0);
  assert.deepEqual(r.dificiles, []);
});

// ---------- Gráficas SVG ----------

test('graficas: maximoRedondo da 1-2-5 × 10^n', () => {
  assert.equal(Graficas.maximoRedondo(0), 1);
  assert.equal(Graficas.maximoRedondo(1), 1);
  assert.equal(Graficas.maximoRedondo(3), 5);
  assert.equal(Graficas.maximoRedondo(17), 20);
  assert.equal(Graficas.maximoRedondo(51), 100);
  assert.equal(Graficas.maximoRedondo(200), 200);
});

test('graficas: barras apiladas con un rect por valor > 0 y textos escapados', () => {
  const svg = Graficas.barras([
    { etiqueta: '<a>', valores: [3, 2] },
    { etiqueta: 'b', valores: [0, 0] },
    { etiqueta: 'c', valores: [5, 0] },
  ], { series: ['A', 'B'], descripcion: 'Prueba "x"' });
  assert.match(svg, /^<svg /);
  assert.match(svg, /<\/svg>$/);
  assert.equal((svg.match(/class="serie-0"/g) || []).length, 2);
  assert.equal((svg.match(/class="serie-1"/g) || []).length, 1);
  assert.equal((svg.match(/class="zona"/g) || []).length, 3);
  assert.ok(svg.includes('&lt;a&gt;'));
  assert.ok(!svg.includes('<a>'));
  assert.ok(svg.includes('aria-label="Prueba &quot;x&quot;"'));
  assert.ok(!/NaN|undefined|Infinity/.test(svg));
});

test('graficas: la barra más alta llega justo al máximo redondeado y todo a cero no rompe', () => {
  const svg = Graficas.barras([{ etiqueta: 'a', valores: [10] }], { alto: 200 });
  // alto útil = 200 - 10 - 26 = 164: con max = 10 la barra ocupa todo el alto útil
  assert.match(svg, /height="164"/);
  const vacio = Graficas.barras([{ etiqueta: 'a', valores: [0] }, { etiqueta: 'b', valores: [0] }]);
  assert.ok(!/NaN|Infinity/.test(vacio));
  assert.ok(!vacio.includes('serie-0'));
  assert.ok(!/NaN/.test(Graficas.barras([])));
});

test('graficas: cadaEtiqueta muestra una de cada N más la última', () => {
  const datos = Array.from({ length: 30 }, (_, i) => ({ etiqueta: 'd' + i, valores: [i] }));
  const svg = Graficas.barras(datos, { cadaEtiqueta: 5 });
  const etiquetas = (svg.match(/>d\d+</g) || []).map((x) => x.slice(1, -1));
  assert.deepEqual(etiquetas, ['d0', 'd5', 'd10', 'd15', 'd20', 'd25', 'd29']);
});

// ---------- Ajustes ----------

test('ajustes: por defecto coinciden con el algoritmo y no se guarda nada', () => {
  const e = Datos.crearEstado();
  const a = Datos.ajustes(e);
  assert.equal(a.tema, 'sistema');
  assert.equal(a.horaCorte, 4);
  assert.deepEqual(a.pasosAprendizaje, [1, 10]);
  assert.equal(e.ajustes, undefined);
  // Modificar la copia devuelta no toca los valores por defecto.
  a.pasosAprendizaje.push(99);
  assert.deepEqual(Datos.ajustes(e).pasosAprendizaje, [1, 10]);
});

test('cambiarAjustes: guarda solo diferencias y acepta pasos como texto', () => {
  const e = Datos.crearEstado();
  Datos.cambiarAjustes(e, { pasosAprendizaje: '1, 5  30', tema: 'oscuro', horaCorte: 4 });
  assert.deepEqual(e.ajustes, { tema: 'oscuro', pasosAprendizaje: [1, 5, 30] });
  Datos.cambiarAjustes(e, { tema: 'sistema', pasosAprendizaje: '1 10' });
  assert.equal(e.ajustes, undefined);
});

test('cambiarAjustes: valida y es todo o nada', () => {
  const e = Datos.crearEstado();
  Datos.cambiarAjustes(e, { factorOlvido: 0.3 });
  assert.throws(() => Datos.cambiarAjustes(e, { factorOlvido: 0.1, horaCorte: 24 }), /horaCorte/);
  assert.equal(Datos.ajustes(e).factorOlvido, 0.3); // no se aplicó el 0,1
  assert.throws(() => Datos.cambiarAjustes(e, { horaCorte: 2.5 }), /entero/);
  assert.throws(() => Datos.cambiarAjustes(e, { facilidadInicial: 1 }), /facilidadInicial/);
  assert.throws(() => Datos.cambiarAjustes(e, { pasosAprendizaje: '' }), /al menos un paso/);
  assert.throws(() => Datos.cambiarAjustes(e, { pasosAprendizaje: '1 diez' }), /minutos/);
  assert.throws(() => Datos.cambiarAjustes(e, { pasosReaprendizaje: '0' }), /minutos/);
  assert.throws(() => Datos.cambiarAjustes(e, { tema: 'rosa' }), /Tema/);
  assert.throws(() => Datos.cambiarAjustes(e, { inventado: 1 }), /desconocido/);
  assert.throws(() => Datos.cambiarAjustes(e, { intervaloGraduar: 5, intervaloFacil: 2 }), /Fácil/);
  assert.throws(() => Datos.cambiarAjustes(e, { intervaloMaximo: NaN }), /intervaloMaximo/);
});

test('restablecerAjustes: vuelve a los valores por defecto conservando el tema si se pide', () => {
  const e = Datos.crearEstado();
  Datos.cambiarAjustes(e, { tema: 'oscuro', intervaloGraduar: 2, intervaloFacil: 6 });
  Datos.restablecerAjustes(e, true);
  assert.deepEqual(e.ajustes, { tema: 'oscuro' });
  Datos.restablecerAjustes(e);
  assert.equal(e.ajustes, undefined);
});

test('responder usa los ajustes: pasos, graduación y facilidad inicial', () => {
  const { e } = estadoConMazo(1);
  Datos.cambiarAjustes(e, { pasosAprendizaje: '5', intervaloGraduar: 3, intervaloFacil: 7, facilidadInicial: 2 });
  const id = e.tarjetas[0].id;
  let t = T0;
  Datos.responder(e, id, NOTAS.OTRA_VEZ, t);
  assert.equal(e.tarjetas[0].srs.vence - t, 5 * MINUTO);
  assert.equal(e.tarjetas[0].srs.facilidad, 2);
  t += 5 * MINUTO;
  Datos.responder(e, id, NOTAS.BIEN, t);
  assert.equal(e.tarjetas[0].srs.estado, 'repaso');
  assert.equal(e.tarjetas[0].srs.intervalo, 3);
  t = e.tarjetas[0].srs.vence;
  Datos.responder(e, id, NOTAS.BIEN, t);
  assert.equal(e.tarjetas[0].srs.intervalo, 6); // 3 × facilidad 2
});

test('el intervalo máximo de los ajustes limita el crecimiento', () => {
  const { e } = estadoConMazo(1);
  Datos.cambiarAjustes(e, { intervaloMaximo: 10 });
  const id = e.tarjetas[0].id;
  let t = T0;
  Datos.responder(e, id, NOTAS.FACIL, t);
  for (let i = 0; i < 5; i++) { t = e.tarjetas[0].srs.vence; Datos.responder(e, id, NOTAS.FACIL, t); }
  assert.equal(e.tarjetas[0].srs.intervalo, 10);
});

test('la hora de corte de los ajustes cambia el límite diario de nuevas', () => {
  const e = Datos.crearEstado();
  const m = Datos.crearMazo(e, { nombre: 'M', limiteNuevas: 1 }, hace(2));
  Datos.crearTarjeta(e, m.id, 'a', 'b', hace(2));
  Datos.crearTarjeta(e, m.id, 'c', 'd', hace(2) + 1);
  Datos.responder(e, e.tarjetas[0].id, NOTAS.FACIL, hace(1, 23)); // ayer a las 23:00
  const a1 = hace(0, 1); // hoy a la 1:00
  // Con corte a las 4:00, las 23:00 y la 1:00 son el mismo día de estudio: cupo agotado.
  assert.equal(Datos.contadores(e, m.id, a1).nuevas, 0);
  // Con corte a medianoche ya es otro día: vuelve a haber cupo.
  Datos.cambiarAjustes(e, { horaCorte: 0 });
  assert.equal(Datos.contadores(e, m.id, a1).nuevas, 1);
});

test('las copias de seguridad conservan los ajustes y rechazan ajustes con forma rara', () => {
  const { e } = estadoConMazo(1);
  Datos.cambiarAjustes(e, { tema: 'oscuro', factorOlvido: 0.25 });
  const json = Intercambio.exportarJson(e, T0);
  const otro = Datos.crearEstado();
  Intercambio.restaurarCopia(otro, json);
  assert.equal(Datos.ajustes(otro).tema, 'oscuro');
  assert.equal(Datos.ajustes(otro).factorOlvido, 0.25);
  const malo = JSON.parse(json);
  malo.datos.ajustes = [1, 2];
  assert.throws(() => Intercambio.leerCopia(JSON.stringify(malo)), /no es una copia/);
});

test('ajustes con pasos dañados en los datos guardados vuelven a los de por defecto', () => {
  const e = Datos.crearEstado();
  e.ajustes = { pasosAprendizaje: 'roto', pasosReaprendizaje: [] };
  assert.deepEqual(Datos.ajustes(e).pasosAprendizaje, [1, 10]);
  assert.deepEqual(Datos.ajustes(e).pasosReaprendizaje, [10]);
});
