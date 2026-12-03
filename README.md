# appsdiarias

Dos proyectos por semana, avanzando un poco cada día: de lunes a miércoles un proyecto "clásico" (web HTML/CSS/JS, Python, Java o PHP) y de jueves a domingo un proyecto de **inteligencia artificial** en Python. Cada carpeta lleva la fecha en que se empezó e incluye su código comentado, un `PLAN.md` con los hitos diarios y un README con cómo ejecutarlo y qué se aprende.

Las primeras carpetas del repo son de la etapa anterior, cuando se hacía una app pequeña cada día.

## Índice

| Fecha de inicio | Proyecto | Tecnología | Estado | Descripción |
|-----------------|----------|------------|--------|-------------|
| 2026-12-03 | [agente-qlearning](2026-12-03-agente-qlearning/) | IA · Python (numpy) | 🚧 en curso | Aprendizaje por refuerzo desde cero: entorno de cuadrícula tipo Gym con muros, trampas y suelo resbaladizo, Q-learning tabular con exploración epsilon-greedy, curvas de aprendizaje, mapa de valores y animación del agente en la terminal. Siguen SARSA, programación dinámica, Double Q-learning y demo web. |
| 2026-11-30 | [bloques-cayendo](2026-11-30-bloques-cayendo/) | Web (HTML/CSS/JS) | ✅ terminado | Juego de bloques que caen con canvas y JavaScript puro: motor de lógica separado y probado con Node, bolsa de 7 con semilla, pieza fantasma, reserva, lock delay, combos, controles táctiles, menú con ajustes, récords en `localStorage`, sonido con Web Audio y estadísticas. 45 tests. |
| 2026-11-26 | [detector-spam](2026-11-26-detector-spam/) | IA · Python (numpy, scikit-learn) | ✅ terminado | Detector de SMS de spam en español desde cero: tokenización, n-gramas, TF-IDF, Naive Bayes y regresión logística a mano (verificados contra scikit-learn), validación cruzada, curvas ROC/PR, ajuste del umbral y explicación de cada predicción; modelos guardados en JSON, análisis de sentimiento con marcado de negaciones (0.876 → 0.988) y demo web con `http.server`. 95 tests. |
| 2026-11-23 | [tablero-kanban-php](2026-11-23-tablero-kanban-php/) | PHP + SQLite | ✅ terminado | Tablero Kanban estilo Trello en PHP puro con SQLite: tableros, columnas y tarjetas con etiquetas y fechas límite, arrastrar y soltar, búsqueda y filtros, estadísticas, exportación CSV/JSON, API JSON de solo lectura, CSRF y 31 tests. |
| 2026-11-23 | [nutrisnap](2026-11-23-nutrisnap/) | Web (HTML/CSS/JS) · PWA + IA | ✅ terminado | App para iPhone: foto del plato → calorías y macros con Claude, plan de déficit calórico, registro de peso con tendencia y diseño estilo iOS. [Abrir app](https://fardatxo.github.io/appsdiarias/2026-11-23-nutrisnap/) |
| 2026-11-19 | [red-neuronal-numpy](2026-11-19-red-neuronal-numpy/) | IA · Python (numpy) | ✅ terminado | Redes neuronales desde cero con numpy: del perceptrón a un MLP con backpropagation, optimizadores (SGD, momentum, Adam), parada temprana, softmax para dígitos 8×8 (97 %), modelos guardados en .npz, predicción de dígitos dibujados y comparación con scikit-learn. |
| 2026-11-16 | [biblioteca-api](2026-11-16-biblioteca-api/) | Java | ✅ terminado | API REST de una biblioteca en Java puro, sin frameworks: CRUD de libros, búsqueda con filtros, préstamos y estadísticas, JSON hecho a mano, persistencia en fichero, cliente de terminal y 67 tests. |
| 2026-11-14 | [clasificador-digitos](2026-11-14-clasificador-digitos/) | IA · Python (numpy, scikit-learn) | ✅ terminado | Clasificador de dígitos manuscritos con k-NN implementado a mano: validación cruzada, métricas por clase, comparación con scikit-learn y demo para clasificar dígitos dibujados en texto. |
| 2026-11-13 | [gestor-gastos-cli](2026-11-13-gestor-gastos-cli/) | Python | ✅ terminado | Gestor de gastos por terminal: añade, lista, borra y resume gastos por categoría con gráfico de barras, guardando en JSON. |
| 2026-11-12 | [generador-paletas](2026-11-12-generador-paletas/) | Web (HTML/CSS/JS) | ✅ terminado | Generador de paletas de color por armonías, con fijado de colores, copia al portapapeles y contraste WCAG. |
