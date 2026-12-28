// Tests del algoritmo de repetición espaciada: node --test tests/
const test = require('node:test');
const assert = require('node:assert/strict');
const Srs = require('../js/srs.js');

const { MINUTO, DIA, NOTAS } = Srs;
const T0 = Date.UTC(2026, 11, 28, 10, 0, 0);

// Ayuda: aplica una serie de notas, avanzando el reloj hasta que vence cada vez.
function responderSerie(notas, inicio = T0) {
  let t = Srs.nuevaTarjetaSrs();
  let ahora = inicio;
  for (const n of notas) {
    t = Srs.calificar(t, n, ahora);
    ahora = t.vence;
  }
  return t;
}

test('una tarjeta nueva empieza en estado nueva con facilidad 2,5', () => {
  const t = Srs.nuevaTarjetaSrs();
  assert.equal(t.estado, 'nueva');
  assert.equal(t.facilidad, 2.5);
  assert.equal(t.repeticiones, 0);
});

test('calificar no modifica el objeto original', () => {
  const t = Srs.nuevaTarjetaSrs();
  const copia = JSON.stringify(t);
  Srs.calificar(t, NOTAS.BIEN, T0);
  assert.equal(JSON.stringify(t), copia);
});

test('nota fuera de rango lanza RangeError', () => {
  const t = Srs.nuevaTarjetaSrs();
  assert.throws(() => Srs.calificar(t, 0, T0), RangeError);
  assert.throws(() => Srs.calificar(t, 5, T0), RangeError);
  assert.throws(() => Srs.calificar(t, '3', T0), RangeError);
});

test('nueva + Bien → aprendiendo, paso 1, vuelve en 10 min', () => {
  const t = Srs.calificar(Srs.nuevaTarjetaSrs(), NOTAS.BIEN, T0);
  assert.equal(t.estado, 'aprendiendo');
  assert.equal(t.paso, 1);
  assert.equal(t.vence - T0, 10 * MINUTO);
});

test('nueva + Otra vez → vuelve en 1 min', () => {
  const t = Srs.calificar(Srs.nuevaTarjetaSrs(), NOTAS.OTRA_VEZ, T0);
  assert.equal(t.estado, 'aprendiendo');
  assert.equal(t.paso, 0);
  assert.equal(t.vence - T0, 1 * MINUTO);
});

test('nueva + Difícil → media entre pasos (5,5 min)', () => {
  const t = Srs.calificar(Srs.nuevaTarjetaSrs(), NOTAS.DIFICIL, T0);
  assert.equal(t.vence - T0, 5.5 * MINUTO);
  assert.equal(t.paso, 0);
});

test('Difícil en el último paso: 1,5 veces el paso', () => {
  const t = responderSerie([NOTAS.BIEN]);
  const d = Srs.calificar(t, NOTAS.DIFICIL, t.vence);
  assert.equal(d.vence - t.vence, 15 * MINUTO);
});

test('nueva + Fácil → se gradúa directamente a 4 días', () => {
  const t = Srs.calificar(Srs.nuevaTarjetaSrs(), NOTAS.FACIL, T0);
  assert.equal(t.estado, 'repaso');
  assert.equal(t.intervalo, 4);
  assert.equal(t.vence - T0, 4 * DIA);
});

test('Bien, Bien → se gradúa a 1 día', () => {
  const t = responderSerie([NOTAS.BIEN, NOTAS.BIEN]);
  assert.equal(t.estado, 'repaso');
  assert.equal(t.intervalo, 1);
});

test('Otra vez durante el aprendizaje vuelve al paso 0', () => {
  const t = responderSerie([NOTAS.BIEN, NOTAS.OTRA_VEZ]);
  assert.equal(t.paso, 0);
  assert.equal(t.estado, 'aprendiendo');
});

test('en repaso, Bien multiplica el intervalo por la facilidad', () => {
  // 1 d → 3 d (máx(1+1, 1·2,5) = 2,5 → redondeo 3) → 8 d (3·2,5 = 7,5 → 8)
  const t1 = responderSerie([NOTAS.BIEN, NOTAS.BIEN, NOTAS.BIEN]);
  assert.equal(t1.intervalo, 3);
  const t2 = Srs.calificar(t1, NOTAS.BIEN, t1.vence);
  assert.equal(t2.intervalo, 8);
  assert.equal(t2.facilidad, 2.5);
});

test('los intervalos con Bien siempre crecen', () => {
  let t = responderSerie([NOTAS.BIEN, NOTAS.BIEN]);
  let anterior = t.intervalo;
  for (let i = 0; i < 10; i++) {
    t = Srs.calificar(t, NOTAS.BIEN, t.vence);
    assert.ok(t.intervalo > anterior, `${t.intervalo} > ${anterior}`);
    anterior = t.intervalo;
  }
});

