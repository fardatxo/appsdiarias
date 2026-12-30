// estadisticas.js — Cálculos para la vista de estadísticas (día 3): repasos por día,
// previsión, aciertos, distribución de intervalos, racha y tarjetas difíciles.
// Puro, sin DOM: todo sale de estado.tarjetas y estado.registro.
(function (global) {
  'use strict';

  const esNode = typeof module !== 'undefined' && module.exports;
  const Srs = esNode ? require('./srs.js') : global.Srs;
  const Datos = esNode ? require('./datos.js') : global.Datos;

  // Tramos para el histograma de intervalos (en días). [desde, hasta] incluidos.
  const TRAMOS_INTERVALO = [
    [1, 1, '1 d'], [2, 3, '2-3 d'], [4, 7, '4-7 d'], [8, 14, '1-2 sem'],
    [15, 30, '2-4 sem'], [31, 90, '1-3 meses'], [91, 365, '3-12 meses'], [366, Infinity, '> 1 año'],
  ];

  // Inicio del día que está "desplazamiento" días después del día de "ahora".
  // Se usa setDate (y no sumar 24 h) para que los cambios de hora no descuadren nada.
  function inicioDiaRelativo(ahora, desplazamiento, horaCorte) {
    const d = new Date(Datos.inicioDelDia(ahora, horaCorte));
    d.setDate(d.getDate() + desplazamiento);
    return d.getTime();
  }

  // Tarjetas y respuestas, opcionalmente solo de un mazo.
  function filtrar(estado, mazoId) {
    if (mazoId === undefined || mazoId === null) {
      return { tarjetas: estado.tarjetas, registro: estado.registro };
    }
    const tarjetas = estado.tarjetas.filter((t) => t.mazoId === mazoId);
    const ids = new Set(tarjetas.map((t) => t.id));
    return { tarjetas, registro: estado.registro.filter((r) => ids.has(r.tarjetaId)) };
  }

  // Respuestas de cada uno de los últimos "dias" días (el último es hoy).
  // Cada día: { inicio, total, aciertos, fallos, nuevas }.
  function repasosPorDia(estado, ahora, opciones) {
    const o = opciones || {};
    const dias = o.dias || 30;
    const corte = Datos.ajustes(estado).horaCorte;
    const { registro } = filtrar(estado, o.mazoId);
    const res = [];
    const indice = new Map(); // inicio del día → posición en res
    for (let i = dias - 1; i >= 0; i--) {
      const inicio = inicioDiaRelativo(ahora, -i, corte);
      indice.set(inicio, res.length);
      res.push({ inicio, total: 0, aciertos: 0, fallos: 0, nuevas: 0 });
    }
    for (const r of registro) {
      const pos = indice.get(Datos.inicioDelDia(r.fecha, corte));
      if (pos === undefined) continue; // fuera de la ventana
      const d = res[pos];
      d.total++;
      if (r.nota === Srs.NOTAS.OTRA_VEZ) d.fallos++; else d.aciertos++;
      if (r.estadoPrevio === 'nueva') d.nuevas++;
    }
    return res;
  }

  // Cuántas tarjetas vencen cada uno de los próximos "dias" días. El día 0 (hoy)
  // incluye las atrasadas. No cuenta nuevas ni suspendidas.
  function prevision(estado, ahora, opciones) {
    const o = opciones || {};
    const dias = o.dias || 7;
    const corte = Datos.ajustes(estado).horaCorte;
    const { tarjetas } = filtrar(estado, o.mazoId);
    const limites = [];
    for (let i = 0; i <= dias; i++) limites.push(inicioDiaRelativo(ahora, i, corte));
    const res = limites.slice(0, dias).map((inicio) => ({ inicio, repaso: 0, aprendiendo: 0, total: 0 }));
    for (const t of tarjetas) {
      if (t.suspendida || t.srs.estado === 'nueva') continue;
      let pos = -1;
      if (t.srs.vence < limites[1]) pos = 0; // hoy o atrasada
      else for (let i = 1; i < dias; i++) if (t.srs.vence < limites[i + 1]) { pos = i; break; }
      if (pos < 0) continue;
      if (t.srs.estado === 'repaso') res[pos].repaso++; else res[pos].aprendiendo++;
      res[pos].total++;
    }
    return res;
  }

  // Porcentaje de aciertos en los últimos "dias" días.
  // - general: todas las respuestas con nota distinta de "Otra vez".
  // - retencion: solo tarjetas que ya estaban en repaso, que es lo que mide de verdad
  //   si la memoria aguanta los intervalos (en aprendizaje es normal fallar).
  function aciertos(estado, ahora, opciones) {
    const o = opciones || {};
    const dias = o.dias || 30;
    const desde = inicioDiaRelativo(ahora, -(dias - 1), Datos.ajustes(estado).horaCorte);
    const { registro } = filtrar(estado, o.mazoId);
    const res = { total: 0, aciertos: 0, repasos: 0, repasosAcertados: 0, porNota: { 1: 0, 2: 0, 3: 0, 4: 0 } };
    for (const r of registro) {
      if (r.fecha < desde || r.fecha > ahora) continue;
      res.total++;
      res.porNota[r.nota] = (res.porNota[r.nota] || 0) + 1;
      const bien = r.nota !== Srs.NOTAS.OTRA_VEZ;
      if (bien) res.aciertos++;
      if (r.estadoPrevio === 'repaso') {
        res.repasos++;
        if (bien) res.repasosAcertados++;
      }
    }
    res.general = res.total ? res.aciertos / res.total : null;
    res.retencion = res.repasos ? res.repasosAcertados / res.repasos : null;
    return res;
  }

  // Histograma de intervalos de las tarjetas en repaso (las que ya "se saben").
  function distribucionIntervalos(estado, opciones) {
    const o = opciones || {};
    const { tarjetas } = filtrar(estado, o.mazoId);
    const res = TRAMOS_INTERVALO.map(([desde, hasta, etiqueta]) => ({ desde, hasta, etiqueta, total: 0 }));
    let suma = 0;
    let n = 0;
    for (const t of tarjetas) {
      if (t.suspendida || t.srs.estado !== 'repaso') continue;
      const iv = t.srs.intervalo;
      const tramo = res.find((x) => iv >= x.desde && iv <= x.hasta);
      if (tramo) tramo.total++;
      suma += iv;
      n++;
    }
    return { tramos: res, media: n ? suma / n : null, tarjetas: n };
  }

  // Racha: días seguidos estudiando hasta hoy. Si hoy aún no has estudiado, la
  // racha de ayer sigue viva (no se rompe hasta que acaba el día).
  function racha(estado, ahora, opciones) {
    const o = opciones || {};
    const corte = Datos.ajustes(estado).horaCorte;
    const { registro } = filtrar(estado, o.mazoId);
    const dias = new Set(registro.filter((r) => r.fecha <= ahora).map((r) => Datos.inicioDelDia(r.fecha, corte)));
    const hoy = inicioDiaRelativo(ahora, 0, corte);
    const estudiadoHoy = dias.has(hoy);
    let actual = 0;
    for (let i = estudiadoHoy ? 0 : -1; dias.has(inicioDiaRelativo(ahora, i, corte)); i--) actual++;

    // Mejor racha: recorre los días ordenados y cuenta los consecutivos.
    const ordenados = Array.from(dias).sort((a, b) => a - b);
    let mejor = 0;
    let seguidos = 0;
    let anterior = null;
    for (const d of ordenados) {
      seguidos = anterior !== null && inicioDiaRelativo(anterior, 1, corte) === d ? seguidos + 1 : 1;
      mejor = Math.max(mejor, seguidos);
      anterior = d;
    }
    return { actual, mejor, estudiadoHoy, diasEstudiados: dias.size };
  }

  // Cuántas tarjetas hay en cada estado.
  function porEstado(estado, opciones) {
    const o = opciones || {};
    const { tarjetas } = filtrar(estado, o.mazoId);
    const res = { nueva: 0, aprendiendo: 0, repaso: 0, reaprendiendo: 0, suspendida: 0, total: tarjetas.length };
    for (const t of tarjetas) {
      if (t.suspendida) res.suspendida++;
      else res[t.srs.estado] = (res[t.srs.estado] || 0) + 1;
    }
    return res;
  }

  // Las tarjetas que más se olvidan (las "sanguijuelas" de Anki): más fallos primero
  // y, a igualdad, menor facilidad. Solo las que se han olvidado alguna vez.
  function tarjetasDificiles(estado, opciones) {
    const o = opciones || {};
    const max = o.max || 5;
    const { tarjetas } = filtrar(estado, o.mazoId);
    return tarjetas.filter((t) => t.srs.fallos > 0)
      .sort((a, b) => b.srs.fallos - a.srs.fallos || a.srs.facilidad - b.srs.facilidad || a.id - b.id)
      .slice(0, max);
  }

  // Todo junto, para pintar la vista de una vez.
  function resumen(estado, ahora, opciones) {
    return {
      porDia: repasosPorDia(estado, ahora, opciones),
      prevision: prevision(estado, ahora, opciones),
      aciertos: aciertos(estado, ahora, opciones),
      intervalos: distribucionIntervalos(estado, opciones),
      racha: racha(estado, ahora, opciones),
      porEstado: porEstado(estado, opciones),
      dificiles: tarjetasDificiles(estado, opciones),
    };
  }

  const Estadisticas = {
    TRAMOS_INTERVALO, inicioDiaRelativo, repasosPorDia, prevision, aciertos,
    distribucionIntervalos, racha, porEstado, tarjetasDificiles, resumen,
  };

  if (esNode) module.exports = Estadisticas;
  else global.Estadisticas = Estadisticas;
})(typeof window !== 'undefined' ? window : globalThis);
