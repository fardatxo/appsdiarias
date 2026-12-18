# recomendador-peliculas 🎬

> 🚧 Proyecto en curso: día 2 de 4. Plan e hitos en [PLAN.md](PLAN.md).

Sistema de recomendación **desde cero** con numpy: aprende de las notas que unos usuarios
han puesto a unas películas, predice las que faltan y recomienda las mejores, explicando por
qué. Las películas y los usuarios son inventados.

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
| Factorización con SGD (10 factores) | 0,940 | **0,754** |
| **Factorización con ALS (10 factores)** | **0,939** | 0,757 |
| *Mejor RMSE posible* | *0,667* | |

![Comparación de modelos](graficas/modelos.png)

- **RMSE**: raíz del error cuadrático medio, en estrellas. Castiga más los fallos grandes.
- **MAE**: de media, a cuántas estrellas se queda la predicción.
- **Mejor posible**: las notas llevan ruido al azar que nadie puede predecir. Como los datos
  los generamos nosotros, sabemos dónde está ese suelo. Con datos reales no se conoce.

Con otras particiones (`evaluar --semilla 1` a `4`) la factorización también gana siempre a
los vecinos, por entre 0,02 y 0,03. SGD y ALS quedan empatados, como cabía esperar:
minimizan casi lo mismo. Aún queda distancia hasta 0,667 porque hay unas 25 notas de train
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
| Extra | se adapta a otros objetivos (día 3) | permite explicar cada nota de forma exacta |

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
python main.py recomendar --usuario 7              # con explicación
python main.py recomendar --usuario 7 --modo usuarios --k 40
python main.py similares --pelicula 4
python main.py nuevo --notas 4:5,14:5,24:4,8:1,18:1   # ¡tus propias notas!
python main.py recomendar --usuario 7 --modelo als      # también en similares y nuevo
python main.py entrenar --salida modelos/als.npz   # guardar el modelo...
python main.py recomendar --usuario 7 --cargar modelos/als.npz   # ...y usarlo
python -m pytest -q                                # 66 tests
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
  factorizacion.py       SGD, ALS, parada temprana, guardar/cargar, PCA y t-SNE
  graficas.py            PNG con matplotlib
tests/                   66 tests
```
