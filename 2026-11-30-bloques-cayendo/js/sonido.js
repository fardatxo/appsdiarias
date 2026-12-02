// sonido.js — Efectos de sonido sintetizados con la Web Audio API.
// No hay ficheros de audio: cada efecto es una secuencia de notas generadas
// con osciladores y una envolvente de volumen (sube rápido y se apaga).
(function (global) {
  'use strict';

  // Cada efecto es una lista de notas: [frecuencia Hz, inicio s, duración s, forma de onda].
  const EFECTOS = {
    mover: [[220, 0, 0.03, 'square']],
    girar: [[440, 0, 0.05, 'triangle']],
    fijar: [[110, 0, 0.08, 'square']],
    reservar: [[330, 0, 0.05, 'triangle'], [262, 0.05, 0.06, 'triangle']],
    linea: [[523, 0, 0.08, 'square'], [659, 0.07, 0.1, 'square']],
    cuatro: [[523, 0, 0.08, 'square'], [659, 0.08, 0.08, 'square'], [784, 0.16, 0.08, 'square'], [1047, 0.24, 0.2, 'square']],
    nivel: [[392, 0, 0.1, 'triangle'], [523, 0.1, 0.1, 'triangle'], [659, 0.2, 0.18, 'triangle']],
    fin: [[392, 0, 0.2, 'sawtooth'], [330, 0.2, 0.2, 'sawtooth'], [262, 0.4, 0.4, 'sawtooth']],
    pausa: [[660, 0, 0.06, 'sine']],
  };

  function crearSonido() {
    let contexto = null;
    let activo = true;
    let volumen = 0.5;

    // El navegador solo deja crear/reanudar el audio tras un gesto del usuario,
    // así que lo creamos la primera vez que hace falta (al pulsar "Jugar").
    function asegurarContexto() {
      const Clase = global.AudioContext || global.webkitAudioContext;
      if (!Clase) return null;
      if (!contexto) contexto = new Clase();
      if (contexto.state === 'suspended') contexto.resume();
      return contexto;
    }

    function tocar(nombre) {
      if (!activo || volumen <= 0 || !EFECTOS[nombre]) return;
      const ctx = asegurarContexto();
      if (!ctx) return;
      const t0 = ctx.currentTime;
      for (const [freq, inicio, dur, forma] of EFECTOS[nombre]) {
        const osc = ctx.createOscillator();
        const gan = ctx.createGain();
        osc.type = forma;
        osc.frequency.value = freq;
        // Envolvente: ataque corto y caída exponencial para evitar chasquidos.
        const pico = 0.15 * volumen;
        gan.gain.setValueAtTime(0.0001, t0 + inicio);
        gan.gain.exponentialRampToValueAtTime(pico, t0 + inicio + 0.01);
        gan.gain.exponentialRampToValueAtTime(0.0001, t0 + inicio + dur);
        osc.connect(gan).connect(ctx.destination);
        osc.start(t0 + inicio);
        osc.stop(t0 + inicio + dur + 0.02);
      }
    }

    return {
      tocar,
      activar: () => { asegurarContexto(); },
      configurar(opciones) {
        if ('sonido' in opciones) activo = !!opciones.sonido;
        if ('volumen' in opciones) volumen = opciones.volumen;
      },
    };
  }

  const Sonido = { EFECTOS, crearSonido };
  if (typeof module !== 'undefined' && module.exports) module.exports = Sonido;
  else global.Sonido = Sonido;
})(typeof window !== 'undefined' ? window : globalThis);
