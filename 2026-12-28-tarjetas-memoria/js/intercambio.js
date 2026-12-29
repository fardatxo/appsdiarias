// intercambio.js — Importar y exportar: copia de seguridad completa en JSON y
// tarjetas en lote con CSV/TSV (una tarjeta por línea: pregunta, respuesta).
// Sin DOM: recibe y devuelve texto, así se prueba con Node.
(function (global) {
  'use strict';

  const esNode = typeof module !== 'undefined' && module.exports;
  const Datos = esNode ? require('./datos.js') : global.Datos;

  const MAX_LINEAS = 5000; // tope para no colgar el navegador con un fichero enorme

  // ---------- CSV ----------

  // Adivina el separador mirando la primera línea con contenido: tabulador, punto y
  // coma o coma (en ese orden de preferencia, porque las comas aparecen mucho en textos).
  function detectarSeparador(texto) {
    const primera = (texto.split(/\r?\n/).find((l) => l.trim() !== '') || '');
    if (primera.includes('\t')) return '\t';
    if (primera.includes(';')) return ';';
    return ',';
  }

  // Parser de CSV con comillas (RFC 4180): "campo con, coma", "comillas "" dobles"
  // y saltos de línea dentro de comillas. Devuelve [{ linea, campos }], donde
  // linea es el número de línea (1, 2...) en que empieza cada registro.
  function parsearCsv(texto, separador) {
    const sep = separador || detectarSeparador(texto);
    const filas = [];
    let campos = [];
    let campo = '';
    let entreComillas = false;
    let linea = 1;
    let lineaInicio = 1;
    let i = 0;
    const t = texto.replace(/^\uFEFF/, ''); // quita el BOM que añade Excel

    const cerrarFila = () => {
      campos.push(campo);
      filas.push({ linea: lineaInicio, campos });
      campos = [];
      campo = '';
    };

    while (i < t.length) {
      const c = t[i];
      if (entreComillas) {
        if (c === '"') {
          if (t[i + 1] === '"') { campo += '"'; i += 2; continue; }
          entreComillas = false;
        } else {
          if (c === '\n') linea++;
          campo += c;
        }
        i++;
        continue;
      }
      if (c === '"' && campo === '') { entreComillas = true; i++; continue; }
      if (c === sep) { campos.push(campo); campo = ''; i++; continue; }
      if (c === '\r' && t[i + 1] === '\n') { i++; continue; }
      if (c === '\n' || c === '\r') {
        cerrarFila();
        linea++;
        lineaInicio = linea;
        i++;
        continue;
      }
      campo += c;
      i++;
    }
    if (entreComillas) {
      // Comillas sin cerrar: se marca para que el importador lo cuente como error.
      campos.push(campo);
      filas.push({ linea: lineaInicio, campos, error: 'Comillas sin cerrar' });
    } else if (campo !== '' || campos.length > 0) {
      cerrarFila();
    }
    return filas;
  }

  // Escapa un campo solo si hace falta (contiene separador, comillas o saltos de línea).
  // No se toca el contenido (p. ej. "-1" sigue siendo "-1") para que exportar e
  // importar devuelva exactamente las mismas tarjetas.
  function escaparCampo(valor, sep) {
    let v = String(valor);
    if (v.includes(sep) || v.includes('"') || /[\r\n]/.test(v)) {
      v = '"' + v.replace(/"/g, '""') + '"';
    }
    return v;
  }

  // Exporta las tarjetas de un mazo. Por defecto con tabuladores, que es lo más
  // cómodo para pegar en una hoja de cálculo.
  function exportarCsv(estado, mazoId, separador) {
    const sep = separador || '\t';
    const lineas = ['pregunta' + sep + 'respuesta'];
    for (const t of Datos.tarjetasDe(estado, mazoId)) {
      lineas.push(escaparCampo(t.anverso, sep) + sep + escaparCampo(t.reverso, sep));
    }
    return lineas.join('\n') + '\n';
  }

  // Crea tarjetas en el mazo a partir de un CSV. Nunca lanza por una línea mala:
  // devuelve { creadas, duplicadas, errores: [{ linea, motivo }] }.
  // Opciones: { separador, saltarDuplicadas (por defecto true) }.
  function importarCsv(estado, mazoId, texto, ahora, opciones) {
    if (!Datos.buscarMazo(estado, mazoId)) throw new Error('El mazo ' + mazoId + ' no existe');
    const op = Object.assign({ saltarDuplicadas: true }, opciones || {});
    const filas = parsearCsv(String(texto || ''), op.separador);
    const res = { creadas: 0, duplicadas: 0, errores: [] };
    if (filas.length > MAX_LINEAS) {
      res.errores.push({ linea: 0, motivo: 'Demasiadas líneas (máximo ' + MAX_LINEAS + ')' });
      return res;
    }
    // Para detectar duplicados: preguntas ya existentes en el mazo (sin acentos ni mayúsculas).
    const vistas = new Set(Datos.tarjetasDe(estado, mazoId).map((t) => Datos.normalizar(t.anverso.trim())));

    filas.forEach((fila, idx) => {
      const campos = fila.campos.map((c) => c.trim());
      if (campos.every((c) => c === '')) return; // línea en blanco: se ignora sin error
      if (fila.error) { res.errores.push({ linea: fila.linea, motivo: fila.error }); return; }
      // Cabecera opcional en la primera línea.
      if (idx === 0 && /^(pregunta|anverso|front|question)$/i.test(campos[0])) return;
      if (campos.length < 2) {
        res.errores.push({ linea: fila.linea, motivo: 'Falta la respuesta (se esperaban 2 columnas)' });
        return;
      }
      if (campos.length > 2 && campos.slice(2).some((c) => c !== '')) {
        res.errores.push({ linea: fila.linea, motivo: 'Sobran columnas (' + campos.length + '); ¿falta poner comillas?' });
        return;
      }
      const [anverso, reverso] = campos;
      if (!anverso || !reverso) {
        res.errores.push({ linea: fila.linea, motivo: anverso ? 'La respuesta está vacía' : 'La pregunta está vacía' });
        return;
      }
      const clave = Datos.normalizar(anverso);
      if (op.saltarDuplicadas && vistas.has(clave)) { res.duplicadas++; return; }
      try {
        // ahora + idx: así el orden de creación respeta el orden del fichero.
        Datos.crearTarjeta(estado, mazoId, anverso, reverso, ahora + idx);
        vistas.add(clave);
        res.creadas++;
      } catch (e) {
        res.errores.push({ linea: fila.linea, motivo: e.message });
      }
    });
    return res;
  }

  // ---------- Copia de seguridad en JSON ----------

  function exportarJson(estado, ahora) {
    return JSON.stringify({ app: 'tarjetas-memoria', exportado: ahora, datos: estado }, null, 2);
  }

  // Lee una copia. Acepta el envoltorio de exportarJson o el estado "a pelo".
  // Lanza Error con un mensaje claro si el fichero no sirve.
  function leerCopia(texto) {
    let obj;
    try { obj = JSON.parse(texto); } catch (e) { throw new Error('El fichero no es JSON válido'); }
    const datos = obj && obj.app === 'tarjetas-memoria' ? obj.datos : obj;
    if (!Datos.esEstadoValido(datos)) throw new Error('El JSON no es una copia de tarjetas-memoria');
    return datos;
  }

  // Sustituye todo el estado por la copia (modifica "estado" en su sitio, para que
  // la app no tenga que cambiar de objeto).
  function restaurarCopia(estado, texto) {
    const datos = leerCopia(texto);
    Object.keys(estado).forEach((k) => delete estado[k]);
    Object.assign(estado, JSON.parse(JSON.stringify(datos)));
    return { mazos: estado.mazos.length, tarjetas: estado.tarjetas.length };
  }

  // Añade los mazos de la copia a los actuales, con ids nuevos para que no choquen.
  // Si un mazo se llama igual que uno existente, se le añade " (importado)", " (2)"...
  function combinarCopia(estado, texto) {
    const datos = leerCopia(texto);
    const mapaMazos = new Map();
    const mapaTarjetas = new Map();
    for (const m of datos.mazos) {
      let nombre = m.nombre;
      const existe = (n) => estado.mazos.some((x) => x.nombre.toLowerCase() === n.toLowerCase());
      if (existe(nombre)) {
        nombre = m.nombre + ' (importado)';
        for (let n = 2; existe(nombre); n++) nombre = m.nombre + ' (importado ' + n + ')';
      }
      const nuevo = Object.assign({}, m, { id: estado.siguienteId++, nombre });
      mapaMazos.set(m.id, nuevo.id);
      estado.mazos.push(nuevo);
    }
    for (const t of datos.tarjetas) {
      if (!mapaMazos.has(t.mazoId)) continue; // tarjeta huérfana en la copia: se ignora
      const nueva = JSON.parse(JSON.stringify(t));
      nueva.id = estado.siguienteId++;
      nueva.mazoId = mapaMazos.get(t.mazoId);
      mapaTarjetas.set(t.id, nueva.id);
      estado.tarjetas.push(nueva);
    }
    for (const r of datos.registro) {
      if (!mapaTarjetas.has(r.tarjetaId)) continue;
      const copia = Object.assign({}, r, { tarjetaId: mapaTarjetas.get(r.tarjetaId) });
      delete copia.srsPrevio; // no se puede "deshacer" algo de otra copia
      estado.registro.push(copia);
    }
    // El registro debe quedar en orden de fecha para que "deshacer" y los límites diarios funcionen.
    estado.registro.sort((a, b) => a.fecha - b.fecha);
    return { mazos: mapaMazos.size, tarjetas: mapaTarjetas.size };
  }

  const Intercambio = {
    MAX_LINEAS, detectarSeparador, parsearCsv, escaparCampo, exportarCsv, importarCsv,
    exportarJson, leerCopia, restaurarCopia, combinarCopia,
  };

  if (esNode) module.exports = Intercambio;
  else global.Intercambio = Intercambio;
})(typeof window !== 'undefined' ? window : globalThis);