test('Difícil baja la facilidad y alarga poco; Fácil la sube y alarga más', () => {
  const base = responderSerie([NOTAS.FACIL]); // repaso, 4 días
  const dificil = Srs.calificar(base, NOTAS.DIFICIL, base.vence);
  const bien = Srs.calificar(base, NOTAS.BIEN, base.vence);
  const facil = Srs.calificar(base, NOTAS.FACIL, base.vence);
  assert.equal(dificil.facilidad, 2.35);
  assert.equal(facil.facilidad, 2.65);
  assert.ok(dificil.intervalo < bien.intervalo && bien.intervalo < facil.intervalo);
  assert.equal(dificil.intervalo, 5); // 4·1,2 = 4,8 → 5
  assert.equal(bien.intervalo, 10);   // 4·2,5
  assert.equal(facil.intervalo, 14);  // 4·2,65·1,3 = 13,78 → 14
});

test('olvidar una tarjeta en repaso: reaprendiendo, fallo y facilidad −0,2', () => {
  const base = responderSerie([NOTAS.FACIL]);
  const t = Srs.calificar(base, NOTAS.OTRA_VEZ, base.vence);
  assert.equal(t.estado, 'reaprendiendo');
  assert.equal(t.fallos, 1);
  assert.equal(t.facilidad, 2.3);
  assert.equal(t.intervalo, 2); // conserva la mitad de 4 días
  assert.equal(t.vence - base.vence, 10 * MINUTO);
});

test('tras reaprender con Bien vuelve a repaso con el intervalo reducido', () => {
  const base = responderSerie([NOTAS.FACIL]);
  const olvido = Srs.calificar(base, NOTAS.OTRA_VEZ, base.vence);
  const t = Srs.calificar(olvido, NOTAS.BIEN, olvido.vence);
  assert.equal(t.estado, 'repaso');
  assert.equal(t.intervalo, 2);
  assert.equal(t.vence - olvido.vence, 2 * DIA);
});

test('la facilidad nunca baja de 1,3', () => {
  let t = responderSerie([NOTAS.FACIL]);
  for (let i = 0; i < 20; i++) {
    t = Srs.calificar(t, NOTAS.OTRA_VEZ, t.vence);
    t = Srs.calificar(t, NOTAS.BIEN, t.vence);
  }
  assert.equal(t.facilidad, 1.3);
  assert.equal(t.intervalo, 1);
});

test('repasar con retraso y acertar premia parte del retraso', () => {
  const base = responderSerie([NOTAS.FACIL]); // 4 días
  const puntual = Srs.calificar(base, NOTAS.BIEN, base.vence);
  const tarde = Srs.calificar(base, NOTAS.BIEN, base.vence + 4 * DIA);
  assert.equal(puntual.intervalo, 10);
  assert.equal(tarde.intervalo, 15); // (4 + 4/2)·2,5
});

test('el intervalo tiene un máximo', () => {
  let t = responderSerie([NOTAS.FACIL]);
  for (let i = 0; i < 30; i++) t = Srs.calificar(t, NOTAS.FACIL, t.vence);
  assert.equal(t.intervalo, Srs.CONFIG_POR_DEFECTO.intervaloMaximo);
});

test('se puede cambiar la configuración', () => {
  const t = Srs.calificar(Srs.nuevaTarjetaSrs(), NOTAS.FACIL, T0, { intervaloFacil: 7 });
  assert.equal(t.intervalo, 7);
  const p = Srs.calificar(Srs.nuevaTarjetaSrs(), NOTAS.OTRA_VEZ, T0, { pasosAprendizaje: [5, 30] });
  assert.equal(p.vence - T0, 5 * MINUTO);
});

test('previsualizar da la espera de cada botón en orden creciente', () => {
  const p = Srs.previsualizar(Srs.nuevaTarjetaSrs(), T0);
  assert.deepEqual(p, { 1: MINUTO, 2: 5.5 * MINUTO, 3: 10 * MINUTO, 4: 4 * DIA });
});

test('estaVencida: las nuevas nunca, las demás según la fecha', () => {
  const nueva = Srs.nuevaTarjetaSrs();
  assert.equal(Srs.estaVencida(nueva, T0), false);
  const t = Srs.calificar(nueva, NOTAS.BIEN, T0);
  assert.equal(Srs.estaVencida(t, T0), false);
  assert.equal(Srs.estaVencida(t, T0 + 10 * MINUTO), true);
});

test('formatearIntervalo', () => {
  assert.equal(Srs.formatearIntervalo(30 * 1000), '1 min');
  assert.equal(Srs.formatearIntervalo(10 * MINUTO), '10 min');
  assert.equal(Srs.formatearIntervalo(5.5 * MINUTO), '6 min');
  assert.equal(Srs.formatearIntervalo(3 * Srs.HORA), '3 h');
  assert.equal(Srs.formatearIntervalo(4 * DIA), '4 d');
  assert.equal(Srs.formatearIntervalo(30 * DIA), '1 mes');
  assert.equal(Srs.formatearIntervalo(75 * DIA), '2,5 meses');
  assert.equal(Srs.formatearIntervalo(365 * DIA), '1 año');
  assert.equal(Srs.formatearIntervalo(800 * DIA), '2,2 años');
});
