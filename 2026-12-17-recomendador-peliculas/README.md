# recomendador-peliculas 🎬

> ✅ Proyecto terminado en 4 días. Plan e hitos en [PLAN.md](PLAN.md).

Sistema de recomendación **desde cero** con numpy: aprende de las notas que unos usuarios
han puesto a unas películas, predice las que faltan y recomienda las mejores, explicando por
qué. Las películas y los usuarios son inventados.

![Demo web](graficas/demo.png)

Tecnologías: Python 3, numpy, matplotlib y pytest.

## La idea: filtrado colaborativo

Las notas forman una matriz usuario × película casi vacía (aquí, llena al 15,8 %).
Recomendar es **rellenar los huecos**. El filtrado colaborativo lo hace sin saber de qué va
cada película: solo mira qué notas coinciden.

| | La brújula… | El pozo… | Protocolo… |
|---|---|---|---|
| Ana | 5 | 1 | **?** |
| Luis | 5 | 2 | 5 |
| Eva | 1 | 5 | 2 |

Ana se parece a Luis, así que seguramente `?` sea una nota alta.

Los modelos van de menos a más:

1. **Media global** y **media de la película**: lo mínimo que hay que superar.
2. **Sesgos**: `nota ≈ media + sesgo del usuario + sesgo de la película`. Hay gente que pone
   un 5 a todo y películas que gustan a casi todos. Con pocas notas, la regularización
   acerca el sesgo a 0.
3. **Vecinos (k-NN)**: parte de los sesgos y los corrige con los k vecinos más parecidos.
   - *Entre usuarios*: "a gente como tú le gustó".
   - *Entre películas*: "se parece a otras que te gustaron". Permite explicar el motivo y
     atender a un usuario nuevo sin reentrenar.
4. **Factorización de matrices**: el modelo descubre solo unos rasgos ocultos (ver abajo).
5. **BPR** y **mezcla**: no predicen notas, ordenan películas (ver "La lista, no la nota").
6. **Contenido** e **híbrido**: los únicos que miran los géneros (ver "Arranque en frío").

**¿Qué es parecerse?** Se comparan solo las películas en común, con una de estas medidas:
coseno, correlación de Pearson o coseno sobre *residuos* (lo que queda al quitar los sesgos,
la que se usa por defecto). Hay dos medidas de prudencia:

- **Encogimiento**: multiplica la similitud por `n/(n+30)`, con n = notas en común.
  Coincidir en 2 películas no demuestra nada.
- **Freno**: si ningún vecino se parece mucho, la corrección se queda cerca de 0. En
  validación baja el RMSE del modo películas de 0,982 a 0,970.

## Resultados

Test: el 20 % de las notas de cada usuario (3795), que el modelo no ve al entrenar.

| Modelo | RMSE | MAE |
|---|---|---|
| Media global | 1,154 | 0,974 |
| Media de la película | 1,094 | 0,892 |
| Sesgos | 1,017 | 0,822 |
| Vecinos entre usuarios (k=20) | 0,981 | 0,790 |
| Vecinos entre películas (k=20) | 0,973 | 0,780 |
| Factorización con SGD (10 factores) | 0,940 | 0,754 |
| Factorización con ALS (10 factores) | 0,939 | 0,757 |
| Contenido (solo géneros) | 0,932 | 0,743 |
| **Híbrido (15 factores + géneros)** | **0,887** | **0,709** |
| *Mejor RMSE posible* | *0,667* | |

![Comparación de modelos](graficas/modelos.png)

- **RMSE**: raíz del error cuadrático medio, en estrellas. Castiga más los fallos grandes.
- **MAE**: de media, a cuántas estrellas se queda la predicción.
- **Mejor posible**: las notas llevan ruido al azar que nadie puede predecir. Como los datos
  los generamos nosotros, sabemos dónde está ese suelo. Con datos reales no se conoce.

Con otras particiones (`evaluar --semilla 1` a `4`) la factorización también gana siempre a
los vecinos, por entre 0,02 y 0,03. SGD y ALS quedan empatados, como cabía esperar:
minimizan casi lo mismo. El híbrido es el mejor en las cinco (entre 0,867 y 0,897). Aún queda distancia hasta 0,667 porque hay unas 25 notas de train
por usuario, y con eso no se pueden afinar del todo sus gustos.

El número de vecinos se elige con una parte de *validación* sacada de train, nunca con el
test. A partir de k=10-20 la curva es casi plana:

![Error según k](graficas/curva_k.png)

Los datos imitan dos cosas de los reales: la gente puntúa sobre todo lo que le gusta, y unas
pocas películas acaparan el público (la **cola larga**):

![Datos](graficas/datos.png)

## Factorización de matrices

