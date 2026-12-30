# 🧠 Tarjetas de memoria (repetición espaciada)

> ✅ Proyecto terminado (3 días). Ver [PLAN.md](PLAN.md).

App web para estudiar con **tarjetas de memoria** (pregunta por delante, respuesta por detrás)
que decide **cuándo** repasar cada una, como Anki. Las que fallas vuelven en minutos y las que
sabes, cada vez más tarde (1 día, 3, 8, 20...), para repasar justo antes de olvidar.
HTML, CSS y JavaScript puro: sin frameworks, sin build, sin servidor.

## Qué hace

- **Estudiar** con el algoritmo SM-2 (el de SuperMemo/Anki): cuatro botones, pasos de
  aprendizaje, facilidad por tarjeta, límite diario de nuevas y la espera de cada botón a la vista.
- **Gestionar** mazos y tarjetas: crear, editar, mover, suspender, reiniciar y borrar; deshacer
  las últimas 20 respuestas; buscador sin acentos con filtros y palabras resaltadas.
- **Importar y exportar**: CSV/TSV con informe de errores por línea, y copias de seguridad JSON
  (sustituir todo o combinar).
- **Estadísticas** con gráficas SVG: repasos por día, previsión de la semana, retención,
  intervalos, racha y tarjetas que más se te olvidan, por mazo o de todo.
- **Ajustes** del algoritmo y **modo oscuro**.

## Tecnologías

- HTML5 + CSS plano con variables (tema claro/oscuro y vista móvil)
- JavaScript ES2020 en scripts clásicos (funciona abriendo el fichero con `file://`)
- Enrutado por hash: `#/`, `#/mazo/3`, `#/estudiar/3`, `#/buscar`, `#/estadisticas`, `#/ajustes`, `#/copia`
- `localStorage` para guardar
- SVG generado a mano para las gráficas
- Tests con `node --test` (sin dependencias) y prueba en navegador con Playwright + Chromium

## Cómo ejecutarlo

1. Abre `index.html` en el navegador (doble clic vale).
2. La primera vez se crean dos mazos de ejemplo: *Python básico* e *Inteligencia artificial*.
3. Pulsa **Estudiar**, intenta recordar la respuesta y pulsa **Mostrar respuesta** (`Espacio`).
4. Di qué tal te ha ido: **Otra vez** (`1`), **Difícil** (`2`), **Bien** (`3` o `Espacio`),
   **Fácil** (`4`). Encima de cada botón ves cuándo volverá a salir la tarjeta.
5. Crea tus propios mazos y tarjetas desde la lista de mazos (`Ctrl+Enter` añade la tarjeta).

Tests:

```bash
node --test tests/*.test.js
```

### Atajos durante el estudio

| Tecla | Acción |
|---|---|
| `Espacio` / `Enter` | Mostrar respuesta; con la respuesta visible, **Bien** |
| `1` `2` `3` `4` | Otra vez, Difícil, Bien, Fácil |
| `Z` o `Ctrl+Z` | Deshacer la última respuesta (hasta 20 hacia atrás) |
| `S` | Suspender la tarjeta: deja de salir, pero conserva su progreso |
| `E` | Editar la tarjeta que estás viendo |

## Gestionar tarjetas

- **En cada mazo**: editar el mazo (nombre, descripción, nuevas al día) y, en cada tarjeta,
  *Editar* (también moverla a otro mazo o reiniciar su progreso), *Suspender/Reactivar* y *Borrar*.
- **Buscar** (`#/buscar`): todas las palabras deben aparecer, en la pregunta o en la respuesta,
  sin importar acentos ni mayúsculas ("arbol" encuentra "Árbol"). Filtros por mazo y estado.
- **Importar en lote**: CSV/TSV con una tarjeta por línea (`pregunta;respuesta`). El separador
  se detecta solo (tabulador, `;` o `,`), se admiten comillas, saltos de línea dentro de comillas
  y el BOM de Excel. Las líneas malas no paran la importación: al final ves *"Línea 3: Falta la
  respuesta"*. Las preguntas repetidas se saltan.
- **Exportar** el mazo a TSV (se abre con cualquier hoja de cálculo y se puede volver a importar).
- **Copia de seguridad** (`#/copia`): un JSON con todo (mazos, tarjetas, historial y ajustes).
  Al restaurar puedes sustituir todo o **combinar** (ids nuevos y nombres sin chocar).

## Estadísticas (`#/estadisticas`)

Todo se calcula a partir del historial de respuestas, en `js/estadisticas.js`, y se puede ver
de todos los mazos o de uno:

| Qué | Cómo se calcula |
|---|---|
| Repasos por día (30 días) | Respuestas de cada día de estudio, apiladas en acertadas y *Otra vez* |
| Previsión (7 días) | Tarjetas empezadas que vencen cada día; **hoy incluye las atrasadas** |
| Retención | % de aciertos **solo en tarjetas que ya estaban en repaso**: mide si la memoria aguanta los intervalos (fallar mientras aprendes es normal y no cuenta) |
| Aciertos en total | % de respuestas que no fueron *Otra vez* |
| Intervalos | Histograma de los intervalos de las tarjetas en repaso y su media |
| Racha | Días seguidos estudiando. Si hoy aún no has estudiado, la racha de ayer sigue viva hasta que acabe el día |
| Tarjetas que más se olvidan | Más fallos primero y, a igualdad, menor facilidad (las "sanguijuelas" de Anki) |

