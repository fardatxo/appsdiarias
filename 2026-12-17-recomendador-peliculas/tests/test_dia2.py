"""Tests del día 2: factorización de matrices con SGD y ALS."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import main
from recomendador.basicos import Sesgos
from recomendador.contenido import cargar
from recomendador.datos import Valoraciones, generar_mundo, partir
from recomendador.factorizacion import (ALS, SGD, _afinidades, acierto_de_genero,
                                        acierto_en_mapa, entrenar_con_parada,
                                        proyectar_2d, tsne, unitarios)
from recomendador.metricas import evaluar
from recomendador.vecinos import Vecinos


@pytest.fixture(scope="module")
def mundo():
    return generar_mundo()


@pytest.fixture(scope="module")
def particion(mundo):
    return partir(mundo.valoraciones, 0.2, 0)


@pytest.fixture(scope="module")
def als(particion):
    return ALS(vueltas=20).entrenar(particion[0])


def rango_uno(semilla=0):
    """Notas sin ruido que salen de UN solo rasgo; se conoce el 60 %."""
    rng = np.random.default_rng(semilla)
    completa = 3 + np.outer(rng.uniform(-1, 1, 40), rng.uniform(-1.5, 1.5, 30))
    conocida = rng.random(completa.shape) < 0.6
    u, i = np.nonzero(conocida)
    return Valoraciones(u, i, completa[u, i], 40, 30), completa, conocida


# --- Lo que tienen en común ---

@pytest.mark.parametrize("modelo", [
    ALS(1, 0.01, 0.01, vueltas=100), SGD(1, 0.0005, 0.0005, vueltas=300, tasa=0.05, lote=8)])
def test_recupera_los_huecos_de_una_matriz_de_rango_uno(modelo):
    v, completa, conocida = rango_uno()
    modelo.entrenar(v)
    error = np.abs(modelo._puntuar() - completa)[~conocida]
    assert error.mean() < 0.05


@pytest.mark.parametrize("modelo", [SGD(vueltas=100), ALS()])
def test_gana_a_sesgos_y_vecinos_en_test(modelo, particion):
    train, test = particion
    entrenar_con_parada(modelo, train)
    error = evaluar(modelo, test)["rmse"]
    assert error < evaluar(Vecinos().entrenar(train), test)["rmse"] - 0.01
    assert error < evaluar(Sesgos().entrenar(train), test)["rmse"] - 0.05


@pytest.mark.parametrize("clase", [SGD, ALS])
def test_misma_semilla_mismo_modelo(clase, particion):
    a, b, c = (clase(vueltas=2, semilla=s).entrenar(particion[0]) for s in (3, 3, 4))
    assert np.array_equal(a.Q, b.Q)
    assert not np.array_equal(a.Q, c.Q)


@pytest.mark.parametrize("opciones", [{"factores": 0}, {"vueltas": 0}, {"regularizacion": 0}])
@pytest.mark.parametrize("clase", [SGD, ALS])
def test_opciones_no_validas(clase, opciones):
    with pytest.raises(ValueError):
        clase(**opciones)


# --- SGD ---

def test_gradiente_de_sgd_coincide_con_el_numerico():
    """Compara cada derivada con (J(x+h) - J(x-h)) / 2h en una sola nota."""
    v, _, _ = rango_uno()
    m = SGD(3, 0.1, 0.2, vueltas=1).entrenar(v)
    u, i, nota = 4, 7, 5.0

    def perdida():  # el ½ hace que la derivada salga sin el factor 2
        p, q, bu, bi = m.P[u], m.Q[i], m.b_usuario[u], m.b_pelicula[i]
        e = nota - (m.mu + bu + bi + p @ q)
        return 0.5 * (e ** 2 + 0.1 * (p @ p + q @ q) + 0.2 * (bu ** 2 + bi ** 2))

    g_bu, g_bi, g_p, g_q = m._gradientes(np.array([u]), np.array([i]), np.array([nota]))
    casos = [(m.b_usuario, (u,), g_bu[0]), (m.b_pelicula, (i,), g_bi[0])]
    casos += [(m.P, (u, f), g_p[0, f]) for f in range(3)]
    casos += [(m.Q, (i, f), g_q[0, f]) for f in range(3)]
    h = 1e-5
    for parametro, pos, paso in casos:
        original = parametro[pos]
        parametro[pos] = original + h
        arriba = perdida()
        parametro[pos] = original - h
        abajo = perdida()
        parametro[pos] = original
        assert paso == pytest.approx(-(arriba - abajo) / (2 * h), abs=1e-6)


def test_sgd_suma_las_notas_repetidas_del_lote():
    """Dos notas del mismo usuario en un lote deben contar las dos."""
    v = Valoraciones(np.array([0, 0]), np.array([0, 1]), np.array([5., 1.]), 1, 2)
    m = SGD(1, 0.1, 0.1, vueltas=1, tasa=0.1, lote=2).entrenar(v)
    # Con media 3, los errores son +2 y -2: en el sesgo del usuario casi se anulan.
    assert abs(m.b_usuario[0]) < 0.01
    assert m.b_pelicula[0] > 0.15 and m.b_pelicula[1] < -0.15


# --- ALS ---

def test_als_nunca_sube_el_objetivo(particion):
    m = ALS(vueltas=1).entrenar(particion[0])
    valores = [m.objetivo()]
    for _ in range(8):
        m._vuelta()
        valores.append(m.objetivo())
    assert all(b <= a + 1e-6 for a, b in zip(valores, valores[1:]))
    assert valores[-1] < valores[0]


def test_als_deja_a_cada_usuario_en_su_optimo(als):
    """En la solución exacta, el gradiente respecto a los gustos del usuario es 0."""
    e = (als.R - als._puntuar()) * als.M
    assert np.allclose(e @ als.Q, als.regularizacion * als.P, atol=1e-6)
    assert np.allclose(e.sum(axis=1), als.reg_sesgo * als.b_usuario, atol=1e-6)


def test_las_aportaciones_suman_la_prediccion(als):
    for usuario, pelicula in [(0, 5), (7, 129), (599, 199)]:
        _, aporta = als.aportaciones(usuario, pelicula)
        total = als.mu + als.b_pelicula[pelicula] + aporta.sum()
        assert total == pytest.approx(als._puntuar()[usuario, pelicula])


def test_explicar_solo_cita_peliculas_que_gustaron(als):
    motivos = als.explicar(7, 129)
    assert motivos
    assert all(nota >= 4 and aporta > 0 and als.M[7, i] for i, nota, aporta in motivos)


def test_usuario_nuevo_con_las_notas_de_uno_existente_recibe_lo_mismo(als):
    """El "fold-in" repite el último paso de ALS, así que debe dar el mismo resultado."""
    vistas = np.flatnonzero(als.M[12])
    nuevas = als.recomendar_nuevo({int(i): als.R[12, i] for i in vistas}, 10)
    conocidas = als.recomendar(12, 10)
    assert [i for i, _ in nuevas] == [i for i, _ in conocidas]
    assert np.allclose([n for _, n in nuevas], [n for _, n in conocidas])


@pytest.mark.parametrize("notas", [{}, {999: 5}, {3: 7}])
def test_usuario_nuevo_rechaza_notas_no_validas(als, notas):
    with pytest.raises(ValueError):
        als.recomendar_nuevo(notas)


# --- Parada temprana y regularización ---

def test_parada_temprana_recupera_la_mejor_vuelta(particion):
    entreno, validacion = partir(particion[0], 0.2, 1)
    m = SGD(regularizacion=0.01, vueltas=200, paciencia=5).entrenar(entreno, validacion)
    errores = m.historial["validacion"]
    assert len(errores) == m.mejor_vuelta + 5 < 200
    assert evaluar(m, validacion)["rmse"] == pytest.approx(min(errores))


def test_entrenar_con_parada_usa_todo_el_train(particion):
    m, historial = entrenar_con_parada(ALS(vueltas=8), particion[0])
    assert len(m.train) == len(particion[0])
    assert m.vueltas == 8  # la configuración original no cambia
    assert len(historial["validacion"]) <= 8


def test_poca_regularizacion_sobreajusta(particion):
    entreno, validacion = partir(particion[0], 0.2, 1)
    floja, buena = (ALS(10, r, vueltas=15).entrenar(entreno) for r in (1.0, 8.0))
    assert evaluar(floja, entreno)["rmse"] < evaluar(buena, entreno)["rmse"]
    assert evaluar(floja, validacion)["rmse"] > evaluar(buena, validacion)["rmse"]


# --- Entender los factores ---

def test_los_factores_redescubren_los_generos(als, mundo):
    acierto, azar = acierto_de_genero(als, mundo.peliculas)
    assert acierto > 2 * azar


def test_similares_no_incluye_la_propia_pelicula(als):
    parecidas = als.similares(4, 10)
    assert len(parecidas) == 10 and 4 not in [i for i, _ in parecidas]
    assert [s for _, s in parecidas] == sorted((s for _, s in parecidas), reverse=True)
    with pytest.raises(ValueError):
        als.similares(200)


def test_proyeccion_2d_conserva_una_matriz_plana():
    rng = np.random.default_rng(0)
    plana = rng.normal(size=(30, 2)) @ rng.normal(size=(2, 6))
    puntos, varianza = proyectar_2d(plana)
    assert puntos.shape == (30, 2) and varianza.sum() == pytest.approx(1)
    # Si no se pierde nada, las distancias entre puntos se mantienen.
    assert np.linalg.norm(puntos[0] - puntos[1]) == pytest.approx(
        np.linalg.norm(plana[0] - plana[1]))
    with pytest.raises(ValueError):
        proyectar_2d(plana[:, :1])


def test_afinidades_tienen_los_vecinos_pedidos():
    X = np.random.default_rng(0).normal(size=(40, 4))
    P = _afinidades(X, 8)
    assert P.sum() == pytest.approx(1) and np.allclose(P, P.T)
    assert np.all(np.diag(P) == 0)


def test_tsne_separa_grupos():
    rng = np.random.default_rng(0)
    centros = np.eye(4) * 10
    grupos = np.repeat(np.arange(4), 15)
    Y = tsne(centros[grupos] + rng.normal(size=(60, 4)), perplejidad=8, pasos=400)
    D = ((Y[:, None] - Y[None]) ** 2).sum(axis=2)
    np.fill_diagonal(D, np.inf)
    assert np.all(grupos[D.argmin(axis=1)] == grupos)
    with pytest.raises(ValueError):
        tsne(np.eye(5), perplejidad=15)


def test_tsne_conserva_mejor_los_generos_que_el_pca(als, mundo):
    rasgos = unitarios(als.Q)
    pca, _ = proyectar_2d(rasgos)
    assert (acierto_en_mapa(tsne(rasgos), mundo.peliculas)
            > acierto_en_mapa(pca, mundo.peliculas) + 0.1)


# --- Guardar, cargar y CLI ---

def test_guardar_y_cargar(als, tmp_path):
    copia = cargar(als.guardar(tmp_path / "carpeta" / "m.npz"))
    assert isinstance(copia, ALS)
    assert copia.recomendar(7, 5) == als.recomendar(7, 5)
    assert copia.explicar(7, 129) == als.explicar(7, 129)


def test_cargar_errores_claros(als, tmp_path):
    with pytest.raises(ValueError, match="No existe"):
        cargar(tmp_path / "nada.npz")
    roto = tmp_path / "roto.npz"
    roto.write_text("esto no es un modelo")
    with pytest.raises(ValueError, match="no es un modelo"):
        cargar(roto)
    with pytest.raises(ValueError, match=".npz"):
        als.guardar(tmp_path / "modelo.json")


def test_cli_entrenar_y_usar_el_modelo(tmp_path, capsys):
    ruta = str(tmp_path / "m.npz")
    assert main.main(["entrenar", "--salida", ruta]) == 0
    assert main.main(["recomendar", "--usuario", "7", "--cargar", ruta]) == 0
    assert "porque viste" in capsys.readouterr().out
    assert main.main(["similares", "--pelicula", "4", "--cargar", ruta]) == 0
    assert main.main(["nuevo", "--notas", "4:5,8:1", "--cargar", ruta]) == 0
    assert main.main(["recomendar", "--usuario", "9999", "--cargar", ruta]) == 1
    assert main.main(["entrenar", "--regularizacion", "0", "--salida", ruta]) == 1
