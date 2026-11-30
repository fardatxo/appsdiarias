// main.js — Une motor, dibujo y teclado: bucle del juego y botones.
(function () {
  'use strict';

  const lienzo = document.getElementById('tablero');
  const ctx = lienzo.getContext('2d');
  const ctxSiguiente = document.getElementById('siguiente').getContext('2d');
  const elPuntos = document.getElementById('puntos');
  const elLineas = document.getElementById('lineas');
  const elNivel = document.getElementById('nivel');
  const capa = document.getElementById('capa');
  const capaTitulo = document.getElementById('capa-titulo');
  const capaTexto = document.getElementById('capa-texto');
  const botonJugar = document.getElementById('boton-jugar');

  lienzo.width = Motor.ANCHO * Render.TAM;
  lienzo.height = Motor.ALTO * Render.TAM;

  let partida = null;
  let ultimo = 0;
  let enMarcha = false;

  // Actualiza los marcadores y vuelve a pintar todo.
  function pintar() {
    Render.dibujarTablero(ctx, partida);
    Render.dibujarMiniatura(ctxSiguiente, partida.proxima);
    elPuntos.textContent = partida.puntos;
    elLineas.textContent = partida.lineas;
    elNivel.textContent = partida.nivel;
  }

  function mostrarCapa(titulo, texto, boton) {
    capaTitulo.textContent = titulo;
    capaTexto.textContent = texto;
    botonJugar.textContent = boton;
    capa.hidden = false;
    // Bloqueamos el botón un momento: si el jugador sigue pulsando Espacio
    // al perder, no queremos que empiece otra partida sin querer.
    botonJugar.disabled = true;
    setTimeout(() => { botonJugar.disabled = false; botonJugar.focus(); }, 700);
  }

  // Bucle principal con requestAnimationFrame: avanza la gravedad según el tiempo real.
  function bucle(ahora) {
    if (!enMarcha) return;
    const delta = Math.min(ahora - ultimo, 250); // evita saltos si la pestaña estuvo oculta
    ultimo = ahora;
    Motor.avanzar(partida, delta);
    pintar();
    if (partida.terminada) {
      enMarcha = false;
      mostrarCapa('Fin de la partida', `Has hecho ${partida.puntos} puntos y ${partida.lineas} líneas.`, 'Jugar otra vez');
      return;
    }
    requestAnimationFrame(bucle);
  }

  function empezar() {
    partida = Motor.crearPartida();
    capa.hidden = true;
    botonJugar.blur();
    enMarcha = true;
    ultimo = performance.now();
    pintar();
    requestAnimationFrame(bucle);
  }

  // Controles de teclado. Se ignoran si no hay partida en marcha.
  const ACCIONES = {
    ArrowLeft: () => Motor.izquierda(partida),
    ArrowRight: () => Motor.derecha(partida),
    ArrowDown: () => Motor.bajar(partida),
    ArrowUp: () => Motor.girar(partida, 1),
    KeyX: () => Motor.girar(partida, 1),
    KeyZ: () => Motor.girar(partida, -1),
    Space: () => Motor.caer(partida),
  };

  document.addEventListener('keydown', (e) => {
    if (!enMarcha) return;
    const accion = ACCIONES[e.code];
    if (!accion) return;
    e.preventDefault(); // que las flechas y el espacio no muevan la página
    accion();
    pintar();
  });

  botonJugar.addEventListener('click', empezar);

  // Pintamos un tablero vacío de fondo mientras se muestra la portada.
  partida = Motor.crearPartida({ semilla: 1 });
  partida.pieza = null;
  pintar();
})();
