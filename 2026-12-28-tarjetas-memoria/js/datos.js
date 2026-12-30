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
  const MAX_DESHACER = 20;    // cuántas respuestas hacia atrás se pueden deshacer

  // Ajustes que el usuario puede cambiar (vista #/ajustes). Se guardan en estado.ajustes
  // y solo se guardan los que cambian; lo que falte se toma de aquí.
  const AJUSTES_POR_DEFECTO = {
    tema: 'sistema',             // sistema | claro | oscuro
    horaCorte: HORA_CORTE,       // hora (0-23) a la que empieza el día de estudio
    pasosAprendizaje: Srs.CONFIG_POR_DEFECTO.pasosAprendizaje.slice(),
    pasosReaprendizaje: Srs.CONFIG_POR_DEFECTO.pasosReaprendizaje.slice(),
    intervaloGraduar: Srs.CONFIG_POR_DEFECTO.intervaloGraduar,
    intervaloFacil: Srs.CONFIG_POR_DEFECTO.intervaloFacil,
    facilidadInicial: Srs.CONFIG_POR_DEFECTO.facilidadInicial,
    factorDificil: Srs.CONFIG_POR_DEFECTO.factorDificil,
    bonusFacil: Srs.CONFIG_POR_DEFECTO.bonusFacil,
    factorOlvido: Srs.CONFIG_POR_DEFECTO.factorOlvido,
    intervaloMaximo: Srs.CONFIG_POR_DEFECTO.intervaloMaximo,
  };

  // Reglas de validación de cada ajuste numérico: [mínimo, máximo, ¿entero?].
  const LIMITES_AJUSTES = {
    horaCorte: [0, 23, true],
    intervaloGraduar: [1, 365, true],
    intervaloFacil: [1, 365, true],
    facilidadInicial: [1.3, 5, false],
    factorDificil: [1, 3, false],
    bonusFacil: [1, 3, false],
    factorOlvido: [0, 1, false],
    intervaloMaximo: [1, 36500, true],
  };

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

  // Cambia nombre, descripción o límite de un mazo. Solo toca los campos que vienen.
  function editarMazo(estado, id, cambios) {
    const mazo = buscarMazo(estado, id);
    if (!mazo) throw new Error('El mazo ' + id + ' no existe');
    if (cambios.nombre !== undefined) {
      const nombre = limpiarTexto(cambios.nombre, 80);
      if (!nombre) throw new Error('El mazo necesita un nombre');
      const choca = estado.mazos.some(
        (m) => m.id !== id && m.nombre.toLowerCase() === nombre.toLowerCase()
      );
      if (choca) throw new Error('Ya existe un mazo llamado "' + nombre + '"');
      mazo.nombre = nombre;
    }
    if (cambios.descripcion !== undefined) mazo.descripcion = limpiarTexto(cambios.descripcion, 300);
    if (cambios.limiteNuevas !== undefined) {
      if (!Number.isInteger(cambios.limiteNuevas)) throw new Error('El límite debe ser un número entero');
      mazo.limiteNuevas = Math.max(0, Math.min(999, cambios.limiteNuevas));
    }
    return mazo;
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

  // Cambia el texto de una tarjeta y/o la mueve de mazo. El progreso se conserva.
  function editarTarjeta(estado, id, cambios) {
    const t = buscarTarjeta(estado, id);
    if (!t) throw new Error('La tarjeta ' + id + ' no existe');
    const a = cambios.anverso !== undefined ? limpiarTexto(cambios.anverso, 2000) : t.anverso;
    const r = cambios.reverso !== undefined ? limpiarTexto(cambios.reverso, 2000) : t.reverso;
    if (!a || !r) throw new Error('La tarjeta necesita pregunta y respuesta');
    if (cambios.mazoId !== undefined && !buscarMazo(estado, cambios.mazoId)) {
      throw new Error('El mazo ' + cambios.mazoId + ' no existe');
    }
    t.anverso = a;
    t.reverso = r;
    if (cambios.mazoId !== undefined) t.mazoId = cambios.mazoId;
    return t;
  }

  // Borra la tarjeta y su historial (si no, el historial apuntaría a la nada).
  function borrarTarjeta(estado, id) {
    const antes = estado.tarjetas.length;
    estado.tarjetas = estado.tarjetas.filter((t) => t.id !== id);
    estado.registro = estado.registro.filter((r) => r.tarjetaId !== id);
    return estado.tarjetas.length < antes;
  }

  // Una tarjeta suspendida no sale al estudiar, pero guarda su progreso.
  function suspender(estado, id, valor) {
    const t = buscarTarjeta(estado, id);
    if (!t) throw new Error('La tarjeta ' + id + ' no existe');
    t.suspendida = valor === undefined ? !t.suspendida : Boolean(valor);
    if (!t.suspendida) delete t.suspendida; // los datos quedan limpios
    return Boolean(t.suspendida);
  }

  // Olvida el progreso: la tarjeta vuelve a ser nueva (el historial se queda).
  function reiniciarTarjeta(estado, id) {
    const t = buscarTarjeta(estado, id);
    if (!t) throw new Error('La tarjeta ' + id + ' no existe');
    t.srs = Srs.nuevaTarjetaSrs();
    return t;
  }

  // Quita acentos y pasa a minúsculas: "Árbol" encuentra "arbol".
  function normalizar(texto) {
    return String(texto).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  }

  // Busca en todas las tarjetas. filtros: { texto, mazoId, estado } donde estado puede
  // ser nueva | aprendiendo | repaso | reaprendiendo | suspendida | vencida.
  // Todas las palabras del texto deben aparecer (en pregunta o respuesta).
  function buscarTarjetas(estado, filtros, ahora) {
    const f = filtros || {};
    const palabras = normalizar(f.texto || '').split(/\s+/).filter(Boolean);
    return estado.tarjetas.filter((t) => {
      if (f.mazoId !== undefined && f.mazoId !== null && t.mazoId !== f.mazoId) return false;
      if (f.estado === 'suspendida') { if (!t.suspendida) return false; }
      else if (f.estado === 'vencida') { if (t.suspendida || !Srs.estaVencida(t.srs, ahora)) return false; }
      else if (f.estado && t.srs.estado !== f.estado) return false;
      if (palabras.length === 0) return true;
      const texto = normalizar(t.anverso + ' ' + t.reverso);
      return palabras.every((p) => texto.includes(p));
    });
  }

  // ---------- Ajustes ----------

  // Ajustes efectivos: los por defecto con los cambios del usuario encima.
  function ajustes(estado) {
    const a = Object.assign({}, AJUSTES_POR_DEFECTO, (estado && estado.ajustes) || {});
    // Si los datos guardados traen algo raro en los pasos, se usan los de por defecto.
    for (const k of ['pasosAprendizaje', 'pasosReaprendizaje']) {
      a[k] = Array.isArray(a[k]) && a[k].length ? a[k].slice() : AJUSTES_POR_DEFECTO[k].slice();
    }
    return a;
  }

  // Solo la parte que entiende el algoritmo (Srs.calificar).
  function configSrs(estado) {
    const a = ajustes(estado);
    const cfg = {};
    for (const k of Object.keys(Srs.CONFIG_POR_DEFECTO)) if (k in a) cfg[k] = a[k];
    return cfg;
  }

  // "1 10 60" o "1, 10" → [1, 10, 60]. Lanza error si hay algo que no es un número > 0.
  function parsearPasos(texto, nombre) {
    const lista = Array.isArray(texto) ? texto : String(texto).split(/[\s,;]+/).filter(Boolean).map(Number);
    if (lista.length === 0) throw new Error(nombre + ': hace falta al menos un paso');
    if (lista.length > 10) throw new Error(nombre + ': como mucho 10 pasos');
    for (const n of lista) {
      if (!Number.isFinite(n) || n <= 0 || n > 1440) {
        throw new Error(nombre + ': cada paso debe ser un número de minutos entre 0 y 1440');
      }
    }
    return lista;
  }

  // Valida y aplica cambios de ajustes. Todo o nada: si algo no vale, no se cambia nada.
  function cambiarAjustes(estado, cambios) {
    const nuevo = ajustes(estado);
    for (const [k, v] of Object.entries(cambios || {})) {
      if (!(k in AJUSTES_POR_DEFECTO)) throw new Error('Ajuste desconocido: ' + k);
      if (k === 'tema') {
        if (!['sistema', 'claro', 'oscuro'].includes(v)) throw new Error('Tema no válido: ' + v);
        nuevo.tema = v;
      } else if (k === 'pasosAprendizaje' || k === 'pasosReaprendizaje') {
        nuevo[k] = parsearPasos(v, k === 'pasosAprendizaje' ? 'Pasos de aprendizaje' : 'Pasos de reaprendizaje');
      } else {
        const [min, max, entero] = LIMITES_AJUSTES[k];
        const n = Number(v);
        if (!Number.isFinite(n) || n < min || n > max || (entero && !Number.isInteger(n))) {
          throw new Error(k + ' debe ser ' + (entero ? 'un entero' : 'un número') + ' entre ' + min + ' y ' + max);
        }
        nuevo[k] = n;
      }
    }
    if (nuevo.intervaloFacil < nuevo.intervaloGraduar) {
      throw new Error('El intervalo con Fácil no puede ser menor que el de graduarse con Bien');
    }
    // Se guardan solo las diferencias con los valores por defecto (datos más limpios).
    const guardar = {};
    for (const k of Object.keys(AJUSTES_POR_DEFECTO)) {
      if (JSON.stringify(nuevo[k]) !== JSON.stringify(AJUSTES_POR_DEFECTO[k])) guardar[k] = nuevo[k];
    }
    if (Object.keys(guardar).length) estado.ajustes = guardar; else delete estado.ajustes;
    return ajustes(estado);
  }

  function restablecerAjustes(estado, conservarTema) {
    const tema = ajustes(estado).tema;
    delete estado.ajustes;
    if (conservarTema && tema !== AJUSTES_POR_DEFECTO.tema) estado.ajustes = { tema };
    return ajustes(estado);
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
    const desde = inicioDelDia(ahora, ajustes(estado).horaCorte);
    const ids = new Set(tarjetasDe(estado, mazoId).map((t) => t.id));
    return estado.registro.filter(
      (r) => r.estadoPrevio === 'nueva' && r.fecha >= desde && ids.has(r.tarjetaId)
    ).length;
  }

  // ---------- Cola de estudio ----------

  // Tarjetas del mazo que pueden salir al estudiar (no suspendidas).
  function activas(estado, mazoId) {
    return estado.tarjetas.filter((t) => t.mazoId === mazoId && !t.suspendida);
  }

  // Devuelve las tarjetas que tocan ahora, en orden:
  // 1) aprendiendo/reaprendiendo vencidas (son las más urgentes: minutos),
  // 2) repasos vencidos (la más atrasada primero),
  // 3) nuevas, en orden de creación, hasta el límite diario del mazo.
  // Si no queda nada de eso, adelanta las de aprendizaje que venzan en <20 min.
  function colaDeEstudio(estado, mazoId, ahora) {
    const mazo = buscarMazo(estado, mazoId);
    if (!mazo) return [];
    const todas = activas(estado, mazoId);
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
    const res = { total: todas.length, nuevas: 0, aprendiendo: 0, repasar: 0, nuevasSinVer: 0, suspendidas: 0 };
    for (const t of todas) {
      const s = t.srs;
      if (t.suspendida) { res.suspendidas++; continue; }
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
    for (const t of activas(estado, mazoId)) {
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
    tarjeta.srs = Srs.calificar(previo, nota, ahora, configSrs(estado));
    estado.registro.push({
      tarjetaId, fecha: ahora, nota,
      estadoPrevio: previo.estado,
      intervalo: tarjeta.srs.intervalo,
      srsPrevio: previo, // para poder deshacer
    });
    // Solo hace falta guardar srsPrevio en las últimas respuestas: se poda el resto
    // para que el historial no crezca sin control.
    for (let i = estado.registro.length - 1 - MAX_DESHACER; i >= 0; i--) {
      if (!estado.registro[i].srsPrevio) break;
      delete estado.registro[i].srsPrevio;
    }
    return tarjeta;
  }

  // ¿Se puede deshacer la última respuesta? (opcionalmente, solo si es de este mazo)
  function puedeDeshacer(estado, mazoId) {
    const r = estado.registro[estado.registro.length - 1];
    if (!r || !r.srsPrevio) return false;
    const t = buscarTarjeta(estado, r.tarjetaId);
    return Boolean(t) && (mazoId === undefined || t.mazoId === mazoId);
  }

  // Deshace la última respuesta: la tarjeta vuelve a su estado anterior y la entrada
  // desaparece del historial. Devuelve la tarjeta o null si no hay nada que deshacer.
  function deshacer(estado, mazoId) {
    if (!puedeDeshacer(estado, mazoId)) return null;
    const r = estado.registro.pop();
    const t = buscarTarjeta(estado, r.tarjetaId);
    t.srs = r.srsPrevio;
    return t;
  }

  // ---------- Guardar y cargar ----------

  // Comprueba la forma de los datos cargados; si algo no cuadra, se descarta.
  function esEstadoValido(e) {
    return e && typeof e === 'object' && e.version === VERSION &&
      Number.isInteger(e.siguienteId) &&
      Array.isArray(e.mazos) && Array.isArray(e.tarjetas) && Array.isArray(e.registro) &&
      e.mazos.every((m) => Number.isInteger(m.id) && typeof m.nombre === 'string') &&
      e.tarjetas.every((t) => Number.isInteger(t.id) && Number.isInteger(t.mazoId) &&
        t.srs && typeof t.srs.estado === 'string') &&
      (e.ajustes === undefined || (e.ajustes && typeof e.ajustes === 'object' && !Array.isArray(e.ajustes)));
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
    VERSION, CLAVE, HORA_CORTE, ADELANTO, MAX_DESHACER, AJUSTES_POR_DEFECTO,
    ajustes, configSrs, parsearPasos, cambiarAjustes, restablecerAjustes,
    crearEstado, crearMazo, buscarMazo, editarMazo, borrarMazo,
    crearTarjeta, buscarTarjeta, tarjetasDe, editarTarjeta, borrarTarjeta,
    suspender, reiniciarTarjeta, normalizar, buscarTarjetas, activas,
    inicioDelDia, nuevasEmpezadasHoy, colaDeEstudio, contadores, proximoVencimiento,
    responder, puedeDeshacer, deshacer, esEstadoValido, cargar, guardar,
  };

  if (typeof module !== 'undefined' && module.exports) module.exports = Datos;
  else global.Datos = Datos;
})(typeof window !== 'undefined' ? window : globalThis);
