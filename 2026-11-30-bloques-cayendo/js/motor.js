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

  // Puntos extra (también por nivel): por cada combo seguido y por dejar el tablero vacío.
  const PUNTOS_COMBO = 50;
  const PUNTOS_LIMPIO = 2000;

  // "Lock delay": ms que la pieza puede estar apoyada antes de fijarse, y cuántas
  // veces como máximo se reinicia ese tiempo al moverla (para que no sea infinito).
  const RETRASO_FIJAR = 500;
  const MAX_REINICIOS = 15;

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
    // Nivel inicial elegido en los ajustes (1-15): se empieza más rápido.
    const nivelInicial = Math.min(15, Math.max(1, Math.floor(opciones.nivelInicial ?? 1)));
    const partida = {
      tablero: crearTablero(),
      siguienteTipo: siguiente,
      pieza: null,
      proxima: siguiente(),
      puntos: 0,
      lineas: 0,
      nivel: nivelInicial,
      nivelInicial,
      terminada: false,
      acumulado: 0, // milisegundos acumulados para la gravedad
      reserva: null, // pieza guardada con "hold"
      puedeReservar: true, // solo se puede reservar una vez por pieza
      bloqueo: 0, // ms que lleva la pieza apoyada (lock delay)
      reinicios: 0, // veces que se ha reiniciado el lock delay con esta pieza
      combo: -1, // -1 = sin combo; 0 = primera limpieza; 1, 2... = combos
      ultimoEvento: null, // info de la última limpieza de líneas (para la interfaz)
      tiempo: 0, // ms jugados (sin contar pausas)
      // Estadísticas para la pantalla final
      estadisticas: {
        piezas: 0, // piezas fijadas
        porTipo: Object.fromEntries(Piezas.TIPOS.map((t) => [t, 0])),
        porLineas: [0, 0, 0, 0, 0], // cuántas veces se hicieron 1, 2, 3 o 4 líneas de golpe
        maxCombo: 0,
        limpios: 0,
        reservas: 0,
      },
    };
    sacarPieza(partida);
    return partida;
  }

  // Pone en juego la pieza "próxima" y prepara otra. Si no cabe, fin de partida.
  function sacarPieza(partida) {
    ponerPieza(partida, partida.proxima);
    partida.proxima = partida.siguienteTipo();
  }

  // Coloca arriba una pieza del tipo dado y reinicia sus contadores.
  function ponerPieza(partida, tipo) {
    partida.pieza = nuevaPieza(tipo);
    partida.bloqueo = 0;
    partida.reinicios = 0;
    partida.acumulado = 0;
    if (!cabe(partida.tablero, partida.pieza)) partida.terminada = true;
  }

  // ¿Está la pieza apoyada (no puede bajar más)?
  function enSuelo(partida) {
    const p = partida.pieza;
    return !cabe(partida.tablero, { ...p, fila: p.fila + 1 });
  }

  // Si la pieza está apoyada y el jugador la mueve o gira, le damos más tiempo.
  function reiniciarBloqueo(partida) {
    if (partida.reinicios < MAX_REINICIOS && enSuelo(partida)) {
      partida.bloqueo = 0;
      partida.reinicios++;
    }
  }

  // Posición donde caería la pieza actual (para dibujar la "pieza fantasma").
  function posicionFantasma(partida) {
    let p = partida.pieza;
    if (!p) return null;
    while (cabe(partida.tablero, { ...p, fila: p.fila + 1 })) p = { ...p, fila: p.fila + 1 };
    return p;
  }

  // Reserva ("hold"): guarda la pieza actual y saca la reservada (o la próxima).
  // Solo se permite una vez hasta que se fije la pieza, para que no se abuse.
  function reservar(partida) {
    if (partida.terminada || !partida.puedeReservar) return false;
    const actual = partida.pieza.tipo;
    if (partida.reserva === null) sacarPieza(partida);
    else ponerPieza(partida, partida.reserva);
    partida.reserva = actual;
    partida.puedeReservar = false;
    partida.estadisticas.reservas++;
    return true;
  }

  // Intenta desplazar la pieza; devuelve true si se ha podido.
  function mover(partida, dFila, dCol) {
    if (partida.terminada) return false;
    const prueba = { ...partida.pieza, fila: partida.pieza.fila + dFila, col: partida.pieza.col + dCol };
    if (!cabe(partida.tablero, prueba)) return false;
    partida.pieza = prueba;
    if (dFila === 0) reiniciarBloqueo(partida);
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
        reiniciarBloqueo(partida);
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
    // Guardamos cómo estaba el tablero antes de borrar, para animar las líneas.
    const est = partida.estadisticas;
    est.piezas++;
    est.porTipo[pieza.tipo]++;
    const tableroAntes = tablero.map((f) => f.slice());
    const filas = filasCompletas(tablero);
    const puntosAntes = partida.puntos;
    const hechas = borrarLineas(partida);
    if (hechas > 0) {
      partida.combo++;
      if (partida.combo > 0) partida.puntos += PUNTOS_COMBO * partida.combo * partida.nivel;
      const limpio = partida.tablero.every((f) => f.every((celda) => celda === null));
      if (limpio) { partida.puntos += PUNTOS_LIMPIO * partida.nivel; est.limpios++; }
      est.porLineas[hechas]++;
      est.maxCombo = Math.max(est.maxCombo, partida.combo);
      partida.ultimoEvento = {
        lineas: hechas, filas, tableroAntes, combo: partida.combo, limpio,
        puntos: partida.puntos - puntosAntes,
      };
    } else {
      partida.combo = -1;
    }
    partida.puedeReservar = true;
    sacarPieza(partida);
    return hechas;
  }

  // Índices de las filas que están completas.
  function filasCompletas(tablero) {
    const filas = [];
    tablero.forEach((fila, i) => { if (fila.every((c) => c !== null)) filas.push(i); });
    return filas;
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
      partida.nivel = nivelPorLineas(partida.lineas, partida.nivelInicial);
    }
    return hechas;
  }

  // Bajada suave: baja una fila (1 punto). Si ya está apoyada no la fija al
  // momento: deja que actúe el lock delay, así se puede deslizar por el suelo.
  function bajar(partida) {
    if (partida.terminada) return false;
    if (mover(partida, 1, 0)) { partida.puntos += 1; partida.acumulado = 0; return true; }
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

  // Nivel según las líneas: se sube cada 10, pero nunca por debajo del nivel inicial.
  function nivelPorLineas(lineas, nivelInicial = 1) {
    return Math.max(nivelInicial, 1 + Math.floor(lineas / 10));
  }

  // Resumen de la partida para la pantalla final (piezas por minuto, eficiencia...).
  function resumen(partida) {
    const est = partida.estadisticas;
    const minutos = partida.tiempo / 60000;
    const lineasHechas = est.porLineas.reduce((a, n, i) => a + n * i, 0);
    return {
      puntos: partida.puntos,
      lineas: partida.lineas,
      nivel: partida.nivel,
      piezas: est.piezas,
      tiempo: partida.tiempo,
      piezasPorMinuto: minutos > 0 ? Math.round((est.piezas / minutos) * 10) / 10 : 0,
      // Porcentaje de líneas que se hicieron de 4 en 4 (la jugada más rentable)
      eficiencia: lineasHechas > 0 ? Math.round((est.porLineas[4] * 4 * 100) / lineasHechas) : 0,
      cuatros: est.porLineas[4],
      maxCombo: est.maxCombo,
      limpios: est.limpios,
    };
  }

  // Milisegundos entre cada caída automática según el nivel.
  function intervaloGravedad(nivel) {
    return Math.max(80, 800 - (nivel - 1) * 70);
  }

  // Avanza el tiempo: aplica la gravedad y, si la pieza está apoyada,
  // cuenta el lock delay; cuando se agota, la pieza se fija.
  function avanzar(partida, ms) {
    if (partida.terminada) return;
    partida.tiempo += ms;
    const intervalo = intervaloGravedad(partida.nivel);
    if (enSuelo(partida)) {
      partida.acumulado = 0;
      partida.bloqueo += ms;
      if (partida.bloqueo >= RETRASO_FIJAR) fijar(partida);
      return;
    }
    partida.acumulado += ms;
    while (partida.acumulado >= intervalo && !enSuelo(partida)) {
      partida.acumulado -= intervalo;
      mover(partida, 1, 0);
    }
  }

  const Motor = {
    ANCHO, ALTO, PUNTOS_LINEAS, PUNTOS_COMBO, PUNTOS_LIMPIO, RETRASO_FIJAR, MAX_REINICIOS,
    crearAleatorio, crearBolsa, crearTablero, crearPartida, nuevaPieza, cabe,
    mover, izquierda, derecha, girar, bajar, caer, fijar, borrarLineas, filasCompletas,
    intervaloGravedad, avanzar, enSuelo, posicionFantasma, reservar, nivelPorLineas, resumen,
  };

  if (typeof module !== 'undefined' && module.exports) module.exports = Motor;
  else global.Motor = Motor;
})(typeof window !== 'undefined' ? window : globalThis);
