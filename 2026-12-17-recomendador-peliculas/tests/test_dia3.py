"""Tests del día 3: calidad de la lista, BPR y mezcla."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import main
from recomendador.datos import Valoraciones, generar_mundo, partir
from recomendador.factorizacion import ALS, entrenar_con_parada
from recomendador.implicito import BPR, Azar, MasPopulares, Mezcla, entrenar_bpr
from recomendador.metricas import evaluar
from recomendador.ranking import (auc, cobertura, diversidad, evaluar_lista, listas,
                                  matriz_relevantes, ndcg, popularidad, precision, recall)


@pytest.fixture(scope="module")
def mundo():
    return generar_mundo()


@pytest.fixture(scope="module")
def particion(mundo):
    return partir(mundo.valoraciones, 0.2, 0)


@pytest.fixture(scope="module")
def als(particion):
    return entrenar_con_parada(ALS(), particion[0])[0]


# --- Métricas, con casos calculados a mano ---

TOP = np.array([[3, 1, 0], [2, 0, 1]])
RELEVANTES = np.array([[1, 0, 0, 1, 0], [0, 0, 0, 0, 0]], dtype=bool)


def test_listas_quita_las_vistas_y_ordena():
    puntos = np.array([[0.1, 0.9, 0.5, 0.7]])
    vistas = np.array([[False, True, False, False]])
    assert listas(puntos, vistas, 2).tolist() == [[3, 2]]
    with pytest.raises(ValueError, match="menos de 4"):
        listas(puntos, vistas, 4)
    with pytest.raises(ValueError, match="entre 1 y 4"):
        listas(puntos, vistas, 0)


def test_precision_recall_y_ndcg_a_mano():
    # Usuario 0: aciertos en los puestos 1 y 3 de sus 2 relevantes. Usuario 1: ninguna.
    assert precision(TOP, RELEVANTES)[0] == pytest.approx(2 / 3)
    assert recall(TOP, RELEVANTES)[0] == pytest.approx(1)
    assert ndcg(TOP, RELEVANTES)[0] == pytest.approx((1 + 0.5) / (1 + 1 / np.log2(3)))
    for metrica in (precision, recall, ndcg):
        assert np.isnan(metrica(TOP, RELEVANTES)[1])


def test_ndcg_premia_acertar_arriba():
    relevantes = np.array([[True, False, False]])
    valores = [ndcg(np.array([orden]), relevantes)[0]
               for orden in ([0, 1, 2], [1, 0, 2], [1, 2, 0])]
    assert valores[0] == 1 and valores[0] > valores[1] > valores[2] > 0


def test_ndcg_perfecto_con_mas_relevantes_que_puestos():
    assert ndcg(np.array([[0, 1]]), np.ones((1, 5), dtype=bool))[0] == pytest.approx(1)


def test_auc_a_mano_y_empates():
    vistas = np.array([[False, False, False, True]])
    relevantes = np.array([[True, False, False, False]])
    # La relevante gana a una y pierde con otra; la vista (9) no cuenta.
    assert auc(np.array([[2.0, 1.0, 3.0, 9.0]]), vistas, relevantes)[0] == 0.5
    assert auc(np.array([[5.0, 1.0, 3.0, 9.0]]), vistas, relevantes)[0] == 1
    assert auc(np.ones((1, 4)), vistas, relevantes)[0] == 0.5


def test_cobertura_diversidad_y_popularidad():
    assert cobertura(TOP, 8) == 0.5
    generos = np.array([[1, 0], [1, 0], [0, 1]], dtype=float)
    assert diversidad(np.array([[0, 1]]), generos) == pytest.approx(0)
    assert diversidad(np.array([[0, 2]]), generos) == pytest.approx(1)
    assert diversidad(np.array([[0]]), generos) == 0
    vistas = np.array([[1, 0], [1, 0], [1, 1], [0, 0]], dtype=bool)
    assert popularidad(np.array([[0], [1]]), vistas) == pytest.approx((0.75 + 0.25) / 2)


def test_matriz_relevantes_filtra_por_nota():
    v = Valoraciones(np.array([0, 0, 1]), np.array([0, 1, 1]), np.array([5.0, 2.0, 4.0]), 2, 2)
    assert matriz_relevantes(v).sum() == 3
    assert matriz_relevantes(v, 4).tolist() == [[True, False], [False, True]]


def test_evaluar_lista_sin_relevantes(particion):
    train, test = particion
    with pytest.raises(ValueError, match="relevantes"):
        evaluar_lista(MasPopulares().entrenar(train), test, nota_minima=6)


# --- Modelos ---

def test_populares_y_azar(particion):
    train, test = particion
    populares, azar = MasPopulares().entrenar(train), Azar().entrenar(train)
    vistas_7 = populares.M[7]
    esperada = max(np.flatnonzero(~vistas_7), key=lambda i: populares.M[:, i].sum())
    assert populares.recomendar(7, 1)[0] == (esperada, populares.M[:, esperada].sum())
    assert evaluar_lista(azar, test)["auc"] == pytest.approx(0.5, abs=0.03)
    with pytest.raises(ValueError, match="no predice notas"):
        evaluar(populares, test)
    with pytest.raises(ValueError, match="usuario"):
        populares.recomendar(-1)


def test_gradiente_de_bpr_contra_diferencias_finitas():
    rng = np.random.default_rng(0)
    v = Valoraciones(np.array([0, 1]), np.array([0, 1]), np.array([5.0, 4.0]), 2, 4)
    m = BPR(3, regularizacion=0.2, vueltas=1).entrenar(v)
    m.P, m.Q, m.b = rng.normal(size=(2, 3)), rng.normal(size=(4, 3)), rng.normal(size=4)
    u, i, j = np.array([1]), np.array([1]), np.array([3])

    def objetivo():
        partes = (m.P[1], m.Q[1], m.Q[3], m.b[1], m.b[3])
        return (m._gradientes(u, i, j)[1][0]
                + 0.1 * sum(float(np.sum(np.square(x))) for x in partes))

    gradientes = [np.atleast_1d(g[0]) for g in m._gradientes(u, i, j)[0]]
    trozos = [(m.P, (1, slice(None))), (m.Q, (1, slice(None))), (m.Q, (3, slice(None))),
              (m.b, slice(1, 2)), (m.b, slice(3, 4))]
    for g, (matriz, donde) in zip(gradientes, trozos):
        vista = matriz[donde]
        for n in range(len(vista)):
            original = vista[n]
            vista[n] = original + 1e-5
            mas = objetivo()
            vista[n] = original - 1e-5
            menos = objetivo()
            vista[n] = original
            assert -(mas - menos) / 2e-5 == pytest.approx(g[n], abs=1e-6)


def test_bpr_negativas_nunca_son_vistas(particion):
    m = BPR(vueltas=1).entrenar(particion[0])
    u = np.repeat(np.arange(600), 20)
    assert not m.M[u, m._negativas(u)].any()


def test_bpr_aprende_gustos_que_la_popularidad_no_ve():
    """Dos grupos que ven mitades distintas del catálogo, todas igual de populares."""
    rng = np.random.default_rng(0)
    vistas = np.zeros((60, 40), dtype=bool)
    for u in range(60):
        vistas[u, rng.choice(20, 12, replace=False) + 20 * (u % 2)] = True
    u, i = np.nonzero(vistas)
    train, test = partir(Valoraciones(u, i, np.full(len(u), 5.0), 60, 40), 0.25, 0)
    m = BPR(4, vueltas=60, tasa=0.05).entrenar(train)
    assert m.historial["perdida"][-1] < m.historial["perdida"][0] / 2
    top = listas(m.puntuaciones, m.M, 5)
    del_grupo = (top // 20) == (np.arange(60) % 2)[:, None]
    assert del_grupo.mean() > 0.95
    assert (evaluar_lista(m, test, 5)["ndcg"]
            > evaluar_lista(MasPopulares().entrenar(train), test, 5)["ndcg"] + 0.1)


def test_bpr_reproducible_y_parada(particion):
    train, test = particion
    a, historial = entrenar_bpr(BPR(vueltas=10, paciencia=3), train)
    b, _ = entrenar_bpr(BPR(vueltas=10, paciencia=3), train)
    assert np.array_equal(a.puntuaciones, b.puntuaciones)
    assert a.vueltas == 10  # se restaura el máximo
    assert a.mejor_vuelta == int(np.argmax(historial["ndcg"])) + 1
    assert evaluar_lista(a, test)["auc"] > 0.65


def test_bpr_parametros_incorrectos(particion):
    for malos in ({"factores": 0}, {"vueltas": 0}, {"tasa": 0}, {"regularizacion": -1}):
        with pytest.raises(ValueError):
            BPR(**malos)
    with pytest.raises(ValueError, match="mínima"):
        BPR(nota_minima=6).entrenar(particion[0])


def test_bpr_gana_a_populares_si_se_elige_por_gusto():
    train, test = partir(generar_mundo(peso_gusto=2).valoraciones, 0.2, 0)
    bpr = evaluar_lista(entrenar_bpr(BPR(), train)[0], test)["ndcg"]
    assert bpr > 1.5 * evaluar_lista(MasPopulares().entrenar(train), test)["ndcg"]


def test_mezcla_en_los_extremos(particion, als):
    train, _ = particion
    cero, mucho = Mezcla(0, als).entrenar(train), Mezcla(1e6, als).entrenar(train)
    populares = MasPopulares().entrenar(train)
    for u in (0, 7, 300):
        assert [i for i, _ in cero.recomendar(u)] == [i for i, _ in populares.recomendar(u)]
        assert [i for i, _ in mucho.recomendar(u)] == [i for i, _ in als.recomendar(u)]


def test_mezcla_acierta_mas_lo_que_gusta(particion, als, mundo):
    train, test = particion
    mezcla, populares, solo_als = (
        evaluar_lista(m, test, nota_minima=4, esperada=mundo.esperada)
        for m in (Mezcla(0.5, als).entrenar(train), MasPopulares().entrenar(train), als))
    assert mezcla["ndcg"] > populares["ndcg"] + 0.02 > solo_als["ndcg"]
    assert populares["nota_real"] < mezcla["nota_real"] < solo_als["nota_real"]


def test_mezcla_errores(particion, als):
    with pytest.raises(ValueError, match="negativo"):
        Mezcla(-1)
    with pytest.raises(ValueError, match="otras valoraciones"):
        Mezcla(0.5, als).entrenar(particion[1])


def test_peso_gusto_no_cambia_el_mundo_por_defecto(mundo):
    otro = generar_mundo(peso_gusto=2)
    assert np.array_equal(otro.esperada, mundo.esperada)  # mismos gustos y películas
    assert otro.valoraciones.peliculas.tolist() != mundo.valoraciones.peliculas.tolist()
    assert len(mundo.valoraciones) == len(otro.valoraciones)


# --- CLI ---

def test_cli_dia3(capsys):
    assert main.main(["ranking", "--semillas", "1", "--k", "5"]) == 0
    salida = capsys.readouterr().out
    assert "Más populares" in salida and "BPR" in salida and "Gráfica" not in salida
    for modelo in ("bpr", "mezcla", "populares"):
        assert main.main(["recomendar", "--usuario", "7", "--modelo", modelo]) == 0
        assert "no estrellas" in capsys.readouterr().out
    assert main.main(["similares", "--pelicula", "4", "--modelo", "bpr"]) == 0
    assert main.main(["ranking", "--semillas", "0"]) == 1
    assert main.main(["recomendar", "--usuario", "7", "--modelo", "mezcla", "--peso", "-1"]) == 1
