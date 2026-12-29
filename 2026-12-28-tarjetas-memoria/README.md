# 🧠 Tarjetas de memoria (repetición espaciada)

> 🚧 Proyecto en curso (día 2 de 3). Ver [PLAN.md](PLAN.md).

App web para estudiar con **tarjetas de memoria** (pregunta por delante, respuesta por detrás)
que decide **cuándo** repasar cada una, como Anki. HTML, CSS y JavaScript puro: sin
frameworks, sin build, sin servidor.

## Cómo usarla

1. Abre `index.html` en el navegador (doble clic vale; también funciona con `file://`).
2. La primera vez se crean dos mazos de ejemplo: *Python básico* e *Inteligencia artificial*.
3. Pulsa **Estudiar**, intenta recordar la respuesta y pulsa **Mostrar respuesta** (`Espacio`).
4. Di qué tal te ha ido: **Otra vez** (`1`), **Difícil** (`2`), **Bien** (`3` o `Espacio`),
   **Fácil** (`4`). Encima de cada botón ves cuándo volverá a salir la tarjeta.
5. Crea tus propios mazos y tarjetas desde la lista de mazos (`Ctrl+Enter` añade la tarjeta).

Todo se guarda en el navegador (`localStorage`).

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
- **Buscar** (`#/buscar`): busca en todas las tarjetas a la vez. Todas las palabras deben
  aparecer, en la pregunta o en la respuesta, sin importar acentos ni mayúsculas ("arbol"
  encuentra "Árbol"). Filtros por mazo y por estado (nuevas, en repaso, vencidas, suspendidas...).
- **Importar en lote**: pega o sube un CSV/TSV con una tarjeta por línea (`pregunta;respuesta`).
  El separador se detecta solo (tabulador, `;` o `,`), se admiten comillas (`"a, b",c`), saltos
  de línea dentro de comillas y el BOM de Excel. Las líneas malas no paran la importación: al
  final ves un informe del tipo *"Línea 3: Falta la respuesta"*. Las preguntas repetidas se saltan.
- **Exportar** el mazo a TSV (se abre con cualquier hoja de cálculo y se puede volver a importar).
- **Copia de seguridad** (`#/copia`): descarga un JSON con todo (mazos, tarjetas e historial) y
  restáuralo sustituyendo todo o **combinándolo** con lo que ya tienes (ids nuevos y nombres
  sin chocar: *"Inglés (importado)"*).

## Tests

```bash
node --test tests/*.test.js
```

71 tests: algoritmo, modelo de datos (cola de estudio, límites diarios, guardado y datos
corruptos), gestión (editar, borrar, suspender, buscar, deshacer) e intercambio (parser CSV,
importación con errores por línea, ida y vuelta exportar → importar, copias JSON).

## Cómo decide cuándo repasar (SM-2)

Cada tarjeta tiene un **estado** y una **facilidad** (empieza en 2,5):

| Estado | Qué significa | Esperas |
|---|---|---|
| Nueva | Nunca vista | Entran como mucho N al día (límite del mazo) |
| Aprendiendo | Recién vista | Pasos cortos: 1 min → 10 min → se gradúa a 1 día (o 4 días con Fácil) |
| Repaso | Ya aprendida | Intervalo en días que se multiplica por la facilidad: 1 → 3 → 8 → 20... |
| Reaprendiendo | Olvidada estando en repaso | 10 min; luego vuelve a repaso con la mitad del intervalo |

En repaso: **Bien** multiplica el intervalo por la facilidad, **Difícil** por 1,2 (y baja la
facilidad 0,15), **Fácil** por facilidad × 1,3 (y la sube 0,15) y **Otra vez** cuenta como
fallo (facilidad −0,2, nunca por debajo de 1,3). Si repasas tarde y aun así aciertas, se te
premia parte del retraso. El "día de estudio" empieza a las 4:00, para que estudiar a la
1 de la madrugada cuente como el día anterior.

## Estructura

```
index.html        vistas: mazos, detalle de mazo, estudio, buscar, copia de seguridad
css/estilos.css   estilos
js/srs.js         algoritmo de repetición espaciada (puro, sin DOM)
js/datos.js       mazos, tarjetas, historial, cola de estudio y guardado (puro)
js/intercambio.js parser CSV, importar/exportar CSV y copias de seguridad JSON (puro)
js/demo.js        mazos de ejemplo
js/app.js         interfaz y enrutado por hash
tests/            tests con node --test
```
