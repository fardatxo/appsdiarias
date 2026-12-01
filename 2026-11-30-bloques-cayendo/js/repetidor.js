// repetidor.js — Repetición de acciones al mantener pulsada una tecla o botón (DAS).
// DAS = "Delayed Auto Shift": al pulsar, la acción ocurre una vez; si se mantiene,
// tras un retraso inicial se repite cada cierto intervalo. No depende del DOM:
// el controlador le dice qué se pulsa/suelta y cuánto tiempo pasa.
(function (global) {
  'use strict';

  // config: { accion: { retraso, intervalo } } en milisegundos.
  function crearRepetidor(config) {
    const pulsadas = new Map(); // accion -> { tiempo, enRepeticion }

    // Devuelve true si es una pulsación nueva (hay que ejecutar la acción una vez).
    function pulsar(accion) {
      if (!config[accion] || pulsadas.has(accion)) return false;
      // Izquierda y derecha se excluyen: la última pulsada manda.
      if (accion === 'izquierda') pulsadas.delete('derecha');
      if (accion === 'derecha') pulsadas.delete('izquierda');
      pulsadas.set(accion, { tiempo: 0, enRepeticion: false });
      return true;
    }

    function soltar(accion) {
      pulsadas.delete(accion);
    }

    function soltarTodo() {
      pulsadas.clear();
    }

    // Avanza el tiempo y devuelve la lista de acciones a repetir (puede repetir varias veces).
    function actualizar(ms) {
      const disparos = [];
      for (const [accion, estado] of pulsadas) {
        const { retraso, intervalo } = config[accion];
        estado.tiempo += ms;
        if (!estado.enRepeticion) {
          if (estado.tiempo < retraso) continue;
          estado.enRepeticion = true;
          estado.tiempo -= retraso;
          disparos.push(accion);
        }
        while (estado.tiempo >= intervalo) {
          estado.tiempo -= intervalo;
          disparos.push(accion);
        }
      }
      return disparos;
    }

    return { pulsar, soltar, soltarTodo, actualizar, pulsadas: () => [...pulsadas.keys()] };
  }

  const Repetidor = { crearRepetidor };
  if (typeof module !== 'undefined' && module.exports) module.exports = Repetidor;
  else global.Repetidor = Repetidor;
})(typeof window !== 'undefined' ? window : globalThis);