Los días van de 4:00 a 4:00 (o la hora que elijas en ajustes) y se calculan con `setDate`,
no sumando 24 h, para que los cambios de hora de marzo y octubre no descuadren nada.

Las gráficas las genera `js/graficas.js` como texto SVG: barras apiladas, eje con un máximo
"redondo" (1, 2, 5, 10, 20...), un tooltip por columna y colores por clase CSS, de modo que el
modo oscuro las cambia sin tocar el código. Las etiquetas se escapan antes de meterlas en el SVG.

## Ajustes (`#/ajustes`)

- **Tema**: claro, oscuro o como el sistema (también con el botón 🌓 de la cabecera).
- **Hora de corte** del día de estudio.
- **Algoritmo**: pasos de aprendizaje y reaprendizaje (minutos), días al graduarse con Bien y con
  Fácil, facilidad inicial, multiplicador de Difícil, bonus de Fácil, parte del intervalo que se
  conserva al olvidar e intervalo máximo.

Mientras cambias los valores ves un ejemplo en vivo, p. ej. con los de por defecto:
*"una tarjeta nueva respondida siempre con Bien vuelve en: 10 min → 1 d → 3 d → 8 d → 20 d →
1,7 meses → 4,2 meses"*. La validación es **todo o nada** (si un valor no vale, no se guarda
ninguno) y solo se guardan los valores que difieren de los de por defecto.

## Cómo decide cuándo repasar (SM-2)

Cada tarjeta tiene un **estado** y una **facilidad** (empieza en 2,5):

| Estado | Qué significa | Esperas (por defecto) |
|---|---|---|
| Nueva | Nunca vista | Entran como mucho N al día (límite del mazo) |
| Aprendiendo | Recién vista | Pasos cortos: 1 min → 10 min → se gradúa a 1 día (o 4 días con Fácil) |
| Repaso | Ya aprendida | Intervalo en días que se multiplica por la facilidad: 1 → 3 → 8 → 20... |
| Reaprendiendo | Olvidada estando en repaso | 10 min; luego vuelve a repaso con la mitad del intervalo |

En repaso: **Bien** multiplica el intervalo por la facilidad, **Difícil** por 1,2 (y baja la
facilidad 0,15), **Fácil** por facilidad × 1,3 (y la sube 0,15) y **Otra vez** cuenta como
fallo (facilidad −0,2, nunca por debajo de 1,3). Si repasas tarde y aun así aciertas, se te
premia parte del retraso.

## Estructura

```
index.html           vistas: mazos, mazo, estudio, buscar, estadísticas, ajustes, copia
css/estilos.css      estilos con variables (tema claro y oscuro) y vista móvil
js/srs.js            algoritmo de repetición espaciada (puro, sin DOM)
js/datos.js          mazos, tarjetas, historial, cola de estudio, ajustes y guardado (puro)
js/intercambio.js    parser CSV, importar/exportar CSV y copias de seguridad JSON (puro)
js/estadisticas.js   repasos por día, previsión, retención, intervalos, racha (puro)
js/graficas.js       gráficas de barras en SVG generadas como texto (puro)
js/demo.js           mazos de ejemplo
js/app.js            interfaz, enrutado por hash y teclado
tests/               99 tests con node --test
```

## Tests

99 tests: algoritmo (`srs.test.js`), modelo de datos con cola de estudio, límites diarios y
datos corruptos (`datos.test.js`), gestión (`gestion.test.js`), importar/exportar
(`intercambio.test.js`) y estadísticas, gráficas y ajustes (`estadisticas.test.js`, incluido un
caso que cruza el cambio de hora y otro que comprueba que la hora de corte mueve el límite
diario). Además se ha probado en Chromium con Playwright: estudiar, ver las estadísticas,
cambiar el tema, guardar ajustes y comprobar que la espera de los botones cambia con ellos.

## Qué se aprende

1. **Repetición espaciada y SM-2**: cómo un algoritmo pequeño (intervalo × facilidad) decide
   cuándo repasar, y por qué la *retención* en repasos es la métrica que importa.
2. **Separar lógica e interfaz**: casi todo el código es JavaScript puro sin DOM, con el
   almacén inyectado, así que se prueba con `node --test` sin navegador.
3. **Fechas bien hechas**: "días de estudio" con hora de corte y aritmética con `setDate` para
   que los cambios de horario no rompan rachas ni previsiones.
4. **Gráficas sin librerías**: escalar datos a coordenadas, ejes "redondos", SVG accesible
   (`role="img"`, `aria-label`, `<title>`) y escapado de texto.
5. **Temas con variables CSS** y `prefers-color-scheme`, y validación "todo o nada" de
   ajustes guardando solo las diferencias con los valores por defecto.
