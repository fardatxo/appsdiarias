// main.js — Une motor, dibujo y controles: pantallas (menú, récords, ajustes,
// pausa, fin), bucle del juego, animaciones, sonido, teclado con repetición (DAS)
// y botones táctiles.
(function () {
  'use strict';

  const $ = (id) => document.getElementById(id);
  const lienzo = $('tablero');
  const ctx = lienzo.getContext('2d');
  const ctxSiguiente = $('siguiente').getContext('2d');
  const ctxReserva = $('reserva').getContext('2d');
  const el = {
    puntos: $('puntos'), lineas: $('lineas'), nivel: $('nivel'), tiempo: $('tiempo'),
    record: $('record'), aviso: $('aviso'), capa: $('capa'), pausa: $('boton-pausa'),
    mejor: $('mejor-puntuacion'), cuerpoRecords: $('cuerpo-records'), sinRecords: $('sin-records'),
    formAjustes: $('form-ajustes'), selectNivel: $('ajuste-nivel'), estadisticas: $('estadisticas'),
    formRecord: $('form-record'), nombreRecord: $('nombre-record'), puestoRecord: $('puesto-record'),
  };

  lienzo.width = Motor.ANCHO * Render.TAM;
  lienzo.height = Motor.ALTO * Render.TAM;

  const DURACION_ANIMACION = 300; // ms del destello al borrar líneas

  // localStorage puede no existir o lanzar error (modo privado, file:// en algunos navegadores).
  let almacen = null;
  try { almacen = window.localStorage; } catch (e) { almacen = null; }

  let ajustes = Records.cargarAjustes(almacen);
  const sonido = Sonido.crearSonido();
  sonido.configurar(ajustes);

  // Estados posibles: 'menu', 'jugando', 'animando', 'pausa', 'fin'
  let estado = 'menu';
  let partida = null;
  let ultimo = 0;
  let animacion = null; // { evento, tiempo }
  let temporizadorAviso = null;
  let recordPendiente = false; // la partida acabada entra en la tabla y falta el nombre

  // Repetición al mantener pulsado: mover a los lados y bajar.
  const repetidor = Repetidor.crearRepetidor({
    izquierda: { retraso: 170, intervalo: 50 },
    derecha: { retraso: 170, intervalo: 50 },
    bajar: { retraso: 45, intervalo: 45 },
  });

  // Cada acción del jugador llama a una función del motor; algunas tienen sonido.
  const ACCIONES = {
    izquierda: () => Motor.izquierda(partida) && sonido.tocar('mover'),
    derecha: () => Motor.derecha(partida) && sonido.tocar('mover'),
    bajar: () => Motor.bajar(partida),
    girar: () => Motor.girar(partida, 1) && sonido.tocar('girar'),
    girarAntihorario: () => Motor.girar(partida, -1) && sonido.tocar('girar'),
    caer: () => Motor.caer(partida),
    reservar: () => Motor.reservar(partida) && sonido.tocar('reservar'),
  };

  // Teclas → acciones.
  const TECLAS = {
    ArrowLeft: 'izquierda', ArrowRight: 'derecha', ArrowDown: 'bajar',
    ArrowUp: 'girar', KeyX: 'girar', KeyZ: 'girarAntihorario', Space: 'caer',
    KeyC: 'reservar', ShiftLeft: 'reservar', ShiftRight: 'reservar',
    KeyP: 'pausa', Escape: 'pausa',
  };

  const mejorPuntuacion = () => (Records.cargarRecords(almacen)[0] || { puntos: 0 }).puntos;

  // ---------- Dibujo ----------

  function pintar() {
    const opciones = { fantasma: ajustes.fantasma };
    if (animacion) {
      opciones.animacion = {
        evento: animacion.evento,
        progreso: Math.min(1, animacion.tiempo / DURACION_ANIMACION),
      };
    }
    Render.dibujarTablero(ctx, partida, opciones);
    Render.dibujarMiniatura(ctxSiguiente, partida.proxima);
    Render.dibujarMiniatura(ctxReserva, partida.reserva, !partida.puedeReservar);
    el.puntos.textContent = partida.puntos;
    el.lineas.textContent = partida.lineas;
    el.nivel.textContent = partida.nivel;
    el.tiempo.textContent = Records.formatearTiempo(partida.tiempo);
  }

  // Mensaje corto encima del tablero ("¡Doble!", "Combo x2"...).
  function avisar(texto) {
    el.aviso.textContent = texto;
    el.aviso.classList.remove('visible');
    void el.aviso.offsetWidth; // fuerza reinicio de la animación CSS
    el.aviso.classList.add('visible');
    clearTimeout(temporizadorAviso);
    temporizadorAviso = setTimeout(() => el.aviso.classList.remove('visible'), 1200);
  }

  const NOMBRES_LINEAS = ['', 'Simple', '¡Doble!', '¡Triple!', '¡CUATRO!'];

  function textoEvento(ev) {
    const partes = [NOMBRES_LINEAS[ev.lineas]];
    if (ev.combo > 0) partes.push(`Combo x${ev.combo}`);
    if (ev.limpio) partes.push('¡Tablero limpio!');
    return `${partes.join(' · ')}  +${ev.puntos}`;
  }

  // ---------- Pantallas de la capa ----------

  // Muestra una vista de la capa (o ninguna si nombre es null) y enfoca su primer botón.
  function mostrarVista(nombre, { bloquear = false } = {}) {
    el.capa.hidden = nombre === null;
    document.querySelectorAll('.vista').forEach((v) => { v.hidden = v.id !== `vista-${nombre}`; });
    if (!nombre) return;
    const vista = $(`vista-${nombre}`);
    const botones = vista.querySelectorAll('button');
    // Bloqueamos los botones un momento: si el jugador sigue pulsando Espacio
    // al perder, no queremos que empiece otra partida sin querer.
    if (bloquear) {
      botones.forEach((b) => { b.disabled = true; });
      setTimeout(() => {
        botones.forEach((b) => { b.disabled = false; });
        if (!recordPendiente) botones[0]?.focus();
      }, 700);
    } else {
      const primero = vista.querySelector('input:not([type=checkbox]), button');
      primero?.focus();
    }
  }

  function irAlMenu() {
    estado = 'menu';
    el.pausa.disabled = true;
    repetidor.soltarTodo();
    const mejor = mejorPuntuacion();
    el.mejor.textContent = mejor > 0 ? `Mejor puntuación: ${mejor}` : '';
    el.record.textContent = mejor;
    mostrarVista('menu');
  }

  function verRecords() {
    const lista = Records.cargarRecords(almacen);
    el.cuerpoRecords.replaceChildren(...lista.map((r, i) => {
      const tr = document.createElement('tr');
      // textContent (no innerHTML) para que un nombre no pueda inyectar HTML
      for (const valor of [i + 1, r.nombre, r.puntos, r.lineas, r.nivel]) {
        const td = document.createElement('td');
        td.textContent = valor;
        tr.appendChild(td);
      }
      return tr;
    }));
    el.sinRecords.hidden = lista.length > 0;
    el.cuerpoRecords.closest('table').hidden = lista.length === 0;
    mostrarVista('records');
  }

  function verAjustes() {
    const f = el.formAjustes.elements;
    f.nivelInicial.value = ajustes.nivelInicial;
    f.fantasma.checked = ajustes.fantasma;
    f.sonido.checked = ajustes.sonido;
    f.volumen.value = ajustes.volumen;
    mostrarVista('ajustes');
  }

  function guardarAjustes() {
    const f = el.formAjustes.elements;
    ajustes = Records.guardarAjustes(almacen, {
      nivelInicial: Number(f.nivelInicial.value),
      fantasma: f.fantasma.checked,
      sonido: f.sonido.checked,
      volumen: Number(f.volumen.value),
    });
    sonido.configurar(ajustes);
    sonido.tocar('girar'); // para oír el volumen elegido
    irAlMenu();
  }

  // Rellena la lista de estadísticas de la pantalla final.
  function mostrarEstadisticas() {
    const r = Motor.resumen(partida);
    const filas = [
      ['Puntos', r.puntos], ['Líneas', r.lineas], ['Nivel', r.nivel],
      ['Tiempo', Records.formatearTiempo(r.tiempo)], ['Piezas', r.piezas],
      ['Piezas/min', r.piezasPorMinuto], ['Cuatros', r.cuatros],
      ['Eficiencia', `${r.eficiencia} %`], ['Mejor combo', r.maxCombo],
    ];
    el.estadisticas.replaceChildren(...filas.flatMap(([k, v]) => {
      const dt = document.createElement('dt'); dt.textContent = k;
      const dd = document.createElement('dd'); dd.textContent = v;
      return [dt, dd];
    }));
  }

  // ---------- Partida ----------

  function empezar() {
    sonido.activar(); // el audio necesita un gesto del usuario para arrancar
    partida = Motor.crearPartida({ nivelInicial: ajustes.nivelInicial });
    animacion = null;
    recordPendiente = false;
    repetidor.soltarTodo();
    mostrarVista(null);
    document.activeElement?.blur();
    estado = 'jugando';
    el.pausa.disabled = false;
    el.record.textContent = mejorPuntuacion();
    ultimo = performance.now();
    pintar();
    requestAnimationFrame(bucle);
  }

  function pausar() {
    if (estado !== 'jugando' && estado !== 'animando') return;
    estado = 'pausa';
    repetidor.soltarTodo();
    sonido.tocar('pausa');
    mostrarVista('pausa');
  }

  function reanudar() {
    if (estado !== 'pausa') return;
    mostrarVista(null);
    document.activeElement?.blur();
    estado = animacion ? 'animando' : 'jugando';
    ultimo = performance.now();
    requestAnimationFrame(bucle);
  }

  function terminar() {
    estado = 'fin';
    el.pausa.disabled = true;
    repetidor.soltarTodo();
    sonido.tocar('fin');
    mostrarEstadisticas();
    const lista = Records.cargarRecords(almacen);
    recordPendiente = Records.esRecord(lista, partida.puntos);
    el.formRecord.hidden = !recordPendiente;
    if (recordPendiente) {
      const { posicion } = Records.insertarRecord(lista, { puntos: partida.puntos, lineas: partida.lineas, nivel: partida.nivel });
      el.puestoRecord.textContent = `#${posicion + 1}`;
    }
    mostrarVista('fin', { bloquear: true });
    if (recordPendiente) el.nombreRecord.focus();
  }

  function guardarRecord() {
    if (!recordPendiente) return;
    const nombre = el.nombreRecord.value;
    Records.guardarRecord(almacen, { nombre, puntos: partida.puntos, lineas: partida.lineas, nivel: partida.nivel });
    recordPendiente = false;
    el.formRecord.hidden = true;
    el.record.textContent = mejorPuntuacion();
    verRecords();
  }

  // ---------- Acciones y bucle ----------

  // Ejecuta algo sobre la partida y reacciona a lo que haya pasado:
  // líneas borradas (animación y sonido), pieza fijada o subida de nivel.
  function conEventos(fn) {
    const antes = { evento: partida.ultimoEvento, piezas: partida.estadisticas.piezas, nivel: partida.nivel };
    fn();
    if (partida.ultimoEvento !== antes.evento) {
      const ev = partida.ultimoEvento;
      animacion = { evento: ev, tiempo: 0 };
      estado = 'animando';
      avisar(textoEvento(ev));
      sonido.tocar(partida.nivel > antes.nivel ? 'nivel' : ev.lineas === 4 ? 'cuatro' : 'linea');
    } else if (partida.estadisticas.piezas > antes.piezas) {
      sonido.tocar('fijar');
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
      partida.tiempo += delta; // la animación también cuenta como tiempo jugado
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
    // Solo capturamos teclas durante la partida o la pausa (en los menús
    // el teclado sirve para los botones y el campo del nombre).
    if (!accion || (estado !== 'jugando' && estado !== 'animando' && estado !== 'pausa')) return;
    if (estado === 'pausa' && accion !== 'pausa') return;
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

  // ---------- Botones de las pantallas ----------

  const DESTINOS = {
    jugar: empezar,
    records: verRecords,
    ajustes: verAjustes,
    menu: irAlMenu,
    continuar: reanudar,
    abandonar: () => { partida.terminada = true; partida.pieza = null; pintar(); irAlMenu(); },
  };
  document.querySelectorAll('[data-ir]').forEach((boton) => {
    boton.addEventListener('click', () => DESTINOS[boton.dataset.ir]());
  });

  $('boton-borrar-records').addEventListener('click', () => {
    if (window.confirm('¿Borrar todas las puntuaciones?')) {
      Records.borrarRecords(almacen);
      verRecords();
    }
  });

  el.formAjustes.addEventListener('submit', (e) => { e.preventDefault(); guardarAjustes(); });
  el.formRecord.addEventListener('submit', (e) => { e.preventDefault(); guardarRecord(); });
  el.pausa.addEventListener('click', () => pulsar('pausa'));

  // Opciones del selector de nivel inicial (1-15).
  for (let n = 1; n <= 15; n++) el.selectNivel.add(new Option(`Nivel ${n}`, n));

  // Pintamos un tablero vacío de fondo mientras se muestra el menú.
  partida = Motor.crearPartida({ semilla: 1 });
  partida.pieza = null;
  pintar();
  irAlMenu();

  // Para las pruebas automáticas en el navegador.
  window.__juego = { estado: () => estado, partida: () => partida, ajustes: () => ajustes };
})();
