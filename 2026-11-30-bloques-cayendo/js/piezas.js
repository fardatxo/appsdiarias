// piezas.js — Definición de las 7 piezas (tetrominós) y sus rotaciones.
// Se carga como script clásico (funciona abriendo index.html con file://)
// y también como módulo CommonJS para poder probarlo con Node.
(function (global) {
  'use strict';

  // Cada pieza se define en su orientación inicial como matriz cuadrada.
  // 1 = celda ocupada. Las rotaciones se calculan girando la matriz.
  const FORMAS = {
    I: [
      [0, 0, 0, 0],
      [1, 1, 1, 1],
      [0, 0, 0, 0],
      [0, 0, 0, 0],
    ],
    O: [
      [1, 1],
      [1, 1],
    ],
    T: [
      [0, 1, 0],
      [1, 1, 1],
      [0, 0, 0],
    ],
    S: [
      [0, 1, 1],
      [1, 1, 0],
      [0, 0, 0],
    ],
    Z: [
      [1, 1, 0],
      [0, 1, 1],
      [0, 0, 0],
    ],
    J: [
      [1, 0, 0],
      [1, 1, 1],
      [0, 0, 0],
    ],
    L: [
      [0, 0, 1],
      [1, 1, 1],
      [0, 0, 0],
    ],
  };

  // Color de cada pieza (se usa en el tablero y en la vista previa).
  const COLORES = {
    I: '#22d3ee',
    O: '#facc15',
    T: '#a855f7',
    S: '#22c55e',
    Z: '#ef4444',
    J: '#3b82f6',
    L: '#f97316',
  };

  const TIPOS = Object.keys(FORMAS);

  // Gira una matriz cuadrada 90º en sentido horario.
  function girarHorario(matriz) {
    const n = matriz.length;
    const resultado = [];
    for (let f = 0; f < n; f++) {
      resultado.push([]);
      for (let c = 0; c < n; c++) {
        resultado[f].push(matriz[n - 1 - c][f]);
      }
    }
    return resultado;
  }

  // Precalculamos las 4 orientaciones de cada pieza (0, 90, 180, 270 grados).
  const ROTACIONES = {};
  for (const tipo of TIPOS) {
    const lista = [FORMAS[tipo]];
    for (let i = 1; i < 4; i++) lista.push(girarHorario(lista[i - 1]));
    ROTACIONES[tipo] = lista;
  }

  // Devuelve las celdas ocupadas [fila, columna] de una pieza en una orientación.
  function celdas(tipo, rotacion) {
    const matriz = ROTACIONES[tipo][((rotacion % 4) + 4) % 4];
    const lista = [];
    matriz.forEach((fila, f) => fila.forEach((v, c) => { if (v) lista.push([f, c]); }));
    return lista;
  }

  const Piezas = { FORMAS, COLORES, TIPOS, ROTACIONES, girarHorario, celdas };

  if (typeof module !== 'undefined' && module.exports) module.exports = Piezas;
  else global.Piezas = Piezas;
})(typeof window !== 'undefined' ? window : globalThis);
