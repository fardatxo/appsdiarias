// motor.js — Lógica pura del juego (sin DOM ni canvas).
// Todo el estado vive en un objeto "partida" y las funciones lo modifican.
// Así se puede probar con Node sin abrir un navegador.
(function (global) {
  'use strict';

  const Piezas = (typeof module !== 'undefined' && module.exports)
    ? require('./piezas.js')
    : global.Piezas;

  const ANCHO = 10;
  const ALTO = 20;

  // Puntos por número de líneas hechas de golpe (se multiplican por el nivel).
  const PUNTOS_LINEAS = [0, 100, 300, 500, 800];

  // Generador pseudoaleatorio con semilla (mulberry32): mismas semillas → mismas piezas.
  function crearAleatorio(semilla) {
    let a = semilla >>> 0;
    return function () {
      a = (a + 0x6d2b79f5) >>> 0;
      let t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  // "Bolsa de 7": se barajan las 7 piezas y se reparten en ese orden.
  // Evita rachas largas sin una pieza concreta (por ejemplo, sin la I).
  function crearBolsa(aleatorio) {
    let bolsa = [];
    return function siguiente() {
      if (bolsa.length === 0) {
        bolsa = Piezas.TIPOS.slice();
        // Barajado de Fisher-Yates
        for (let i = bolsa.length - 1; i > 0; i--) {
          const j = Math.floor(aleatorio() * (i + 1));
          [bolsa[i], bolsa[j]] = [bolsa[j], bolsa[i]];
        }
      }
      return bolsa.shift();
    };
  }

  function crearTablero() {
    return Array.from({ length: ALTO }, () => Array(ANCHO).fill(null));
  }

  // Crea una pieza nueva centrada arriba del tablero.
  function nuevaPieza(tipo) {
    const tam = Piezas.FORMAS[tipo].length;
    return { tipo, rotacion: 0, fila: 0, col: Math.floor((ANCHO - tam) / 2) };
  }

  // ¿Cabe la pieza en esa posición? (dentro de los límites y sin pisar bloques)
  function cabe(tablero, pieza) {
    for (const [f, c] of Piezas.celdas(pieza.tipo, pieza.rotacion)) {
      const fila = pieza.fila + f;
      const col = pieza.col + c;
      if (col < 0 || col >= ANCHO || fila >= ALTO) return false;
      if (fila >= 0 && tablero[fila][col] !== null) return false;
    }
    return true;
  }

  function crearPartida(opciones = {}) {
    const semilla = opciones.semilla ?? Date.now();
    const siguiente = crearBolsa(crearAleatorio(semilla));
    const partida = {
      tablero: crearTablero(),
      siguienteTipo: siguiente,
      pieza: null,
      proxima: siguiente(),
      puntos: 0,
      lineas: 0,
      nivel: 1,
      terminada: false,
      acumulado: 0, // milisegundos acumulados para la gravedad
    };
    sacarPieza(partida);
    return partida;
  }

  // Pone en juego la pieza "próxima" y prepara otra. Si no cabe, fin de partida.
  function sacarPieza(partida) {
    partida.pieza = nuevaPieza(partida.proxima);
    partida.proxima = partida.siguienteTipo();
    if (!cabe(partida.tablero, partida.pieza)) partida.terminada = true;
  }

  // Intenta desplazar la pieza; devuelve true si se ha podido.
  function mover(partida, dFila, dCol) {
    if (partida.terminada) return false;
    const prueba = { ...partida.pieza, fila: partida.pieza.fila + dFila, col: partida.pieza.col + dCol };
    if (!cabe(partida.tablero, prueba)) return false;
    partida.pieza = prueba;
    return true;
  }

  const izquierda = (p) => mover(p, 0, -1);
  const derecha = (p) => mover(p, 0, 1);

  // Desplazamientos que se prueban al girar si la pieza choca ("wall kicks" sencillos).
  const EMPUJES = [[0, 0], [0, -1], [0, 1], [0, -2], [0, 2], [-1, 0]];

  // Gira la pieza (sentido 1 = horario, -1 = antihorario) probando los empujes.
  function girar(partida, sentido = 1) {
    if (partida.terminada || partida.pieza.tipo === 'O') return false;
    const rotacion = (partida.pieza.rotacion + sentido + 4) % 4;
    for (const [df, dc] of EMPUJES) {
      const prueba = { ...partida.pieza, rotacion, fila: partida.pieza.fila + df, col: partida.pieza.col + dc };
      if (cabe(partida.tablero, prueba)) {
        partida.pieza = prueba;
        return true;
      }
    }
    return false;
  }

  // Copia la pieza al tablero, borra líneas completas y saca la siguiente.
  function fijar(partida) {
    const { pieza, tablero } = partida;
    for (const [f, c] of Piezas.celdas(pieza.tipo, pieza.rotacion)) {
      const fila = pieza.fila + f;
      if (fila < 0) { partida.terminada = true; return 0; }
      tablero[fila][pieza.col + c] = pieza.tipo;
    }
    const hechas = borrarLineas(partida);
    sacarPieza(partida);
    return hechas;
  }

  // Elimina las filas completas, baja las de arriba y suma puntos.
  function borrarLineas(partida) {
    const restantes = partida.tablero.filter((fila) => fila.some((celda) => celda === null));
    const hechas = ALTO - restantes.length;
    while (restantes.length < ALTO) restantes.unshift(Array(ANCHO).fill(null));
    partida.tablero = restantes;
    if (hechas > 0) {
      partida.puntos += PUNTOS_LINEAS[hechas] * partida.nivel;
      partida.lineas += hechas;
      partida.nivel = 1 + Math.floor(partida.lineas / 10);
    }
    return hechas;
  }

  // Bajada suave: baja una fila (1 punto). Si no puede, la pieza se fija.
  function bajar(partida) {
    if (partida.terminada) return false;
    if (mover(partida, 1, 0)) { partida.puntos += 1; return true; }
    fijar(partida);
    return false;
  }

  // Caída instantánea: baja hasta el fondo (2 puntos por fila) y fija.
  function caer(partida) {
    if (partida.terminada) return 0;
    let filas = 0;
    while (mover(partida, 1, 0)) filas++;
    partida.puntos += filas * 2;
    fijar(partida);
    return filas;
  }

  // Milisegundos entre cada caída automática según el nivel.
  function intervaloGravedad(nivel) {
    return Math.max(80, 800 - (nivel - 1) * 70);
  }

  // Avanza el tiempo: aplica la gravedad tantas veces como toque.
  function avanzar(partida, ms) {
    if (partida.terminada) return;
    partida.acumulado += ms;
    const intervalo = intervaloGravedad(partida.nivel);
    while (partida.acumulado >= intervalo && !partida.terminada) {
      partida.acumulado -= intervalo;
      if (!mover(partida, 1, 0)) fijar(partida);
    }
  }

  const Motor = {
    ANCHO, ALTO, PUNTOS_LINEAS,
    crearAleatorio, crearBolsa, crearTablero, crearPartida, nuevaPieza, cabe,
    mover, izquierda, derecha, girar, bajar, caer, fijar, borrarLineas,
    intervaloGravedad, avanzar,
  };

  if (typeof module !== 'undefined' && module.exports) module.exports = Motor;
  else global.Motor = Motor;
})(typeof window !== 'undefined' ? window : globalThis);
