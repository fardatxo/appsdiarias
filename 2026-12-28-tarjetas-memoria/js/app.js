// app.js — Interfaz: enrutado por hash (#/, #/mazo/ID, #/estudiar/ID), pintado de
// las vistas y teclado. Toda la lógica vive en srs.js y datos.js.
(function () {
  'use strict';

  const $ = (id) => document.getElementById(id);
  const ahora = () => Date.now();

  // localStorage puede no existir o lanzar error (modo privado, file:// en algunos navegadores).
  let almacen = null;
  try { almacen = window.localStorage; } catch (e) { almacen = null; }

  const carga = Datos.cargar(almacen);
  const estado = carga.estado;
  if (carga.nuevo && estado.mazos.length === 0) {
    Demo.cargarDemo(estado, ahora());
    Datos.guardar(almacen, estado);
  }
  if (carga.aviso) avisar(carga.aviso);

  function persistir() {
    if (!Datos.guardar(almacen, estado) && almacen) {
      avisar('No se ha podido guardar (¿almacenamiento lleno?).');
    }
  }

  let temporizadorAviso = null;
  function avisar(texto) {
    const el = $('aviso');
    el.textContent = texto;
    el.hidden = false;
    clearTimeout(temporizadorAviso);
    temporizadorAviso = setTimeout(() => { el.hidden = true; }, 3500);
  }

  // Crea un elemento con texto (textContent: nunca innerHTML con datos del usuario).
  function el(etiqueta, texto, clase) {
    const e = document.createElement(etiqueta);
    if (texto !== undefined) e.textContent = texto;
    if (clase) e.className = clase;
    return e;
  }

  function mostrarVista(id) {
    document.querySelectorAll('.vista').forEach((v) => { v.hidden = v.id !== id; });
  }

  const NOMBRES_ESTADO = {
    nueva: 'Nueva', aprendiendo: 'Aprendiendo', repaso: 'Repaso', reaprendiendo: 'Reaprendiendo',
  };

  function textoVence(srs, t) {
    if (srs.estado === 'nueva') return '—';
    const falta = srs.vence - t;
    if (falta <= 0) return 'Ahora';
    return 'en ' + Srs.formatearIntervalo(falta);
  }

  // ---------- Vista: lista de mazos ----------

  function pintarMazos() {
    mostrarVista('vista-mazos');
    const cuerpo = $('cuerpo-mazos');
    cuerpo.replaceChildren();
    const t = ahora();
    estado.mazos.forEach((m) => {
      const c = Datos.contadores(estado, m.id, t);
      const fila = document.createElement('tr');
      const celdaNombre = document.createElement('td');
      const enlace = el('a', m.nombre);
      enlace.href = '#/mazo/' + m.id;
      celdaNombre.append(enlace, el('div', c.total + ' tarjetas', 'suave pequeño'));
      fila.append(
        celdaNombre,
        el('td', String(c.nuevas), 'num cifra-nueva'),
        el('td', String(c.aprendiendo), 'num cifra-aprendiendo'),
        el('td', String(c.repasar), 'num cifra-repaso'),
      );
      const celdaBoton = document.createElement('td');
      const estudiar = el('a', 'Estudiar', 'boton boton-pequeño');
      estudiar.href = '#/estudiar/' + m.id;
      celdaBoton.append(estudiar);
      fila.append(celdaBoton);
      cuerpo.append(fila);
    });
    $('sin-mazos').hidden = estado.mazos.length > 0;
  }

  $('form-mazo').addEventListener('submit', (ev) => {
    ev.preventDefault();
    const f = ev.target;
    try {
      const mazo = Datos.crearMazo(estado, {
        nombre: f.nombre.value,
        descripcion: f.descripcion.value,
        limiteNuevas: parseInt(f.limite.value, 10),
      }, ahora());
      persistir();
      f.reset();
      location.hash = '#/mazo/' + mazo.id;
    } catch (e) {
      avisar(e.message);
    }
  });

  // ---------- Vista: detalle de mazo ----------

  function pintarMazo(mazo) {
    mostrarVista('vista-mazo');
    $('mazo-nombre').textContent = mazo.nombre;
    $('mazo-descripcion').textContent = mazo.descripcion || '';
    const t = ahora();
    const c = Datos.contadores(estado, mazo.id, t);
    $('mazo-resumen').replaceChildren(
      el('span', c.nuevas + ' nuevas hoy', 'pastilla cifra-nueva'),
      el('span', c.aprendiendo + ' aprendiendo', 'pastilla cifra-aprendiendo'),
      el('span', c.repasar + ' por repasar', 'pastilla cifra-repaso'),
      el('span', c.total + ' en total', 'pastilla'),
    );
    $('boton-estudiar').href = '#/estudiar/' + mazo.id;

    const cuerpo = $('cuerpo-tarjetas');
    cuerpo.replaceChildren();
    // Las más recientes arriba.
    Datos.tarjetasDe(estado, mazo.id).slice().reverse().forEach((tar) => {
      const fila = document.createElement('tr');
      fila.append(
        el('td', tar.anverso),
        el('td', tar.reverso),
        el('td', NOMBRES_ESTADO[tar.srs.estado] || tar.srs.estado, 'estado-' + tar.srs.estado),
        el('td', textoVence(tar.srs, t)),
      );
      cuerpo.append(fila);
    });
    const form = $('form-tarjeta');
    form.dataset.mazo = mazo.id;
    $('boton-borrar-mazo').dataset.mazo = mazo.id;
  }

  function anadirTarjeta() {
    const f = $('form-tarjeta');
    const mazoId = parseInt(f.dataset.mazo, 10);
    try {
      Datos.crearTarjeta(estado, mazoId, f.anverso.value, f.reverso.value, ahora());
      persistir();
      f.reset();
      pintarMazo(Datos.buscarMazo(estado, mazoId));
      f.anverso.focus();
      avisar('Tarjeta añadida');
    } catch (e) {
      avisar(e.message);
    }
  }

  $('form-tarjeta').addEventListener('submit', (ev) => { ev.preventDefault(); anadirTarjeta(); });
  $('form-tarjeta').addEventListener('keydown', (ev) => {
    if (ev.key === 'Enter' && (ev.ctrlKey || ev.metaKey)) { ev.preventDefault(); anadirTarjeta(); }
  });

  $('boton-borrar-mazo').addEventListener('click', (ev) => {
    const id = parseInt(ev.target.dataset.mazo, 10);
    const mazo = Datos.buscarMazo(estado, id);
    if (!mazo) return;
    if (!confirm('¿Borrar el mazo "' + mazo.nombre + '" y todas sus tarjetas?')) return;
    Datos.borrarMazo(estado, id);
    persistir();
    location.hash = '#/';
    avisar('Mazo borrado');
  });

  // ---------- Vista: estudio ----------

  const sesion = { mazoId: null, tarjeta: null, mostrada: false, hechas: 0 };

  function pintarEstudio(mazo) {
    mostrarVista('vista-estudio');
    sesion.mazoId = mazo.id;
    sesion.hechas = 0;
    $('volver-mazo').href = '#/mazo/' + mazo.id;
    siguienteTarjeta();
  }

  function siguienteTarjeta() {
    const t = ahora();
    const cola = Datos.colaDeEstudio(estado, sesion.mazoId, t);
    const c = Datos.contadores(estado, sesion.mazoId, t);
    $('contador-estudio').replaceChildren(
      el('span', String(c.nuevas), 'cifra-nueva'), el('span', ' · '),
      el('span', String(c.aprendiendo), 'cifra-aprendiendo'), el('span', ' · '),
      el('span', String(c.repasar), 'cifra-repaso'),
    );
    if (cola.length === 0) {
      sesion.tarjeta = null;
      $('zona-tarjeta').hidden = true;
      $('fin-estudio').hidden = false;
      $('fin-volver').href = '#/mazo/' + sesion.mazoId;
      const prox = Datos.proximoVencimiento(estado, sesion.mazoId);
      let detalle = sesion.hechas > 0 ? 'Has respondido ' + sesion.hechas + ' tarjetas en esta sesión. ' : '';
      if (prox !== null) detalle += 'La próxima tarjeta vence ' + (prox <= t ? 'ya' : 'en ' + Srs.formatearIntervalo(prox - t)) + '.';
      else if (c.nuevasSinVer > 0) detalle += 'Quedan ' + c.nuevasSinVer + ' nuevas para otro día.';
      $('fin-detalle').textContent = detalle;
      return;
    }
    sesion.tarjeta = cola[0];
    sesion.mostrada = false;
    $('zona-tarjeta').hidden = false;
    $('fin-estudio').hidden = true;
    $('carta-anverso').textContent = sesion.tarjeta.anverso;
    $('carta-reverso').textContent = sesion.tarjeta.reverso;
    $('carta-reverso').hidden = true;
    $('carta-separador').hidden = true;
    $('boton-mostrar').hidden = false;
    $('botones-nota').hidden = true;
  }

  function mostrarRespuesta() {
    if (!sesion.tarjeta || sesion.mostrada) return;
    sesion.mostrada = true;
    $('carta-reverso').hidden = false;
    $('carta-separador').hidden = false;
    $('boton-mostrar').hidden = true;
    $('botones-nota').hidden = false;
    // Encima de cada botón, cuándo volvería a salir la tarjeta.
    const prev = Srs.previsualizar(sesion.tarjeta.srs, ahora());
    document.querySelectorAll('[data-prev]').forEach((s) => {
      s.textContent = Srs.formatearIntervalo(prev[s.dataset.prev]);
    });
  }

  function calificar(nota) {
    if (!sesion.tarjeta || !sesion.mostrada) return;
    Datos.responder(estado, sesion.tarjeta.id, nota, ahora());
    sesion.hechas++;
    persistir();
    siguienteTarjeta();
  }

  $('boton-mostrar').addEventListener('click', mostrarRespuesta);
  $('botones-nota').addEventListener('click', (ev) => {
    const boton = ev.target.closest('[data-nota]');
    if (boton) calificar(parseInt(boton.dataset.nota, 10));
  });

  document.addEventListener('keydown', (ev) => {
    if ($('vista-estudio').hidden) return;
    if (ev.target.matches('input, textarea')) return;
    if (ev.key === ' ' || ev.key === 'Enter') {
      ev.preventDefault();
      if (!sesion.mostrada) mostrarRespuesta(); else calificar(3); // Enter/Espacio = Bien
    } else if (['1', '2', '3', '4'].includes(ev.key)) {
      calificar(parseInt(ev.key, 10));
    }
  });

  // ---------- Enrutado ----------

  function enrutar() {
    const partes = location.hash.replace(/^#\/?/, '').split('/');
    const id = parseInt(partes[1], 10);
    if (partes[0] === 'mazo' || partes[0] === 'estudiar') {
      const mazo = Datos.buscarMazo(estado, id);
      if (!mazo) { mostrarVista('vista-404'); return; }
      if (partes[0] === 'mazo') pintarMazo(mazo); else pintarEstudio(mazo);
      return;
    }
    pintarMazos();
  }

  window.addEventListener('hashchange', enrutar);
  enrutar();
})();
