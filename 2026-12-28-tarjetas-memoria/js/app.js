// app.js — Interfaz: enrutado por hash (#/, #/mazo/ID, #/estudiar/ID, #/buscar,
// #/estadisticas, #/ajustes, #/copia), pintado de las vistas y teclado. Toda la lógica
// vive en srs.js, datos.js, intercambio.js y estadisticas.js.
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

  // ---------- Tema (claro / oscuro / como el sistema) ----------

  const ORDEN_TEMAS = ['sistema', 'claro', 'oscuro'];
  const NOMBRES_TEMA = { sistema: 'como el sistema', claro: 'claro', oscuro: 'oscuro' };
  function aplicarTema() {
    const tema = Datos.ajustes(estado).tema;
    document.documentElement.dataset.tema = tema;
    $('boton-tema').title = 'Tema: ' + NOMBRES_TEMA[tema] + ' (pulsa para cambiar)';
  }
  aplicarTema();
  $('boton-tema').addEventListener('click', () => {
    const actual = Datos.ajustes(estado).tema;
    const siguiente = ORDEN_TEMAS[(ORDEN_TEMAS.indexOf(actual) + 1) % ORDEN_TEMAS.length];
    Datos.cambiarAjustes(estado, { tema: siguiente });
    persistir();
    aplicarTema();
    avisar('Tema: ' + NOMBRES_TEMA[siguiente]);
    if (!$('vista-ajustes').hidden) pintarAjustes();
  });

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
    // Si el foco se ha quedado en un campo de la vista anterior (ya oculta), se quita:
    // si no, el teclado del estudio lo ignoraría creyendo que estás escribiendo.
    const activo = document.activeElement;
    if (activo && activo !== document.body && activo.closest('.vista[hidden]')) activo.blur();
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
      celdaNombre.append(enlace, el('div', c.total + ' tarjetas' +
        (c.suspendidas ? ' (' + c.suspendidas + ' suspendidas)' : ''), 'suave pequeño'));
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

    if (c.suspendidas > 0) $('mazo-resumen').append(el('span', c.suspendidas + ' suspendidas', 'pastilla'));

    const cuerpo = $('cuerpo-tarjetas');
    cuerpo.replaceChildren();
    const tarjetas = Datos.tarjetasDe(estado, mazo.id);
    // Las más recientes arriba.
    tarjetas.slice().reverse().forEach((tar) => {
      const fila = document.createElement('tr');
      fila.dataset.id = tar.id;
      if (tar.suspendida) fila.classList.add('suspendida');
      fila.append(
        el('td', tar.anverso),
        el('td', tar.reverso),
        celdaEstado(tar),
        el('td', tar.suspendida ? '—' : textoVence(tar.srs, t)),
        celdaAcciones(tar),
      );
      cuerpo.append(fila);
    });
    $('sin-tarjetas').hidden = tarjetas.length > 0;
    const form = $('form-tarjeta');
    form.dataset.mazo = mazo.id;
    mazoActual = mazo.id;
    $('form-editar-mazo').hidden = true;
  }

  let mazoActual = null; // mazo que se está viendo en la vista de detalle

  function celdaEstado(tar) {
    const td = el('td', NOMBRES_ESTADO[tar.srs.estado] || tar.srs.estado, 'estado-' + tar.srs.estado);
    if (tar.suspendida) td.append(el('span', 'suspendida', 'etiqueta-suspendida'));
    return td;
  }

  // Botones de cada fila. Usan data-accion y un único listener por tabla (delegación).
  function celdaAcciones(tar) {
    const td = el('td', undefined, 'acciones');
    const boton = (texto, accion, clase) => {
      const b = el('button', texto, clase);
      b.type = 'button';
      b.dataset.accion = accion;
      b.dataset.id = tar.id;
      return b;
    };
    td.append(
      boton('Editar', 'editar'),
      boton(tar.suspendida ? 'Reactivar' : 'Suspender', 'suspender'),
      boton('Borrar', 'borrar', 'peligro'),
    );
    return td;
  }

  // Ejecuta la acción de un botón de fila; "repintar" vuelve a pintar la vista actual.
  function accionTarjeta(ev, repintar) {
    const b = ev.target.closest('button[data-accion]');
    if (!b) return;
    const tar = Datos.buscarTarjeta(estado, parseInt(b.dataset.id, 10));
    if (!tar) return;
    if (b.dataset.accion === 'editar') {
      abrirEdicion(tar, repintar);
    } else if (b.dataset.accion === 'suspender') {
      const susp = Datos.suspender(estado, tar.id);
      persistir();
      repintar();
      avisar(susp ? 'Tarjeta suspendida: no saldrá al estudiar' : 'Tarjeta reactivada');
    } else if (b.dataset.accion === 'borrar') {
      if (!confirm('¿Borrar la tarjeta "' + recortar(tar.anverso, 60) + '"? Se pierde su historial.')) return;
      Datos.borrarTarjeta(estado, tar.id);
      persistir();
      repintar();
      avisar('Tarjeta borrada');
    }
  }

  function recortar(texto, n) {
    return texto.length > n ? texto.slice(0, n - 1) + '…' : texto;
  }

  $('cuerpo-tarjetas').addEventListener('click', (ev) => {
    accionTarjeta(ev, () => pintarMazo(Datos.buscarMazo(estado, mazoActual)));
  });

  // ---------- Editar mazo ----------

  $('boton-editar-mazo').addEventListener('click', () => {
    const mazo = Datos.buscarMazo(estado, mazoActual);
    const f = $('form-editar-mazo');
    f.nombre.value = mazo.nombre;
    f.descripcion.value = mazo.descripcion || '';
    f.limite.value = mazo.limiteNuevas;
    f.hidden = false;
    f.nombre.focus();
  });
  $('cancelar-editar-mazo').addEventListener('click', () => { $('form-editar-mazo').hidden = true; });
  $('form-editar-mazo').addEventListener('submit', (ev) => {
    ev.preventDefault();
    const f = ev.target;
    try {
      Datos.editarMazo(estado, mazoActual, {
        nombre: f.nombre.value,
        descripcion: f.descripcion.value,
        limiteNuevas: parseInt(f.limite.value, 10),
      });
      persistir();
      pintarMazo(Datos.buscarMazo(estado, mazoActual));
      avisar('Mazo guardado');
    } catch (e) {
      avisar(e.message);
    }
  });

  // ---------- Editar tarjeta (diálogo compartido) ----------

  let edicion = null; // { tarjeta, repintar }

  function abrirEdicion(tar, repintar) {
    edicion = { tarjeta: tar, repintar };
    const f = $('form-editar-tarjeta');
    f.anverso.value = tar.anverso;
    f.reverso.value = tar.reverso;
    f.mazo.replaceChildren(...estado.mazos.map((m) => {
      const o = el('option', m.nombre);
      o.value = m.id;
      o.selected = m.id === tar.mazoId;
      return o;
    }));
    const s = tar.srs;
    $('editar-info').textContent = s.estado === 'nueva'
      ? 'Todavía no la has estudiado.'
      : 'Respondida ' + s.repeticiones + ' veces · olvidada ' + s.fallos + ' · facilidad ' +
        s.facilidad.toLocaleString('es-ES', { maximumFractionDigits: 2 }) +
        (s.estado === 'repaso' ? ' · intervalo ' + s.intervalo + ' d' : '');
    $('dialogo-tarjeta').showModal();
    f.anverso.focus();
  }

  $('dialogo-tarjeta').addEventListener('close', () => {
    const dlg = $('dialogo-tarjeta');
    const accion = dlg.returnValue;
    dlg.returnValue = '';
    if (!edicion) return;
    const { tarjeta, repintar } = edicion;
    edicion = null;
    const f = $('form-editar-tarjeta');
    try {
      if (accion === 'guardar') {
        Datos.editarTarjeta(estado, tarjeta.id, {
          anverso: f.anverso.value, reverso: f.reverso.value, mazoId: parseInt(f.mazo.value, 10),
        });
        avisar('Tarjeta guardada');
      } else if (accion === 'reiniciar') {
        if (!confirm('¿Olvidar el progreso de esta tarjeta? Volverá a ser nueva.')) return;
        Datos.reiniciarTarjeta(estado, tarjeta.id);
        avisar('Progreso reiniciado');
      } else {
        return; // cancelar o Escape
      }
      persistir();
      repintar();
    } catch (e) {
      avisar(e.message);
    }
  });

  // ---------- Importar y exportar CSV ----------

  // Descarga un texto como fichero (funciona también con file://).
  function descargar(nombre, texto, tipo) {
    const blob = new Blob([texto], { type: tipo + ';charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = el('a');
    a.href = url;
    a.download = nombre;
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  // Nombre de fichero seguro a partir del nombre del mazo.
  function nombreFichero(texto) {
    return Datos.normalizar(texto).replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'mazo';
  }

  $('boton-exportar-csv').addEventListener('click', () => {
    const mazo = Datos.buscarMazo(estado, mazoActual);
    descargar(nombreFichero(mazo.nombre) + '.tsv', Intercambio.exportarCsv(estado, mazo.id, '\t'), 'text/tab-separated-values');
  });

  function leerFichero(input) {
    const fich = input.files && input.files[0];
    if (!fich) return Promise.resolve(null);
    return fich.text();
  }

  $('boton-importar').addEventListener('click', async () => {
    const pegado = $('importar-texto').value;
    let texto = pegado.trim() ? pegado : await leerFichero($('importar-fichero'));
    if (!texto) { avisar('Elige un fichero o pega el texto'); return; }
    const res = Intercambio.importarCsv(estado, mazoActual, texto, ahora(), {
      separador: $('importar-separador').value || undefined,
      saltarDuplicadas: $('importar-duplicadas').checked,
    });
    if (res.creadas > 0) persistir();
    pintarMazo(Datos.buscarMazo(estado, mazoActual));
    $('importar').open = true;
    pintarInforme(res);
    if (res.errores.length === 0) {
      $('importar-texto').value = '';
      $('importar-fichero').value = '';
    }
  });

  function pintarInforme(res) {
    const caja = $('importar-informe');
    const partes = [res.creadas + ' tarjetas creadas'];
    if (res.duplicadas) partes.push(res.duplicadas + ' repetidas saltadas');
    if (res.errores.length) partes.push(res.errores.length + ' líneas con errores');
    caja.replaceChildren(el('strong', partes.join(' · ')));
    if (res.errores.length) {
      const lista = el('ul');
      res.errores.forEach((e) => lista.append(el('li', (e.linea ? 'Línea ' + e.linea + ': ' : '') + e.motivo, 'mal')));
      caja.append(lista);
    }
    caja.hidden = false;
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

  $('boton-borrar-mazo').addEventListener('click', () => {
    const id = mazoActual;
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

  // "forzada": tarjeta que debe salir sí o sí (la que se acaba de deshacer).
  function siguienteTarjeta(forzada) {
    const t = ahora();
    const cola = forzada ? [forzada] : Datos.colaDeEstudio(estado, sesion.mazoId, t);
    const puede = Datos.puedeDeshacer(estado, sesion.mazoId) && sesion.hechas > 0;
    $('boton-deshacer').hidden = !puede;
    $('fin-deshacer').hidden = !puede;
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
    const prev = Srs.previsualizar(sesion.tarjeta.srs, ahora(), Datos.configSrs(estado));
    document.querySelectorAll('[data-prev]').forEach((s) => {
      s.textContent = Srs.formatearIntervalo(prev[s.dataset.prev]);
    });
  }

  // Deshace la última respuesta de esta sesión y vuelve a enseñar esa tarjeta.
  function deshacerUltima() {
    if (sesion.hechas === 0) return;
    const tar = Datos.deshacer(estado, sesion.mazoId);
    if (!tar) return;
    sesion.hechas--;
    persistir();
    siguienteTarjeta(tar);
    avisar('Respuesta deshecha');
  }

  function suspenderActual() {
    if (!sesion.tarjeta) return;
    Datos.suspender(estado, sesion.tarjeta.id, true);
    persistir();
    avisar('Tarjeta suspendida');
    siguienteTarjeta();
  }

  function editarActual() {
    if (!sesion.tarjeta) return;
    const tar = sesion.tarjeta;
    const estabaMostrada = sesion.mostrada;
    abrirEdicion(tar, () => {
      // Si se ha movido a otro mazo o reiniciado, se pasa a la siguiente; si no, se repinta el texto.
      if (tar.mazoId !== sesion.mazoId || tar.srs.estado === 'nueva') { siguienteTarjeta(); return; }
      $('carta-anverso').textContent = tar.anverso;
      $('carta-reverso').textContent = tar.reverso;
      if (estabaMostrada) { sesion.mostrada = false; mostrarRespuesta(); }
    });
  }

  $('boton-deshacer').addEventListener('click', deshacerUltima);
  $('fin-deshacer').addEventListener('click', deshacerUltima);
  $('boton-suspender-actual').addEventListener('click', suspenderActual);
  $('boton-editar-actual').addEventListener('click', editarActual);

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
    if ($('dialogo-tarjeta').open) return;
    if (ev.target.matches('input, textarea, select')) return;
    if (ev.ctrlKey || ev.metaKey || ev.altKey) {
      if (ev.key.toLowerCase() === 'z') { ev.preventDefault(); deshacerUltima(); }
      return;
    }
    const tecla = ev.key.toLowerCase();
    if (tecla === 'z') { deshacerUltima(); return; }
    if (tecla === 's') { suspenderActual(); return; }
    if (tecla === 'e') { ev.preventDefault(); editarActual(); return; }
    if (ev.key === ' ' || ev.key === 'Enter') {
      ev.preventDefault();
      if (!sesion.mostrada) mostrarRespuesta(); else calificar(3); // Enter/Espacio = Bien
    } else if (['1', '2', '3', '4'].includes(ev.key)) {
      calificar(parseInt(ev.key, 10));
    }
  });

  // ---------- Vista: buscador ----------

  // Pinta "texto" resaltando las palabras buscadas con <mark>. Compara sin acentos
  // ni mayúsculas, así que se normaliza letra a letra guardando la posición original.
  function resaltar(texto, palabras) {
    const td = el('td');
    if (palabras.length === 0) { td.textContent = texto; return td; }
    let norm = '';
    const origen = []; // origen[i] = índice en "texto" de la letra norm[i]
    for (let i = 0; i < texto.length; i++) {
      const n = Datos.normalizar(texto[i]);
      for (let k = 0; k < n.length; k++) { norm += n[k]; origen.push(i); }
    }
    const marcado = new Array(texto.length).fill(false);
    for (const p of palabras) {
      let desde = norm.indexOf(p);
      while (desde !== -1) {
        for (let k = desde; k < desde + p.length; k++) marcado[origen[k]] = true;
        desde = norm.indexOf(p, desde + p.length);
      }
    }
    let i = 0;
    while (i < texto.length) {
      let j = i;
      while (j < texto.length && marcado[j] === marcado[i]) j++;
      const trozo = texto.slice(i, j);
      td.append(marcado[i] ? el('mark', trozo) : document.createTextNode(trozo));
      i = j;
    }
    return td;
  }

  function pintarBuscar() {
    mostrarVista('vista-buscar');
    // Rellena el desplegable de mazos conservando la selección.
    const sel = $('buscar-mazo');
    const elegido = sel.value;
    sel.replaceChildren(el('option', 'Todos los mazos'), ...estado.mazos.map((m) => {
      const o = el('option', m.nombre);
      o.value = m.id;
      return o;
    }));
    sel.options[0].value = '';
    sel.value = Datos.buscarMazo(estado, parseInt(elegido, 10)) ? elegido : '';
    pintarResultados();
  }

  function pintarResultados() {
    const texto = $('buscar-texto').value;
    const mazoId = parseInt($('buscar-mazo').value, 10);
    const filtros = { texto, mazoId: Number.isNaN(mazoId) ? null : mazoId, estado: $('buscar-estado').value || null };
    const t = ahora();
    const res = Datos.buscarTarjetas(estado, filtros, t);
    const palabras = Datos.normalizar(texto).split(/\s+/).filter(Boolean);
    const MAX = 200; // no pintar miles de filas
    const cuerpo = $('cuerpo-buscar');
    cuerpo.replaceChildren();
    res.slice(0, MAX).forEach((tar) => {
      const fila = document.createElement('tr');
      if (tar.suspendida) fila.classList.add('suspendida');
      const mazo = Datos.buscarMazo(estado, tar.mazoId);
      const celdaMazo = el('td');
      const enlace = el('a', mazo ? mazo.nombre : '?');
      enlace.href = '#/mazo/' + tar.mazoId;
      celdaMazo.append(enlace);
      fila.append(celdaMazo, resaltar(tar.anverso, palabras), resaltar(tar.reverso, palabras), celdaEstado(tar), celdaAcciones(tar));
      cuerpo.append(fila);
    });
    $('buscar-total').textContent = res.length === 0 ? 'No hay tarjetas que coincidan.'
      : res.length + (res.length === 1 ? ' tarjeta' : ' tarjetas') +
        (res.length > MAX ? ' (se muestran las ' + MAX + ' primeras)' : '');
  }

  $('buscar-texto').addEventListener('input', pintarResultados);
  $('buscar-mazo').addEventListener('change', pintarResultados);
  $('buscar-estado').addEventListener('change', pintarResultados);
  $('cuerpo-buscar').addEventListener('click', (ev) => accionTarjeta(ev, pintarResultados));

  // ---------- Vista: copia de seguridad ----------

  function pintarCopia() {
    mostrarVista('vista-copia');
    $('copia-resumen').textContent = estado.mazos.length + ' mazos · ' + estado.tarjetas.length +
      ' tarjetas · ' + estado.registro.length + ' respuestas en el historial';
  }

  $('boton-descargar-copia').addEventListener('click', () => {
    const fecha = new Date().toISOString().slice(0, 10);
    descargar('tarjetas-memoria-' + fecha + '.json', Intercambio.exportarJson(estado, ahora()), 'application/json');
  });

  $('boton-restaurar').addEventListener('click', async () => {
    const texto = await leerFichero($('copia-fichero'));
    if (!texto) { avisar('Elige primero el fichero de copia'); return; }
    const modo = document.querySelector('input[name="copia-modo"]:checked').value;
    try {
      Intercambio.leerCopia(texto); // valida antes de preguntar
      if (modo === 'reemplazar' && !confirm('Se borrarán todos tus mazos actuales y se sustituirán por la copia. ¿Seguir?')) return;
      const r = modo === 'reemplazar' ? Intercambio.restaurarCopia(estado, texto) : Intercambio.combinarCopia(estado, texto);
      persistir();
      $('copia-fichero').value = '';
      aplicarTema();
      pintarCopia();
      avisar((modo === 'reemplazar' ? 'Copia restaurada: ' : 'Añadidos ') + r.mazos + ' mazos y ' + r.tarjetas + ' tarjetas');
    } catch (e) {
      avisar(e.message);
    }
  });

  // ---------- Vista: estadísticas ----------

  const DIAS_SEMANA = ['dom', 'lun', 'mar', 'mié', 'jue', 'vie', 'sáb'];
  const fechaCorta = (ms) => { const d = new Date(ms); return d.getDate() + '/' + (d.getMonth() + 1); };
  const porcentaje = (x) => (x === null ? '—' : Math.round(x * 100) + ' %');

  function cifra(valor, texto, clase) {
    const caja = el('div', undefined, 'cifra');
    caja.append(el('strong', String(valor), clase), el('span', texto));
    return caja;
  }

  function pintarEstadisticas() {
    mostrarVista('vista-estadisticas');
    const sel = $('estadisticas-mazo');
    const elegido = sel.value;
    sel.replaceChildren(el('option', 'Todos los mazos'), ...estado.mazos.map((m) => {
      const o = el('option', m.nombre);
      o.value = m.id;
      return o;
    }));
    sel.options[0].value = '';
    sel.value = Datos.buscarMazo(estado, parseInt(elegido, 10)) ? elegido : '';
    pintarResultadosEstadisticas();
  }

  function pintarResultadosEstadisticas() {
    const mazoId = parseInt($('estadisticas-mazo').value, 10);
    const opciones = { mazoId: Number.isNaN(mazoId) ? null : mazoId };
    const t = ahora();
    const r = Estadisticas.resumen(estado, t, opciones);
    const hoy = r.porDia[r.porDia.length - 1];

    // Cifras principales.
    $('estadisticas-cifras').replaceChildren(
      cifra(hoy.total, 'respuestas hoy'),
      cifra(r.racha.actual + (r.racha.actual === 1 ? ' día' : ' días'),
        r.racha.estudiadoHoy || r.racha.actual === 0 ? 'de racha' : 'de racha (¡estudia hoy para no perderla!)'),
      cifra(r.racha.mejor + (r.racha.mejor === 1 ? ' día' : ' días'), 'mejor racha'),
      cifra(porcentaje(r.aciertos.retencion), 'retención en repasos (30 d)', 'cifra-repaso'),
      cifra(porcentaje(r.aciertos.general), 'aciertos en total (30 d)'),
      cifra(r.porEstado.repaso, 'tarjetas aprendidas', 'cifra-repaso'),
      cifra(r.porEstado.aprendiendo + r.porEstado.reaprendiendo, 'aprendiendo', 'cifra-aprendiendo'),
      cifra(r.porEstado.nueva, 'nuevas sin ver', 'cifra-nueva'),
    );

    // Las gráficas se generan como texto SVG; las etiquetas se escapan en Graficas.
    $('grafica-dias').innerHTML = Graficas.barras(r.porDia.map((d) => ({
      etiqueta: fechaCorta(d.inicio),
      valores: [d.aciertos, d.fallos],
      titulo: fechaCorta(d.inicio) + ': ' + d.total + ' respuestas (' + d.aciertos + ' acertadas, ' +
        d.fallos + ' Otra vez, ' + d.nuevas + ' nuevas)',
    })), { series: ['Acertadas', 'Otra vez'], cadaEtiqueta: 5, descripcion: 'Respuestas por día en los últimos 30 días' });

    $('grafica-prevision').innerHTML = Graficas.barras(r.prevision.map((d, i) => {
      const nombre = i === 0 ? 'hoy' : i === 1 ? 'mañana' : DIAS_SEMANA[new Date(d.inicio).getDay()];
      return {
        etiqueta: nombre,
        valores: [0, d.aprendiendo, d.repaso],
        titulo: nombre + ' (' + fechaCorta(d.inicio) + '): ' + d.total + ' tarjetas (' + d.repaso + ' repasos, ' + d.aprendiendo + ' aprendiendo)',
      };
    }), { alto: 170, series: ['', 'Aprendiendo', 'Repasos'], descripcion: 'Tarjetas que vencen cada día de la próxima semana' });

    $('grafica-intervalos').innerHTML = Graficas.barras(r.intervalos.tramos.map((x) => ({
      etiqueta: x.etiqueta, valores: [0, 0, x.total], titulo: x.etiqueta + ': ' + x.total + ' tarjetas',
    })), { alto: 170, series: ['', '', 'Tarjetas'], descripcion: 'Distribución de intervalos de las tarjetas en repaso' });
    $('intervalos-media').textContent = r.intervalos.media === null
      ? 'Aún no hay tarjetas en repaso.'
      : r.intervalos.tarjetas + ' tarjetas en repaso · intervalo medio ' +
        r.intervalos.media.toLocaleString('es-ES', { maximumFractionDigits: 1 }) + ' días';

    // Barra con el reparto de botones pulsados.
    const notas = $('estadisticas-notas');
    notas.replaceChildren();
    if (r.aciertos.total === 0) {
      notas.append(el('div', 'Sin respuestas en los últimos 30 días'));
      notas.firstChild.style.flex = '1';
      notas.firstChild.style.color = 'var(--suave)';
    } else {
      for (const n of [1, 2, 3, 4]) {
        const k = r.aciertos.porNota[n];
        if (!k) continue;
        const trozo = el('div', Srs.NOMBRES_NOTA[n] + ' ' + Math.round((k / r.aciertos.total) * 100) + ' %', 'nota-' + n);
        trozo.style.flex = String(k);
        trozo.title = Srs.NOMBRES_NOTA[n] + ': ' + k + ' respuestas';
        notas.append(trozo);
      }
    }

    // Tarjetas difíciles.
    const cuerpo = $('cuerpo-dificiles');
    cuerpo.replaceChildren();
    r.dificiles.forEach((tar) => {
      const fila = document.createElement('tr');
      const mazo = Datos.buscarMazo(estado, tar.mazoId);
      fila.append(
        el('td', tar.anverso), el('td', mazo ? mazo.nombre : '?'),
        el('td', tar.srs.fallos + (tar.srs.fallos === 1 ? ' vez' : ' veces')),
        el('td', tar.srs.facilidad.toLocaleString('es-ES', { maximumFractionDigits: 2 })),
        celdaAcciones(tar),
      );
      cuerpo.append(fila);
    });
    $('sin-dificiles').hidden = r.dificiles.length > 0;
    $('tabla-dificiles').hidden = r.dificiles.length === 0;
  }

  $('estadisticas-mazo').addEventListener('change', pintarResultadosEstadisticas);
  $('cuerpo-dificiles').addEventListener('click', (ev) => accionTarjeta(ev, pintarResultadosEstadisticas));

  // ---------- Vista: ajustes ----------

  const CAMPOS_AJUSTES = ['tema', 'horaCorte', 'pasosAprendizaje', 'pasosReaprendizaje', 'intervaloGraduar',
    'intervaloFacil', 'facilidadInicial', 'factorDificil', 'bonusFacil', 'factorOlvido', 'intervaloMaximo'];

  function pintarAjustes() {
    mostrarVista('vista-ajustes');
    const a = Datos.ajustes(estado);
    const f = $('form-ajustes');
    for (const k of CAMPOS_AJUSTES) f[k].value = Array.isArray(a[k]) ? a[k].join(' ') : a[k];
    pintarEjemploAjustes();
  }

  // Ejemplo en vivo: qué esperas saldrían para una tarjeta nueva respondida siempre con Bien.
  function pintarEjemploAjustes() {
    const f = $('form-ajustes');
    const cambios = leerFormAjustes(f);
    const prueba = Datos.crearEstado();
    try {
      Datos.cambiarAjustes(prueba, cambios);
    } catch (e) {
      $('ajustes-ejemplo').textContent = '⚠️ ' + e.message;
      return;
    }
    const cfg = Datos.configSrs(prueba);
    let s = Srs.nuevaTarjetaSrs();
    let t = 0;
    const esperas = [];
    for (let i = 0; i < 7; i++) {
      s = Srs.calificar(s, Srs.NOTAS.BIEN, t, cfg);
      esperas.push(Srs.formatearIntervalo(s.vence - t));
      t = s.vence;
    }
    $('ajustes-ejemplo').textContent = 'Con estos ajustes, una tarjeta nueva respondida siempre con Bien vuelve en: ' +
      esperas.join(' → ') + '.';
  }

  function leerFormAjustes(f) {
    const cambios = {};
    for (const k of CAMPOS_AJUSTES) {
      const v = f[k].value;
      cambios[k] = (k === 'tema' || k.startsWith('pasos')) ? v : (v === '' ? NaN : Number(v));
    }
    return cambios;
  }

  $('form-ajustes').addEventListener('input', pintarEjemploAjustes);
  $('form-ajustes').addEventListener('submit', (ev) => {
    ev.preventDefault();
    try {
      Datos.cambiarAjustes(estado, leerFormAjustes(ev.target));
      persistir();
      aplicarTema();
      pintarAjustes();
      avisar('Ajustes guardados');
    } catch (e) {
      avisar(e.message);
    }
  });
  $('boton-restablecer').addEventListener('click', () => {
    if (!confirm('¿Volver a los valores por defecto del algoritmo? (el tema se conserva)')) return;
    Datos.restablecerAjustes(estado, true);
    persistir();
    pintarAjustes();
    avisar('Ajustes restablecidos');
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
    if (partes[0] === 'buscar') { pintarBuscar(); return; }
    if (partes[0] === 'copia') { pintarCopia(); return; }
    if (partes[0] === 'estadisticas') { pintarEstadisticas(); return; }
    if (partes[0] === 'ajustes') { pintarAjustes(); return; }
    pintarMazos();
  }

  window.addEventListener('hashchange', enrutar);
  enrutar();
})();
