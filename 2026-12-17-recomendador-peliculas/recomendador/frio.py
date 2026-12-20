"""Experimento de arranque en frío: ¿cuánto falla cada modelo cuando hay muy pocas notas?"""

import numpy as np

from .basicos import Sesgos
from .contenido import Contenido, Hibrido, rasgos_de_genero
from .datos import NOTA_MAX, NOTA_MIN
from .factorizacion import ALS, entrenar_con_parada

NIVELES = (0, 1, 2, 5, 10, 20)


def separar(valoraciones, eje, frios, semilla=0, reserva=max(NIVELES)):
    """Prepara las notas de las películas (o usuarios) `frios`, en orden aleatorio.

    Devuelve (resto, conocidas, test): `resto` son las filas de los demás, `conocidas` hasta
    `reserva` filas de cada frío (se irán descubriendo de una en una) y `test` las demás
    filas de los fríos. El test es el mismo con 0 notas que con 20: si no, los errores no se
    podrían comparar.
    """
    if eje not in ("peliculas", "usuarios"):
        raise ValueError("El eje debe ser 'peliculas' o 'usuarios'")
    rng = np.random.default_rng(semilla)
    ids = getattr(valoraciones, eje)
    resto = np.flatnonzero(~np.isin(ids, frios))
    barajadas = [rng.permutation(np.flatnonzero(ids == x)) for x in frios]
    return (resto, [filas[:reserva] for filas in barajadas],
            np.concatenate([filas[reserva:] for filas in barajadas]))


def arranque_en_frio(mundo, eje, niveles=NIVELES, grupos=5, semilla=0):
    """RMSE de cada modelo según las notas conocidas: {modelo: [error por nivel]}.

    Como en la validación cruzada, las películas (o usuarios) se reparten en grupos y cada
    uno hace de "recién llegado" una vez, mientras los demás conservan todas sus notas.
    """
    v = mundo.valoraciones
    G = rasgos_de_genero(mundo.peliculas)
    total = v.n_peliculas if eje == "peliculas" else v.n_usuarios
    cuantas = np.bincount(getattr(v, eje), minlength=total)
    # Solo los que tienen notas de sobra para apartar un test.
    aptos = np.flatnonzero(cuantas >= max(niveles) + 5)
    aptos = np.random.default_rng(semilla).permutation(aptos)
    cuadrados = {}
    for frios in np.array_split(aptos, grupos):
        resto, conocidas, filas_test = separar(v, eje, frios, semilla, max(niveles))
        test = v.filtrar(filas_test)
        for nivel in niveles:
            train = v.filtrar(np.concatenate([resto] + [f[:nivel] for f in conocidas]))
            modelos = {"Sesgos": Sesgos().entrenar(train)}
            for nombre, modelo in (("ALS", ALS()), ("Contenido", Contenido(G)),
                                   ("Híbrido", Hibrido(G))):
                modelos[nombre] = entrenar_con_parada(modelo, train)[0]
            predicciones = {n: m.predecir(test.usuarios, test.peliculas)
                            for n, m in modelos.items()}
            predicciones["(mejor posible)"] = np.clip(
                mundo.esperada[test.usuarios, test.peliculas], NOTA_MIN, NOTA_MAX)
            for nombre, p in predicciones.items():
                cuadrados.setdefault(nombre, {}).setdefault(nivel, []).append(
                    (p - test.notas) ** 2)
    return {nombre: [float(np.sqrt(np.concatenate(por_nivel[n]).mean())) for n in niveles]
            for nombre, por_nivel in cuadrados.items()}
