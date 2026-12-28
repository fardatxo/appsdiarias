// datos.js — Modelo de datos: mazos, tarjetas, historial de respuestas, cola de
// estudio y guardado. Sin DOM: el almacén (localStorage) se inyecta para poder
// probarlo con Node usando un objeto falso.
(function (global) {
  'use strict';

  const Srs = (typeof module !== 'undefined' && module.exports)
    ? require('./srs.js')
    : global.Srs;

  const VERSION = 1;
  const CLAVE = 'tarjetas-memoria:v1';
  const HORA_CORTE = 4;       // el "día de estudio" empieza a las 4:00 (como Anki)
  const ADELANTO = 20 * Srs.MINUTO; // si no queda nada, se adelantan las de aprendizaje

  function crearEstado() {
    return { version: VERSION, siguienteId: 1, mazos: [], tarjetas: [], registro: [] };
  }

  function nuevoId(estado) {
    return estado.siguienteId++;
  }

  function limpiarTexto(texto, max) {
    return String(texto == null ? '' : texto).trim().slice(0, max);
  }

  // ---------- Mazos ----------

  function crearMazo(estado, datos, ahora) {
    const nombre = limpiarTexto(datos && datos.nombre, 80);
    if (!nombre) throw new Error('El mazo necesita un nombre');
    if (estado.mazos.some((m) => m.nombre.toLowerCase() === nombre.toLowerCase())) {
      throw new Error('Ya existe un mazo llamado "' + nombre + '"');
    }
    const limite = Number.isInteger(datos.limiteNuevas) ? datos.limiteNuevas : 20;
    const mazo = {
      id: nuevoId(estado),
      nombre,
      descripcion: limpiarTexto(datos.descripcion, 300),
      limiteNuevas: Math.max(0, Math.min(999, limite)),
      creado: ahora,
    };
    estado.mazos.push(mazo);
    return mazo;
  }

  function buscarMazo(estado, id) {
    return estado.mazos.find((m) => m.id === id) || null;
  }

  function borrarMazo(estado, id) {
    const antes = estado.mazos.length;
    estado.mazos = estado.mazos.filter((m) => m.id !== id);
    const ids = new Set(estado.tarjetas.filter((t) => t.mazoId === id).map((t) => t.id));
    estado.tarjetas = estado.tarjetas.filter((t) => t.mazoId !== id);
    estado.registro = estado.registro.filter((r) => !ids.has(r.tarjetaId));
    return estado.mazos.length < antes;
  }

  // ---------- Tarjetas ----------

  function crearTarjeta(estado, mazoId, anverso, reverso, ahora) {
    if (!buscarMazo(estado, mazoId)) throw new Error('El mazo ' + mazoId + ' no existe');
    const a = limpiarTexto(anverso, 2000);
    const r = limpiarTexto(reverso, 2000);
    if (!a || !r) throw new Error('La tarjeta necesita pregunta y respuesta');
    const tarjeta = {
      id: nuevoId(estado), mazoId, anverso: a, reverso: r, creada: ahora,
      srs: Srs.nuevaTarjetaSrs(),
    };
    estado.tarjetas.push(tarjeta);
    return tarjeta;
  }

  function buscarTarjeta(estado, id) {
    return estado.tarjetas.find((t) => t.id === id) || null;
  }

  function tarjetasDe(estado, mazoId) {
    return estado.tarjetas.filter((t) => t.mazoId === mazoId);
  }

  // ---------- Días de estudio ----------

  // Marca de tiempo en que empezó el día de estudio actual (última vez que fueron las 4:00).
  function inicioDelDia(ahora, horaCorte) {
    const corte = horaCorte === undefined ? HORA_CORTE : horaCorte;
    const d = new Date(ahora);
    d.setHours(corte, 0, 0, 0);
    if (d.getTime() > ahora) d.setDate(d.getDate() - 1);
    return d.getTime();
  }

  // Cuántas tarjetas nuevas de este mazo se han empezado hoy (primera respuesta hoy).
  function nuevasEmpezadasHoy(estado, mazoId, ahora) {
    const desde = inicioDelDia(ahora);
    const ids = new Set(tarjetasDe(estado, mazoId).map((t) => t.id));
    return estado.registro.filter(
      (r) => r.estadoPrevio === 'nueva' && r.fecha >= desde && ids.has(r.tarjetaId)
    ).length;
  }

  // ---------- Cola de estudio ----------

  // Devuelve las tarjetas que tocan ahora, en orden:
  // 1) aprendiendo/reaprendiendo vencidas (son las más urgentes: minutos),
  // 2) repasos vencidos (la más atrasada primero),
  // 3) nuevas, en orden de creación, hasta el límite diario del mazo.
  // Si no queda nada de eso, adelanta las de aprendizaje que venzan en <20 min.
  function colaDeEstudio(estado, mazoId, ahora) {
    const mazo = buscarMazo(estado, mazoId);
    if (!mazo) return [];
    const todas = tarjetasDe(estado, mazoId);
    const enPasos = (t) => t.srs.estado === 'aprendiendo' || t.srs.estado === 'reaprendiendo';
    const porVence = (a, b) => a.srs.vence - b.srs.vence || a.id - b.id;

    const aprendiendo = todas.filter((t) => enPasos(t) && t.srs.vence <= ahora).sort(porVence);
    const repasos = todas.filter((t) => t.srs.estado === 'repaso' && t.srs.vence <= ahora).sort(porVence);
    const cupo = Math.max(0, mazo.limiteNuevas - nuevasEmpezadasHoy(estado, mazoId, ahora));
    const nuevas = todas.filter((t) => t.srs.estado === 'nueva')
      .sort((a, b) => a.creada - b.creada || a.id - b.id)
      .slice(0, cupo);

    const cola = aprendiendo.concat(repasos, nuevas);
    if (cola.length > 0) return cola;
    return todas.filter((t) => enPasos(t) && t.srs.vence <= ahora + ADELANTO).sort(porVence);
  }

  // Números para la lista de mazos (como Anki: nuevas · aprendiendo · por repasar).
  function contadores(estado, mazoId, ahora) {
    const mazo = buscarMazo(estado, mazoId);
    const todas = tarjetasDe(estado, mazoId);
    const cupo = mazo ? Math.max(0, mazo.limiteNuevas - nuevasEmpezadasHoy(estado, mazoId, ahora)) : 0;
    const res = { total: todas.length, nuevas: 0, aprendiendo: 0, repasar: 0, nuevasSinVer: 0 };
    for (const t of todas) {
      const s = t.srs;
      if (s.estado === 'nueva') res.nuevasSinVer++;
      else if (s.vence <= ahora) {
        if (s.estado === 'repaso') res.repasar++;
        else res.aprendiendo++;
      }
    }
    res.nuevas = Math.min(cupo, res.nuevasSinVer);
    return res;
  }

  // Cuándo vence la próxima tarjeta ya empezada (para "vuelve en X"). null si ninguna.
  function proximoVencimiento(estado, mazoId) {
    let min = null;
    for (const t of tarjetasDe(estado, mazoId)) {
      if (t.srs.estado === 'nueva') continue;
      if (min === null || t.srs.vence < min) min = t.srs.vence;
    }
    return min;
  }

  // ---------- Responder ----------

  function responder(estado, tarjetaId, nota, ahora) {
    const tarjeta = buscarTarjeta(estado, tarjetaId);
    if (!tarjeta) throw new Error('La tarjeta ' + tarjetaId + ' no existe');
    const previo = tarjeta.srs;
    tarjeta.srs = Srs.calificar(previo, nota, ahora);
    estado.registro.push({
      tarjetaId, fecha: ahora, nota,
      estadoPrevio: previo.estado,
      intervalo: tarjeta.srs.intervalo,
    });
    return tarjeta;
  }

  // ---------- Guardar y cargar ----------

  // Comprueba la forma de los datos cargados; si algo no cuadra, se descarta.
  function esEstadoValido(e) {
    return e && typeof e === 'object' && e.version === VERSION &&
      Number.isInteger(e.siguienteId) &&
      Array.isArray(e.mazos) && Array.isArray(e.tarjetas) && Array.isArray(e.registro) &&
      e.mazos.every((m) => Number.isInteger(m.id) && typeof m.nombre === 'string') &&
      e.tarjetas.every((t) => Number.isInteger(t.id) && Number.isInteger(t.mazoId) &&
        t.srs && typeof t.srs.estado === 'string');
  }

  // Devuelve { estado, aviso }. Nunca lanza: si hay datos corruptos empieza de cero.
  function cargar(almacen) {
    if (!almacen) return { estado: crearEstado(), aviso: null, nuevo: true };
    let texto = null;
    try { texto = almacen.getItem(CLAVE); } catch (e) { texto = null; }
    if (texto === null || texto === undefined) return { estado: crearEstado(), aviso: null, nuevo: true };
    try {
      const datos = JSON.parse(texto);
      if (esEstadoValido(datos)) return { estado: datos, aviso: null, nuevo: false };
    } catch (e) { /* JSON roto: se trata igual que datos no válidos */ }
    return { estado: crearEstado(), aviso: 'Los datos guardados estaban dañados y se ha empezado de cero.', nuevo: true };
  }

  function guardar(almacen, estado) {
    if (!almacen) return false;
    try {
      almacen.setItem(CLAVE, JSON.stringify(estado));
      return true;
    } catch (e) {
      return false; // cuota llena o almacenamiento no disponible
    }
  }

  const Datos = {
    VERSION, CLAVE, HORA_CORTE, ADELANTO,
    crearEstado, crearMazo, buscarMazo, borrarMazo,
    crearTarjeta, buscarTarjeta, tarjetasDe,
    inicioDelDia, nuevasEmpezadasHoy, colaDeEstudio, contadores, proximoVencimiento,
    responder, esEstadoValido, cargar, guardar,
  };

  if (typeof module !== 'undefined' && module.exports) module.exports = Datos;
  else global.Datos = Datos;
})(typeof window !== 'undefined' ? window : globalThis);