Dos usuarios pueden tener gustos iguales sin haber visto ni una película en común; para los
vecinos son desconocidos. La factorización lo evita resumiendo a cada uno en unos pocos
números:

    nota ≈ media + sesgo usuario + sesgo película + (gustos del usuario · rasgos de la película)

Ni los gustos ni los rasgos se conocen: se **aprenden** los que mejor reproducen las notas.
Hay dos maneras, ambas en `factorizacion.py`:

| | SGD | ALS |
|---|---|---|
| Idea | mira 32 notas, corrige un poco y sigue | fija las películas y resuelve los usuarios; luego al revés |
| Cada paso | aproximado | solución exacta (regresión ridge) |
| Hay que ajustar | tasa, λ, factores, vueltas | λ, factores |
| Extra | se adapta a otros objetivos (como BPR) | permite explicar cada nota de forma exacta |

**Regularización (λ)**: castiga los números grandes. Sin ella, 10 factores por usuario
memorizan sus 25 notas: el error de train se desploma y el de validación *sube*. Eso es el
**sobreajuste**:

![Curvas de aprendizaje de SGD](graficas/aprendizaje_sgd.png)

**Parada temprana**: se para cuando la validación deja de mejorar y se recupera la mejor
vuelta. Después se reentrena con todo el train ese número de vueltas, para no desperdiciar
las notas apartadas.

**¿Cuántos factores?** Se decide con validación: 10, con λ = 8. Con λ = 20 todo se aplasta a
0 y quedan solo los sesgos, da igual cuántos factores haya:

![Error según factores y λ](graficas/factores.png)

### ¿Qué ha aprendido?

El modelo solo ve notas, nunca géneros. Aun así, de las 5 películas más cercanas a cada una:

| | Comparten género |
|---|---|
| Parejas al azar | 34 % |
| Según los 10 factores | **86 %** |
| En un mapa 2D con PCA | 44 % |
| En un mapa 2D con t-SNE | 80 % |

Ha **redescubierto los géneros** a partir de los gustos de la gente. El PCA no sirve para
dibujarlo (10 géneros no caben en 2 ejes), así que el mapa usa un t-SNE, también hecho a
mano. Cada panel es el mismo mapa con un género resaltado. Ojo al leerlo: estar cerca
significa parecerse, pero los ejes y las distancias grandes no significan nada.

![Mapa de películas](graficas/mapa.png)

## La lista, no la nota

El RMSE da la misma importancia a todas las notas, pero el usuario solo ve **las 10 primeras**.
`ranking` ordena, para cada uno, todo lo que no ha visto en train y mira qué hay arriba:

- **Precisión@10**: de las 10 recomendadas, cuántas estaban en su test.
- **Recall@10**: de las que estaban en su test, cuántas salen entre las 10.
- **NDCG@10**: como la precisión, pero acertar en el puesto 1 vale más que en el 10. 1 = perfecto.
- **AUC**: probabilidad de poner un acierto por delante de otra película cualquiera. 0,5 = azar.
- **Cobertura**: parte del catálogo que se recomienda a alguien.
- **Diversidad**: cuánto cambian los géneros dentro de una lista.
- **Popularidad**: qué parte de los usuarios ha visto ya lo recomendado.
- **Nota real**: la nota que el usuario pondría de media a lo recomendado. Solo se puede saber
  porque los datos son inventados.

Media de 5 particiones (la desviación del NDCG entre particiones es de 0,006 como mucho):

| Modelo | Precisión | NDCG | NDCG (solo notas ≥ 4) | Cobertura | Popularidad | Nota real |
|---|---|---|---|---|---|---|
| Azar | 0,038 | 0,049 | 0,041 | 100 % | 12 % | 3,30 |
| Más populares | **0,155** | **0,239** | 0,193 | 17 % | 36 % | 3,29 |
| Media de la película | 0,041 | 0,057 | 0,066 | 10 % | 13 % | 3,96 |
| Vecinos entre usuarios | 0,052 | 0,070 | 0,086 | 38 % | 13 % | 4,14 |
| Vecinos entre películas | 0,057 | 0,077 | 0,095 | 46 % | 14 % | 4,19 |
| Factorización SGD | 0,059 | 0,080 | 0,103 | 73 % | 13 % | 4,27 |
| Factorización ALS | 0,074 | 0,105 | 0,131 | 53 % | 15 % | **4,28** |
| BPR (lo visto) | 0,154 | 0,236 | 0,192 | 18 % | 35 % | 3,31 |
| BPR (lo que gustó) | 0,143 | 0,225 | 0,199 | 18 % | 34 % | 3,52 |
| Mezcla (peso 0,5) | 0,151 | 0,236 | **0,228** | 28 % | 33 % | 3,72 |
| *Máximo: sabiendo qué verá* | *0,175* | *0,276* | *0,279* | | | |
| *Máximo: sabiendo qué le gusta* | *0,083* | *0,115* | *0,162* | | | *4,75* |

