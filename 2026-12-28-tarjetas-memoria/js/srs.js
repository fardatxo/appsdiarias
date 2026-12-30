// srs.js — Algoritmo de repetición espaciada (variante de SM-2, el de SuperMemo/Anki).
// Lógica pura: recibe el estado de una tarjeta, la nota y la hora, y devuelve el
// estado nuevo SIN modificar el original. Así se prueba con Node sin navegador.
(function (global) {
  'use strict';

  const MINUTO = 60 * 1000;
  const HORA = 60 * MINUTO;
  const DIA = 24 * HORA;

  // Notas posibles al responder (como los cuatro botones de Anki).
  const NOTAS = {
    OTRA_VEZ: 1, // no me acordaba
    DIFICIL: 2,  // me acordé con mucho esfuerzo
    BIEN: 3,     // me acordé
    FACIL: 4,    // me acordé sin pensar
  };
  const NOMBRES_NOTA = { 1: 'Otra vez', 2: 'Difícil', 3: 'Bien', 4: 'Fácil' };

  // Ajustes del algoritmo. Se pueden sobrescribir pasando un objeto "config".
  const CONFIG_POR_DEFECTO = {
    pasosAprendizaje: [1, 10],   // minutos entre repasos de una tarjeta nueva
    pasosReaprendizaje: [10],    // minutos tras olvidar una tarjeta ya aprendida
    intervaloGraduar: 1,         // días cuando una tarjeta nueva se "gradúa" con Bien
    intervaloFacil: 4,           // días cuando se gradúa directamente con Fácil
    facilidadInicial: 2.5,       // multiplicador del intervalo (la "ease" de SM-2)
    facilidadMinima: 1.3,
    bonusFacil: 1.3,             // multiplicador extra al pulsar Fácil en repaso
    factorDificil: 1.2,          // multiplicador al pulsar Difícil en repaso
    factorOlvido: 0.5,           // qué parte del intervalo se conserva al olvidar
    intervaloMaximo: 36500,      // 100 años: tope de seguridad
  };

  // Estado de una tarjeta que aún no se ha estudiado nunca.
  function nuevaTarjetaSrs() {
    return {
      estado: 'nueva',  // nueva | aprendiendo | repaso | reaprendiendo
      paso: 0,          // en qué paso de aprendizaje está
      intervalo: 0,     // días hasta el siguiente repaso (solo en repaso)
      facilidad: CONFIG_POR_DEFECTO.facilidadInicial,
      vence: 0,         // marca de tiempo (ms) en la que toca repasarla
      repeticiones: 0,  // veces que se ha respondido
      fallos: 0,        // veces que se ha olvidado estando ya aprendida
    };
  }

  function mezclarConfig(config) {
    return Object.assign({}, CONFIG_POR_DEFECTO, config || {});
  }

  function validarNota(nota) {
    if (![1, 2, 3, 4].includes(nota)) {
      throw new RangeError('La nota debe ser 1, 2, 3 o 4 (recibido: ' + nota + ')');
    }
  }

  // Redondea a días enteros y aplica los límites.
  function limitarIntervalo(dias, cfg) {
    return Math.min(cfg.intervaloMaximo, Math.max(1, Math.round(dias)));
  }

  // Pasa la tarjeta a "repaso" con el intervalo indicado (en días).
  function graduar(t, dias, ahora, cfg) {
    t.estado = 'repaso';
    t.paso = 0;
    t.intervalo = limitarIntervalo(dias, cfg);
    t.vence = ahora + t.intervalo * DIA;
  }

  // Responde dentro de una lista de pasos (aprendiendo o reaprendiendo).
  // Devuelve true si la tarjeta ha completado los pasos.
  function responderEnPasos(t, nota, pasos, ahora) {
    if (nota === NOTAS.OTRA_VEZ) {
      t.paso = 0;
      t.vence = ahora + pasos[0] * MINUTO;
      return false;
    }
    if (nota === NOTAS.DIFICIL) {
      // Repite el paso actual, un poco más tarde (media entre este paso y el siguiente).
      const actual = pasos[t.paso];
      const siguiente = pasos[t.paso + 1];
      const minutos = siguiente !== undefined ? (actual + siguiente) / 2 : actual * 1.5;
      t.vence = ahora + minutos * MINUTO;
      return false;
    }
    // BIEN: avanza un paso; si no quedan, ha terminado.
    t.paso += 1;
    if (t.paso >= pasos.length) return true;
    t.vence = ahora + pasos[t.paso] * MINUTO;
    return false;
  }

  // Corazón del algoritmo: devuelve el nuevo estado tras responder con "nota".
  function calificar(tarjeta, nota, ahora, config) {
    validarNota(nota);
    const cfg = mezclarConfig(config);
    const t = Object.assign({}, tarjeta);
    t.repeticiones += 1;

    if (t.estado === 'nueva') {
      t.estado = 'aprendiendo';
      t.facilidad = cfg.facilidadInicial; // se aplica al empezar, por si se ha cambiado en ajustes
    }

    if (t.estado === 'aprendiendo') {
      if (nota === NOTAS.FACIL) {
        graduar(t, cfg.intervaloFacil, ahora, cfg);
      } else if (responderEnPasos(t, nota, cfg.pasosAprendizaje, ahora)) {
        graduar(t, cfg.intervaloGraduar, ahora, cfg);
      }
      return t;
    }

    if (t.estado === 'reaprendiendo') {
      if (nota === NOTAS.FACIL) {
        graduar(t, t.intervalo + 1, ahora, cfg);
      } else if (responderEnPasos(t, nota, cfg.pasosReaprendizaje, ahora)) {
        graduar(t, t.intervalo, ahora, cfg);
      }
      return t;
    }

    if (t.estado === 'repaso') {
      // Si se repasa con retraso y aun así se recuerda, se premia parte del retraso
      // (la memoria aguantó más de lo previsto). Igual que hace Anki.
      const retraso = Math.max(0, (ahora - t.vence) / DIA);
      const anterior = t.intervalo;
      let dias;
      if (nota === NOTAS.OTRA_VEZ) {
        t.fallos += 1;
        t.facilidad = Math.max(cfg.facilidadMinima, t.facilidad - 0.2);
        t.estado = 'reaprendiendo';
        t.paso = 0;
        t.intervalo = limitarIntervalo(anterior * cfg.factorOlvido, cfg);
        t.vence = ahora + cfg.pasosReaprendizaje[0] * MINUTO;
        return t;
      }
      if (nota === NOTAS.DIFICIL) {
        t.facilidad = Math.max(cfg.facilidadMinima, t.facilidad - 0.15);
        dias = (anterior + retraso / 4) * cfg.factorDificil;
      } else if (nota === NOTAS.BIEN) {
        dias = (anterior + retraso / 2) * t.facilidad;
      } else {
        t.facilidad += 0.15;
        dias = (anterior + retraso) * t.facilidad * cfg.bonusFacil;
      }
      // Cada respuesta correcta debe alargar el intervalo al menos un día.
      graduar(t, Math.max(anterior + 1, dias), ahora, cfg);
      return t;
    }

    throw new Error('Estado de tarjeta desconocido: ' + t.estado);
  }

  // Cuánto tiempo (ms) hasta el siguiente repaso con cada botón. Para mostrarlo
  // encima de los botones, como hace Anki.
  function previsualizar(tarjeta, ahora, config) {
    const res = {};
    for (const nota of [1, 2, 3, 4]) {
      res[nota] = calificar(tarjeta, nota, ahora, config).vence - ahora;
    }
    return res;
  }

  // ¿Le toca repasar a esta tarjeta? Las nuevas no "vencen": entran por el límite diario.
  function estaVencida(tarjeta, ahora) {
    return tarjeta.estado !== 'nueva' && tarjeta.vence <= ahora;
  }

  // Formato corto y legible de una duración: "1 min", "10 min", "3 h", "4 d", "2,5 meses".
  function formatearIntervalo(ms) {
    const uno = (n) => n.toLocaleString('es-ES', { maximumFractionDigits: 1 });
    if (ms < HORA) return Math.max(1, Math.round(ms / MINUTO)) + ' min';
    if (ms < DIA) return uno(ms / HORA) + ' h';
    const dias = ms / DIA;
    if (dias < 30) return Math.round(dias) + ' d';
    if (dias < 365) return uno(dias / 30) + (dias / 30 >= 1.05 ? ' meses' : ' mes');
    return uno(dias / 365) + (dias / 365 >= 1.05 ? ' años' : ' año');
  }

  const Srs = {
    MINUTO, HORA, DIA, NOTAS, NOMBRES_NOTA, CONFIG_POR_DEFECTO,
    nuevaTarjetaSrs, calificar, previsualizar, estaVencida, formatearIntervalo,
  };

  if (typeof module !== 'undefined' && module.exports) module.exports = Srs;
  else global.Srs = Srs;
})(typeof window !== 'undefined' ? window : globalThis);
