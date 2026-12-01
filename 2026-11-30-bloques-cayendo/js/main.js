// main.js — Une motor, dibujo y controles: bucle del juego, pausa, animaciones,
// teclado con repetición (DAS) y botones táctiles.
(function () {
  'use strict';

  const $ = (id) => document.getElementById(id);
  const lienzo = $('tablero');
  const ctx = lienzo.getContext('2d');
  const ctxSiguiente = $('siguiente').getContext('2d');
  const ctxReserva = $('reserva').getContext('2d');
  const elPuntos = $('puntos');
  const elLineas = $('lineas');
  const elNivel = $('nivel');
  const elAviso = $('aviso');
  const capa = $('capa');
  const capaTitulo = $('capa-titulo');
  const capaTexto = $('capa-texto');
  const botonJugar = $('boton-jugar');
  const botonPausa = $('boton-pausa');

  lienzo.width = Motor.ANCHO * Render.TAM;
  lienzo.height = Motor.ALTO * Render.TAM;

  const DURACION_ANIMACION = 300; // ms del destello al borrar líneas

  // Estados posibles: 'portada', 'jugando', 'animando', 'pausa', 'fin'
  let estado = 'portada';
  let partida = null;
  let ultimo = 0;
  let animacion = null; // { evento, tiempo }
  let temporizadorAviso = null;

  // Repetición al mantener pulsado: mover a los lados y bajar.
  const repetidor = Repetidor.crearRepetidor({
    izquierda: { retraso: 170, intervalo: 50 },
    derecha: { retraso: 170, intervalo: 50 },
    bajar: { retraso: 45, intervalo: 45 },
  });

  // Cada acción del jugador llama a una función del motor.
  const ACCIONES = {
    izquierda: () => Motor.izquierda(partida),
    derecha: () => Motor.derecha(partida),
    bajar: () => Motor.bajar(partida),
    girar: () => Motor.girar(partida, 1),
    girarAntihorario: () => Motor.girar(partida, -1),
    caer: () => Motor.caer(partida),
    reservar: () => Motor.reservar(partida),
  };

  // Teclas → acciones.
  const TECLAS = {
    ArrowLeft: 'izquierda',
    ArrowRight: 'derecha',
    ArrowDown: 'bajar',
    ArrowUp: 'girar',
    KeyX: 'girar',
    KeyZ: 'girarAntihorario',
    Space: 'caer',
    KeyC: 'reservar',
    ShiftLeft: 'reservar',
    ShiftRight: 'reservar',
    KeyP: 'pausa',
    Escape: 'pausa',
  };

  // ---------- Dibujo ----------

  function pintar() {
    const opciones = { fantasma: true };
    if (animacion) {
      opciones.animacion = {
        evento: animacion.evento,
        progreso: Math.min(1, animacion.tiempo / DURACION_ANIMACION),
      };
    }
    Render.dibujarTablero(ctx, partida, opciones);
    Render.dibujarMiniatura(ctxSiguiente, partida.proxima);
    Render.dibujarMiniatura(ctxReserva, partida.reserva, !partida.puedeReservar);
    elPuntos.textContent = partida.puntos;
    elLineas.textContent = partida.lineas;
    elNivel.textContent = partida.nivel;
  }

  // Mensaje corto encima del tablero ("¡Doble!", "Combo x2"...).
  function avisar(texto) {
    elAviso.textContent = texto;
    elAviso.classList.remove('visible');
    void elAviso.offsetWidth; // fuerza reinicio de la animación CSS
    elAviso.classList.add('visible');
    clearTimeout(temporizadorAviso);
    temporizadorAviso = setTimeout(() => elAviso.classList.remove('visible'), 1200);
  }

  const NOMBRES_LINEAS = ['', 'Simple', '¡Doble!', '¡Triple!', '¡CUATRO!'];

  function textoEvento(ev) {
    const partes = [NOMBRES_LINEAS[ev.lineas]];
    if (ev.combo > 0) partes.push(`Combo x${ev.combo}`);
    if (ev.limpio) partes.push('¡Tablero limpio!');
    return `${partes.join(' · ')}  +${ev.puntos}`;
  }

  // ---------- Pantallas ----------

  function mostrarCapa(titulo, texto, boton, bloquear = true) {
    capaTitulo.textContent = titulo;
    capaTexto.textContent = texto;
    botonJugar.textContent = boton;
    capa.hidden = false;
    // Bloqueamos el botón un momento: si el jugador sigue pulsando Espacio
    // al perder, no queremos que empiece otra partida sin querer.
    if (bloquear) {
      botonJugar.disabled = true;
      setTimeout(() => { botonJugar.disabled = false; botonJugar.focus(); }, 700);
    } else {
      botonJugar.focus();
    }
  }

  function empezar() {
    partida = Motor.crearPartida();
    animacion = null;
    repetidor.soltarTodo();
    capa.hidden = true;
    botonJugar.blur();
    estado = 'jugando';
    botonPausa.disabled = false;
    ultimo = performance.now();
    pintar();
    requestAnimationFrame(bucle);
  }

  function pausar() {
    if (estado !== 'jugando' && estado !== 'animando') return;
    estado = 'pausa';
    repetidor.soltarTodo();
    mostrarCapa('Pausa', 'Pulsa P o Esc para seguir.', 'Continuar', false);
  }

  function reanudar() {
    if (estado !== 'pausa') return;
    capa.hidden = true;
    botonJugar.blur();
    estado = animacion ? 'animando' : 'jugando';
    ultimo = performance.now();
    requestAnimationFrame(bucle);
  }

  function terminar() {
    estado = 'fin';
    botonPausa.disabled = true;
    repetidor.soltarTodo();
    mostrarCapa('Fin de la partida', `Has hecho ${partida.puntos} puntos y ${partida.lineas} líneas.`, 'Jugar otra vez');
  }

  // ---------- Acciones y bucle ----------

  // Ejecuta algo sobre la partida y, si ha borrado líneas, lanza la animación.
  function conEventos(fn) {
    const antes = partida.ultimoEvento;
    fn();
    if (partida.ultimoEvento !== antes) {
      animacion = { evento: partida.ultimoEvento, tiempo: 0 };
      estado = 'animando';
      avisar(textoEvento(partida.ultimoEvento));
    }
  }

  function ejecutar(accion) {
    if (estado !== 'jugando') return;
    conEventos(ACCIONES[accion]);
    pintar();
  }

  // Bucle principal con requestAnimationFrame: avanza según el tiempo real.
  function bucle(ahora) {
    if (estado !== 'jugando' && estado !== 'animando') return;
    const delta = Math.min(ahora - ultimo, 250); // evita saltos si la pestaña estuvo oculta
    ultimo = ahora;

    if (estado === 'animando') {
      animacion.tiempo += delta;
      if (animacion.tiempo >= DURACION_ANIMACION) {
        animacion = null;
        estado = 'jugando';
      }
    } else {
      // Repeticiones de teclas mantenidas (DAS) y gravedad
      for (const accion of repetidor.actualizar(delta)) {
        if (estado === 'jugando') conEventos(ACCIONES[accion]);
      }
      if (estado === 'jugando') conEventos(() => Motor.avanzar(partida, delta));
    }

    pintar();
    if (partida.terminada) { terminar(); return; }
    requestAnimationFrame(bucle);
  }

  // Pulsación (teclado o botón táctil). Las repetibles se registran en el repetidor.
  function pulsar(accion) {
    if (accion === 'pausa') {
      if (estado === 'pausa') reanudar(); else pausar();
      return;
    }
    if (estado !== 'jugando') return;
    if (repetidor.pulsar(accion) || !['izquierda', 'derecha', 'bajar'].includes(accion)) {
      ejecutar(accion);
    }
  }

  function soltar(accion) {
    repetidor.soltar(accion);
  }

  // ---------- Teclado ----------

  document.addEventListener('keydown', (e) => {
    const accion = TECLAS[e.code];
    if (!accion || estado === 'portada' || estado === 'fin') return;
    e.preventDefault(); // que las flechas y el espacio no muevan la página
    if (e.repeat) return; // la repetición la gestiona el repetidor, no el sistema
    pulsar(accion);
  });

  document.addEventListener('keyup', (e) => {
    const accion = TECLAS[e.code];
    if (accion) soltar(accion);
  });

  // Si se cambia de pestaña o la ventana pierde el foco, pausamos.
  document.addEventListener('visibilitychange', () => { if (document.hidden) pausar(); });
  window.addEventListener('blur', pausar);

  // ---------- Botones táctiles ----------

  document.querySelectorAll('[data-accion]').forEach((boton) => {
    const accion = boton.dataset.accion;
    boton.addEventListener('pointerdown', (e) => {
      e.preventDefault();
      boton.setPointerCapture?.(e.pointerId);
      boton.classList.add('pulsado');
      pulsar(accion);
    });
    const fin = () => { boton.classList.remove('pulsado'); soltar(accion); };
    boton.addEventListener('pointerup', fin);
    boton.addEventListener('pointercancel', fin);
    boton.addEventListener('lostpointercapture', fin);
    boton.addEventListener('contextmenu', (e) => e.preventDefault());
  });

  botonJugar.addEventListener('click', () => {
    if (estado === 'pausa') reanudar(); else empezar();
  });
  botonPausa.addEventListener('click', () => pulsar('pausa'));

  // Pintamos un tablero vacío de fondo mientras se muestra la portada.
  partida = Motor.crearPartida({ semilla: 1 });
  partida.pieza = null;
  pintar();

  // Para las pruebas automáticas en el navegador.
  window.__juego = { estado: () => estado, partida: () => partida };
})();