![Comparación de listas](graficas/ranking.png)

**La sorpresa**: el modelo con mejor RMSE (ALS) acierta la mitad que recomendar a todos lo más
visto. ¿Es peor? No: es la métrica la que engaña. El test solo contiene lo que la gente
*llegó a ver*, y eso depende sobre todo de la popularidad. Si se recomienda una joya que nadie
conoce, cuenta como fallo. La prueba es que ordenar con los gustos **reales** (4,75 de nota)
también saca menos precisión que lo más popular. Es el **sesgo de popularidad**, y por eso
las plataformas comprueban sus cambios con usuarios de verdad (pruebas A/B).

### BPR: aprender a ordenar sin notas

Casi nadie puntúa, pero todos dejan rastro de lo que ven (**datos implícitos**). BPR usa solo
eso: toma una película vista y otra no vista del mismo usuario y mueve los factores para que la
primera quede por delante. Es SGD, como antes, con otro objetivo.

Aquí **empata con los más populares**, no les gana. No es un fallo del código: en estos datos
el gusto influye poco en lo que se ve y no hay casi nada personal que aprender. `gusto` lo
comprueba generando mundos en los que pesa más. Cuando la gente elige por gusto, BPR consigue
0,508 frente a 0,113:

![NDCG según el peso del gusto](graficas/gusto.png)

### Mezcla: lo verá y le gustará

Suma las dos señales: `log(1 + popularidad) + peso · nota predicha por ALS`. Con peso 0,5,
elegido con validación (es el mejor en "NDCG solo notas ≥ 4"), casi no pierde aciertos,
sube la nota real de 3,29 a 3,72 y es el que más acierta entre las películas que **gustaron**.
El peso es una decisión de negocio, no solo técnica:

![Equilibrio entre acertar y gustar](graficas/mezcla.png)

(Las tablas de esta sección son anteriores al híbrido: solo comparan los modelos que no miran
los géneros.)

## Arranque en frío

El filtrado colaborativo tiene un punto ciego: de una película recién estrenada no hay notas,
así que no puede decir nada personal. Pero sus **géneros** se conocen desde el primer día. En
`contenido.py` hay dos modelos que los usan:

- **Contenido**: los rasgos de cada película *son* sus géneros y solo se aprende cuánto le
  gusta cada uno a cada usuario. Es fácil de entender, pero casi no distingue dos películas con
  los mismos géneros.
- **Híbrido**: es ALS con un cambio pequeño. La regularización normal empuja los rasgos de
  cada película hacia 0; aquí los empuja hacia lo que se espera *de una película con esos
  géneros* (`géneros · W`, y W también se aprende). Sin notas mandan los géneros y, según
  llegan notas, mandan ellas. Nadie tiene que decidir cuándo cambiar de un modelo a otro.

`frio` lo mide: por grupos, a cada película se le dejan solo 0, 1, 2... 20 notas en train y se
predicen siempre las mismas notas de test. Después, lo mismo con los usuarios.

| RMSE según las notas conocidas | 0 | 1 | 2 | 5 | 10 | 20 |
|---|---|---|---|---|---|---|
| **Película nueva** · Sesgos | 1,075 | 1,072 | 1,059 | 1,042 | 1,026 | 1,016 |
| ALS | 1,075 | 1,069 | 1,055 | 1,035 | 1,011 | 0,989 |
| Contenido | **1,001** | **0,996** | **0,980** | 0,962 | 0,944 | 0,933 |
| Híbrido | 1,008 | 0,999 | 0,983 | **0,960** | **0,938** | **0,919** |
| **Usuario nuevo** · Sesgos | **1,079** | 1,067 | 1,058 | 1,029 | 1,010 | 1,000 |
| ALS | 1,080 | 1,065 | 1,054 | 1,017 | 0,979 | 0,941 |
| Contenido | **1,079** | **1,064** | **1,049** | 1,009 | 0,974 | 0,939 |
| Híbrido | 1,084 | 1,066 | **1,049** | **1,004** | **0,959** | **0,908** |

![Arranque en frío](graficas/frio.png)

- **Película nueva**: los géneros ayudan desde el principio. El híbrido sin ninguna nota
  (1,008) acierta como ALS con unas 10 (1,011).
- **Usuario nuevo**: con 0 notas todos empatan, porque saber los géneros de las películas no
  dice nada de una persona desconocida. Por eso las plataformas te piden elegir unos títulos al
  registrarte, y por eso la demo empieza enseñando lo más visto.
