# modelo-lenguaje 🗣️

> ✅ Proyecto terminado (4 días). Plan e hitos en [PLAN.md](PLAN.md).

Un **mini modelo de lenguaje desde cero** en Python: aprende de un montón de frases qué
palabra (o qué letra) suele venir después de otras, y con eso puntúa frases, autocompleta e
inventa texto nuevo. Es la misma pregunta que se hacen los grandes modelos de lenguaje
—*¿qué viene después?*— pero a escala de juguete, para entender cada pieza.

Tecnologías: Python 3, numpy (también para la red neuronal, sin PyTorch), matplotlib, pytest
y `http.server` de la librería estándar para la demo web.

Lo que hay dentro, de lo más sencillo a lo más avanzado:

1. **n-gramas** que cuentan qué palabra sigue a cuál, con suavizado sencillo (día 1).
2. **Suavizado de verdad**: interpolación con EM, *backoff* y Kneser-Ney (día 2).
3. Una **red neuronal con embeddings** hecha a mano con numpy, que aprende la concordancia
   a larga distancia que los n-gramas no ven (día 3).
4. **Búsqueda en haz** para encontrar la frase más probable y una **demo web** para jugar
   con todo: autocompletar, generar, puntuar frases (día 4).

![Demo web](graficas/demo_web.png)

## La idea: predecir lo siguiente

Un modelo de lenguaje da una probabilidad a cada continuación posible:

```
"los gatos que duermen ___"   →   hacia 19 %, en 18 %, por 12 %, llevan 8 %, comen 6 %...
```

La probabilidad de una frase entera es el producto de esas probabilidades, palabra a palabra:

```
P(los gatos comen) = P(los) · P(gatos | los) · P(comen | los gatos) · P(fin | ... comen)
```

### n-gramas: solo importan las últimas n-1 palabras

El modelo más sencillo supone que para adivinar la siguiente palabra basta con mirar las
**n-1 anteriores** (es una cadena de Markov). Con n=3 (trigramas):

```
P(comen | los gatos)  =  veces que aparece "los gatos comen" / veces que aparece "los gatos"
```

Entrenar es **contar**. Se añaden marcas de inicio `<s>` y de fin `</s>` para que el modelo
aprenda también cómo empiezan y cómo acaban las frases.

### El problema de los ceros y el suavizado

Si un trigrama no salió nunca en el entrenamiento, su probabilidad es 0, y basta un 0 para
que la frase entera valga 0. Con n grande casi todo está sin ver: con 5-gramas, el 32 % de
las palabras de test son "imposibles" para el modelo sin suavizar (MLE). Soluciones de hoy:

- **Laplace**: sumar 1 a todas las cuentas. Funciona, pero regala demasiado a lo no visto.
- **add-k**: sumar un k pequeño (0,01). El k se elige con la parte de *validación*.

