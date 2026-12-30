# PLAN — tarjetas-memoria

## Descripción

Una app web de **tarjetas de memoria con repetición espaciada** (al estilo de Anki), hecha con
**HTML, CSS y JavaScript puro**, sin frameworks ni build: se abre `index.html` y funciona.
Organizas tus tarjetas (pregunta / respuesta) en mazos y la app decide **cuándo repasar cada
una**: las que fallas vuelven en minutos y las que sabes, cada vez más tarde (1 día, 3, 8,
20...). Así se estudia justo antes de olvidar, que es cuando más rinde el repaso.

Capas separadas como en un proyecto real: algoritmo (`srs.js`) y modelo de datos
(`datos.js`) en JavaScript puro sin DOM, probados con Node; la interfaz (`app.js`) solo pinta
y escucha eventos. Los datos se guardan en `localStorage`.

Proyecto del bloque A (lunes a miércoles): 3 hitos, uno por día.

## Tecnologías

- HTML5 + CSS plano (adaptable a móvil)
- JavaScript (ES2020) en scripts clásicos, para que funcione con `file://`
- Enrutado por hash (`#/`, `#/mazo/3`, `#/estudiar/3`) para tener varias vistas sin servidor
- `localStorage` para la persistencia
- Tests con el runner integrado de Node (`node --test`), sin dependencias
- Prueba en navegador con Playwright + Chromium

## Hitos

- [x] **Día 1 (lun 2026-12-28)** — Estructura base y app ya usable: algoritmo SM-2 con pasos
  de aprendizaje y reaprendizaje, cuatro notas (Otra vez, Difícil, Bien, Fácil), facilidad
  variable, premio por repaso tardío e intervalo máximo; modelo de mazos y tarjetas con
  historial; cola de estudio (aprendiendo → repasos → nuevas con límite diario y día que
  empieza a las 4:00); guardado tolerante a datos corruptos; mazos de ejemplo; vistas de
  mazos, detalle de mazo y sesión de estudio con teclado (Espacio, 1-4) y la espera de cada
  botón; 44 tests y README inicial.
- [x] **Día 2 (mar 2026-12-29)** — Gestión completa de las tarjetas: editar (texto y mazo,
  conservando el progreso), reiniciar y borrar tarjetas (con su historial), editar mazo
  (nombre, descripción, límite), buscador en todas las tarjetas sin acentos ni mayúsculas con
  filtros por mazo y estado y palabras resaltadas, deshacer las últimas 20 respuestas
  (`Z` / `Ctrl+Z`), suspender tarjetas (`S`) y editar la actual (`E`) durante el estudio,
  importar CSV/TSV con parser propio (comillas, separador autodetectado, BOM, duplicados) e
  informe de errores por línea, exportar el mazo a TSV, y copia de seguridad JSON
  (descargar, sustituir todo o combinar con ids nuevos). Vista móvil en fichas. 27 tests
  nuevos (71 en total).
- [x] **Día 3 (mié 2026-12-30)** — Estadísticas y cierre: módulo puro `estadisticas.js`
  (repasos por día de los últimos 30 días, previsión de la próxima semana con las atrasadas
  en hoy, aciertos en general y retención en repasos, histograma de intervalos, racha actual y
  mejor racha, tarjetas que más se olvidan), todo respetando la hora de corte y filtrable por
  mazo; gráficas de barras apiladas en SVG generadas por `graficas.js` (sin librerías, con
  tooltips y colores por CSS); modo oscuro (claro / oscuro / como el sistema) con botón en la
  cabecera; vista de ajustes del algoritmo validada "todo o nada" con ejemplo en vivo de las
  esperas, guardando solo lo que cambia y viajando en las copias de seguridad; arreglo del
  foco que se quedaba en un campo oculto y bloqueaba el teclado al estudiar. 28 tests nuevos
  (99 en total) y README final.