- **Ojo**: estos datos favorecen a los géneros, porque el generador los usa para crear los
  gustos. Con datos reales, donde las etiquetas son más pobres, la ventaja sería
  probablemente menor.

`estreno --generos fantasia,terror` usa el híbrido para una película que aún no existe: qué nota
media tendría y a qué usuarios avisar primero.

## Demo web

```bash
python main.py web        # http://localhost:8000
```

Puntúa películas y la lista cambia al momento: cuánto sube o baja cada una, por qué sale y qué
géneros cree el modelo que te gustan. Se puede cambiar entre híbrido, ALS y contenido para
comparar. Los modelos se entrenan una vez al arrancar; tu vector de gustos se calcula en cada
petición sin reentrenar nada (*fold-in*). Tus notas se guardan solo en tu navegador.

## Cómo ejecutarlo

```bash
pip install -r requirements.txt
python main.py datos                               # resumen de los datos
python main.py peliculas --buscar fantasia         # buscar películas y ver su id
python main.py evaluar                             # comparar modelos en test
python main.py curva                               # error según k (validación)
python main.py factores                            # error según factores y λ
python main.py aprendizaje --modelo sgd --vueltas 300   # ver el sobreajuste
python main.py mapa                                # mapa 2D de películas
python main.py ranking                             # calidad de las listas (medio minuto)
python main.py ranking --nota-minima 4 --k 5       # acierto = vista y con un 4 o un 5
python main.py mezcla                              # popularidad frente a gusto
python main.py gusto                               # cuándo aprende algo BPR
python main.py recomendar --usuario 7              # con explicación
python main.py recomendar --usuario 7 --modo usuarios --k 40
python main.py similares --pelicula 4
python main.py nuevo --notas 4:5,14:5,24:4,8:1,18:1   # ¡tus propias notas!
python main.py recomendar --usuario 7 --modelo hibrido  # o als, sgd, contenido; también en similares y nuevo
python main.py recomendar --usuario 7 --modelo mezcla --peso 1   # o bpr, o populares
python main.py entrenar --salida modelos/als.npz   # guardar el modelo...
python main.py recomendar --usuario 7 --cargar modelos/als.npz   # ...y usarlo
python main.py entrenar --modelo hibrido --salida modelos/h.npz   # o sgd, o contenido
python main.py frio                                # arranque en frío (unos dos minutos)
python main.py estreno --generos fantasia,terror   # película sin ninguna nota
python main.py web --puerto 8000                   # demo web
python -m pytest -q                                # 118 tests (menos de un minuto)
```

Ejemplo de `nuevo` (con vecinos) para alguien a quien le gusta la fantasía y no el terror:

```
Recomendadas:
  4.35  #171 La travesía de la isla hueca (2019) · aventura
  4.28  #146 La testigo del hotel Aurora (2008) · misterio, accion
  4.17  #184 La hechicera de cristal (1996) · fantasia, scifi
  4.15  #129 Colonia Cero (1991) · scifi, aventura
  4.13  #164 El dragón de las mareas (1980) · fantasia
```

El modelo no ha visto los géneros en ningún momento: solo se muestran en pantalla.

## Estructura

```
main.py                  línea de comandos
recomendador/
  datos.py               generador de datos y partición train/test
  metricas.py            RMSE y MAE
  basicos.py             clase común, medias y sesgos
  vecinos.py             similitudes y k-NN entre usuarios o películas
  factorizacion.py       SGD, ALS, parada temprana, usuario nuevo, PCA y t-SNE
  contenido.py           modelo por géneros, híbrido y cargar modelos guardados
  frio.py                experimento de arranque en frío
  implicito.py           más populares, BPR y mezcla
  ranking.py             precisión, recall, NDCG, AUC, cobertura, diversidad...
  graficas.py            PNG con matplotlib
web/
  servidor.py            API y servidor con http.server
  index.html             la página (sin librerías)
tests/                   118 tests
```

## Qué se aprende

1. **Filtrado colaborativo**: predecir gustos solo a partir de qué notas coinciden, con vecinos
   o con **factores latentes** que el modelo descubre solo (y que resultan ser los géneros).
2. **Dos formas de optimizar lo mismo**: SGD (pasos pequeños) y ALS (soluciones exactas por
   turnos), y cómo la regularización y la parada temprana frenan el sobreajuste.
3. **La métrica decide quién gana**: acertar la nota (RMSE) y hacer una buena lista (NDCG,
   cobertura) son objetivos distintos, y los datos tienen sesgo de popularidad.
4. **Arranque en frío**: cuando no hay notas hace falta otra información, y la regularización
   sirve para introducirla: en vez de "cerca de 0", "cerca de lo que es normal en su género".
5. **De modelo a producto**: explicar cada recomendación, atender a alguien nuevo sin
   reentrenar y servirlo todo con una API pequeña.
