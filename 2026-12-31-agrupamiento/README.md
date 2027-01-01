# agrupamiento — aprendizaje no supervisado desde cero

> 🚧 **En curso** (día 2 de 4). Plan completo en [PLAN.md](PLAN.md).

Proyecto de inteligencia artificial en Python. En los proyectos de IA anteriores del repo el
modelo aprendía de ejemplos **con la respuesta** (aprendizaje supervisado). Aquí el algoritmo
recibe solo los datos, sin etiquetas, y tiene que **descubrir grupos** por sí mismo. Es lo que
se usa para segmentar clientes, comprimir colores de una imagen, organizar documentos o
encontrar datos raros.

Todo está implementado a mano con numpy y comprobado contra scikit-learn.

## Qué hay hasta ahora

### Día 2: reducción de dimensionalidad

- **PCA desde cero con la SVD**: varianza explicada y acumulada, elegir cuántas componentes
  por número o por fracción de varianza, proyección, reconstrucción y **blanqueo**. Da
  exactamente lo mismo que scikit-learn (también el signo de cada componente).
- **Compresión de dígitos**: error de reconstrucción según el nº de componentes y cuánto
  ocupa; las componentes vistas como imágenes.
- **k-means después de PCA**: ¿agrupar en menos dimensiones mejora o empeora?
- **k-means mini-batch**: hasta 90 veces más rápido con 300 000 puntos y solo un 0,07 % más
  de inercia.
- 5 subcomandos nuevos, 7 gráficas nuevas y **32 tests nuevos (76 en total)**.

### Día 1: k-means

- **Conjuntos de datos**: sintéticos generados por código (manchas, rejilla de 15 manchas,
  nubes alargadas, lunas y círculos) y reales de scikit-learn (iris, vino y dígitos 8×8).
- **k-means** con el algoritmo de Lloyd, inicialización aleatoria o **k-means++**, varios
  inicios y tratamiento de grupos vacíos.
- **Métricas** hechas a mano: inercia, silueta, ARI, NMI y pureza (iguales a las de
  scikit-learn, lo comprueban los tests).
- **Elegir k**: barrido con el método del codo (automático) y la silueta.
- **CLI** con 6 subcomandos y 44 tests.

## Cómo ejecutarlo

```bash
pip install -r requirements.txt
python main.py conjuntos                          # lista los conjuntos de datos
python main.py agrupar vino --estandarizar        # k-means con métricas y tabla de aciertos
python main.py agrupar iris -k 4 --centros        # otro k y los centros encontrados
python main.py elegir-k manchas                   # codo y silueta para k = 2..10
python main.py inicios rejilla                    # aleatorio vs k-means++
python main.py comparar-sklearn                   # nuestros resultados frente a scikit-learn
python main.py pca vino --estandarizar -q 2       # varianza por componente y pesos de los rasgos
python main.py comprimir                          # comprimir los dígitos con q componentes
python main.py kmeans-pca digitos                 # k-means tras reducir a q componentes
python main.py kmeans-pca vino --estandarizar --blanquear
python main.py minibatch --tamanos 1000 100000    # k-means normal vs mini-batch
python main.py comparar-pca                       # nuestra PCA frente a scikit-learn
python main.py graficas                           # regenera las PNG de graficas/ (~20 s)
python -m pytest -q                               # tests
```

Todo usa la semilla 0 por defecto (`--semilla N` para cambiarla), así que los resultados de
abajo salen idénticos al ejecutarlo.

## Conceptos

### k-means

Busca `k` centros de forma que cada punto quede cerca de su centro. Lo que minimiza es la
**inercia**: la suma de las distancias al cuadrado de cada punto a su centro. El algoritmo
de Lloyd repite dos pasos hasta que nada cambia:

1. **Asignación**: cada punto se une al centro más cercano.
2. **Actualización**: cada centro se mueve a la media de sus puntos.

Ninguno de los dos pasos puede subir la inercia, así que siempre converge... pero a un
**mínimo local**, que depende de dónde empezaron los centros:

![Pasos de Lloyd que acaban bien](graficas/pasos_lloyd.png)

Con otra semilla, dos centros empiezan en la misma mancha y ya no salen de ahí (inercia 3172
frente a 729):

![Pasos de Lloyd que acaban en un mal mínimo](graficas/pasos_lloyd_malo.png)

### k-means++ y varios inicios

Dos remedios: **k-means++** elige el primer centro al azar y cada siguiente con probabilidad
proporcional a la distancia² al centro más cercano ya elegido (los puntos lejanos tienen más
opciones, así que los centros empiezan repartidos), y **varios inicios** repite todo y se
queda con la menor inercia. En la rejilla de 15 manchas, con un solo inicio:

