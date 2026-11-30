// render.js — Dibuja el estado de la partida en <canvas>.
// No modifica la partida: solo la lee y la pinta.
(function (global) {
  'use strict';

  const TAM = 30; // tamaño de cada celda en píxeles

  // Dibuja un bloque con un pequeño brillo para que parezca en relieve.
  function bloque(ctx, x, y, color, tam = TAM) {
    ctx.fillStyle = color;
    ctx.fillRect(x * tam + 1, y * tam + 1, tam - 2, tam - 2);
    ctx.fillStyle = 'rgba(255,255,255,0.25)';
    ctx.fillRect(x * tam + 1, y * tam + 1, tam - 2, 4);
    ctx.fillStyle = 'rgba(0,0,0,0.2)';
    ctx.fillRect(x * tam + 1, y * tam + tam - 5, tam - 2, 4);
  }

  // Rejilla de fondo para orientarse.
  function rejilla(ctx, ancho, alto) {
    ctx.strokeStyle = 'rgba(255,255,255,0.05)';
    ctx.lineWidth = 1;
    for (let c = 1; c < ancho; c++) {
      ctx.beginPath(); ctx.moveTo(c * TAM + 0.5, 0); ctx.lineTo(c * TAM + 0.5, alto * TAM); ctx.stroke();
    }
    for (let f = 1; f < alto; f++) {
      ctx.beginPath(); ctx.moveTo(0, f * TAM + 0.5); ctx.lineTo(ancho * TAM, f * TAM + 0.5); ctx.stroke();
    }
  }

  // Pinta el tablero completo: fondo, bloques fijos y pieza actual.
  function dibujarTablero(ctx, partida) {
    const { ANCHO, ALTO } = Motor;
    ctx.fillStyle = '#0f172a';
    ctx.fillRect(0, 0, ANCHO * TAM, ALTO * TAM);
    rejilla(ctx, ANCHO, ALTO);

    partida.tablero.forEach((fila, f) => fila.forEach((tipo, c) => {
      if (tipo) bloque(ctx, c, f, Piezas.COLORES[tipo]);
    }));

    const p = partida.pieza;
    if (p && !partida.terminada) {
      for (const [f, c] of Piezas.celdas(p.tipo, p.rotacion)) {
        if (p.fila + f >= 0) bloque(ctx, p.col + c, p.fila + f, Piezas.COLORES[p.tipo]);
      }
    }
  }

  // Pinta una pieza centrada en un canvas pequeño (vista de "siguiente").
  function dibujarMiniatura(ctx, tipo) {
    const { width, height } = ctx.canvas;
    ctx.clearRect(0, 0, width, height);
    if (!tipo) return;
    const tam = 22;
    const cel = Piezas.celdas(tipo, 0);
    const filas = cel.map(([f]) => f);
    const cols = cel.map(([, c]) => c);
    const anchoP = (Math.max(...cols) - Math.min(...cols) + 1) * tam;
    const altoP = (Math.max(...filas) - Math.min(...filas) + 1) * tam;
    const ox = (width - anchoP) / 2 - Math.min(...cols) * tam;
    const oy = (height - altoP) / 2 - Math.min(...filas) * tam;
    ctx.save();
    ctx.translate(ox, oy);
    for (const [f, c] of cel) bloque(ctx, c, f, Piezas.COLORES[tipo], tam);
    ctx.restore();
  }

  const Render = { TAM, dibujarTablero, dibujarMiniatura };
  global.Render = Render;
})(typeof window !== 'undefined' ? window : globalThis);
