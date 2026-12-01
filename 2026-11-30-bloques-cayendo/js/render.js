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

  // Pieza fantasma: solo el contorno, semitransparente, donde caería la pieza.
  function fantasma(ctx, pieza) {
    ctx.save();
    ctx.globalAlpha = 0.35;
    ctx.strokeStyle = Piezas.COLORES[pieza.tipo];
    ctx.lineWidth = 2;
    for (const [f, c] of Piezas.celdas(pieza.tipo, pieza.rotacion)) {
      const fila = pieza.fila + f;
      if (fila < 0) continue;
      ctx.fillStyle = Piezas.COLORES[pieza.tipo];
      ctx.globalAlpha = 0.12;
      ctx.fillRect((pieza.col + c) * TAM + 2, fila * TAM + 2, TAM - 4, TAM - 4);
      ctx.globalAlpha = 0.5;
      ctx.strokeRect((pieza.col + c) * TAM + 2, fila * TAM + 2, TAM - 4, TAM - 4);
    }
    ctx.restore();
  }

  // Pinta el tablero completo: fondo, bloques fijos, fantasma y pieza actual.
  // opciones.fantasma: mostrar la pieza fantasma.
  // opciones.animacion: { evento, progreso } para el destello al borrar líneas.
  function dibujarTablero(ctx, partida, opciones = {}) {
    const { ANCHO, ALTO } = Motor;
    const anim = opciones.animacion;
    ctx.fillStyle = '#0f172a';
    ctx.fillRect(0, 0, ANCHO * TAM, ALTO * TAM);
    rejilla(ctx, ANCHO, ALTO);

    // Durante la animación se pinta el tablero de antes de borrar las líneas.
    const tablero = anim ? anim.evento.tableroAntes : partida.tablero;
    tablero.forEach((fila, f) => fila.forEach((tipo, c) => {
      if (tipo) bloque(ctx, c, f, Piezas.COLORES[tipo]);
    }));

    if (anim) {
      // Las filas completas parpadean en blanco y se encogen hacia el centro.
      const { progreso, evento } = anim;
      const parpadeo = Math.abs(Math.sin(progreso * Math.PI * 3));
      for (const f of evento.filas) {
        const ancho = ANCHO * TAM * (1 - progreso);
        ctx.fillStyle = `rgba(255,255,255,${0.4 + 0.6 * parpadeo})`;
        ctx.fillRect((ANCHO * TAM - ancho) / 2, f * TAM, ancho, TAM);
      }
      return; // mientras dura la animación no hay pieza en juego
    }

    const p = partida.pieza;
    if (p && !partida.terminada) {
      if (opciones.fantasma) fantasma(ctx, Motor.posicionFantasma(partida));
      for (const [f, c] of Piezas.celdas(p.tipo, p.rotacion)) {
        if (p.fila + f >= 0) bloque(ctx, p.col + c, p.fila + f, Piezas.COLORES[p.tipo]);
      }
    }
  }

  // Pinta una pieza centrada en un canvas pequeño (vista de "siguiente").
  // apagada = true la pinta en gris (p. ej. la reserva cuando no se puede usar).
  function dibujarMiniatura(ctx, tipo, apagada = false) {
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
    for (const [f, c] of cel) bloque(ctx, c, f, apagada ? '#475569' : Piezas.COLORES[tipo], tam);
    ctx.restore();
  }

  const Render = { TAM, dibujarTablero, dibujarMiniatura };
  global.Render = Render;
})(typeof window !== 'undefined' ? window : globalThis);