| inicio     | inercia media | peor  | iteraciones medias | malos mínimos |
|------------|--------------:|------:|-------------------:|--------------:|
| aleatorio  | 231,0         | 396,0 | 8,8                | 92 %          |
| k-means++  | 158,6         | 280,3 | 5,8                | 65 %          |

(mejor inercia vista: 88,8; "malo" = más de un 1 % por encima). k-means++ no garantiza el
óptimo, pero acierta más y converge antes. Con 10 inicios (lo que se usa por defecto) la
rejilla se resuelve perfectamente: ARI 1,000.

![Aleatorio vs k-means++](graficas/inicios_rejilla.png)

### Cómo medir un agrupamiento

- **Inercia**: siempre baja al subir k (con k = n vale 0), así que sola no sirve para elegir k.
- **Silueta** de un punto: `a` = distancia media a los de su grupo, `b` = distancia media al
  grupo vecino más cercano, `s = (b − a) / max(a, b)`. Cerca de 1 = bien agrupado, 0 = en la
  frontera, negativa = seguramente en el grupo equivocado. No necesita etiquetas.
- **ARI** (índice de Rand ajustado): compara con las clases reales mirando **pares** de
  puntos (¿están juntos en las dos particiones o separados en las dos?) y se corrige para que
  agrupar al azar dé 0. Vale 1 si coinciden, numeren como numeren los grupos.
- **NMI** (información mutua normalizada) y **pureza**: otras dos formas de comparar con las
  clases reales. Las etiquetas reales **nunca** las ve el algoritmo, solo la evaluación.

![Diagrama de silueta de iris](graficas/silueta_iris.png)

### Elegir k

- **Codo**: se dibuja la inercia según k y se busca dónde deja de bajar mucho (el código lo
  detecta como el punto más alejado de la recta entre el primero y el último).
- **Silueta**: el k con mayor silueta media.

| conjunto               | k real | codo | mejor silueta |
|------------------------|-------:|-----:|--------------:|
| manchas                | 4      | 4    | 4             |
| rejilla (k = 10..20)   | 15     | 15   | 15            |
| vino (estandarizado)   | 3      | 4    | 3             |
| iris (estandarizado)   | 3      | 5    | 2             |

En iris dos de las especies (versicolor y virginica) se solapan, así que la silueta prefiere
k = 2: los datos de verdad no siempre tienen los grupos que dicen sus etiquetas.

![Elegir k en manchas](graficas/elegir_k_manchas.png)
![Elegir k en iris](graficas/elegir_k_iris.png)

### Estandarizar (o no)

k-means usa la distancia euclídea, que suma todos los rasgos tal cual. En el vino la prolina
se mide en cientos y otros rasgos en décimas, así que sin estandarizar decide casi todo la
prolina:

| conjunto | sin estandarizar (ARI) | estandarizado (ARI) |
|----------|-----------------------:|--------------------:|
| vino     | 0,371                  | **0,897**           |
| iris     | **0,730**              | 0,620               |

Pero en iris pasa lo contrario: las medidas de pétalo, que son las que mejor separan las
especies, también son las que más varían; al estandarizar se les quita peso frente a la
anchura del sépalo, que apenas ayuda. Estandarizar es lo razonable por defecto, no una regla
que siempre mejora.

### Dónde falla k-means

k-means asume grupos **redondos y de tamaño parecido** (cada punto va al centro más cercano,
así que las fronteras son rectas). Con otras formas falla:

![k-means en cuatro conjuntos](graficas/galeria_kmeans.png)

| conjunto  | ARI  |
|-----------|-----:|
| manchas   | 1,00 |
| alargadas | 0,46 |
| lunas     | 0,32 |
| círculos  | 0,00 |

Los días 3 y 4 llegan métodos que sí pueden con estas formas (mezclas gaussianas, DBSCAN y
agrupamiento jerárquico).

### PCA: resumir muchos rasgos en pocas direcciones

Un dígito tiene 64 píxeles, pero muchos van juntos (si el trazo pasa por un píxel, casi
seguro pasa por el de al lado). **PCA** (análisis de componentes principales) busca las
direcciones en las que los datos varían más:

- La **1ª componente** es la dirección de máxima varianza; la 2ª, la de máxima varianza
  entre las perpendiculares a la 1ª; y así hasta tener tantas como rasgos.
