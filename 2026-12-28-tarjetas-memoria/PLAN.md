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
- [ ] **Día 2 (mar 2026-12-29)** — Gestión completa de las tarjetas: editar y borrar
  tarjetas, editar mazo (nombre, descripción, límite), buscador en todas las tarjetas,
  deshacer la última respuesta, suspender tarjetas, importar y exportar (JSON de copia de
  seguridad y CSV/TSV para crear tarjetas en lote, con informe de errores por línea).
- [ ] **Día 3 (mié 2026-12-30)** — Estadísticas y cierre: vista de estadísticas (repasos por
  día de los últimos 30 días, previsión de la próxima semana, porcentaje de aciertos,
  distribución de intervalos, racha de días estudiando) con gráficas en SVG, modo oscuro,
  ajustes del algoritmo, más tests y README final.