Día 2: interpolación, *backoff* y Kneser-Ney, que lo hacen mucho mejor ([más abajo](#día-2-suavizado-de-verdad)).

### La métrica: perplejidad

```
perplejidad = exp( − media de log P(cada palabra de test) )
```

Se lee como **"entre cuántas palabras duda el modelo"** en cada paso. Uno que acierta siempre
con seguridad tiene perplejidad 1; uno que reparte a partes iguales entre 100 palabras, 100.
Cuanto más baja, mejor. Se mide siempre en frases que el modelo no ha visto.

## Los dos corpus

**Gramática de juguete** (`lenguaje/gramatica.py`). Frases generadas por código con
concordancia de género y número, adjetivos, complementos y oraciones de relativo:

```
una cocinera que salta hacia la cocina busca los panes.
un profesor que canta por la escuela come unas manzanas hacia el parque.
```

Como la fuente es nuestra, sabemos la probabilidad **exacta** de cada frase. Eso da dos
cosas que con texto real no se tienen: la **perplejidad mínima posible** (la del modelo
perfecto) y un **reconocedor** que dice si una frase inventada es gramatical.

**Los README del propio repo** (`datos/readmes.txt`, 95 KB): la prosa de los 15 proyectos
anteriores, limpia de código y tablas con `herramientas/preparar_corpus.py`. Texto real, a
nivel de palabras o de **caracteres**.

## Resultados del día 1

Gramática: 5000 frases de train, 1000 de validación y 1000 de test.

| n | MLE | ceros MLE | Laplace | add-k | k elegido |
|---|---|---|---|---|---|
| 1 | 48,00 | 0 % | 48,00 | 48,00 | 0,0003 |
| 2 | ∞ | 0,1 % | 7,31 | 6,28 | 0,003 |
| **3** | ∞ | 4,8 % | 9,95 | **5,75** | 0,01 |
| 4 | ∞ | 17,7 % | 17,74 | 9,15 | 0,03 |
| 5 | ∞ | 31,6 % | 26,68 | 14,11 | 0,01 |
| *Fuente real* | | | | *4,38* | |

![Perplejidad según n](graficas/perplejidad_gramatica.png)

- Pasar de unigramas a bigramas lo cambia todo (48 → 6,3): saber la palabra anterior ya
  dice mucho.
- El mejor es n=3 (5,75), aún lejos del 4,38 de la fuente.
- Con n mayor **empeora**: hay muy pocos ejemplos de cada contexto largo, y add-k reparte la
  probabilidad casi al azar entre las palabras no vistas. Con más datos los n grandes sí
  compensan:

![Curva de datos](graficas/curva_datos.png)

README del repo, a nivel de caracteres (1336 frases de train): el mejor es n=4 con
perplejidad **6,40** (frente a 23,96 sin contexto). A nivel de palabras el corpus es
demasiado pequeño: hay 2554 palabras distintas para 16 668 de entrenamiento.

![Perplejidad README](graficas/perplejidad_readmes.png)

### ¿Inventa frases correctas?

500 frases generadas por cada modelo add-k, comprobadas con el reconocedor:

| n | gramaticales | copiadas del train | nuevas y gramaticales |
|---|---|---|---|
| 1 | 0 % | 0 % | 0 % |
| 2 | 8,6 % | 3,4 % | 5,2 % |
| **3** | **63,2 %** | 16,2 % | **47,0 %** |
| 4 | 19,0 % | 10,6 % | 8,4 % |
| 5 | 25,0 % | 20,2 % | 4,8 % |

![Calidad de la generación](graficas/calidad_generacion.png)

Los trigramas inventan casi la mitad de las veces frases correctas **que no estaban en el
entrenamiento**: han aprendido algo de las reglas. Con n=4-5, en cuanto el modelo se sale de
lo visto, add-k le da a todas las palabras la misma probabilidad y sale una ensalada:

```
✗ un perro feliz que espera mira un pan perro un cocina sopas los negra comen ...
```

### Lo que un trigrama no puede saber

```
$ python main.py siguiente "los gatos que duermen por el parque"
contexto ['el', 'parque'] (visto 399 veces en train)
      '.'   76,0 %
   'come'    2,0 %    ← singular, aunque el sujeto es "los gatos"
  'comen'    1,5 %
```

El trigrama solo ve "el parque", así que no sabe que el sujeto era plural. Esa dependencia a
larga distancia es lo que intentará aprender la red neuronal del día 3.

## Día 2: suavizado de verdad

add-k tiene un defecto de fondo: cuando el contexto largo no se ha visto, reparte la
probabilidad **por igual** entre todas las palabras. Pero aunque "el gato que corre por" no
se haya visto nunca, "corre por" sí, y sabe muchísimo. La idea de hoy es **combinar
n-gramas de varios tamaños**: si el contexto largo sabe poco, preguntar al corto.

| Método | Cómo combina los órdenes |
|---|---|
| **Interpolado** (Jelinek-Mercer) | `P = λ3·P(w│a b) + λ2·P(w│b) + λ1·P(w) + λ0·uniforme`, siempre. Los λ se aprenden en validación con **EM** |
| **Backoff** (estilo Katz) | Si el trigrama se vio, su cuenta menos un descuento D. Si no, se "retrocede" al bigrama con la probabilidad descontada |
| **Descuento absoluto** | A cada cuenta se le resta D y lo quitado se reparte *siempre* según el orden inferior |
| **Kneser-Ney** | Lo mismo, pero los órdenes inferiores usan **cuentas de continuación** |

**El algoritmo EM** (en `Interpolado.ajustar_lambdas`) es la forma de elegir los λ sin
probar a ciegas: para cada palabra de validación mira qué parte de la probabilidad aporta
cada orden (paso E) y pone cada λ igual a esa parte media (paso M). Se repite hasta que no
cambian; cada vuelta la verosimilitud sube. En la gramática con n=3 aprende
`λ3 = 0,79, λ2 = 0,21, λ1 ≈ 0`: el trigrama casi siempre basta.

**El descuento D** no se elige a mano: `D = n1 / (n1 + 2·n2)`, con n1 y n2 los n-gramas
vistos 1 y 2 veces (Ney, 1994). Si hay muchos vistos una sola vez, el modelo se fía menos.

**Kneser-Ney y "San Francisco".** "Francisco" sale mucho, pero casi siempre detrás de
"San". Si el modelo tiene que recurrir al unigrama es porque el contexto *no* era "San"... y
ahí "Francisco" es rara. Kneser-Ney no cuenta cuántas veces sale una palabra, sino **detrás
de cuántas palabras distintas** sale (`N1+(• w)`). Es el mejor suavizado clásico.

### Resultados

Perplejidad en test (`python main.py comparar`):

| Gramática, n | add-k | interpolado | backoff | desc. absoluto | **Kneser-Ney** |
|---|---|---|---|---|---|
| 2 | 6,28 | 6,29 | 6,32 | 6,31 | 6,30 |
| **3** | 5,75 | 5,20 | 5,11 | 5,05 | **4,98** |
| 4 | 9,15 | 5,20 | 5,46 | 5,51 | 5,24 |
| 5 | 14,11 | 5,19 | 5,81 | 5,89 | 5,36 |
| *Fuente real* | | | | | *4,38* |

![Suavizados en la gramática](graficas/suavizados_gramatica.png)

| README a nivel de caracteres, n | add-k | interpolado | backoff | desc. absoluto | **Kneser-Ney** |
|---|---|---|---|---|---|
| 4 | 6,40 | 5,53 | 5,53 | 5,55 | 5,29 |
| 6 | 11,15 | 4,77 | 5,15 | 5,28 | 4,51 |
| **7** | 16,71 | 4,74 | 5,43 | 5,54 | **4,51** |
| 8 | 23,37 | 4,72 | 5,76 | 5,74 | 4,51 |

![Suavizados en los README](graficas/suavizados_readmes.png)

- Kneser-Ney gana en los dos corpus: gramática 5,75 → **4,98** (de los 1,37 puntos que
  separaban add-k de la fuente real, recupera más de la mitad) y caracteres 6,40 → **4,51**.
- Con n grande **ya no empeora**: add-k se hundía (14,11 con n=5) y los demás se quedan
  casi planos, porque cuando el contexto largo no sabe nada se apoyan en el corto.
- El interpolado, con un solo juego de λ, aguanta mejor los n muy grandes que KN con un solo
  D: EM aprende a dar casi 0 a los órdenes que no ayudan (`λ5 = 0,02` en la gramática).

### Se acabó la ensalada de palabras

![Calidad con cada suavizado](graficas/calidad_suavizados.png)

| n | add-k: gramaticales | Kneser-Ney: gramaticales | KN: nuevas y gramaticales |
|---|---|---|---|
| 3 | 63,2 % | 71,2 % | 50,6 % |
| 4 | 19,0 % | 74,2 % | 49,2 % |
| 5 | 25,0 % | **79,6 %** | 48,4 % |

```
$ python main.py generar -n 5 --cuantas 4 --semilla 1
  ✓ las vacas comen un pan en la cocina.
  ✓ un gato grande tiene el pan.
  ✗ el gato que corre hacia la escuela espera en la casa tiene la manzana hacia la cocina.
  ✓ las niñas cantan en la cocina.
```

Con n=5 también copia más frases del entrenamiento (31 %): el contexto largo memoriza.
Por eso el porcentaje de frases **nuevas** y correctas se queda en torno al 50 %.

A nivel de caracteres, un 7-grama de Kneser-Ney ya escribe "en español del repo":

```
$ python main.py generar --corpus readmes --nivel caracteres -n 7 --temperatura 0.6
  El proyecto de 15).
  se quedan solo la de ser "del otro lado de una parte de la forma de verdad (se rompe.
```

### La trampa de `<unk>`

En los README a nivel de palabras, el 8 % de las palabras de test no salen nunca en train y
se convierten en `<unk>`. Si `<unk>` no aparece en el entrenamiento, cada método le da una
probabilidad casi arbitraria, y el que más le regale "gana": con unigramas el backoff saca
228 frente a 377 de los demás, solo porque le da a `<unk>` todo lo descontado.

La solución estándar es `--minimo 2`: las palabras vistas una sola vez en train también
pasan a `<unk>`, y así el modelo **aprende** dónde suele ir una palabra rara. Con eso el
orden vuelve a ser el esperado (`python main.py comparar --corpus readmes --minimo 2`):

| README palabras, n | add-k | interpolado | backoff | desc. absoluto | **Kneser-Ney** |
|---|---|---|---|---|---|
| 1 | 160,54 | 158,32 | 167,24 | 158,32 | 158,32 |
| 2 | 147,25 | 87,67 | 85,92 | 82,47 | 81,80 |
| **3** | 388,02 | 81,25 | 85,58 | 78,02 | **75,47** |

(Las perplejidades solo se pueden comparar entre modelos con el **mismo vocabulario**.)

### Guardar y cargar modelos

```bash
python main.py guardar -n 5 modelos/kn5.json            # 688 KB
python main.py generar --cargar modelos/kn5.json
python main.py siguiente --cargar modelos/kn5.json "los gatos que duermen por el parque"
```

El JSON guarda solo el vocabulario, los parámetros y las cuentas del orden mayor: las de
los órdenes menores, las de continuación y los descuentos se recalculan al cargar (los λ
del interpolado sí se guardan, porque salen de validación). La carpeta `modelos/` no se sube
al repo.

Con n=5 el contexto ya ve "duermen por el parque" y sube el plural (`llevan` 6,2 %,
`tienen` 5,6 %), pero en cuanto la relativa es más larga se pierde otra vez el sujeto. Eso
es lo que intenta la red neuronal del día 3.

## Día 3: un modelo de lenguaje neuronal

Los n-gramas tienen dos límites que ningún suavizado arregla:

1. **Cada palabra es un símbolo aislado.** Saber que "los gatos comen" no ayuda nada con
   "los perros comen": para el modelo "gatos" y "perros" no se parecen en nada.
2. **El contexto largo explota.** Con un vocabulario de V palabras hay V⁴ contextos posibles
   de 4 palabras; casi todos están "sin ver", así que un 5-grama acaba retrocediendo a
   órdenes menores justo cuando más falta le hace mirar lejos.

La solución de Bengio et al. (2003), antepasada directa de los grandes modelos actuales, es
**aprender** la función en vez de contar:

```
las c palabras anteriores ──► embedding de cada una (vector de 16 números, aprendido)
                          ──► se concatenan (c·16 números)
                          ──► capa oculta: h = tanh(x·W1 + b1)        (64 neuronas)
                          ──► una puntuación por palabra: z = h·W2 + b2
                          ──► softmax: P(siguiente = w) = exp(z_w) / Σ exp(z)
```

- **Embedding**: cada palabra empieza con un vector al azar y el entrenamiento lo va
  moviendo. Las palabras que aparecen en los mismos sitios acaban con vectores parecidos,
  y entonces lo que la red aprende de una sirve para las demás.
- **Entrenamiento**: se minimiza la entropía cruzada, −log P(palabra que de verdad viene),
  que es exactamente el logaritmo de la perplejidad. Los gradientes salen con
  *backpropagation* (regla de la cadena, escrita a mano en `perdida_y_gradientes` y
  comprobada con diferencias finitas en los tests) y los pesos se actualizan con **Adam**
  en mini-lotes de 128.
- **Truco de arranque**: el sesgo de salida empieza en log P(w) (la frecuencia de cada
  palabra), así que la red arranca sabiendo lo que sabe un unigrama.
- **Parada temprana**: tras cada época se mide la perplejidad en validación; si en 3
  épocas no mejora se para y se recuperan los pesos de la mejor época.
- Los parámetros crecen **linealmente** con el contexto: 9 447 números con c=1 y 16 615 con
  c=8. Ver 8 palabras atrás solo añade filas a W1, no un contexto nuevo por cada combinación.

### Resultados en la gramática de juguete

`python main.py neuronal` (perplejidad en test, misma partición que los días anteriores):

| modelo | perplejidad | parámetros |
|---|---|---|
| Kneser-Ney n=3 (el mejor de los n-gramas) | 4,98 | — |
| red, contexto 1 | 6,26 | 9 447 |
| red, contexto 2 | 4,65 | 10 471 |
| red, contexto 4 | 4,58 | 12 519 |
| **red, contexto 8** | **4,49** | 16 615 |
| fuente real (el mínimo posible) | 4,38 | |

Con el mismo contexto que un trigrama (2 palabras) la red ya gana a Kneser-Ney (4,65 frente
a 4,98) porque comparte lo aprendido entre palabras parecidas; y, al contrario que los
n-gramas, **mejora al alargar el contexto** en lugar de empeorar. Con 8 palabras queda a solo
0,11 del mínimo teórico.

![Curvas de entrenamiento](graficas/neuronal_entrenamiento.png)

En la primera época ya baja de 7,5 a 5,1; a partir de la novena la validación deja de
mejorar y la parada temprana corta.

### Concordancia a larga distancia

`python main.py concordancia`: 600 **pares mínimos** sacados de la gramática. En
"los gatos que duermen en el parque ___" se mira si el modelo da más probabilidad a
"comen" (correcto) que a "come" (incorrecto). El número lo lleva el verbo de la relativa
("duermen"): a veces está justo antes, y a veces a 4 palabras, tras "en el parque".

| modelo | total | verbo de la relativa a 1 palabra | a 4 palabras |
|---|---|---|---|
| Kneser-Ney n=3 | 76,3 % | 100 % | 52,8 % |
| Kneser-Ney n=5 | 79,3 % | 100 % | 58,8 % |
| Kneser-Ney n=6 | 79,3 % | 100 % | 58,8 % |
| red, contexto 2 | 78,5 % | 100 % | 57,1 % |
| **red, contexto 4** | **100 %** | 100 % | **100 %** |
| red, contexto 8 | 100 % | 100 % | 100 % |

![Concordancia](graficas/neuronal_concordancia.png)

Lo interesante es Kneser-Ney con n=5 y n=6: su contexto **sí** llega hasta "duermen", pero
la combinación exacta "duermen en el parque comen" casi nunca está en train, así que
retrocede a órdenes menores, donde ya no hay sujeto, y acierta poco más que tirando una
moneda. La red, con contexto 4, acierta el 100 %: ha aprendido una **regla** ("verbo en
plural detrás → verbo en plural") que vale para cualquier verbo, lugar y preposición.

### ¿Inventa frases correctas?

500 frases generadas a temperatura 1 (las mismas medidas del día 1):

| modelo | gramaticales | copiadas de train | nuevas y correctas |
|---|---|---|---|
| Kneser-Ney n=3 | 71,2 % | 20,6 % | 50,6 % |
| Kneser-Ney n=5 | 79,6 % | 31,2 % | 48,4 % |
| red, contexto 2 | 74,2 % | 13,8 % | 60,4 % |
| red, contexto 4 | 82,6 % | 14,0 % | 68,6 % |
| **red, contexto 8** | **89,2 %** | 16,4 % | **72,8 %** |

Kneser-Ney n=5 sube en frases correctas **copiando** más; la red sube copiando menos:
generaliza en vez de memorizar.

```text
python main.py guardar -n 9 --suavizado neuronal modelos/red.npz    # 126 KB
python main.py generar --cargar modelos/red.npz --cuantas 6

  ✓ los gatos buscan el pan por la escuela.
  ✓ una abuela salta.
  ✓ el pájaro negro duerme.
  ✓ el perro pequeño mira la sopa vieja en la escuela.
  ✗ niñas niños miran las sopas viejas en la cocina.
  ✓ la vaca duerme en el parque.
```

### Lo que han aprendido los embeddings

`python main.py vecinos gato come negra casa` (similitud del coseno entre embeddings):

```text
  gato  → perro (0,78), abuela (0,74), vecino (0,70), profesor (0,67), vaca (0,66)
  come  → busca (0,91), lee (0,91), tiene (0,90), leen (0,90), lleva (0,90)
  negra → rojo (0,87), pequeño (0,87), negro (0,87), grande (0,83), vieja (0,81)
  casa  → cocina (0,86), jardín (0,83), parque (0,79), mercado (0,75), grandes (0,72)
```

Nadie le ha dicho a la red qué es un sujeto, un verbo o un lugar: lo deduce de dónde
aparece cada palabra. Proyectando los embeddings a 2D con PCA (hecha con la SVD de numpy):

![Mapa de embeddings](graficas/neuronal_embeddings.png)

Cada categoría forma su grupo; los verbos incluso se separan en singular / plural y en
transitivos / intransitivos, que es justo lo que necesita para predecir qué viene después.

### Texto real: aquí gana la mezcla

Con los README del repo hay mucho menos texto (16 668 palabras o 74 943 caracteres de train)
y nada de estructura fija, y la red sola **pierde** contra Kneser-Ney: memoriza el train
(con palabras, en la última época la perplejidad es 33 en train y 86 en validación). Pero los dos modelos se
equivocan en sitios distintos, así que se puede **mezclar** sus probabilidades,
P = a·P_red + (1 − a)·P_KN, eligiendo el peso a en validación (`--suavizado mezcla`):

| README | Kneser-Ney | red | **mezcla** (peso de la red) |
|---|---|---|---|
| palabras (`--minimo 2`, KN n=3, red c=4, 128 neuronas) | 75,47 | 84,64 | **67,51** (0,45) |
| caracteres (KN n=8, red c=8, 128 neuronas) | 4,51 | 6,24 | **4,32** (0,20) |

```bash
python main.py neuronal --corpus readmes --minimo 2 --contexto 4 --oculta 128
python main.py neuronal --corpus readmes --nivel caracteres --n-kn 8 --oculta 128
```

La lección: una red necesita **datos** para aprovechar su flexibilidad. Con poco texto, el
mejor resultado sale de combinarla con el método clásico, no de sustituirlo.

## Día 4: la frase más probable y la demo web

### Búsqueda en haz (*beam search*)

Generar muestreando (días 1-3) da frases variadas. Pero a veces se quiere **la mejor**: la
continuación con mayor probabilidad según el modelo. Probar todas es imposible (con 50
palabras y frases de 10, 50¹⁰ combinaciones), así que hay atajos (`lenguaje/haz.py`):

- **Voraz** (*greedy*): en cada paso, la palabra más probable. Una buena palabra ahora puede
  llevar a un final malo.
- **En haz** de ancho B: se mantienen las B frases a medias más probables; en cada paso se
  alarga cada una con sus B mejores palabras y de las B·B candidatas se quedan las B mejores.
  Con B=1 es la voraz. No es exacta, pero cuanto más ancho menos se equivoca (un test lo
  compara con la fuerza bruta en un vocabulario diminuto).

```text
$ python main.py haz --suavizado neuronal -n 9 "los gatos que" --ancho 3
   -9,13  ✓ los gatos que duermen en el jardín miran el pan.
   -9,19  ✓ los gatos que duermen en el jardín comen el pan.
   -9,20  ✓ los gatos que duermen por el jardín miran el pan.

$ python main.py haz "los gatos que" --ancho 3          # Kneser-Ney, trigramas
   -4,79  ✗ los gatos que duermen en el mercado.
   -4,81  ✗ los gatos que cantan hacia la casa.
   -4,83  ✗ los gatos que duermen en el jardín.
```

La frase **más probable** para Kneser-Ney ni siquiera es gramatical: se ha olvidado del
verbo principal. Un trigrama solo ve "el mercado" cuando decide si poner el punto, así que
no sabe que la oración de relativa sigue abierta. La red, con 8 palabras de contexto, sí.

**Experimento** (`python main.py experimento-haz`): la mejor continuación de 100 comienzos
de frases de test («un perro…», «unas niñas felices…»), según el ancho del haz:

| modelo | voraz (B=1) | B=4 | B=16 | muestrear (T=1) |
|---|---|---|---|---|
| KN n=3: log P media | −4,59 | −3,50 | −2,77 | −8,47 |
| KN n=3: gramaticales | 40 % | 75 % | 93 % | 73 % |
| KN n=5: gramaticales | 56 % | 80 % | 92 % | 80 % |
| **red c=8: log P media** | −7,13 | −5,94 | −3,39 | −8,36 |
| **red c=8: gramaticales** | **100 %** | **100 %** | **100 %** | 93 % |

![Búsqueda en haz](graficas/haz.png)

- Más ancho = frases más probables (izquierda), como se esperaba.
- Pero también **más cortas** (derecha, líneas continuas): de 5,5 a 3,3 palabras con KN.
  Cada palabra multiplica la probabilidad por un número menor que 1, así que "un perro
  duerme." siempre gana a cualquier frase larga. Parte de la "mejora" de gramaticalidad de
  Kneser-Ney con B=16 viene de ahí: es difícil equivocarse en tres palabras.
- La corrección habitual es dividir por la longitud: `puntuación = log P / longitud^α`.
  Con `--alfa 1` (líneas discontinuas) las frases ya no se acortan, y entonces Kneser-Ney
  se queda en un 61 % de frases gramaticales (n=3) frente al **100 %** de la red.
- La frase más probable **no es una frase típica**: las muestreadas tienen una log P mucho
  más baja (−8,4 frente a −3,4) y sin embargo la red acierta el 93 % de las veces. Por eso los
  modelos de lenguaje usan haz para traducir (hay una respuesta "correcta") y muestreo con
  temperatura para escribir (se quiere variedad).

### Demo web

```bash
python main.py web            # o: python web/servidor.py   →   http://localhost:8000
```

Al arrancar entrena tres modelos (unos 6 segundos): la red neuronal y Kneser-Ney en la
gramática de juguete, y un Kneser-Ney de 7-gramas de caracteres con los README del repo.
Cuatro pestañas:

- **Autocompletar**: mientras escribes, las 10 palabras (o letras) más probables con su
  barra. Si estás a mitad de palabra («los ga») completa esa palabra repartiendo la
  probabilidad solo entre las que empiezan así: P(gatos | los, empieza por "ga") = 99,96 %.
  Clic o <kbd>Tab</kbd> para aceptar.
- **Generar**: con temperatura y top-k; cada palabra se colorea según la probabilidad que le
  daba el modelo (verde = la esperaba, rojo = la eligió el azar) y se marca ✓/✗ si es
  gramatical.
- **Puntuar una frase**: probabilidad de cada palabra y qué esperaba el modelo en su lugar.
  Con «los gatos que duermen en el parque **come** el pan.» la red señala «come» (0,2 %)
  y dice que esperaba «comen» (14,3 %).
- **La más probable**: la búsqueda en haz con su ancho y su α.

El servidor (`web/servidor.py`) solo usa `http.server`; la lógica está en una clase `Demo`
sin nada de HTTP, que se prueba aparte. Comprueba cada petición (tipos, rangos, tamaño
máximo) y responde con errores JSON en español. La página es HTML + JavaScript sin
librerías.

## Cómo ejecutarlo

```bash
pip install -r requirements.txt
python main.py corpus                                   # resumen y ejemplos
python main.py evaluar                                  # tabla de perplejidades
python main.py evaluar --corpus readmes --nivel caracteres --n-max 8
python main.py comparar                                 # add-k, interpolado, backoff, KN...
python main.py comparar --corpus readmes --minimo 2 --n-max 4
python main.py generar -n 3 --cuantas 5                 # ✓/✗ = gramatical o no
python main.py generar --corpus readmes --nivel caracteres -n 4 --temperatura 0.6
python main.py siguiente "los gatos que duermen"        # autocompletar
python main.py calidad --suavizado kn                   # ¿cuántas frases inventadas son correctas?
python main.py guardar -n 5 modelos/kn5.json            # y luego --cargar en generar/siguiente
python main.py neuronal                                 # red neuronal frente a Kneser-Ney
python main.py concordancia                             # pares mínimos comen/come
python main.py vecinos gato come casa                   # embeddings más parecidos
python main.py guardar -n 9 --suavizado neuronal modelos/red.npz
python main.py haz "los gatos que" --ancho 5            # la continuación más probable
python main.py haz --suavizado neuronal -n 9 "el perro" --alfa 1
python main.py experimento-haz                          # voraz, haz y muestreo
python main.py web                                      # demo en http://localhost:8000
python main.py graficas                                 # regenera graficas/ (~1 minuto)
python -m pytest -q                                     # 175 tests
```

Opciones de los modelos: `-n` (tamaño del n-grama),
`--suavizado mle|laplace|addk|interpolado|backoff|absoluto|kn|neuronal|mezcla` (por defecto `kn`; la red usa n-1 símbolos de contexto), `--k`
(si no se da, se elige en validación), `--minimo` (apariciones para entrar en el vocabulario), `--temperatura` (más baja = más conservador),
`--top-k` y `--semilla`. `--corpus` admite también la ruta de cualquier `.txt`.

## Estructura

```
main.py                  CLI
lenguaje/gramatica.py    gramática de juguete: generador con probabilidad exacta y reconocedor
lenguaje/corpus.py       tokenizar, partir en frases, train/val/test, cargar corpus
lenguaje/ngramas.py      vocabulario y modelo de n-gramas (MLE, Laplace, add-k), perplejidad
lenguaje/suavizado.py    interpolado (EM), backoff, descuento absoluto y Kneser-Ney
lenguaje/persistencia.py guardar y cargar modelos en JSON (o .npz si son neuronales)
lenguaje/neuronal.py     red con embeddings + tanh + softmax, backprop a mano, Adam, parada temprana
lenguaje/mezcla.py       mezcla de la red con Kneser-Ney (peso elegido en validación)
lenguaje/concordancia.py pares mínimos para medir la concordancia a larga distancia
lenguaje/generar.py      muestreo con temperatura y top-k (y la probabilidad de cada elección)
lenguaje/haz.py          búsqueda voraz y en haz, con normalización por longitud
lenguaje/evaluar.py      crear modelos por nombre, elegir k, comparar, calidad, mapa de embeddings
lenguaje/graficas.py     gráficas PNG
herramientas/preparar_corpus.py   crea datos/readmes.txt a partir de los README del repo
web/servidor.py          demo web: clase Demo (lógica) + http.server (API JSON)
web/index.html           la página: autocompletar, generar, puntuar y haz
tests/                   pytest (un fichero por día)
```

Todo es reproducible: las frases, las particiones, los pesos iniciales de la red, el orden de
los mini-lotes y la generación usan semillas fijas.

## Qué se aprende

- **Un modelo de lenguaje es una distribución de probabilidad sobre lo siguiente.** Con
  eso se puntúan frases, se autocompleta, se genera texto y se busca la frase más probable.
  Los grandes modelos actuales hacen exactamente esto, solo que a escala gigante.
- **La perplejidad mide lo bien que predice** ("entre cuántas palabras duda"), siempre en
  datos que no ha visto. Tener una fuente con probabilidad exacta (la gramática de juguete)
  permite saber cuánto falta para el modelo perfecto: KN 4,98, red 4,49, mínimo 4,38.
- **El suavizado es lo que hace funcionar a los n-gramas**: lo no visto no puede valer 0.
  Combinar órdenes (interpolación con EM, Kneser-Ney) gana con mucho a sumar k.
- **Los embeddings generalizan**: una red que aprende un vector por palabra comparte lo
  aprendido entre palabras parecidas y puede mirar lejos sin que el número de contextos
  explote. Así aprende la concordancia a 4 palabras (100 % frente a 59 %), pero necesita
  datos: con poco texto real gana mezclarla con Kneser-Ney.
- **Decodificar también es un problema**: la frase más probable (haz) no es la más natural,
  favorece las frases cortas (se corrige con α) y es distinta de muestrear con temperatura.
