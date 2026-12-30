// graficas.js — Gráficas de barras en SVG generadas como texto. Sin librerías y sin
// DOM, así que se prueban con Node. Los colores van por clase CSS (serie-0, serie-1...)
// para que el modo oscuro las cambie sin tocar el código.
(function (global) {
  'use strict';

  function escapar(texto) {
    return String(texto).replace(/[&<>"']/g, (c) => ({
      '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
    })[c]);
  }

  // Máximo "bonito" para el eje Y: 1, 2, 5, 10, 20, 50... por encima del valor.
  function maximoRedondo(valor) {
    if (!(valor > 0)) return 1;
    const potencia = Math.pow(10, Math.floor(Math.log10(valor)));
    for (const m of [1, 2, 5, 10]) if (m * potencia >= valor) return m * potencia;
    return 10 * potencia;
  }

  // Redondea a 1 decimal para que el SVG no lleve números de 15 cifras.
  const r1 = (n) => Math.round(n * 10) / 10;

  // Barras apiladas.
  // datos: [{ etiqueta, valores: [n1, n2...], titulo? }]
  // opciones: { ancho, alto, series: ['Aciertos', 'Fallos'], cadaEtiqueta, descripcion }
  function barras(datos, opciones) {
    const o = Object.assign({ ancho: 600, alto: 200, series: ['Valor'], cadaEtiqueta: 1, descripcion: 'Gráfica de barras' }, opciones);
    const margen = { izq: 34, der: 8, arr: 10, aba: 26 };
    const anchoUtil = o.ancho - margen.izq - margen.der;
    const altoUtil = o.alto - margen.arr - margen.aba;
    const totales = datos.map((d) => d.valores.reduce((a, b) => a + b, 0));
    const max = maximoRedondo(Math.max(0, ...totales));
    const hueco = datos.length ? anchoUtil / datos.length : anchoUtil;
    const anchoBarra = Math.max(1, hueco * 0.72);
    const y = (v) => margen.arr + altoUtil - (v / max) * altoUtil;

    const partes = [];
    partes.push('<svg xmlns="http://www.w3.org/2000/svg" class="grafica" viewBox="0 0 ' + o.ancho + ' ' + o.alto +
      '" role="img" aria-label="' + escapar(o.descripcion) + '">');
    // Líneas guía: 0, mitad (si es entera: son recuentos) y máximo.
    const guias = Number.isInteger(max / 2) ? [0, max / 2, max] : [0, max];
    for (const v of guias) {
      partes.push('<line class="guia" x1="' + margen.izq + '" x2="' + (o.ancho - margen.der) +
        '" y1="' + r1(y(v)) + '" y2="' + r1(y(v)) + '"/>');
      partes.push('<text class="eje" x="' + (margen.izq - 4) + '" y="' + r1(y(v) + 4) + '" text-anchor="end">' +
        escapar(v) + '</text>');
    }
    datos.forEach((d, i) => {
      const x = margen.izq + i * hueco + (hueco - anchoBarra) / 2;
      let base = 0;
      const titulo = d.titulo || (d.etiqueta + ': ' + d.valores.map((v, k) => (o.series[k] || '') + ' ' + v).join(', '));
      partes.push('<g><title>' + escapar(titulo) + '</title>');
      d.valores.forEach((v, k) => {
        if (v <= 0) return;
        partes.push('<rect class="serie-' + k + '" x="' + r1(x) + '" y="' + r1(y(base + v)) +
          '" width="' + r1(anchoBarra) + '" height="' + r1(y(base) - y(base + v)) + '" rx="2"/>');
        base += v;
      });
      // Zona invisible de toda la columna, para que el tooltip salga aunque la barra sea 0.
      partes.push('<rect class="zona" x="' + r1(margen.izq + i * hueco) + '" y="' + margen.arr +
        '" width="' + r1(hueco) + '" height="' + altoUtil + '"/></g>');
      if (i % o.cadaEtiqueta === 0 || i === datos.length - 1) {
        partes.push('<text class="eje" x="' + r1(x + anchoBarra / 2) + '" y="' + (o.alto - 8) +
          '" text-anchor="middle">' + escapar(d.etiqueta) + '</text>');
      }
    });
    partes.push('</svg>');
    return partes.join('');
  }

  const Graficas = { escapar, maximoRedondo, barras };

  if (typeof module !== 'undefined' && module.exports) module.exports = Graficas;
  else global.Graficas = Graficas;
})(typeof window !== 'undefined' ? window : globalThis);
