// records.js — Mejores puntuaciones y ajustes guardados en localStorage.
// La lógica (ordenar, recortar, validar) es pura; el almacenamiento se pasa como
// parámetro, así en los tests usamos un objeto falso en vez de localStorage.
(function (global) {
  'use strict';

  const CLAVE_RECORDS = 'bloques-cayendo:records';
  const CLAVE_AJUSTES = 'bloques-cayendo:ajustes';
  const MAX_RECORDS = 10;
  const MAX_NOMBRE = 12;

  const AJUSTES_POR_DEFECTO = Object.freeze({ nivelInicial: 1, fantasma: true, sonido: true, volumen: 0.5 });

  // Lee JSON del almacenamiento sin romper nunca: si no hay datos, están
  // corruptos o el navegador bloquea localStorage, devuelve el valor por defecto.
  function leerJSON(almacen, clave, porDefecto) {
    try {
      const texto = almacen && almacen.getItem(clave);
      return texto ? JSON.parse(texto) : porDefecto;
    } catch (e) {
      return porDefecto;
    }
  }

  function escribirJSON(almacen, clave, valor) {
    try {
      if (almacen) almacen.setItem(clave, JSON.stringify(valor));
      return true;
    } catch (e) {
      return false; // modo privado, cuota llena...
    }
  }

  // Limpia un nombre: sin espacios sobrantes, sin caracteres de control y corto.
  function limpiarNombre(nombre) {
    const limpio = String(nombre ?? '').replace(/[\u0000-\u001f<>]/g, '').trim().slice(0, MAX_NOMBRE);
    return limpio || 'Anónimo';
  }

  // Comprueba que un récord tiene la forma esperada (por si alguien edita localStorage).
  function esRecordValido(r) {
    return r && typeof r === 'object' && Number.isFinite(r.puntos) && r.puntos >= 0 &&
      Number.isFinite(r.lineas) && Number.isFinite(r.nivel) && typeof r.nombre === 'string';
  }

  // Orden: más puntos primero; a igualdad, más líneas; a igualdad, el más antiguo.
  function comparar(a, b) {
    return (b.puntos - a.puntos) || (b.lineas - a.lineas) || ((a.fecha || '') < (b.fecha || '') ? -1 : 1);
  }

  function cargarRecords(almacen) {
    const lista = leerJSON(almacen, CLAVE_RECORDS, []);
    if (!Array.isArray(lista)) return [];
    return lista.filter(esRecordValido).sort(comparar).slice(0, MAX_RECORDS);
  }

  // ¿Entraría esta puntuación en la tabla? (0 puntos nunca entra)
  function esRecord(lista, puntos) {
    if (puntos <= 0) return false;
    return lista.length < MAX_RECORDS || puntos > lista[lista.length - 1].puntos;
  }

  // Devuelve una lista nueva con el récord añadido y la posición (0..9) o -1.
  function insertarRecord(lista, record) {
    const nuevo = {
      nombre: limpiarNombre(record.nombre),
      puntos: Math.floor(record.puntos),
      lineas: Math.floor(record.lineas || 0),
      nivel: Math.floor(record.nivel || 1),
      fecha: record.fecha || new Date().toISOString().slice(0, 10),
    };
    const todos = lista.concat([nuevo]).sort(comparar);
    const recortada = todos.slice(0, MAX_RECORDS);
    return { lista: recortada, posicion: recortada.indexOf(nuevo) };
  }

  function guardarRecord(almacen, record) {
    const resultado = insertarRecord(cargarRecords(almacen), record);
    escribirJSON(almacen, CLAVE_RECORDS, resultado.lista);
    return resultado;
  }

  function borrarRecords(almacen) {
    escribirJSON(almacen, CLAVE_RECORDS, []);
  }

  // Mezcla los ajustes guardados con los de por defecto y corrige valores raros.
  function validarAjustes(datos) {
    const a = { ...AJUSTES_POR_DEFECTO, ...(datos && typeof datos === 'object' ? datos : {}) };
    const nivel = Math.floor(Number(a.nivelInicial));
    const volumen = Number(a.volumen);
    return {
      nivelInicial: Number.isFinite(nivel) ? Math.min(15, Math.max(1, nivel)) : 1,
      fantasma: a.fantasma !== false,
      sonido: a.sonido !== false,
      volumen: Number.isFinite(volumen) ? Math.min(1, Math.max(0, volumen)) : AJUSTES_POR_DEFECTO.volumen,
    };
  }

  function cargarAjustes(almacen) {
    return validarAjustes(leerJSON(almacen, CLAVE_AJUSTES, null));
  }

  function guardarAjustes(almacen, ajustes) {
    const validos = validarAjustes(ajustes);
    escribirJSON(almacen, CLAVE_AJUSTES, validos);
    return validos;
  }

  // 83500 ms → "1:23" (minutos:segundos), para el marcador y las estadísticas.
  function formatearTiempo(ms) {
    const total = Math.max(0, Math.floor((ms || 0) / 1000));
    return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, '0')}`;
  }

  const Records = {
    MAX_RECORDS, MAX_NOMBRE, AJUSTES_POR_DEFECTO, CLAVE_RECORDS, CLAVE_AJUSTES,
    limpiarNombre, cargarRecords, esRecord, insertarRecord, guardarRecord, borrarRecords,
    validarAjustes, cargarAjustes, guardarAjustes, formatearTiempo,
  };

  if (typeof module !== 'undefined' && module.exports) module.exports = Records;
  else global.Records = Records;
})(typeof window !== 'undefined' ? window : globalThis);
