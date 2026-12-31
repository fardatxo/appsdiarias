# agrupamiento — aprendizaje no supervisado desde cero

> 🚧 **En curso** (día 1 de 4). Plan completo en [PLAN.md](PLAN.md).

Proyecto de inteligencia artificial en Python. En los proyectos de IA anteriores del repo el
modelo aprendía de ejemplos **con la respuesta** (aprendizaje supervisado). Aquí el algoritmo
recibe solo los datos, sin etiquetas, y tiene que **descubrir grupos** por sí mismo. Es lo que
se usa para segmentar clientes, comprimir colores de una imagen, organizar documentos o
encontrar datos raros.

Todo está implementado a mano con numpy y comprobado contra scikit-learn.

## Qué hay hoy (día 1)

- **Conjuntos de datos**: sintéticos generados por código (manchas, rejilla de 15 manchas,
  nubes alargadas, lunas y círculos) y reales de scikit-learn (iris, vino y dígitos 8×8).
- **k-means** con el algoritmo de Lloyd, inicialización aleatoria o **k-means++**, varios
  inicios y tratamiento de grupos vacíos.
- **Métricas** hechas a mano: inercia, silueta, ARI, NMI y pureza (iguales a las de
  scikit-learn, lo comprueban los tests).
- **Elegir k**: barrido con el método del codo (automático) y la silueta.
- **CLI** con 6 subcomandos y **44 tests**.

## Cómo ejecutarlo

```bash
pip install -r requirements.txt
python main.py conjuntos                          # lista los conjuntos de datos
python main.py agrupar vino --estandarizar        # k-means con métricas y tabla de aciertos
python main.py agrupar iris -k 4 --centros        # otro k y los centros encontrados
python main.py elegir-k manchas                   # codo y silueta para k = 2..10
python main.py inicios rejilla                    # aleatorio vs k-means++
python main.py comparar-sklearn                   # nuestros resultados frente a scikit-learn
python main.py graficas                           # regenera las PNG de graficas/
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

### Comparación con scikit-learn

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
│   ├── kmeans.py            # k-means: Lloyd, aleatorio, k-means++, varios inicios
│   ├── metricas.py          # inercia, silueta, ARI, NMI, pureza, contingencia
│   ├── seleccion.py         # barrido de k, codo, comparación de inicios
│   └── graficas.py          # gráficas PNG con matplotlib
├── graficas/                # PNG generadas con `python main.py graficas`
├── tests/test_dia1.py       # 44 tests
├── PLAN.md
└── requirements.txt
```