- Proyectar en las `q` primeras da `q` números por muestra en vez de 64, perdiendo lo menos
  posible. Las nuevas coordenadas **no están correlacionadas** entre sí (los tests lo comprueban).

Cómo se calcula: se centran los datos (se resta la media) y se hace la **SVD**
`Xc = U·S·Vᵀ`. Las filas de `Vᵀ` son las componentes y la varianza de cada una es
`S² / (n − 1)`. El signo de cada dirección es arbitrario, así que se fija con el mismo
convenio que scikit-learn para que las proyecciones coincidan exactamente:

| datos            | q | varianza explicada (propia / sklearn) | diferencia máxima en la proyección | con blanqueo |
|------------------|--:|--------------------------------------:|-----------------------------------:|-------------:|
| iris (estand.)   | 4 | 100,00 % / 100,00 %                   | 2,4·10⁻¹⁵                          | 2,3·10⁻¹⁴    |
| vino (estand.)   | 5 | 80,16 % / 80,16 %                     | 1,4·10⁻¹⁴                          | 1,5·10⁻¹⁴    |
| dígitos          | 5 | 54,50 % / 54,50 %                     | 3,2·10⁻¹³                          | 3,0·10⁻¹⁴    |

**Varianza explicada**: qué fracción de la variación total recoge cada componente. En el
vino basta con 2 componentes para el 55 % y 8 para el 90 %; en los dígitos hacen falta 21
para el 90 % y 41 para el 99 %:

![Varianza explicada](graficas/varianza_explicada.png)

Proyectados en las 2 primeras componentes, las 3 bodegas del vino ya se separan casi solas,
y en los dígitos se ven zonas por clase (el 0 abajo, el 4 y el 6 a la derecha, el 3 a la izquierda) aunque muchas se
solapan: dos números no bastan para 10 clases.

![Proyección a 2D con PCA](graficas/proyeccion_pca.png)

**Qué mide cada componente.** En el vino, la CP1 combina flavonoides (0,42), fenoles
totales (0,39) y OD280 (0,38); la CP2, intensidad del color (0,53), alcohol (0,48) y
prolina (0,36) (`python main.py pca vino --estandarizar`). En los dígitos cada componente es
una "imagen" de 64 píxeles: moverse por ella enciende los azules y apaga los rojos.

![Componentes de los dígitos](graficas/componentes_digitos.png)

### Comprimir y reconstruir

Reconstruir = volver de las `q` coordenadas a los 64 píxeles (`coordenadas · componentes +
media`). Lo que se pierde es exactamente la varianza de las componentes descartadas (un
test lo comprueba). Para guardar los 1797 dígitos con `q` componentes hacen falta las
coordenadas (1797·q), las componentes (q·64) y la media (64):

| q  | varianza | error cuadrático medio por píxel | tamaño frente al original |
|---:|---------:|---------------------------------:|--------------------------:|
| 2  | 28,5 %   | 13,42                            | 3,3 %                     |
| 5  | 54,5 %   | 8,54                             | 8,1 %                     |
| 10 | 73,8 %   | 4,91                             | 16,2 %                    |
| 20 | 89,4 %   | 1,98                             | 32,4 %                    |
| 40 | 98,8 %   | 0,22                             | 64,8 %                    |

(Los píxeles van de 0 a 16.) Con 10 componentes, un 16 % del tamaño, los dígitos ya se
reconocen; con 20 casi no se distinguen del original:

![Reconstrucción de dígitos](graficas/reconstruccion_digitos.png)
![Error de reconstrucción](graficas/error_reconstruccion.png)

### ¿k-means funciona mejor después de PCA?

A veces sí. Quitar las últimas componentes quita sobre todo ruido, y k-means trabaja con
menos dimensiones (más rápido):

| dígitos, q | varianza | ARI   |   | vino (estand.), q | varianza | ARI   |
|-----------:|---------:|------:|---|------------------:|---------:|------:|
| 2          | 28,5 %   | 0,392 |   | 1                 | 36,2 %   | 0,505 |
| 5          | 54,5 %   | 0,555 |   | 2                 | 55,4 %   | 0,895 |
| 10         | 73,8 %   | 0,652 |   | 4                 | 73,6 %   | 0,847 |
| 20         | 89,4 %   | **0,672** |   | 6             | 85,1 %   | 0,897 |
| 64 (todo)  | 100 %    | 0,663 |   | 13 (todo)         | 100 %    | 0,897 |

En los dígitos, con 20 componentes se agrupa un poco mejor que con los 64 píxeles (0,672
frente a 0,663) y el ajuste tarda la mitad. En el vino, con **solo 2** componentes ya se
llega a 0,895, casi lo mismo que con los 13 rasgos. Pero quedarse corto es peor que no
reducir: con 1 componente se pierde la mitad del acierto.

