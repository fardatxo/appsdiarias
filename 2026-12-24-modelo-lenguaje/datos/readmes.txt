Genera paletas de 5 colores a partir de armonías de la rueda de color (análoga, complementaria, tríada, tétrada y monocromática). Permite fijar colores para conservarlos entre generaciones, copiar el código hexadecimal con un clic y ver el contraste WCAG de cada color sobre blanco y sobre negro.
HTML, CSS y JavaScript puro, sin dependencias ni paso de build.
Abre en el navegador (doble clic). Pulsa Espacio o el botón Generar.
Para lanzar las pruebas de la lógica (requiere Node.js):
lógica pura (conversiones HSL/RGB/HEX, luminancia, contraste, generación de la paleta).
interfaz (eventos y pintado en el DOM).
pruebas con de Node.
Modelos de color: por qué HSL es cómodo para generar armonías (basta con sumar grados al tono) y cómo convertirlo a RGB y hexadecimal.
Accesibilidad: cálculo de la luminancia relativa y del ratio de contraste WCAG (4.5 para el nivel AA) para elegir un texto legible.
Separar lógica e interfaz: no toca el DOM, así que se puede probar con Node; además recibe el generador de azar como parámetro para que los tests sean deterministas.
Ámbito global de los: las funciones de un script clásico son globales para los siguientes, y volver a declararlas con en otro script provoca un error.
Gestor de gastos CLI
Pequeño gestor de gastos personales para la terminal. Guarda los gastos en un fichero JSON y permite añadirlos, listarlos (filtrando por mes o categoría), borrarlos y ver un resumen por categoría con un gráfico de barras en texto.
Python 3.10+ (solo biblioteca estándar:,,,, )
Los comandos tienen alias sin ñ:, y. Los datos se guardan en junto al script; con (antes del comando) se usa otro fichero.
Subcomandos con:, alias, y validadores propios con que lanzan.
Persistencia en JSON: leer y escribir una lista de diccionarios con y.
Agrupar y ordenar datos:, comprensiones de listas y con.
Formato de texto con f-strings: alineación, decimales y porcentajes para pintar tablas y barras.
Clasificador de dígitos manuscritos (0-9) con un modelo k-NN implementado a mano
con numpy. Le das una imagen de 88 píxeles y te dice qué número es. El proyecto recorre
el pipeline completo de un proyecto de IA: datos entrenamiento evaluación demo,
y compara el modelo propio con modelos ya hechos de scikit-learn.
Proyecto de 2 días (bloque de IA de la semana). El plan y los hitos están en PLAN.md.
Qué hace el modelo
k-NN (k vecinos más cercanos) es probablemente el modelo de IA más fácil de entender:
Entrenar" es simplemente memorizar todas las imágenes de ejemplo con su etiqueta.
Para clasificar una imagen nueva se calcula su distancia a todas las memorizadas
(cada imagen es un punto con 64 coordenadas, una por píxel; dos imágenes parecidas
Se cogen las k más cercanas y se hace una votación: gana el dígito más repetido.
es un hiperparámetro: no lo aprende el modelo, lo elegimos nosotros. Con
el modelo se fía de un único vecino (sensible al ruido); con un muy grande opinan
vecinos que ya no se parecen tanto.
Variante ponderada : cada vecino vota con peso, así que
un vecino casi idéntico cuenta más que uno que ha entrado entre los k por poco.
Dataset de scikit-learn: 1797 imágenes de 88 en escala de grises (no hay que
descargar nada). Se dividen en 75 % entrenamiento (1347) y 25 % test (450), de
forma estratificada y con semilla fija , así que los resultados son reproducibles.
El conjunto de test son imágenes que el modelo nunca ha visto: es la única forma
honesta de medir si ha aprendido a generalizar y no solo a recordar.
Todos los números de esta sección son reales: salen de ejecutar los comandos indicados.
Elegir k sin hacer trampa 
Si probamos muchos valores de y nos quedamos con el que mejor nota saca en el test,
el test deja de ser un examen "nunca visto". La solución es la validación cruzada: el
entrenamiento se parte en 5 trozos y, por turnos, cada uno hace de examen de un modelo
entrenado con los otros 4. La nota de cada es la media de los 5 exámenes, y el test
solo se mira al final.
La validación cruzada elige (empatado con ). En el test el mejor habría sido
pero por una sola imagen de diferencia (447 frente a 446 aciertos de 450): eso es
ruido, no una mejora real, y justo por eso no hay que elegir mirando el test. La
tendencia sí es clara en las dos curvas: con este dataset, cuantos más vecinos, peor.
Informe por clase (, k=3)
Exactitud en test: 99,11 % (446 de 450).
Qué significa cada métrica:
Exactitud (accuracy): porcentaje de imágenes de test bien clasificadas.
Precisión de un dígito: de todas las veces que el modelo dijo "es un 5", cuántas
lo era de verdad. Baja cuando el modelo "ve" ese dígito donde no lo hay.
Recall (exhaustividad): de todos los 5 que había, cuántos encontró. Baja cuando se
le escapan. El 5 es el dígito más difícil aquí: se le escapan 2 de 46.
F1: media armónica de precisión y recall; solo es alta si las dos lo son.
Soporte: cuántos ejemplos reales de ese dígito hay en el test.
Matriz de confusión: tabla "dígito real dígito predicho". La diagonal son los
aciertos; fuera de ella se ve qué se confunde con qué.
Los 4 errores, dibujados (un 1 tomado por 5, un 5 por 9, un 5 por 6 y un 8 por 1).
Mirarlos ayuda a entender el modelo: varios son dudosos hasta para una persona.
Comparación con scikit-learn (, k=3)
Mismos datos de entrenamiento y test para todos los modelos:
Un modelo tan simple como k-NN queda a una sola imagen del mejor (SVM). En imágenes
pequeñas y limpias, "parecerse a un ejemplo conocido" funciona muy bien.
La regresión logística es un modelo lineal (traza fronteras rectas entre clases) y
se queda claramente atrás: los dígitos no se separan del todo con rectas.
El comando también mide tiempos (varían según la máquina, por eso no están en la
tabla). El patrón sí se repite: k-NN "entrena" en 0 ms porque solo memoriza, pero es
el más lento prediciendo, porque compara cada imagen nueva con las 1347 guardadas. Los
demás modelos hacen lo contrario: trabajan al entrenar y predicen rápido.
El voto ponderado no cambia nada con k=3 en este test; con k=5 acierta 447 de 450
Demo: dibuja tu propio dígito
Crea un fichero de texto de 8 líneas 8 caracteres. o espacio es papel en blanco y
es tinta; para grises puedes usar números del (nada) al (máximo). En
hay cinco dibujos hechos a mano. Por ejemplo,:
También puedes sacar un dígito real del test a un fichero, retocarlo y ver cuándo
cambia de opinión el modelo:
Cómo funciona un modelo por dentro: k-NN no tiene magia; son distancias y una
votación. Implementarlo con numpy enseña además a vectorizar (calcular todas las
distancias con operaciones de matrices en vez de bucles).
Train/test y validación cruzada: por qué se evalúa con datos que el modelo no ha
visto, y por qué los hiperparámetros se eligen con validación y no con el test.
Métricas más allá de la exactitud: precisión, recall, F1 y matriz de confusión
dicen dónde falla el modelo, no solo cuánto.
Comparar modelos de forma justa: mismos datos, mismas métricas, semillas fijas; y
comprobar la implementación propia contra una de referencia (scikit-learn) en los tests.
Los modelos dependen de sus datos: mirar los errores uno a uno y probar con
dibujos propios enseña los límites del modelo mejor que cualquier número.
Terminado (3 días, del 16 al 18 de noviembre de 2026). Plan e hitos en PLAN.md.
API REST para gestionar los libros y préstamos de una biblioteca, con su cliente de
terminal, escrita en Java puro: sin Spring, sin Maven y sin ninguna librería externa.
El servidor HTTP es el del JDK, el JSON se procesa con una mini librería hecha a mano, los
datos se guardan en un fichero y el cliente usa el estándar.
La idea es ver qué hay "debajo" de un framework: rutas, códigos de estado, validación,
serialización, persistencia y cómo se consume una API desde otro programa.
Java 17 o superior (probado con Java 21): records, con flechas, pattern matching,
para el cliente y los tests de integración
Scripts bash con / (sin Maven ni Gradle) y un mini runner de tests propio
Hace falta un JDK 17 o superior .
La primera vez se crean tres libros de ejemplo. Los datos se guardan en.
Con el servidor arrancado, desde otra terminal:
Códigos de salida: todo bien, error de la API o de conexión (se muestra el código
HTTP y el mensaje), uso incorrecto (se detecta antes de llamar a la API).
La API con curl
Los filtros se pueden combinar y no distinguen mayúsculas ni tildes ( encuentra
Márquez"). Todos los errores tienen la forma y los 405 incluyen la
Un libro tiene, y (obligatorios), (entero entre 1000 y 2100),
(opcional) y (lo gestionan los préstamos; un no lo cambia). Un
Ejecuta 67 pruebas (todas pasan): la librería JSON, el modelo, el repositorio (búsqueda,
reglas de préstamo y persistencia en disco), pruebas de integración que arrancan el servidor
de verdad en un puerto libre y le hacen peticiones HTTP, y pruebas del cliente:
y el CLI completo ejecutado contra ese servidor, comprobando lo que imprime y su código de
salida. Se usa un reloj fijo para que las fechas (y los préstamos vencidos) sean
reproducibles. No hay JUnit: incluye un mini runner casero.
Cómo funciona una API REST por dentro. Rutas, métodos HTTP, códigos de estado (201
con, 204, 400, 404, 405 con, 409, 413) y un formato de error común,
sin que un framework lo esconda.
Serializar y parsear JSON a mano. Un parser descendente recursivo pequeño enseña qué
hace realmente Jackson o Gson, incluidos los escapes y los números.
Separar capas. Modelo (validación), repositorio (datos y reglas de negocio) y API
(HTTP); las excepciones de dominio se traducen a códigos HTTP en un único sitio
Consumir una API desde otro programa., codificar parámetros de URL
(tildes y espacios), convertir respuestas de error en excepciones con código y mensaje, y
distinguir "el servidor dijo que no" de "no hay servidor".
Tests que se pueden repetir. Puerto 0 para que el sistema elija uno libre, reloj fijo
 para controlar las fechas y un CLI que recibe y devuelve su código
de salida para poder probarlo sin abrir procesos.
Redes neuronales desde cero con numpy: del perceptrón de una sola neurona a una red
multicapa con backpropagation, sin PyTorch ni TensorFlow, para entender qué pasa por dentro.
Una herramienta de terminal  con la que se entrena, evalúa, compara, guarda y
usa una red neuronal implementada línea a línea con numpy:
Una sola neurona (perceptrón, regresión logística) y por qué no basta.
Red multicapa (MLP) con backpropagation escrito a mano y comprobado numéricamente.
Entrenar mejor: optimizadores SGD/momentum/Adam, inicialización de pesos,
validación con parada temprana y softmax para 10 clases (dígitos 88, 97.11 % en test).
Usar el modelo: guardarlo en un, cargarlo para predecir puntos nuevos o
dígitos dibujados en un fichero de texto, y compararlo con de scikit-learn.
Conceptos, día a día
Una sola neurona (día 1)
Perceptrón (Rosenblatt): calcula y predice 1 si. Solo aprende
cuando se equivoca: mueve la recta hacia el ejemplo mal clasificado.
Regresión logística: la misma neurona, pero con activación sigmoide
que da una probabilidad. Se entrena con descenso de gradiente
minimizando la entropía cruzada; su gradiente sale sorprendentemente simple:.
Opcionalmente con regularización L2 (penaliza pesos grandes).
Red multicapa con backpropagation (día 2)
Un MLP apila capas:.
Capa densa:. Sola sigue siendo lineal; apilar varias densas sin nada
en medio sigue dando una recta.
Activación no lineal (,, ) entre capas: es lo que permite
doblar la frontera. Cada neurona oculta aporta un "pliegue".
Backpropagation: la regla de la cadena aplicada de la salida hacia la entrada. Cada
capa guarda en el forward lo que necesita (su entrada o su ) y en el backward
salida (sigmoide + entropía cruzada):
Mini-lotes: en cada época se barajan los datos y se actualizan los pesos cada 32
ejemplos, en vez de una vez por época.
Comprobación de gradientes: se compara backprop con la derivada numérica
Si el error relativo es 1e-6, backprop está bien hecho.
(Con ReLU hay que evitar caer justo en, donde no tiene derivada.)
Entrenar mejor (día 3)
Optimizadores : cómo se usa el gradiente para mover los pesos.
SGD:. Avanza despacio por "valles" alargados.
Momentum:. Acumula inercia como una bola rodando:
acelera en la dirección buena y amortigua los zigzags.
Adam: media del gradiente (momentum) dividida por la raíz de la media de,
así cada peso tiene su propio tamaño de paso. Corrige el sesgo de esas medias, que
empiezan en 0 (por eso su primer paso mide justo ).
Inicialización de pesos: la desviación típica inicial decide si la señal sobrevive
al cruzar muchas capas. =, =
(pensada para tanh/sigmoide), = (para ReLU, que anula la mitad de
la señal) y = 0.01 (para ver qué pasa si se hace mal).
Validación y parada temprana: se aparta un 20-25 % de train (estratificado) que el
modelo no usa para aprender. Si la pérdida de validación lleva épocas sin
mejorar, se para y se restauran los pesos de la mejor época: es el momento en que
el modelo empieza a memorizar train en vez de generalizar.
Softmax multiclase: con k 2 clases la red tiene k salidas y las
convierte en probabilidades que suman 1. Se entrena con entropía cruzada categórica
y el gradiente de salida vuelve a ser: la
misma fórmula que sigmoide + entropía binaria.
Dataset: 1797 imágenes 88 de dígitos manuscritos (64 píxeles 10 clases).
Usar el modelo (día 4)
Guardar/cargar : un modelo entrenado es su "receta"
(arquitectura e hiperparámetros, guardados como JSON) + sus pesos, + la
estandarización de train (media y desviación). Todo va a un comprimido
(5 KB el de lunas, 21 KB el de dígitos) y se carga con, así
que abrir un modelo no puede ejecutar código.
Por qué guardar la estandarización: la red aprendió con datos centrados en 0 y
con desviación 1. Si al predecir se le pasan los píxeles 0-16 tal cual, recibe números
en otra escala y responde cualquier cosa. El preprocesado es parte del modelo.
Predecir con datos nuevos : puntos 2D en coordenadas originales o
dígitos dibujados en texto (8 líneas 8 caracteres, de claro a oscuro ).
Comparación con scikit-learn : misma arquitectura y optimizador en
si el nuestro estuviera mal, se notaría aquí.
Datasets 2D generados por código: (separable con una recta),,
y (no separables con una recta).
muestra exactitud en train/test, precisión, recall, F1, la matriz de confusión
y la frontera de decisión dibujada en ASCII. Con guarda en la
frontera y la curva de aprendizaje como PNG. Opciones del MLP: (neuronas por
capa, = sin capas ocultas),,,,,,
(,, ), (,,, ),
(fracción de train para validar), (parada temprana) y
(fichero ). Los modelos guardados van a, que no se sube al
repo (se regeneran en un par de segundos).
Exactitud en test (; 100 ejemplos de test por dataset, ruido 0.2,
semilla 42; MLP con tanh, 500 épocas, lotes de 32, tasa 0.1):
Qué significa: una neurona sola solo puede trazar una recta. En y
se queda en 50 % (tirar una moneda): no existe ninguna recta que los separe. Es la
limitación que Minsky y Papert señalaron en 1969. Con capas ocultas el MLP curva la
frontera y pasa a 99 %. En se queda en 94 % (97.7 % en train): con ruido 0.2 las
dos lunas se solapan y parte de esos fallos son puntos "del otro lado".
¿Cuántas neuronas hacen falta? (, círculos, una capa oculta):
Con 3 neuronas ya hay tres "rectas" que, combinadas, encierran el círculo interior (un
triángulo). Más neuronas apenas mejoran: el problema no necesita más capacidad.
Comprobación de gradientes : error relativo máximo entre
1e-12 y 3e-8 para las tres activaciones y redes de 0 a 3 capas ocultas backprop correcto.
(lunas, MLP tanh, 100 épocas):
Momentum y Adam llegan en 10 épocas a una pérdida que SGD no alcanza hasta la época 35 (la de momentum) o la 46 (la de Adam). Pero
fíjate en la última columna: menos pérdida en train no es más exactitud en test. Con
ruido 0.2 las lunas se solapan y los optimizadores rápidos empiezan a ajustarse a ese
ruido. Por eso hace falta un conjunto de validación.
(8 capas ocultas de 32, círculos, 30
épocas de SGD). Desviación típica de las activaciones en la capa 1, la del medio y la
última, antes de entrenar:
Con ReLU, es la única que mantiene la señal estable capa tras capa, y es la que más
aprende. Con pesos diminutos la señal (y con ella el gradiente) se apaga y la red se
queda en, que es lo que pierde quien responde siempre "50 %".
Dígitos 88 con softmax (día 3)
(MLP, ReLU, inicialización He, 2410 parámetros,
20 % de train para validación, paciencia 15). Test = 450 imágenes:
Sin parada temprana (200 épocas, Adam) la exactitud baja a 96.89 % y la pérdida en test
sube de 0.276 a 0.299: el modelo sigue bajando la pérdida de train pero ya no aprende
nada útil. Añadiendo L2  se llega a 97.11 % con pérdida en
test de 0.161: la regularización evita que se vuelva demasiado seguro de sus fallos.
Los dígitos que más confunde son el 2 (93 %) y algunos 1 que toma por 8.
Algunos fallos (real predicho):
Predecir con el modelo guardado (día 4)
(MLP de lunas con Adam y parada temprana, 95 % en test):
El punto cae entre las dos lunas y el modelo lo nota: 27 % en vez de 0 % o 100 %.
Resultados con los dibujos de: 7 (96.7 %), 1
(95.5 %), 0 (98.4 %)... y 3 (99.3 %). Ese 7
dibujado sin la barra del medio y con un trazo muy grueso arriba no se parece a los 7 del
dataset (casi todos llevan barra) y la red, además de fallar, lo hace muy segura.
Es la lección más importante del día: un modelo solo sabe de los datos que ha visto, y
su "confianza" no avisa cuando le llega algo distinto (cambio de distribución).
Comparación con scikit-learn (día 4)
(Adam, tasa 0.01, lotes de 32, 200 épocas; en dígitos ambos
con 20 % de validación y paciencia 15):
Diferencias de 1 punto (1 de 100 puntos de test, o 3 de 450 dígitos), que vienen de la
inicialización aleatoria, el orden de los mini-lotes y que la parada temprana de
scikit-learn vigila la exactitud y la nuestra la pérdida. En tiempo también van a la par
(0.2-0.5 s por modelo): con redes tan pequeñas numpy basta y sobra.
Qué aprende cada neurona oculta (día 4)
guarda también los pesos de entrada de las 32
neuronas ocultas, cada uno como una imagen 88 (rojo = ese píxel activa la neurona,
azul = la apaga). No salen "plantillas" de dígitos limpias: cada neurona mira una mezcla
de zonas y trazos, y es la combinación de todas en la capa de salida la que decide.
Exactitud: % de aciertos.
Precisión: de los que el modelo dice "clase 1", cuántos lo son.
Recall: de los que son "clase 1", cuántos encuentra.
F1: media armónica de precisión y recall.
Entropía cruzada (log-loss): la pérdida que se minimiza; castiga mucho estar
muy seguro y equivocarse. En multiclase es de media.
Matriz de confusión 1010: fila = dígito real, columna = dígito predicho; lo que
queda fuera de la diagonal son las confusiones.
Por qué hacen falta capas ocultas: una neurona solo traza rectas (50 % en XOR y
círculos); con una capa oculta no lineal la frontera se curva (99 %).
Backpropagation es la regla de la cadena: cada capa recibe y devuelve
y se puede (y se debe) comprobar con diferencias finitas.
Entrenar bien importa tanto como la arquitectura: optimizador (Adam/momentum),
inicialización acorde a la activación (He para ReLU) y parada temprana con un
conjunto de validación para no sobreajustar.
Softmax + entropía cruzada generalizan la regresión logística a k clases con el
Un modelo es pesos + preprocesado, y su confianza no garantiza nada fuera de la
distribución de entrenamiento (el 7 sin barra que la red ve como un 3 al 99 %).
App web progresiva (PWA) para iPhone: haz una foto a tu plato y la IA (Claude) calcula calorías y macros. Incluye plan de déficit calórico, registro de peso con tendencia y diario de comidas. Diseño inspirado en iOS.
Escáner IA: foto o descripción ingredientes, gramos, kcal, proteína, carbohidratos, grasa, fibra y azúcar; gramos y ración editables.
Plan de peso: Mifflin-St Jeor + nivel de actividad gasto diario (TDEE); déficit según ritmo (0,251 kg/semana), mínimo seguro de calorías, macros y fecha estimada de objetivo. Se recalcula con cada pesaje.
Resumen: anillo de calorías, anillos de macros, peso con tendencia, déficit de 7 días y agua.
Diario por días y comidas, Peso con gráfica de tendencia (media exponencial), IMC y ritmo real.
Offline (service worker), datos en el dispositivo (IndexedDB) y copia de seguridad JSON.
Abre la URL en Safari.
Compartir Añadir a pantalla de inicio.
En Perfil Clave de API, pega una clave de console.anthropic.com.
un solo archivo organizado en módulos:,, (cálculo nutricional puro), (IndexedDB), (API de Anthropic),,, (router y eventos).
caché del app shell instalación PWA.
Tablero Kanban en PHP
Aplicación web para organizar tareas en tableros Kanban (estilo Trello), escrita en
PHP puro + SQLite, sin frameworks ni dependencias externas. Está pensada para ver por
dentro las piezas que normalmente esconde un framework: controlador frontal, router,
plantillas, PDO, transacciones, CSRF, respuestas JSON
Tableros: crear, listar (con el número de tarjetas) y borrar. Cada tablero nuevo trae
las columnas Por hacer, En curso y Hecho.
Tarjetas con título, descripción, etiqueta de color (Urgente, Importante, En espera,
Fácil, Idea, Bug) y fecha límite. Las vencidas se marcan en rojo y las que vencen hoy
en naranja. Se pueden editar y borrar.
Mover tarjetas entre columnas y reordenarlas con los botones (funcionan sin
JavaScript) o arrastrando y soltando.
Columnas: añadir, renombrar, mover y borrar desde su menú (mínimo 1, máximo 10).
Búsqueda y filtros: texto (sin distinguir mayúsculas ni tildes: camion encuentra
Contratar camión), etiqueta y estado de la fecha (vencidas, vencen hoy, con/sin fecha).
Los filtros viven en la URL, así que se pueden guardar como marcador.
Estadísticas del tablero: progreso (% de tarjetas en la última columna), tarjetas por
columna y por etiqueta, vencidas y próximas fechas límite.
Exportar a CSV (se abre en Excel/LibreOffice) o JSON. Si hay filtros activos,
se exporta solo lo filtrado.
API JSON de solo lectura para usar los datos desde otros programas.
Validación con mensajes por campo, avisos tras cada acción, páginas de error 404/405/419,
protección CSRF, escapado de todo el texto, modo oscuro automático y diseño para móvil.
Necesitas PHP 8.1+ con la extensión (viene activada en casi todas las
La base de datos se crea sola en. Para usar otra ruta:
Los errores también llegan en JSON: con
31 tests con un mini runner propio (sin PHPUnit). Cada test usa SQLite en memoria:
repositorios, router, movimientos de tarjetas (las posiciones quedan siempre 0, 1, 2 sin
huecos), columnas, fechas, migración de una base antigua, filtros, estadísticas, CSV (comas,
comillas, saltos de línea y fórmulas peligrosas), API y la app completa simulando peticiones.
Controlador frontal + router: un único recibe todas las peticiones y el
router decide qué función ejecutar según el método y la URL . Las
respuestas son objetos , así la app se puede probar sin servidor.
SQL seguro y consistente: consultas preparadas contra la inyección SQL, claves
foráneas con borrado en cascada y transacciones para operaciones "todo o nada"
(crear un tablero con sus columnas, mover una tarjeta cerrando y abriendo huecos).
Seguridad web básica: escapado de salida con (XSS), token CSRF en
cada formulario, patrón POST/Redirect/GET con y CSV sin inyección de fórmulas
(una celda que empieza por se exporta como ).
Mejora progresiva y APIs: todo funciona con formularios HTML normales; JavaScript solo
añade el arrastrar y soltar. La misma lógica sirve HTML, descargas y una API JSON, y el
estado de los filtros vive en la URL , no en la sesión.
Código testeable: separar repositorios (SQL), clases puras (,,
y vistas permite probar cada pieza con datos de ejemplo y una BD en memoria.
Detector de SMS de spam en español construido desde cero: preprocesado de texto,
bolsa de palabras, n-gramas, TF-IDF, Naive Bayes y regresión logística escritos a mano
con numpy (y comprobados contra scikit-learn). El mismo pipeline se reutiliza después
para análisis de sentimiento de reseñas, los modelos se guardan en JSON y hay
una demo web que explica cada predicción palabra a palabra. Es el proyecto de IA de
la semana (jueves a domingo); el plan día a día está en PLAN.md.
Requisitos: Python 3.10+ y numpy, scikit-learn (solo para comparar), matplotlib y pytest.
La demo web usa solo la librería estándar , sin frameworks ni nada que
genera 1200 SMS (720 ham y 480 spam) a partir de plantillas con huecos
(nombres, sitios, premios, marcas, enlaces, teléfonos). Para que no sea un problema
de juguete incluye casos difíciles (spam que parece una conversación, como el
timo de "hola mamá, este es mi número nuevo", y mensajes normales que hablan de
ofertas o premios), erratas aleatorias y un 3 % de etiquetas invertidas, que
imitan los errores de etiquetado de los datasets reales. Todo con semilla fija.
2. Del texto a números
Normalizar : minúsculas, sin tildes (conservando la ñ), y las
cosas que cambian mucho pero significan lo mismo se sustituyen por tokens especiales:
Así "500" y "20 euros" cuentan como la misma pista.
Tokenizar: separar en palabras, guardar las exclamaciones como y quitar las
palabras vacías (de, la, que, el), que salen en todos los mensajes y no ayudan.
Bolsa de palabras : cada mensaje se convierte en un vector
con el número de veces que aparece cada palabra del vocabulario. El vocabulario se
aprende solo con train, para no hacer trampas con el test.
3. Naive Bayes multinomial
aplica el teorema de Bayes:
P(spam mensaje) P(spam) Π P(palabra spam)recuento.
Es naive porque supone que las palabras son independientes entre sí (falso, pero
funciona). P(palabra clase) se calcula contando, con suavizado de Laplace 
para que una palabra no vista no deje la probabilidad a 0, y todo se hace con
logaritmos para no perder precisión al multiplicar números muy pequeños. Un test
comprueba que da exactamente las mismas probabilidades que de scikit-learn.
4. Mejores características (día 2)
amplía la bolsa de palabras:
N-gramas de palabras : además de cada palabra, cada pareja
de palabras seguidas ("premio gratis"). Recupera algo del orden que la bolsa pierde.
En la salida se muestran con .
N-gramas de caracteres : cada palabra se trocea en
pedazos de 2 a 4 letras con un espacio en los bordes (,,,
Una errata como "gratiss" cambia la palabra entera, pero comparte más del
70 % de sus trozos con "gratis", así que el modelo la sigue reconociendo.
TF-IDF: en vez del recuento bruto, cada término pesa
con (que algo salga 5 veces no es 5 veces más
señal) e (los términos que salen en casi todos los
mensajes valen poco; los raros, mucho). Al final cada mensaje se normaliza a longitud 1
para que los largos no dominen. Un test comprueba que la matriz es idéntica a la de
5. Regresión logística con descenso de gradiente (día 2)
Naive Bayes cuenta; la regresión logística aprende un peso por
término:. Los pesos se ajustan minimizando la
entropía cruzada (castiga estar muy seguro y equivocarse) más una penalización
L2 que evita pesos enormes (sobreajuste). El gradiente es
y se baja por él con momento de Nesterov; el tamaño del paso
se calcula solo a partir de la curvatura máxima del problema , así no hay que
afinarlo a mano. Un test compara el gradiente con diferencias finitas y otro comprueba
que las probabilidades coinciden con de scikit-learn (diferencia
máxima 1.3e-6, 100 % de predicciones iguales).
6. Validación cruzada y búsqueda de hiperparámetros (día 3)
Con 300 mensajes de test, dos aciertos más o menos mueven la F1
casi un punto: una sola división train/test es una medida con mucho ruido. La
validación cruzada k-fold parte el train en k trozos (pliegues) con la misma
proporción de spam (estratificados), entrena k veces dejando fuera uno distinto y
valida con él. Sale una media y una desviación, y cada mensaje del train recibe una
P(spam) de un modelo que no lo vio (probabilidades fuera de pliegue).
Con eso se eligen (Bayes) y (logística) sin mirar el test: si se eligieran
con el test, el test dejaría de ser "datos nuevos" y la nota saldría inflada. A
igualdad de F1 se elige el modelo más sencillo (más suavizado / más regularización).
7. Curvas ROC y precisión-recall, y el umbral (día 3)
El modelo no dice "spam/ham": dice P(spam), y el 0.5 es solo un umbral por defecto.
Ordenando los mensajes por puntuación y bajando el umbral poco a poco se obtienen:
Curva ROC: tasa de falsos positivos (ham marcado como spam) frente a recall. Su
área, el AUC, es la probabilidad de que un spam al azar puntúe más que un ham al
azar (0.5 = moneda al aire, 1 = orden perfecto). Mide lo bien que el modelo ordena,
sin depender del umbral.
Curva precisión-recall y su área, la precisión media (AP). Con clases
desequilibradas es más sincera que la ROC: la ROC divide los falsos positivos entre
todos los ham, y unos pocos casi no se notan.
Las dos se calculan en una sola pasada (ordenar + sumas acumuladas) y los tests
comprueban que dan exactamente lo mismo que, y
El umbral se elige también con las probabilidades de validación: o el que maximiza
la F1, o el que consigue más recall con una precisión mínima ("prefiero que se cuele
algo de spam a perder un mensaje bueno"). Después se comprueba una sola vez en test.
8. Explicar una predicción (día 3)
Los dos modelos son lineales en los log-odds
: en la logística,; en Naive Bayes,
Cada sumando es la
contribución exacta de un término, así que la explicación no es una aproximación:
sumando las barras y aplicando la sigmoide sale la P(spam) del modelo (hay un test
que lo comprueba). En el modelo de n-gramas de caracteres los trozos se reparten
entre las palabras donde aparecen para poder leerlo por palabras.
El modelo ha aprendido el timo de "hola mamá": "nuevo", "móvil" y "roto" pesan mucho
más que "mamá" (que por sí sola apunta a ham). Con el modelo de caracteres, "Has
ganadoo un premiio graatis" sigue siendo spam (P = 0.66) aunque ninguna de esas
palabras exista en el vocabulario: sus trozos sí.
9. Guardar y cargar el modelo en JSON (día 4)
Entrenar es lo caro; predecir, un producto escalar. Por eso se
entrena una vez  y se guarda lo que se ha aprendido: el
vocabulario en el orden de las columnas, los si es TF-IDF y los parámetros del
modelo ( y en Naive Bayes;, y en la
logística). Se usa JSON y no porque se puede abrir y leer, y porque cargar un
pickle ajeno puede ejecutar código. Python escribe cada con todos sus dígitos, así
que el modelo cargado da exactamente las mismas probabilidades (hay un test para cada
combinación representación modelo con, no con "aproximadamente").
tarda 0.1 s en vez de reentrenar. Los ficheros (, 48 KB el
de spam y 9 KB el de reseñas) no se suben al repo: se crean solos la primera vez.
En los metadatos se guardan las métricas medidas en un 25 % de test antes de
reentrenar con todos los datos: así el JSON lleva una nota honesta de lo que se puede
10. Segundo caso de uso: análisis de sentimiento (día 4)
genera 1000 reseñas (restaurantes, productos y películas) con
etiqueta positivo/negativo y un 2 % de ruido. Nada del pipeline cambia: solo los datos
y el nombre de las clases. El problema nuevo son las negaciones: "lo recomiendo" y
no lo recomiendo" comparten casi todas las palabras, y el "no" sale también en reseñas
buenas ("no está nada mal", "no tengo ninguna queja"). Para una bolsa de palabras son
casi el mismo mensaje.
La solución clásica (Das Chen, 2001) está en: después de
un negador (,,, ) las 3 palabras siguientes, hasta un signo de
puntuación o un "pero", llevan el prefijo. Así "no me gustó",, y
y son términos distintos con pesos opuestos. Se usa con
11. Demo web (día 4)
Un servidor con de la librería estándar
carga los dos modelos al arrancar y expone ("tarea", "texto",
La página (HTML + JS sin dependencias) tiene una pestaña para SMS y otra para reseñas,
ejemplos con un clic, un deslizador para el umbral y las barras de la explicación. Valida
la entrada (texto vacío, demasiado largo, JSON roto, umbral fuera de rango error 400).
900 mensajes de train, 300 de test, vocabulario de 804 palabras,:
Matriz de confusión en test: de 180 mensajes normales, 3 acaban marcados como spam
(falsos positivos); de 120 spam, se escapan 10 (falsos negativos).
Qué significan: la precisión dice cuántos de los mensajes marcados como spam lo
eran de verdad (lo importante para no perder mensajes buenos); el recall, cuánto spam
real se caza; F1 resume las dos. Al revisar los errores se ve que varios son justo las
etiquetas invertidas a propósito (p. ej. "Envía GANAR al 6803" etiquetado como ham):
el modelo acierta y es la etiqueta la que está mal. Ningún modelo puede llegar al 100 %
con datos ruidosos, y eso es normal.
Resultados (día 2): representación modelo
mismo train/test,,. La última
columna es la F1 en el mismo test con 3 erratas extra por mensaje:
En el test limpio casi todos empatan en F1 = 0.944. No es casualidad: los 13 errores
que quedan son sobre todo las etiquetas invertidas a propósito y spam disfrazado
de conversación. Hay un "techo" puesto por el ruido de los datos, y cambiar de modelo
no lo rompe. Lección: antes de complicar el modelo, mira los errores.
La diferencia aparece con erratas: la regresión logística sobre recuentos brutos es
la que más cae (0.944 0.893), porque confía mucho en unas pocas palabras exactas; con
TF-IDF o con n-gramas de caracteres aguanta casi sin perder nada. Naive Bayes de
caracteres no pierde nada con las erratas, pero de partida es algo peor (se le escapa
Más términos no es gratis: los n-gramas de caracteres multiplican por 5 el vocabulario
y el tiempo de entrenamiento de la logística (4 s frente a 1 s).
Resultados (día 3): validación cruzada, curvas y umbral
Búsqueda de hiperparámetros (, 5 pliegues sobre los 900
mensajes de train, F1 media desviación):
La desviación entre pliegues (0.018) es mayor que casi todas las diferencias entre
valores: Naive Bayes da prácticamente igual con cualquier entre 0.1 y 3. En la
logística sí se ve la forma típica de la curva de validación: con muy grande (poca
regularización) la F1 baja a 0.935 porque el modelo empieza a memorizar el train. Que
en test C = 1 saque 0.935 frente al 0.944 de C = 10 entra dentro de ese ruido (son 2
mensajes de 120 spam).
Ajuste del umbral (logística TF-IDF, elegido con validación y medido en test):
La precisión se atasca en 0.97 por mucho que se suba el umbral. Si se exige
0.99 , el umbral sube a 0.99 y el recall cae al 1 %: el
programa avisa. El motivo son las etiquetas invertidas a propósito: hay mensajes
que son spam clarísimo pero están etiquetados como ham, y el modelo (con razón) les
da P(spam) 1. Esos "falsos positivos" no se pueden quitar con ningún umbral.
En datos reales pasa lo mismo: el ruido de las etiquetas pone un techo.
El umbral óptimo en validación (0.706) no mejora el test respecto a 0.5: con tan
pocos datos, la diferencia entre ambos es de 3 mensajes. Bajar el umbral a 0.3 caza
más spam (9 FN en vez de 10) a costa de 2 mensajes buenos más en la carpeta de spam:
qué conviene depende de qué error le molesta más al usuario.
Los tres modelos tienen AUC 0.96-0.97: ordenan los mensajes casi igual de bien.
Las diferencias de F1 del día 2 eran sobre todo de dónde caía el umbral.
Resultados (día 4): análisis de sentimiento
750 reseñas de train y 250 de test (171 con alguna
negación). pares = acierto en 16 frases escritas a mano en parejas opuestas (Lo
recomiendo / No lo recomiendo, La pantalla es horrible / La pantalla no es
horrible), que no salen del generador:
Marcar las negaciones lleva a Naive Bayes de 0.876 a 0.988 de exactitud y de
acertar 9 de 16 pares (casi como tirar una moneda) a 16 de 16. Los términos que más
pesa son justo los nuevos: (4.2), (3.9),
La logística sin negaciones ya llega a 0.97 en el test generado (aprende pesos para
combinaciones de palabras que el generador repite), pero falla en los pares escritos a
mano (0.69): una buena nota en datos parecidos a los de entrenamiento no garantiza
que el modelo haya entendido la regla. Por eso conviene probar con ejemplos hechos a
propósito, además del test.
Los bigramas recuperan parte del efecto ("no recomiendo" como pareja), pero con 8 veces
más términos y peor que el truco de las negaciones.
Limitación honesta: el vocabulario es el del generador. "La historia no es mala"
sale positiva por "todo lo contrario", pero no existe en el entrenamiento y
no cuenta (la explicación lo avisa: "Sin peso"). Con reseñas reales y más variadas
esto mejora; con un vocabulario fijo, ningún modelo de bolsa de palabras puede
saber qué significa una palabra que nunca ha visto.
Modelos guardados (, métricas en un test del 25 % apartado
antes de reentrenar con todo):
El texto hay que convertirlo en números, y esa decisión pesa tanto como el modelo:
normalizar, tokenizar, bolsa de palabras, n-gramas de palabras y de caracteres, TF-IDF
y marcar negaciones. Las representaciones resolvieron más problemas (erratas,
negaciones) que cambiar de modelo.
Dos formas de clasificar: Naive Bayes cuenta (probabilidades con suavizado de
Laplace y logaritmos) y la regresión logística aprende pesos minimizando la
entropía cruzada con descenso de gradiente y regularización L2. Ambos son lineales en
los log-odds, y por eso cada predicción se puede explicar exactamente término a
Evaluar bien es la mitad del trabajo: train/test sin mirar el test, validación
cruzada para elegir hiperparámetros, precisión/recall/F1, curvas ROC y PR con su área,
y elegir el umbral según qué error duele más. El ruido de las etiquetas pone un
techo que ningún modelo rompe.
Comprobar contra una referencia: cada pieza hecha a mano (TF-IDF, Naive Bayes,
logística, AUC, AP) se verifica contra scikit-learn con tests, y el gradiente contra
De experimento a aplicación: separar vectorizador y modelo permite reutilizar el
pipeline en otro problema, guardar lo aprendido en un formato legible (JSON) y
servirlo detrás de una pequeña API HTTP con validación de entrada.
Juego de bloques que caen hecho con HTML, CSS y JavaScript puro (sin frameworks ni
build). Mueve y gira las piezas para completar líneas horizontales: cada línea completa
desaparece y suma puntos; cada 10 líneas subes de nivel y las piezas caen más rápido.
Incluye pieza fantasma, reserva, lock delay, combos, pausa, controles táctiles, menú con
ajustes, tabla de récords guardada en el navegador, efectos de sonido sintetizados y
estadísticas al final de cada partida.
HTML5 + 2D para el tablero y las miniaturas
CSS plano (tema oscuro, diseño adaptable a móvil)
JavaScript ES2020 en scripts clásicos (funciona abriendo el fichero con )
para el bucle del juego
Web Audio API para los efectos de sonido (sin ficheros de audio)
para récords y ajustes
Tests con el runner integrado de Node , sin dependencias
Abre en el navegador (doble clic vale, no hace falta servidor). En el menú:
Jugar: empieza una partida con los ajustes guardados.
Récords: las 10 mejores puntuaciones (nombre, puntos, líneas y nivel).
Ajustes: nivel inicial (1-15), pieza fantasma, sonido y volumen.
En el móvil aparecen botones táctiles debajo del tablero (se pueden mantener pulsados).
Mantener repite el movimiento. La silueta transparente del fondo es la
pieza fantasma: muestra dónde caerá la pieza.
Líneas de golpe: 1 100, 2 300, 3 500, 4 800 (multiplicado por el nivel).
Combo: +50 combo nivel si haces líneas con piezas seguidas.
Tablero limpio: +2000 nivel si no queda ningún bloque.
Si empiezas en un nivel alto, no bajas de ese nivel aunque lleves pocas líneas.
Al terminar se muestran las estadísticas (tiempo, piezas, piezas por minuto, "cuatros",
eficiencia = % de líneas hechas de 4 en 4, mejor combo) y, si entras en el top 10, se pide
45 tests que prueban sin navegador el motor (rotaciones, bolsa de 7, colisiones, líneas,
puntuación, gravedad, niveles, fin de partida, fantasma, reserva, lock delay, combos,
tablero limpio, nivel inicial y estadísticas), la repetición de teclas, los récords y
ajustes (con un almacén falso en lugar de, incluidos datos corruptos y un
almacén que lanza errores) y la definición de los sonidos.
Además, el juego se ha probado en Chromium con Playwright: navegar por el menú, guardar
ajustes, jugar, pausar, perder, apuntar un récord y verlo en la tabla, en escritorio y móvil.
Separar lógica y vista:, y no tocan el DOM, así
que se prueban con Node en milisegundos. La interfaz solo lee el estado y lo pinta.
Inyección de dependencias: recibe el almacén como parámetro. En el
navegador es; en los tests, un objeto falso. Y todo acceso va en
porque puede no existir o fallar (modo privado, cuota llena).
Máquina de estados:,,, y. Cada tecla o botón
solo hace algo en los estados donde tiene sentido (por ejemplo, el teclado no se captura
mientras escribes tu nombre).
Bucle con tiempo real: mide los ms transcurridos y el motor
aplica gravedad y lock delay según ese tiempo, no según los fotogramas.
Sonido sin ficheros: con Web Audio un efecto es solo una lista de notas (frecuencia,
inicio, duración, forma de onda) más una envolvente de volumen; el contexto de audio se
crea tras un clic porque los navegadores bloquean el sonido automático.
Día 1: rotaciones como matrices , bolsa de 7 con un
generador con semilla (mulberry32) y barajado Fisher-Yates, gravedad por niveles.
Día 2: lock delay de 500 ms con 15 reinicios máximos, DAS en un módulo puro, eventos
del motor  para animar el borrado de líneas, pointer events para los
Día 3: pantallas de menú, récords y ajustes, estadísticas, sonido y cierre.
Aprendizaje por refuerzo desde cero en Python: un agente aprende a salir de laberintos
probando y equivocándose, sin que nadie le diga el camino. Todo implementado a mano
con numpy: entorno tipo Gym, Q-learning, SARSA, Expected SARSA y Double Q-learning,
cuatro estrategias de exploración, experimentos con varias semillas, la solución exacta
por programación dinámica (iteración de valores y de política) para medir cuánto se
acercan los agentes al óptimo, un mundo con llave y puerta donde el estado no es
solo la posición, y una demo web para dibujar mapas y ver al agente moverse.
CLI con 7 subcomandos: ver mapas, entrenar, jugar (animación
en la terminal), comparar agentes, solución óptima, barridos de hiperparámetros y el
experimento del sesgo de sobreestimación. Guarda gráficas PNG en.
demo en el navegador: editas el mapa con el ratón,
eliges algoritmo e hiperparámetros, entrenas y reproduces el episodio paso a paso con
el valor de cada casilla y la mejor acción dibujados encima.
108 tests con pytest.
La idea en 1 minuto
En los proyectos anteriores (dígitos, spam) el modelo aprendía de ejemplos con la
respuesta correcta. Aquí no hay respuestas: hay un agente dentro de un entorno.
El agente ve su estado (en qué casilla está) y elige una acción .
El entorno le devuelve el nuevo estado y una recompensa:
1 por cada paso (para que tenga prisa), +20 al llegar a la meta, 20 si cae en
una trampa. Los muros no se atraviesan.
El objetivo es maximizar la recompensa total del episodio, no la del siguiente paso.
El agente guarda una tabla = "cuánta recompensa futura espero si
hago esta acción aquí y luego juego bien". Empieza toda a 0 y, tras cada paso
se corrige con la ecuación de Bellman:
α (alfa), tasa de aprendizaje: cuánto se corrige cada vez (0.5 por defecto).
γ (gamma), descuento: cuánto valen las recompensas lejanas (0.95).
ε (epsilon), exploración: con probabilidad ε hace algo al azar para descubrir
caminos nuevos; si no, hace la mejor acción según Q. Empieza en 1 (todo al azar) y
se multiplica por 0.99 en cada episodio hasta un mínimo de 0.05. Es el equilibrio
La recompensa de la meta se va "propagando hacia atrás" episodio a episodio: primero
aprende que la casilla de al lado de la meta es buena, luego la de al lado de esa
Eso es lo que se ve en el mapa de valores.
SARSA y Expected SARSA (día 2)
Los tres agentes usan la misma corrección; solo
cambia qué futuro ponen en el objetivo:
Off-policy (Q-learning): aprende el valor de jugar perfecto aunque él mismo
explore. Su política final es la óptima pero mientras aprende no tiene en cuenta
que a veces dará un paso al azar.
On-policy (SARSA): aprende el valor de su propia forma de jugar, despistes
incluidos. Si cerca del borde un despiste sale caro, esas casillas valen menos y
se aleja. El nombre viene de la tupla que usa: (S, A, R, S', A').
Expected SARSA: igual que SARSA pero en vez de una a' al azar promedia sobre
todas con sus probabilidades. Mismo resultado con menos ruido (varianza).
Truco de implementación: SARSA elige a' dentro de y la deja reservada,
así la siguiente llamada a ejecuta justo esa acción.
Programación dinámica: la solución "de libro" (día 3)
Q-learning y SARSA son model-free: no saben cómo funciona el mundo, solo ven
al jugar. Pero nuestra cuadrícula la hemos escrito nosotros, así que
podemos dar el modelo completo: y la recompensa de cada transición
(con suelo resbaladizo: la acción elegida con y cada perpendicular con
Con el modelo se calcula la solución óptima exacta sin jugar ni un episodio:
Iteración de valores: repetir la ecuación de optimalidad de Bellman en todas las
casillas hasta que V deje de cambiar (menos de 1e-8):
Cada barrido es una contracción (el error se multiplica como mucho por γ), por eso
en la gráfica el error baja en línea recta en escala logarítmica.
Iteración de política: empezar con una política cualquiera (todo "arriba") y
alternar evaluar (calcular su V exacta resolviendo el sistema lineal
con ) y mejorar (en cada casilla elegir
la acción con mejor Q según esa V). Cuando ninguna casilla cambia, es óptima.
Las dos llegan a la misma Q (diferencia 1e-7, comprobado en los tests). Con Q
como "regla" se mide lo bien que ha aprendido un agente:
acierto: % de casillas donde su mejor acción es una de las óptimas (puede haber
empates: varios caminos igual de cortos).
acierto en su camino: lo mismo solo en las casillas por las que pasa de verdad.
error Q Q: error absoluto medio de toda la tabla.
Llave y puerta: qué es un "estado" (día 4)
Mapa: la meta está encerrada tras una puerta que solo se abre si antes has
pisado la llave, que está en un rincón apartado.
En la casilla de debajo de la llave hay que ir hacia arriba si no la llevas y
hacia abajo si ya la llevas. Si el estado fuera solo la posición, esas dos
situaciones serían el mismo estado y la tabla Q no podría guardar dos respuestas
distintas. Por eso en el estado es
y la tabla Q tiene dos capas (90 filas en vez de 45). Es la propiedad de Markov:
el estado tiene que contener todo lo que importa para decidir. El envoltorio
le esconde la llave al agente para comprobarlo .
Para que todo lo anterior (programación dinámica, BFS, demo) funcione igual con este
mundo, el entorno tiene un método con la dinámica sin
azar;, el modelo y la búsqueda en anchura usan ese método, y el
BFS busca sobre estados (pasar dos veces por la misma casilla, antes y después de
coger la llave, no es repetir).
Double Q-learning y el sesgo de sobreestimación (día 4)
El de Q-learning tiene trampa: si las estimaciones tienen ruido, el
máximo de varias estimaciones ruidosas sale más alto que el verdadero máximo (si
tiras 8 dados y te quedas con el mayor, sale de media 5.4, no 3.5). Ese exceso se
propaga hacia atrás y el agente cree que las cosas valen más de lo que valen.
Double Q-learning (van Hasselt, 2010) usa dos tablas, QA y QB. En cada paso se
actualiza una de las dos al azar: esa tabla elige la mejor acción y la otra la
Como el ruido de una tabla no coincide con el de la otra, el valor deja de estar
inflado. Para actuar se usa la media de las dos.
El ejemplo clásico (Sutton y Barto, ej. 6.7) está en: desde A se
puede terminar con 0 (derecha) o ir a B (izquierda), donde cualquiera de sus 8 acciones
da una recompensa aleatoria de media 0.1. Lo correcto es no ir nunca a B.
Elige un mapa de ejemplo o dibuja el tuyo con la paleta (hasta 1515), con muros,
trampas, llave y puerta.
Elige algoritmo, episodios, α, γ, probabilidad de resbalar y semilla, y pulsa
Entrenar (el entrenamiento lo hace Python en el servidor; la página solo dibuja).
Cada casilla se colorea con su valor V(s) y lleva la flecha de su mejor acción. En el
mapa de la llave se ve la capa que corresponde en cada momento: al coger la llave,
todas las flechas cambian de sentido.
Reproduce el episodio con o paso a paso, con la acción y la recompensa de cada
paso, y la curva de aprendizaje debajo.
Usa solo de la librería estándar. API: y
los mapas y parámetros se validan y los
errores vuelven como 400 con un mensaje en español.
acepta las mismas más, (listas separadas por
comas) y (cuántas repeticiones; por defecto 10, empezando en ).
(sigue entrenando desde esa tabla); anima sin
entrenar. El JSON lleva la tabla Q, el mapa y los hiperparámetros; si se intenta cargar
en otro mapa da un error claro. muestra además la comparación con el óptimo.
acepta, y (ejemplo A/B) y
(0.2 por defecto), y (parte del mapa).
Resultados reales (día 1)
500 episodios de entrenamiento, semilla 42, evaluación con 200 episodios sin
explorar (el agente hace siempre su mejor acción):
En los tres mapas el agente encuentra el camino óptimo (igual de largo que el que
calcula una búsqueda en anchura conociendo el mapa), y entrena en menos de 0.2 s.
Detalle curioso: en el mapa de trampas, durante los últimos 100 episodios de
entrenamiento solo llega a la meta el 77 % de las veces. La política aprendida va
pegada a las trampas (es la más corta), pero mientras explora con ε = 0.05 a veces da un
paso al azar y se cae. Es justo lo que se estudia el día 2.
Resultados reales (día 2)
El acantilado: Q-learning contra SARSA
10 semillas (4251), 500 episodios, ε = 0.1
constante, γ = 0.95. Media desviación típica entre semillas:
Q-learning aprende el camino óptimo (13 pasos, pegado al borde), pero mientras
entrena se cae 1 de cada 4 veces, porque el 10 % de pasos al azar le tiran al vacío.
SARSA sabe que va a explorar y elige un rodeo de 15 pasos una fila más arriba:
peor camino "en teoría", pero gana mucho más mientras aprende.
Si ε bajara a 0, los dos acabarían en el camino óptimo: la diferencia viene de
aprender con exploración. Comprobado: con (la temperatura
baja a 0.1) SARSA también acaba yendo por el borde en 13 pasos.
Con α = 0.5 (por defecto) se ve otra lección: SARSA tiene mucha varianza y en 1 de
las 10 semillas su política sin explorar se queda dando vueltas (éxito greedy
90 % 30 %), mientras que Expected SARSA, que promedia en vez de sortear a', saca 100 %
en las 10 con el mismo α.
Estrategias de exploración (Q-learning, 10 semillas, 500 episodios)
Todas terminan con la política óptima (13 y 18 pasos sin explorar). Lo que cambia es
el coste de aprender:
En trampas, softmax gana de calle: caer en una trampa tiene una Q muy negativa,
así que exp(Q/T) le da probabilidad casi cero. Epsilon-greedy explora "a ciegas" y
En el laberinto no hay peligros, solo hay que encontrar el camino: ahí ε = 0.1
desde el principio es lo más barato, y explorar mucho al principio (lineal, softmax
con T = 5) cuesta caro. Al final, con ε = 0.1 fijo nunca deja de perder algún paso
(0.9 frente al 3.0 perfecto).
Resultados reales (día 3)
Solución exacta frente a Q-learning
γ = 0.95; Q-learning con 500
episodios, semilla 42, exploración exponencial:
Lo que se aprende de la tabla:
La programación dinámica tarda milisegundos (unos 20 ms el caso más lento).
Iteración de política necesita muchas menos vueltas con suelo resbaladizo (5 contra
133 en el acantilado), aunque cada vuelta es más cara (resolver un sistema lineal).
En suelo firme Q-learning acierta el 100 % del camino que usa y su V(salida)
coincide con la óptima hasta el segundo decimal. En el resto de casillas (73 % en el
laberinto) falla porque casi nunca pasa por ellas: no las necesita.
Con resbalones es más difícil: en solo acierta el 30 %. La política
óptima con resbalones baja por el borde izquierdo en vez de ir pegada a las
trampas, y Q-learning con 500 episodios no lo descubre.
En varios mapas resbaladizos el V(salida) aprendido es mayor que el óptimo (6.66
frente a 5.01 en ): es el sesgo de sobreestimación de Q-learning, que
usa sobre estimaciones con ruido. Se ataca mañana con Double Q-learning.
Curiosidad del acantilado resbaladizo: en la salida la acción óptima es (chocar
contra el borde). Con hay un 10 % de resbalar a la derecha y caer. Con lo
único que puede pasar es quedarse o resbalar hacia arriba, que es justo lo que quiere.
Barrido de α (tasa de aprendizaje)
10 semillas, media desviación:
Forma de U: con α pequeño aprende demasiado despacio (no le da tiempo); con α
grande cada resbalón sobrescribe lo aprendido (con α = 1, Q es solo "lo que pasó la
última vez"). En suelo firme no hay ruido y α alto es lo mejor: en el laberinto el
error baja de 6.70 (α = 0.05) a 3.38 (α = 1) y la recompensa online de 33.5 a 9.4.
Barrido de γ (descuento)
Cambiar γ cambia el problema: cada γ tiene su propia Q (se calcula una por valor).
En este laberinto determinista todas encuentran el camino de 18 pasos, porque la
única forma de dejar de perder 1 por paso es llegar a la meta. El error de Q crece
con γ porque los valores son más grandes (con γ = 0.5, V ronda 2 en todas partes;
con 0.99 las diferencias llegan a decenas): el error absoluto no se puede comparar
entre γ distintos, solo dentro del mismo γ. Lección de métricas.
Curva de aprendizaje en el laberinto (media móvil de 50 episodios) comparada con el
Valor de cada casilla y la flecha de la mejor acción. Cuanto
más amarillo, más cerca de la meta:
Resultados reales (día 4)
(500 episodios, semilla 42) y
(10 semillas, 500 episodios):
Viendo la llave, Q-learning encuentra el camino óptimo de 30 pasos (el mismo que
el BFS sobre estados) en 0.36 s, y su V(salida) = 10.96 coincide con el de la
Sin ver la llave no aprende nada: 0 % de éxito con las mismas 500 partidas (y
con 800 tampoco, probado con 3 semillas). La casilla bajo la llave necesita dos
acciones distintas y solo tiene una fila en la tabla.
SARSA, con ε = 0.05 al final, aún no ha "limpiado" su política greedy en 3 de las
10 semillas (se queda dando vueltas); Expected SARSA, que promedia, sí.
Double Q aprende más despacio al principio (37.0 online frente a 28.2): cada tabla
solo recibe la mitad de las actualizaciones. Es el precio de quitar el sesgo.
En gris, los estados a los que no se puede llegar (sin llave, detrás de la puerta).
Se ve cómo la misma casilla tiene flechas opuestas en cada capa.
ejemplo A/B con 200 repeticiones 300 episodios,
α = 0.1, ε = 0.1 constante, γ = 1, 8 acciones en B:
Q-learning llega a ir a la izquierda 3 de cada 4 veces, aunque en promedio pierde: el
máximo de 8 estimaciones ruidosas de 0.1 sale positivo. Double Q apenas pica (21 %) y
en los últimos 100 episodios ya está en 2.3 %, frente al 4.8 % de Q-learning.
En el mapa con resbalar = 0.2 (10 semillas 500 episodios), comparando lo
que el agente cree que vale la salida con lo que vale de verdad (V = 5.01):
Resultado honesto: Q-learning sobreestima (+1.04, el sesgo que ya se vio el día 3) y
Double Q lo elimina pero se pasa al otro lado y subestima (1.14), con más error
porque con 500 episodios cada tabla ha visto la mitad de datos. Es lo que dice la
teoría: Double Q tiene un sesgo pequeño hacia abajo. Ningún algoritmo es gratis.
Aprendizaje por refuerzo vs. supervisado: no hay respuestas correctas, solo
recompensas (a menudo retrasadas). La ecuación de Bellman propaga el premio de la
meta hacia atrás, casilla a casilla, y la tabla Q resume "cuánto vale hacer esto aquí".
Exploración y explotación, on-policy y off-policy: Q-learning aprende la política
óptima aunque explore; SARSA aprende la de su propia forma de jugar, y por eso es más
prudente cerca del acantilado. Cómo se explora (ε, softmax) cambia lo que cuesta aprender.
Con modelo o sin modelo: si conoces, la programación dinámica da la
solución exacta en milisegundos; si no, hay que jugar. Tener la solución exacta
permite medir de verdad a los agentes (acierto, error Q Q).
El estado tiene que ser de Markov: en el mapa de la llave, si el agente no sabe
si la lleva, el mismo algoritmo pasa del 100 % al 0 %. Diseñar bien el estado es
tan importante como el algoritmo.
Los estimadores tienen sesgo: el sobre estimaciones ruidosas sobreestima;
Double Q-learning lo corrige separando quién elige de quién evalúa, a cambio de un
ligero sesgo hacia abajo y de aprender más despacio. Y siempre: varias semillas,
media desviación, antes de sacar conclusiones.
Generador de sitios estáticos hecho en Python con la biblioteca estándar: conviertes
una carpeta de ficheros Markdown en un sitio web de HTML puro (con blog, etiquetas y feed
RSS), listo para publicar en cualquier hosting gratuito. Incluye un servidor de
desarrollo que reconstruye y recarga el navegador al guardar, y un comprobador de
enlaces rotos. Sin dependencias: solo Python 3.
Convierte Markdown a HTML con un parser propio: encabezados (con para enlazarlos),
párrafos, listas, citas, bloques de código, separadores, negrita, cursiva,
tachado,, enlaces e imágenes. El HTML que escribas se escapa.
Tablas al estilo GitHub, con alineación por columna (,, ) y
para escribir una barra dentro de una celda.
Tabla de contenidos: escribe una línea con (o ) y se sustituye
por una lista anidada con los y de la página. Las plantillas también la tienen
en (lista) y (HTML ya hecho).
Lee los metadatos del principio de cada página (frontmatter):
Blog automático: toda página con es una entrada. Aparece en
(de la más nueva a la más antigua), con enlaces a la anterior y la siguiente, en una página
por etiqueta  y en (RSS 2.0, si tiene ).
Motor de plantillas propio (estilo Jinja2, con palabras en español o en inglés):
Filtros: (,,, o formato ),,
Los errores dicen la plantilla y la línea:.
Cada página elige su plantilla: la de o, si no hay, (entradas),
Se salta las páginas con (salvo con ) y copia.
Servidor de desarrollo : construye, sirve la salida con y
vigila,, y. Al guardar un cambio
reconstruye y el navegador se recarga solo; si algo falla, el error aparece en una franja
roja encima de la página (y se sigue viendo la última versión buena).
Comprobador de enlaces : revisa cada / interno del HTML
generado que el fichero exista y que el ancla exista en la página destino y
dice la página y la línea de cada enlace roto. Termina con código 1 si hay alguno, así
que sirve para scripts y CI.
Errores claros en vez de trazas de Python: plantilla con fallo (con línea), metadatos
mal escritos, no válido, ficheros que no están en UTF-8, una carpeta de
peligrosa (,, ) o un puerto ocupado.
Solo necesitas Python 3.9 o superior. Desde esta carpeta:
Con, abre y edita cualquier del ejemplo: la página
se actualiza sola. admite, (para verlo desde el
móvil en la misma red) y. Sin servidor, abre
directamente: todos los enlaces son relativos. Las entradas nuevas nacen como
borrador: quita la línea cuando estén listas.
Unas 2 550 líneas de Python (unas 1 700 de código y 850 de tests).
Cómo funciona por dentro
Leer: cada se separa en metadatos y cuerpo; el cuerpo pasa por el conversor de
Markdown, que además apunta los encabezados para el índice.
Reunir: con todas las páginas se calculan las entradas ordenadas por fecha, sus
vecinas, las etiquetas y la variable que ven las plantillas.
Renderizar en memoria: si una plantilla falla, no se toca la salida anterior.
Escribir: se vacía, se escriben las páginas generadas y se copian los estáticos.
Cómo funciona un parser: el Markdown se procesa en dos fases (bloques y elementos en
línea) y el motor de plantillas en tres (tokenizar árbol renderizar), igual que
Jinja2 o un compilador de juguete. Las expresiones (, ) se
analizan con descenso recursivo, una función por nivel de precedencia.
Expresiones regulares con cuidado: apartar el código en línea antes de aplicar el
resto de reglas, para negritas que cruzan líneas, lookbehind para no confundir
Seguridad básica en web: escapar todo el HTML por defecto y marcar como
solo lo que ya es HTML generado por nosotros; no dejar que apunte a una carpeta
Servidores HTTP y concurrencia: en un hilo, el vigilante en
otro y un para el estado compartido; polling de fechas de modificación como
alternativa sencilla a las APIs de cada sistema operativo, y recarga del navegador con
Diseñar una CLI de verdad: subcomandos con, códigos de salida (0 bien,
1 error) útiles para scripts y errores pensados para el usuario en vez de trazas.
Árboles de decisión desde cero con numpy (algoritmo CART) para clasificación y
regresión, evaluados con train/test y validación cruzada, con poda por
coste-complejidad e importancia de variables, y comparados con scikit-learn (la regresión,
la ruta de poda y las importancias salen idénticas). Encima de ellos, los dos grandes
tipos de ensembles: bagging / random forest (muchos árboles grandes en paralelo,
con error out-of-bag e importancia por permutación) y boosting (gradient boosting y
AdaBoost: muchos árboles pequeños en serie, cada uno corrigiendo al anterior). Incluye una
demo web para dibujar puntos con el ratón y ver la frontera de cada modelo.
Tecnologías: Python 3, numpy, scikit-learn (solo datos y comparación), matplotlib, pytest y
de la librería estándar para la demo.
¿Qué es un árbol de decisión?
Es un modelo que clasifica haciendo preguntas de sí/no sobre las características, una detrás
de otra, como el juego de "¿Quién es quién?". Este es el árbol que aprende el programa con
las flores iris (profundidad 3):
¿Cómo elige las preguntas? En cada nodo prueba todas las preguntas posibles (cada
característica y cada umbral a mitad de camino entre dos valores distintos) y se queda con
la que deja los dos grupos más "puros". La pureza se mide con:
Gini:, la probabilidad de equivocarse si etiquetas al azar según las
proporciones del grupo. 0 = puro; 0.5 = mitad y mitad (con 2 clases).
Entropía:, la "sorpresa" media en bits. 0 = puro; 1 bit = mitad y mitad.
Error de clasificación:. Más tosco; está para comparar.
La ganancia de un corte es la impureza del padre menos la media ponderada de la de los
hijos. Después se repite lo mismo en cada mitad (recursión) hasta que el grupo es puro o se
llega a un límite.
Truco de rendimiento: en vez de recorrer cada umbral con un bucle, se ordena la columna
y se acumulan los conteos de clase con: así se calculan las impurezas de todos
los cortes de una característica en una sola operación de numpy.
significa sin límite. Todos los comandos aceptan
(,,; en regresión siempre ),, y
Los conjuntos y son de regresión: el programa elige solo el
explica el camino que sigue el ejemplo:
Resultados reales (semilla 0, 25 % para test, Gini)
Las pequeñas diferencias con scikit-learn vienen de los empates: en iris, "longitud del
pétalo 2.45" y "anchura del pétalo 0.8" separan igual de bien a las setosas; nuestro
árbol se queda con la primera característica y scikit-learn las recorre en orden aleatorio.
Un test comprueba que en el conjunto de cáncer la raíz (característica, umbral e impureza)
es idéntica a la de scikit-learn.
Sobreajuste: exactitud según la profundidad
Con más profundidad el árbol acierta cada vez más en entrenamiento (llega al 100 %: se
memoriza los datos), pero en test el mejor resultado se da con profundidad 4 (0.944) y
luego empeora. Eso es el sobreajuste: el árbol aprende ruido que no se repite en datos
Los cortes de un árbol son siempre paralelos a los ejes, por eso las fronteras son
escalones". Sin límite aparecen islas diminutas alrededor de puntos sueltos (train 1.00,
Si lo que hay que predecir es un número (la progresión de la diabetes, un precio...) el
árbol es el mismo, cambian dos cosas:
La impureza de un nodo es la varianza de sus valores (error cuadrático medio respecto
a la media). Un buen corte deja a cada lado valores parecidos entre sí.
La hoja predice la media de los ejemplos que llegan a ella.
El truco del sigue funcionando: con las sumas acumuladas de y de se saca
la suma de errores de cada lado como, sin bucles. Resultado: el modelo es
una función en escalones:
Con profundidad 1 hay solo dos escalones (R² test 0.61); con 3, ocho escalones siguen bien
la curva (0.72); sin límite el árbol pasa por todos los puntos, ruido incluido (0.66).
Métricas de regresión: MSE (error cuadrático medio), MAE (error absoluto medio, en
las unidades de ) y R² = 1 SSE/SST: 1 es perfecto, 0 es lo mismo que predecir
siempre la media y puede ser negativo si el modelo es peor que eso. En diabetes, con
profundidad 3, el árbol da R² test 0.368 (MAE 49 sobre una con desviación típica 75):
un árbol solo es un modelo modesto para estos datos, y las predicciones coinciden al 100 %
Validación cruzada y búsqueda en rejilla
Si eliges la profundidad mirando el test, el test deja de ser "datos nuevos". La
validación cruzada k-fold decide usando solo el entrenamiento: se parte en k trozos, se
entrena k veces dejando uno fuera para validar y se promedia. prueba todas las
combinaciones de profundidad mínimo por hoja (rejilla):
En diabetes el árbol sin límites es peor que predecir la media (R² negativo): se aprende
el ruido de cada paciente. Exigir 20 pacientes por hoja lo arregla.
Otra forma de controlar el tamaño: dejar crecer el árbol entero y luego podarlo. Para
cada nodo interno se calcula cuánto empeora el árbol por cada hoja que se ahorra si se
donde es la impureza ponderada por la fracción de ejemplos. Se poda siempre el
eslabón más débil (el de menor alfa) y se repite hasta quedarse con la raíz: así sale
una secuencia de árboles cada vez más pequeños. El alfa final se elige con validación
cruzada, y la regla de 1 error estándar prefiere el árbol más pequeño cuya puntuación no
está más de 1 EE por debajo del mejor. La ruta de alfas es idéntica a
de scikit-learn (lo comprueba un test).
En cáncer la poda deja un árbol 7 veces más pequeño casi con la misma exactitud; en
diabetes y seno, además, mejora mucho en test.
Cada corte reduce la impureza en. Sumando por variable y
normalizando a 1 se obtiene qué variables usa de verdad el árbol (igual que
En cáncer (profundidad 4) aporta el 75 % de la reducción de
impureza; solo 9 de las 30 medidas llegan a usarse. Ojo: esta importancia se calcula con
los datos de entrenamiento y favorece a variables con muchos valores distintos; más abajo
está la importancia por permutación, que no tiene ese sesgo.
(o ) escribe el árbol en JSON legible:
parámetros, clases y cada nodo con su característica, umbral e hijos. predecir --modelo
arbol.json lo usa sin volver a entrenar.
Bagging y random forest
Un árbol profundo es inestable: cambia unos pocos datos y sale otro árbol muy distinto
(mucha varianza). La idea de los ensembles es entrenar muchos árboles distintos y
promediarlos: los errores "al azar" de cada uno se compensan y el promedio es mucho más
estable. Para que los árboles salgan distintos con los mismos datos se usan dos trucos:
Bootstrap (bagging = bootstrap aggregating): cada árbol se entrena con una
muestra con reemplazo del mismo tamaño que los datos. Unos ejemplos salen repetidos y
otros no salen: la probabilidad de que un ejemplo no salga nunca es (1 1/n)ⁿ 1/e
36.8 % (un test lo comprueba con 20 000 ejemplos).
Subconjunto aleatorio de características (lo que añade el random forest): en cada
nodo el árbol solo puede elegir entre características al azar (por defecto d en
clasificación y d/3 en regresión). Así no todos los árboles empiezan preguntando por la
misma variable dominante, se parecen menos entre sí y promediar árboles poco
correlacionados reduce más la varianza. En es el parámetro
si las elegidas son constantes en ese nodo se sigue buscando
entre las demás, como hace scikit-learn.
La predicción del bosque es la media: de los valores en regresión y de las
probabilidades en clasificación ("voto suave"). Con se ven los votos:
En regresión, la desviación típica entre árboles da una idea de la duda del bosque.
Error out-of-bag (OOB): validación gratis
Cada ejemplo de entrenamiento queda fuera de 37 % de los árboles. Si lo predices solo con
esos árboles (que nunca lo vieron), obtienes una estimación honesta del error sin apartar
datos para validar. Resultados reales (semilla 0, 100 árboles, sin límite de profundidad):
El bosque acierta el 100 % del entrenamiento (cada árbol se lo ha memorizado), por eso la
puntuación de train no sirve para nada; la OOB sí se parece a la de test. Con
scikit-learn no sale idéntico porque el azar de las muestras es distinto, pero los números
están en el mismo rango. En diabetes, donde un árbol solo era peor que predecir la media,
el bosque llega a R² 0.44 sin tocar ningún hiperparámetro.
Un bosque de un solo árbol es peor que un árbol normal (ve menos datos y menos
características), pero con 10-30 árboles ya supera claramente al árbol solo (0.937). A
partir de ahí la curva se aplana: añadir árboles no produce sobreajuste, solo cuesta más
tiempo. (Para la curva se entrena un único bosque de 300 árboles y se evalúan sus primeros k
Árbol vs bagging vs random forest con 10 particiones
Un solo train/test puede tener suerte. repite todo con 10 particiones distintas
(50 árboles por bosque; el día 4 se añadieron también los modelos de boosting, ver más
El bosque gana al árbol solo en el 100 % de las particiones en cáncer y diabetes (80 % en
lunas, que solo tiene 2 características y deja poco margen al truco de ). Fíjate también
en la desviación: los ensembles no solo aciertan más, sino que dependen menos de la
partición. El salto grande lo da el bagging; el subconjunto de características añade un
La frontera del bosque en las lunas es mucho más suave que la de un árbol sin límite (test
0.93 frente a 0.83):
La importancia por reducción de impureza se mide en entrenamiento. La importancia por
permutación se mide en test: se desordena una columna (se rompe su relación con
sin cambiar su distribución) y se mira cuánto empeora la puntuación. Si no empeora, el
modelo no la necesita. Sirve para cualquier modelo que tenga.
En diabetes, permutar hace caer el R² en 0.156 y en 0.101, mientras que y
no empeoran nada (incluso mejoran un pelo por azar), aunque la impureza les daba un
6 % a cada una: el bosque las usaba para memorizar el entrenamiento. En cáncer
 casi todas las caídas son pequeñas porque muchas medidas
están correlacionadas (radio, perímetro y área miden casi lo mismo): si desordenas una,
el bosque tira de su "gemela". Es la gran limitación de este método.
Con 100 árboles y una malla de 22 500 puntos para dibujar una frontera, bajar ejemplo a
ejemplo con un bucle de Python sería lentísimo. Ahora el árbol se "aplana" en arrays
(característica, umbral, hijo izquierdo, hijo derecho, valor) y todos los ejemplos bajan
un nivel a la vez: el bucle da tantas vueltas como profundidad tiene el árbol, no tantas
como ejemplos. Un test comprueba que da exactamente lo mismo que el recorrido de uno en uno.
Boosting: árboles pequeños en serie
Bagging entrena árboles grandes (poco sesgo, mucha varianza) en paralelo y los
promedia para bajar la varianza. Boosting hace lo contrario: entrena árboles pequeños
(mucho sesgo, poca varianza) uno detrás de otro, y cada uno se fija en lo que los
anteriores hacen mal, para bajar el sesgo.
Para regresión con error cuadrático la idea cabe en cuatro líneas:
Los residuos son el gradiente (cambiado de signo) del error cuadrático, así que esto es
descenso por gradiente, pero en vez de mover pesos se van sumando funciones. Para
clasificación binaria es una puntuación (log-odds),, cada árbol se
ajusta a (el gradiente de la log-loss) y el valor de cada hoja se recalcula con un
Comprobación: con los mismos cortes, el resultado es idéntico a scikit-learn: en
la diferencia máxima de predicción es 8.910¹⁶ y en las probabilidades
coinciden hasta 410¹⁶ (hay un test para cada uno). En conjuntos con muchas variables
(cáncer, diabetes) algún empate entre cortes se rompe distinto y los números se separan un
Así se va formando la predicción en : el primer árbol
apenas hace nada (tasa 0.1), con 20 ya tiene la forma del seno, y con 200 empieza a
En cáncer (200 árboles de profundidad 3, tasa 0.1):
¿Cuántos árboles? Tasa de aprendizaje y parada temprana
A diferencia del random forest, el boosting sí sobreajusta si se añaden demasiados
árboles: cada uno ajusta lo que queda, y al final lo que queda es ruido. En el R²
de test sube hasta 0.808 en la iteración 23 y baja a 0.737 en la 200; en diabetes, de
0.463 (iteración 27) a 0.386.
La tasa de aprendizaje controla el tamaño de cada paso (, R²
Tasa alta: aprende muy rápido y se pasa enseguida. Tasa baja: necesita muchos más árboles
pero llega más lejos y la curva es más plana (es menos grave pasarse). Es el clásico
Elegir la iteración mirando el test es hacer trampa. Lo correcto es la parada temprana
: se aparta un 20 % del entrenamiento como validación, se vigila la
pérdida en validación (la exactitud va a saltos y empata mucho) y se para cuando lleva
iteraciones sin mejorar, quedándose con los árboles hasta la mejor:
También está (boosting estocástico): cada árbol ve solo la mitad de
los datos, lo que añade algo de azar y suele generalizar mejor (lunas: 0.890 0.920).
AdaBoost (variante SAMME, multiclase) usa tocones: árboles de una sola pregunta. Todos
los ejemplos empiezan con el mismo peso; después de cada tocón, los que ha fallado pesan
más, así el siguiente se concentra en ellos. Cada tocón vota con fuerza
cuanto menos se equivoca, más pesa su voto.
El tocón está hecho a mano para minimizar el error ponderado (con de los pesos
de cada clase, igual que el árbol grande).
Los primeros tocones en cáncer :
Doscientas preguntas sueltas, cada una casi inútil, acaban ganando a un árbol de 8 hojas.
En el gráfico, el tamaño de cada punto es su peso final: AdaBoost se obsesiona con los
puntos de la zona donde las lunas se mezclan (los 5 más difíciles acumulan el 15 % del
peso; empezaron con el 1.7 %). Eso también es su debilidad: con etiquetas erróneas
(ruido) les dedica demasiado esfuerzo.
Una limitación curiosa que se ve en la demo web: con el ejemplo XOR AdaBoost con
tocones se queda en 0.74 de exactitud en entrenamiento. Una suma de tocones es una suma de
funciones de una sola variable, y el XOR depende de la combinación de x e y. Los
árboles de profundidad 2 (bosque, gradient boosting) sí capturan esa interacción.
Los cinco modelos con 10 particiones
con 10 particiones (bosques de 50 árboles; boosting con 100 iteraciones):
No hay un ganador universal: en cáncer gana AdaBoost, en lunas y diabetes el random forest
(el gradient boosting sin ajustar, con 100 iteraciones fijas, sobreajusta un poco en
diabetes). Todos los ensembles ganan con claridad al árbol solo. En la práctica el random
forest es el que menos ajuste necesita y el gradient boosting bien ajustado (tasa,
profundidad, parada temprana) suele ser el más preciso en datos tabulares.
Haz clic para poner puntos de la clase elegida (A, B o C), clic derecho para borrar, o
carga un ejemplo (lunas, círculos, XOR, espiral). Elige el modelo (un árbol, random
forest, gradient boosting o AdaBoost) y sus parámetros: el servidor entrena con el código
del proyecto y devuelve la clase predicha en una rejilla de 7070; el fondo se pinta más
intenso cuanto más seguro está el modelo. Debajo se muestra el árbol en texto, el error OOB
del bosque, la log-loss del boosting o los primeros tocones de AdaBoost. Solo usa
de la librería estándar, y valida todo lo que recibe (número de puntos,
coordenadas, clases, límites de los parámetros).
Cómo aprende un árbol: buscar en cada nodo la pregunta que más reduce la impureza
(Gini, entropía o varianza) y repetir de forma recursiva; y cómo hacerlo rápido con
en vez de bucles.
Sobreajuste y su control: un árbol sin límites memoriza el entrenamiento. Se frena
con profundidad máxima, mínimo de muestras por hoja o poda por coste-complejidad, y los
hiperparámetros se eligen con validación cruzada, nunca mirando el test.
Bagging y random forest reducen la varianza: promediar muchos árboles distintos
(bootstrap + subconjunto de características) estabiliza el modelo, no sobreajusta al
añadir árboles y regala una estimación del error (OOB).
Boosting reduce el sesgo: sumar árboles pequeños que corrigen los errores de los
anteriores es descenso por gradiente en el espacio de funciones. Aquí sí hay que vigilar
cuántos árboles usar: tasa de aprendizaje y parada temprana con validación.
Interpretar un modelo: el camino de una predicción, la importancia por impureza
(sesgada hacia lo que sirve para memorizar) frente a la importancia por permutación en
test, y los límites de cada modelo (correlación entre variables, XOR con tocones).
Hoja de cálculo en la terminal escrita en Java puro, sin dependencias. Escribes valores y
fórmulas en celdas y la hoja calcula y recalcula los resultados.
Es un proyecto terminado en 3 días; el PLAN.md cuenta qué se hizo en cada uno.
Necesitas Java 21 o superior (se usan con patrones).
Celdas con números, textos ( para forzar texto), / y fórmulas .
Operadores, para unir textos y comparaciones.
Como en Excel, vale 4 y vale 64.
Rangos y 23 funciones: SUMA, PROMEDIO, MIN, MAX, CONTAR, CONTARA, CONTAR.SI, SUMAR.SI,
SI, SI.ERROR, Y, O, NO, ABS, RAIZ, POTENCIA, REDONDEAR, ENTERO, RESIDUO, CONCATENAR, LARGO,
MAYUSC y MINUSC. Los argumentos se separan con (también vale ).
y ajustan las fórmulas: una fila más abajo es.
y (hasta 100 pasos) para cualquier cambio, también ordenar o abrir un fichero.
y filas o columnas: las fórmulas de toda la hoja se ajustan solas.
por una o varias columnas, con orden alfabético español (tildes y ñ).
de números: decimales fijos,, y separador de miles. Solo cambia lo que se ve.
en un formato propio de texto  e / CSV.
Errores que se propagan como en una hoja de cálculo:,,,,
y para las referencias circulares.
Detalle de cada celda: qué escribiste, su valor, qué celdas usa y cuáles la usan.
Cómo funciona el recálculo
Cada fórmula es un nodo de un grafo, con una flecha desde cada celda o rango que usa. Al cambiar
Se siguen las flechas para encontrar las celdas afectadas. Las demás no se tocan.
Se ordenan para que cada una se calcule después de las que necesita (orden topológico).
El algoritmo de Tarjan da ese orden y, de paso, encuentra los grupos que se usan en círculo.
Las celdas de un círculo valen y el resto se evalúa una sola vez.
En se ve con la orden:
Los ciclos se buscan en la fórmula escrita, sin mirar qué rama se usa:
Cómo se ajustan las fórmulas
La misma fórmula se reescribe de forma distinta según lo que pase:
Al ordenar no se incluye la fila de cabecera en el rango. Los errores y las celdas vacías quedan
siempre al final. Las fórmulas de fuera del rango no cambian: sigue mirando a A2, aunque
ahora haya otra cosa ahí.
Insertar justo debajo de un rango no lo amplía: con, una fila nueva en la 6 queda fuera.
La sugerencia es la función con menor distancia de Levenshtein: cuántas letras hay que añadir,
quitar o cambiar para pasar de un nombre a otro.
Al importar se detecta si el separador es o. Con se entiende la coma decimal .
Se exportan los valores completos, sin fórmulas ni formatos. Para conservarlo todo, usa.
Un CSV no distingue el texto del número 7: al volver a importarlo será un número.
Lexer, parser y evaluador: las tres piezas de cualquier lenguaje de programación. La
precedencia de los operadores sale sola de qué método llama a cuál.
Grafos en un problema real: orden topológico para recalcular lo justo y componentes de Tarjan
Java moderno:, y con patrones. Si añades un tipo de valor nuevo, el
compilador te señala los que no lo tratan.
Deshacer/rehacer: con todos los cambios pasando por un único método , basta
con guardar el antes y el después de cada celda en dos pilas.
Tests de propiedades: además de ejemplos sueltos, 200 hojas aleatorias comprueban que insertar
filas no cambia ningún resultado y que eliminarlas después deja la hoja idéntica.
Sistema de recomendación desde cero con numpy: aprende de las notas que unos usuarios
han puesto a unas películas, predice las que faltan y recomienda las mejores, explicando por
qué. Las películas y los usuarios son inventados.
Tecnologías: Python 3, numpy, matplotlib y pytest.
La idea: filtrado colaborativo
Las notas forman una matriz usuario película casi vacía (aquí, llena al 15,8 %).
Recomendar es rellenar los huecos. El filtrado colaborativo lo hace sin saber de qué va
cada película: solo mira qué notas coinciden.
Ana se parece a Luis, así que seguramente sea una nota alta.
Los modelos van de menos a más:
Media global y media de la película: lo mínimo que hay que superar.
Sesgos:. Hay gente que pone
un 5 a todo y películas que gustan a casi todos. Con pocas notas, la regularización
acerca el sesgo a 0.
Vecinos (k-NN): parte de los sesgos y los corrige con los k vecinos más parecidos.
Entre usuarios: "a gente como tú le gustó".
Entre películas: "se parece a otras que te gustaron". Permite explicar el motivo y
atender a un usuario nuevo sin reentrenar.
Factorización de matrices: el modelo descubre solo unos rasgos ocultos (ver abajo).
BPR y mezcla: no predicen notas, ordenan películas (ver "La lista, no la nota").
Contenido e híbrido: los únicos que miran los géneros (ver "Arranque en frío").
¿Qué es parecerse? Se comparan solo las películas en común, con una de estas medidas:
coseno, correlación de Pearson o coseno sobre residuos (lo que queda al quitar los sesgos,
la que se usa por defecto). Hay dos medidas de prudencia:
Encogimiento: multiplica la similitud por, con n = notas en común.
Coincidir en 2 películas no demuestra nada.
Freno: si ningún vecino se parece mucho, la corrección se queda cerca de 0. En
validación baja el RMSE del modo películas de 0,982 a 0,970.
Test: el 20 % de las notas de cada usuario (3795), que el modelo no ve al entrenar.
RMSE: raíz del error cuadrático medio, en estrellas. Castiga más los fallos grandes.
MAE: de media, a cuántas estrellas se queda la predicción.
Mejor posible: las notas llevan ruido al azar que nadie puede predecir. Como los datos
los generamos nosotros, sabemos dónde está ese suelo. Con datos reales no se conoce.
Con otras particiones ( a ) la factorización también gana siempre a
los vecinos, por entre 0,02 y 0,03. SGD y ALS quedan empatados, como cabía esperar:
minimizan casi lo mismo. El híbrido es el mejor en las cinco (entre 0,867 y 0,897). Aún queda distancia hasta 0,667 porque hay unas 25 notas de train
por usuario, y con eso no se pueden afinar del todo sus gustos.
El número de vecinos se elige con una parte de validación sacada de train, nunca con el
test. A partir de k=10-20 la curva es casi plana:
Los datos imitan dos cosas de los reales: la gente puntúa sobre todo lo que le gusta, y unas
pocas películas acaparan el público (la cola larga):
Dos usuarios pueden tener gustos iguales sin haber visto ni una película en común; para los
vecinos son desconocidos. La factorización lo evita resumiendo a cada uno en unos pocos
nota media + sesgo usuario + sesgo película + (gustos del usuario rasgos de la película)
Ni los gustos ni los rasgos se conocen: se aprenden los que mejor reproducen las notas.
Hay dos maneras, ambas en:
Regularización (λ): castiga los números grandes. Sin ella, 10 factores por usuario
memorizan sus 25 notas: el error de train se desploma y el de validación sube. Eso es el
Parada temprana: se para cuando la validación deja de mejorar y se recupera la mejor
vuelta. Después se reentrena con todo el train ese número de vueltas, para no desperdiciar
¿Cuántos factores? Se decide con validación: 10, con λ = 8. Con λ = 20 todo se aplasta a
0 y quedan solo los sesgos, da igual cuántos factores haya:
El modelo solo ve notas, nunca géneros. Aun así, de las 5 películas más cercanas a cada una:
Ha redescubierto los géneros a partir de los gustos de la gente. El PCA no sirve para
dibujarlo (10 géneros no caben en 2 ejes), así que el mapa usa un t-SNE, también hecho a
mano. Cada panel es el mismo mapa con un género resaltado. Ojo al leerlo: estar cerca
significa parecerse, pero los ejes y las distancias grandes no significan nada.
La lista, no la nota
El RMSE da la misma importancia a todas las notas, pero el usuario solo ve las 10 primeras.
ordena, para cada uno, todo lo que no ha visto en train y mira qué hay arriba:
Precisión10: de las 10 recomendadas, cuántas estaban en su test.
Recall10: de las que estaban en su test, cuántas salen entre las 10.
NDCG10: como la precisión, pero acertar en el puesto 1 vale más que en el 10. 1 = perfecto.
AUC: probabilidad de poner un acierto por delante de otra película cualquiera. 0,5 = azar.
Cobertura: parte del catálogo que se recomienda a alguien.
Diversidad: cuánto cambian los géneros dentro de una lista.
Popularidad: qué parte de los usuarios ha visto ya lo recomendado.
Nota real: la nota que el usuario pondría de media a lo recomendado. Solo se puede saber
porque los datos son inventados.
Media de 5 particiones (la desviación del NDCG entre particiones es de 0,006 como mucho):
La sorpresa: el modelo con mejor RMSE (ALS) acierta la mitad que recomendar a todos lo más
visto. ¿Es peor? No: es la métrica la que engaña. El test solo contiene lo que la gente
llegó a ver, y eso depende sobre todo de la popularidad. Si se recomienda una joya que nadie
conoce, cuenta como fallo. La prueba es que ordenar con los gustos reales (4,75 de nota)
también saca menos precisión que lo más popular. Es el sesgo de popularidad, y por eso
las plataformas comprueban sus cambios con usuarios de verdad (pruebas A/B).
BPR: aprender a ordenar sin notas
Casi nadie puntúa, pero todos dejan rastro de lo que ven (datos implícitos). BPR usa solo
eso: toma una película vista y otra no vista del mismo usuario y mueve los factores para que la
primera quede por delante. Es SGD, como antes, con otro objetivo.
Aquí empata con los más populares, no les gana. No es un fallo del código: en estos datos
el gusto influye poco en lo que se ve y no hay casi nada personal que aprender. lo
comprueba generando mundos en los que pesa más. Cuando la gente elige por gusto, BPR consigue
0,508 frente a 0,113:
Mezcla: lo verá y le gustará
Suma las dos señales:. Con peso 0,5,
elegido con validación (es el mejor en "NDCG solo notas 4"), casi no pierde aciertos,
sube la nota real de 3,29 a 3,72 y es el que más acierta entre las películas que gustaron.
El peso es una decisión de negocio, no solo técnica:
(Las tablas de esta sección son anteriores al híbrido: solo comparan los modelos que no miran
El filtrado colaborativo tiene un punto ciego: de una película recién estrenada no hay notas,
así que no puede decir nada personal. Pero sus géneros se conocen desde el primer día. En
hay dos modelos que los usan:
Contenido: los rasgos de cada película son sus géneros y solo se aprende cuánto le
gusta cada uno a cada usuario. Es fácil de entender, pero casi no distingue dos películas con
Híbrido: es ALS con un cambio pequeño. La regularización normal empuja los rasgos de
cada película hacia 0; aquí los empuja hacia lo que se espera de una película con esos
géneros (, y W también se aprende). Sin notas mandan los géneros y, según
llegan notas, mandan ellas. Nadie tiene que decidir cuándo cambiar de un modelo a otro.
lo mide: por grupos, a cada película se le dejan solo 0, 1, 2... 20 notas en train y se
predicen siempre las mismas notas de test. Después, lo mismo con los usuarios.
Película nueva: los géneros ayudan desde el principio. El híbrido sin ninguna nota
(1,008) acierta como ALS con unas 10 (1,011).
Usuario nuevo: con 0 notas todos empatan, porque saber los géneros de las películas no
dice nada de una persona desconocida. Por eso las plataformas te piden elegir unos títulos al
registrarte, y por eso la demo empieza enseñando lo más visto.
Ojo: estos datos favorecen a los géneros, porque el generador los usa para crear los
gustos. Con datos reales, donde las etiquetas son más pobres, la ventaja sería
usa el híbrido para una película que aún no existe: qué nota
media tendría y a qué usuarios avisar primero.
Puntúa películas y la lista cambia al momento: cuánto sube o baja cada una, por qué sale y qué
géneros cree el modelo que te gustan. Se puede cambiar entre híbrido, ALS y contenido para
comparar. Los modelos se entrenan una vez al arrancar; tu vector de gustos se calcula en cada
petición sin reentrenar nada (fold-in). Tus notas se guardan solo en tu navegador.
Ejemplo de (con vecinos) para alguien a quien le gusta la fantasía y no el terror:
El modelo no ha visto los géneros en ningún momento: solo se muestran en pantalla.
Filtrado colaborativo: predecir gustos solo a partir de qué notas coinciden, con vecinos
o con factores latentes que el modelo descubre solo (y que resultan ser los géneros).
Dos formas de optimizar lo mismo: SGD (pasos pequeños) y ALS (soluciones exactas por
turnos), y cómo la regularización y la parada temprana frenan el sobreajuste.
La métrica decide quién gana: acertar la nota (RMSE) y hacer una buena lista (NDCG,
cobertura) son objetivos distintos, y los datos tienen sesgo de popularidad.
Arranque en frío: cuando no hay notas hace falta otra información, y la regularización
sirve para introducirla: en vez de "cerca de 0", "cerca de lo que es normal en su género".
De modelo a producto: explicar cada recomendación, atender a alguien nuevo sin
reentrenar y servirlo todo con una API pequeña.
Reservas de pistas en PHP
Aplicación web para reservar las pistas de un polideportivo, escrita en PHP puro +
SQLite, sin frameworks, sin dependencias y sin JavaScript. Unas 4.900 líneas y 96 tests.
Agenda del día en cuadrícula: una columna por pista y los turnos libres, ocupados y
tuyos. Se puede cambiar de día (hasta 14 días vista) y filtrar por deporte. Es pública,
pero nunca enseña quién ha reservado.
Cuentas de socio: registro, entrada y salida. Tras 5 contraseñas falladas, ese correo
queda bloqueado 15 minutos.
Reservar uno o dos turnos seguidos. Cada pista tiene su horario, su duración de turno
(60 o 90 minutos) y su precio.
Mis reservas: las pendientes, el historial y el botón de cancelar. Si la administración
cancela una reserva, el socio ve el motivo.
Lista de espera: en un hueco ocupado aparece Lista de espera. Si quien lo tiene
cancela, se reserva automáticamente para el primero de la cola que pueda (si alguien
ya tiene 3 pendientes o está en otra pista a esa hora, se salta y sigue esperando). En
Mis reservas se ve el puesto en la cola y las reservas conseguidas así. Máximo 3 listas
por socio, y si el hueco se libera a menos de 2 horas no se reserva solo (no podrías
cancelarlo): queda libre para el primero que llegue.
Añadir al calendario: cada reserva se descarga como fichero que abren Google
Calendar, Outlook o el móvil, con aviso una hora antes.
Administración (solo con rol ):
Reservas del día con el nombre y el correo de cada socio, el total en euros y un
botón para cancelar cualquier reserva que no haya empezado, sin plazo pero con motivo.
En la agenda, la administración también ve el nombre en cada hueco ocupado.
Pistas: crear, editar (horario, duración del turno, precio) y activar/desactivar.
No se puede desactivar una pista con reservas pendientes.
Cierres: horas sin reservas (mantenimiento, festivos, torneos) en una pista o en
todo el polideportivo; vacío = el día entero. Si el cierre pisa reservas, hay que
marcar Cancelar las reservas afectadas. En la agenda salen rayados con el motivo.
Reservas fijas: algo que se repite cada semana (Escuela de pádel, los miércoles de
18:00 a 19:30, de enero a marzo). Primero una vista previa con los días libres y
los días en conflicto (ya reservados o cerrados) y, al confirmar, se reservan de golpe
todos los libres. Se pueden anular: se liberan los días que quedan.
Estadísticas de un periodo (hasta 92 días): ocupación, horas reservadas, reservas,
cancelaciones e ingresos por pista, por hora del día y por día de la semana,
y cuántas reservas salieron de la lista de espera. Descarga en CSV de las cifras por
pista y de todas las reservas del periodo.
Son constantes al principio de.
Necesitas PHP 8.1+ con las extensiones y.
Abre Con los datos de demo puedes entrar con
o crear tu propia cuenta.
Para la administración, crea una cuenta de administrador desde la terminal (no hay ninguna
página web para hacerse admin):
La base de datos se crea sola en. Para usar otra:
La parte interesante: dos personas, un hueco
Comprobar que el hueco está libre y guardar la reserva son dos pasos. Si dos peticiones
llegan a la vez, las dos pueden ver el hueco libre antes de que ninguna haya guardado, y la
pista acaba reservada dos veces. Se evita con dos barreras:
: coge el permiso de escritura antes de
comprobar. La segunda petición espera su turno y, cuando le toca, ya ve el hueco ocupado.
Triggers en la base de datos: rechazan cualquier reserva activa que pise a otra,
aunque el código PHP tuviera un fallo.
Un test lanza 8 procesos de PHP contra el mismo turno en el mismo instante y comprueba que
gana uno y los otros 7 reciben el aviso de "ocupado". Cambiando por
Los cierres siguen la misma idea: además de la comprobación en PHP, otro trigger
 rechaza cualquier reserva que caiga dentro de un cierre.
Dos intervalos se pisan si y. Con estricto, una
reserva de 10:00 a 11:00 y otra de 11:00 a 12:00 pueden convivir.
Administración: cómo está hecha
Permisos: el rol se guarda en la tabla y se vuelve a leer en cada
petición; quitarle el rol a alguien tiene efecto en su siguiente clic. Cada ruta de
llama a: sin sesión manda a entrar y con sesión de socio da 403.
Migraciones: la versión 2 del esquema añade las tablas y y tres
columnas a (,, ) con. Una base
de datos creada ayer se actualiza sola al arrancar, sin perder nada.
Transacciones anidables: crear un cierre cancela reservas, y cancelar ya abre su propia
transacción. SQLite no admite dentro de, así que
recuerda qué conexiones tienen una abierta y, dentro, solo ejecuta el código: o se
guarda todo o no se guarda nada.
Reservas fijas: se guardan como reservas normales (con ), así la agenda, los
triggers y la comprobación de huecos funcionan sin cambios. El precio es proporcional a lo
que duran (2 h en una pista de turnos de 60 min a 10 = 20 ). Al confirmar se vuelve a
planificar dentro de la transacción, por si alguien reservó entre la vista previa y el clic.
Cierres en la agenda: un cierre general y otro de una pista pueden solaparse, y la
cuadrícula necesita tramos que no se pisen; los recorta al horario de
cada pista y fusiona los que se tocan antes de mezclarlos con las reservas.
Lista de espera, calendario y estadísticas: cómo están hechos
Un aviso en vez de una dependencia: no conoce la lista de espera. Expone
y llama a esas funciones cada vez que cancela algo; conecta ahí
Así cualquier forma de cancelar (el socio, la administración, un
cierre, anular una fija) avisa a la cola sin repetir código.
Todo o nada: la asignación ocurre dentro de la transacción de la cancelación. Si algo
falla, ni se cancela ni se reasigna. Para reservar al de la cola se usa el mismo
que la web, con todas sus reglas y triggers.
El orden importa: al crear un cierre que pisa reservas, primero se guarda el cierre y
luego se cancelan. Al revés, la lista de espera habría dado el hueco a otro socio un
instante antes de cerrarlo (hay un test que lo comprueba).
iCalendar (RFC 5545): horas en UTC  para no tener que describir la
zona horaria;,, y saltos de línea escapados; líneas de 75 bytes como
máximo, partidas sin cortar una ñ por la mitad; saltos CRLF; el mismo siempre, para
que reimportar actualice el evento en vez de duplicarlo.
Ocupación = minutos reservados / minutos abiertos. Los abiertos son el horario de cada
pista menos sus cierres , día a día; por horas, cada intervalo se
reparte entre las horas que toca ( 30, 60 y 30 minutos) y los
ingresos de una reserva se reparten en proporción. Se mide en minutos y no en turnos porque
cada pista tiene su duración. En la página, las barras son: la cabecera CSP
prohíbe los estilos en línea.
CSV para Excel en español: separador (la coma es el decimal), BOM UTF-8 para que
Pádel no salga como PÃ¡del, y protección contra inyección de fórmulas: un socio
llamado se exporta como para que la hoja de
cálculo lo lea como texto.
Concurrencia en una base de datos: por qué comprobar y guardar son dos pasos, y cómo
y los triggers lo convierten en uno (y un test con 8 procesos que lo
Autenticación sin framework:, renovar el id de sesión, CSRF, cookies
bloqueo por intentos y redirecciones solo a rutas internas.
Modelar el tiempo: horas como minutos desde medianoche, solapes con estricto,
cambios de hora, zonas horarias en y plazos (hasta 2 horas antes).
Evolucionar un esquema: migraciones numeradas con y
transacciones anidables, sin perder los datos de ayer.
Exportar datos con cuidado: formatos estándar (iCalendar, CSV) y sus trampas
bytes frente a caracteres, codificación y fórmulas maliciosas.