![ARI de k-means tras PCA](graficas/kmeans_tras_pca.png)

**Blanqueo**: además de proyectar, divide cada componente por su desviación para que todas
tengan varianza 1 (la covarianza pasa a ser la identidad). Así una dirección con poca
varianza pesa tanto como una con mucha. En el vino ayuda (ARI 0,912 con q = 2, 0,935 con
q = 10, frente a 0,897 sin reducir); en los dígitos, con q = 20, empeora (0,586 frente a
0,672), porque da tanto peso a componentes que son casi ruido como a las importantes.

### k-means mini-batch

Cada iteración de Lloyd recorre **todos** los puntos. El mini-batch toma lotes de 256
puntos al azar y mueve cada centro hacia los puntos del lote que le tocan con un paso
`1 / (puntos que ha recibido)`, así que cada centro acaba siendo la media de lo que ha
visto. Como el mini-batch tampoco sale de un mal mínimo local, los centros iniciales salen
de un k-means normal (25 inicios) sobre una muestra de 768 puntos, que es barato.

En la rejilla de 15 manchas, frente a k-means normal con 10 inicios (tiempos medidos en
esta máquina, cambian de una a otra):

| puntos  | k-means | mini-batch | veces más rápido | inercia de más | ARI (ambos) |
|--------:|--------:|-----------:|-----------------:|---------------:|------------:|
| 1 000   | 0,020 s | 0,050 s    | 0,4              | 0,04 %         | 1,000       |
| 10 000  | 0,210 s | 0,056 s    | 3,8              | 0,04 %         | 1,000       |
| 100 000 | 2,857 s | 0,067 s    | 42,5             | 0,07 %         | 1,000       |
| 300 000 | 8,308 s | 0,092 s    | 90,4             | 0,07 %         | 1,000       |

El mini-batch cuesta casi lo mismo con 1 000 que con 300 000 puntos (los 100 pasos de 256
son siempre iguales; solo crece la asignación final). Con pocos datos no compensa. En la
primera versión, que empezaba con k-means++ sin más, el mini-batch caía a menudo en un mal
mínimo (el doble de inercia; en 3 de 4 semillas con 10 000 puntos); con el inicio sobre la
muestra, en 30 semillas y con 1 000, 10 000 y 100 000 puntos, ninguna.

![k-means normal vs mini-batch](graficas/minibatch.png)

### Comparación de k-means con scikit-learn

Datos estandarizados, k = clases reales, 10 inicios:

| datos   | k  | inercia propia | inercia sklearn | ARI   | silueta | NMI   |
|---------|---:|---------------:|----------------:|------:|--------:|------:|
| manchas | 4  | 83,34          | 83,34           | 0,996 | 0,737   | 0,993 |
| rejilla | 15 | 21,68          | 21,68           | 1,000 | 0,693   | 1,000 |
| iris    | 3  | 139,82         | 139,82          | 0,620 | 0,460   | 0,659 |
| vino    | 3  | 1277,93        | 1277,93         | 0,897 | 0,285   | 0,876 |
| dígitos | 10 | 69512,78       | 69405,50        | 0,463 | 0,147   | 0,617 |

Las métricas propias (ARI, silueta, NMI) coinciden con las de scikit-learn en todas las
filas. La inercia es la misma salvo en dígitos, donde scikit-learn encuentra un mínimo local
un 0,15 % mejor con sus semillas: en 64 dimensiones hay muchos mínimos parecidos.

## Estructura

```
2026-12-31-agrupamiento/
├── main.py                  # CLI (argparse) con los subcomandos
├── agrupamiento/
│   ├── datos.py             # conjuntos sintéticos y reales, estandarizador
│   ├── metricas.py          # inercia, silueta, ARI, NMI, pureza, contingencia
│   ├── kmeans.py            # k-means: Lloyd, aleatorio, k-means++, varios inicios, mini-batch
│   ├── pca.py               # PCA con la SVD: proyectar, reconstruir, blanquear
│   ├── reduccion.py         # experimentos: k-means tras PCA, mini-batch vs normal
│   ├── seleccion.py         # barrido de k, codo, comparación de inicios
│   └── graficas.py          # gráficas PNG con matplotlib
├── graficas/                # PNG generadas con `python main.py graficas`
├── tests/
│   ├── test_dia1.py         # 44 tests
│   └── test_dia2.py         # 32 tests
├── PLAN.md
└── requirements.txt
```
