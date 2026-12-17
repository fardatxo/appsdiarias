"""Tests del día 1: datos, métricas, modelos de referencia y vecinos."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import main
from recomendador.basicos import MediaGlobal, MediaPelicula, Sesgos, mejores_no_vistas
from recomendador.datos import GENEROS, Valoraciones, _nota_esperada, generar_mundo, partir
from recomendador.metricas import evaluar, mae, rmse
from recomendador.vecinos import Vecinos, media_de_vecinos, similitud


@pytest.fixture(scope="module")
def mundo():
    return generar_mundo()


@pytest.fixture(scope="module")
def particion(mundo):
    return partir(mundo.valoraciones, 0.2, 0)


@pytest.fixture(scope="module")
def vecinos(particion):
    return Vecinos("peliculas").entrenar(particion[0])


def pequenas():
    """3 usuarios × 3 películas, con dos huecos: (0, 2) y (2, 0)."""
    return Valoraciones(np.array([0, 0, 1, 1, 1, 2, 2]), np.array([0, 1, 0, 1, 2, 1, 2]),
                        np.array([5., 1, 4, 2, 5, 5, 1]), 3, 3)


# --- Datos ---

def test_mundo_reproducible(mundo):
    otro = generar_mundo()
    assert np.array_equal(otro.valoraciones.notas, mundo.valoraciones.notas)
    assert [p.titulo for p in otro.peliculas] == [p.titulo for p in mundo.peliculas]
    assert not np.array_equal(generar_mundo(semilla=1).esperada, mundo.esperada)


def test_valoraciones_validas_y_sin_repetir(mundo):
    v = mundo.valoraciones
    assert set(np.unique(v.notas)) == {1, 2, 3, 4, 5}
    assert len(set(zip(v.usuarios.tolist(), v.peliculas.tolist()))) == len(v)
    assert np.bincount(v.usuarios).min() >= 10


def test_peliculas_bien_formadas(mundo):
    assert len({p.titulo for p in mundo.peliculas}) == len(mundo.peliculas)
    for p in mundo.peliculas:
        assert 1 <= len(p.generos) <= 3 and len(set(p.generos)) == len(p.generos)
        assert set(p.generos) <= set(GENEROS)


def test_demasiadas_peliculas():
    with pytest.raises(ValueError):
        generar_mundo(n_peliculas=251)


def test_nota_esperada_coincide_con_simulacion():
    rng = np.random.default_rng(0)
    for media in (0.5, 3.2, 5.4):
        simuladas = np.clip(np.rint(media + rng.normal(0, 0.7, 200_000)), 1, 5)
        assert _nota_esperada(np.array([media]), 0.7)[0] == pytest.approx(
            simuladas.mean(), abs=0.01)


def test_particion_por_usuario_sin_solapes(mundo, particion):
    train, test = particion
    pares = [set(zip(p.usuarios.tolist(), p.peliculas.tolist())) for p in (train, test)]
    assert not pares[0] & pares[1]
    assert len(train) + len(test) == len(mundo.valoraciones)
    total = np.bincount(mundo.valoraciones.usuarios)
    assert np.array_equal(np.bincount(test.usuarios), np.round(total * 0.2))


def test_particion_fraccion_invalida(mundo):
    with pytest.raises(ValueError):
        partir(mundo.valoraciones, 1.0)


# --- Métricas y referencias ---

def test_metricas_a_mano():
    assert rmse([1, 2, 3], [1, 2, 6]) == pytest.approx(np.sqrt(3))
    assert mae([1, 2, 3], [1, 2, 6]) == pytest.approx(1)


def test_medias_a_mano():
    v = pequenas()
    assert MediaGlobal().entrenar(v).predecir(0, 2) == pytest.approx(23 / 7)
    assert MediaPelicula().entrenar(v).predecir(0, 2) == pytest.approx(3)


def test_pelicula_sin_notas_usa_la_media_global():
    v = Valoraciones(np.array([0, 1]), np.array([0, 0]), np.array([4., 2]), 2, 2)
    assert MediaPelicula().entrenar(v).predecir(0, 1) == pytest.approx(3)


def test_sesgos_recupera_estructura_aditiva():
    bu, bi = np.array([0.5, -0.5, 0.0]), np.array([0.3, -0.3, 0.0, 0.0])
    R = 3 + bu[:, None] + bi[None, :]
    u, i = np.indices(R.shape)
    m = Sesgos(regularizacion=0, vueltas=50).entrenar(
        Valoraciones(u.ravel(), i.ravel(), R.ravel(), 3, 4))
    assert np.allclose(m.puntuaciones, R)


def test_regularizacion_encoge_los_sesgos():
    poca = Sesgos(0.1).entrenar(pequenas())
    mucha = Sesgos(100).entrenar(pequenas())
    assert np.abs(mucha.b_pelicula).max() < np.abs(poca.b_pelicula).max()


def test_entrenar_sin_datos():
    with pytest.raises(ValueError):
        Sesgos().entrenar(pequenas().filtrar([]))


# --- Similitudes ---

def _azar(semilla=0):
    rng = np.random.default_rng(semilla)
    M = rng.random((8, 30)) < 0.6
    return rng.integers(1, 6, M.shape) * M.astype(float), M


def test_pearson_igual_que_numpy():
    R, M = _azar()
    S = similitud(R, M, "pearson")
    for a in range(8):
        for b in range(a):
            c = M[a] & M[b]
            assert S[a, b] == pytest.approx(np.corrcoef(R[a, c], R[b, c])[0, 1])
    assert np.allclose(S, S.T) and np.all(np.diag(S) == 0)


def test_coseno_solo_columnas_comunes():
    R, M = _azar(1)
    S = similitud(R, M, "coseno")
    c = M[0] & M[1]
    x, y = R[0, c], R[1, c]
    assert S[0, 1] == pytest.approx(x @ y / np.linalg.norm(x) / np.linalg.norm(y))


def test_encogimiento():
    R, M = _azar(2)
    n = (M[0] & M[1]).sum()
    assert similitud(R, M, "pearson", 10)[0, 1] == pytest.approx(
        similitud(R, M, "pearson")[0, 1] * n / (n + 10))


def test_sin_columnas_comunes_similitud_cero():
    R = np.array([[5., 0], [0, 5]])
    for tipo in ("coseno", "pearson", "residuos"):
        assert np.array_equal(similitud(R, R > 0, tipo), np.zeros((2, 2)))


def test_similitud_desconocida():
    with pytest.raises(ValueError):
        similitud(np.ones((2, 2)), np.ones((2, 2), bool), "magia")


# --- Vecinos ---

def test_media_de_vecinos_igual_que_version_con_bucles():
    R, M = _azar(3)
    S = similitud(R, M, "pearson")
    rapida = media_de_vecinos(S, R, M, 3)
    for a in range(R.shape[0]):
        for j in range(R.shape[1]):
            v = sorted(((S[a, b], b) for b in range(8) if M[b, j] and S[a, b] > 0),
                       reverse=True)[:3]
            esperado = sum(s * R[b, j] for s, b in v) / sum(s for s, _ in v) if v else 0
            assert rapida[a, j] == pytest.approx(esperado)


def test_cada_modelo_mejora_al_anterior(mundo, particion, vecinos):
    train, test = particion
    errores = [evaluar(m, test)["rmse"] for m in (
        MediaGlobal().entrenar(train), MediaPelicula().entrenar(train),
        Sesgos().entrenar(train), vecinos)]
    errores.append(rmse(test.notas, mundo.esperada[test.usuarios, test.peliculas]))
    assert errores == sorted(errores, reverse=True)
    usuarios = Vecinos("usuarios").entrenar(train)
    assert evaluar(usuarios, test)["rmse"] < errores[2]


def test_recomendar_excluye_vistas_y_ordena(vecinos):
    r = vecinos.recomendar(3, 200)
    assert len(r) == (~vecinos.M[3]).sum()
    assert not any(vecinos.M[3, i] for i, _ in r)
    notas = [n for _, n in r]
    assert notas == sorted(notas, reverse=True) and 1 <= min(notas) and max(notas) <= 5


def test_el_orden_no_empata_al_recortar():
    # Las dos películas pasan de 5, pero la segunda más: debe ir primero.
    m = MediaGlobal().entrenar(pequenas())
    m.puntuaciones = np.array([[0, 0, 0], [0, 0, 0], [5.2, 0, 0]])
    assert mejores_no_vistas(np.array([5.2, 6.0, 9.0]), np.array([False, False, True]), 5) == [
        (1, 5.0), (0, 5.0)]
    assert m.recomendar(2) == [(0, 5.0)]
    assert m.predecir(2, 0) == 5


def test_freno_reduce_la_correccion():
    S = np.array([[0, 0.1], [0.1, 0]])
    residuos, M = np.array([[0.0], [2.0]]), np.array([[False], [True]])
    assert media_de_vecinos(S, residuos, M, 5)[0, 0] == pytest.approx(2)
    assert media_de_vecinos(S, residuos, M, 5, freno=0.4)[0, 0] == pytest.approx(0.4)


def test_usuario_fuera_de_rango(vecinos):
    for u in (-1, 600):
        with pytest.raises(ValueError):
            vecinos.recomendar(u)


def test_similares_comparten_genero_mas_que_el_azar(mundo, vecinos):
    def comparte(a, b):
        return bool(set(mundo.peliculas[a].generos) & set(mundo.peliculas[b].generos))
    n = len(mundo.peliculas)
    parecidas = np.mean([comparte(i, j) for i in range(n) for j, _ in vecinos.similares(i)])
    azar = np.mean([comparte(i, j) for i in range(n) for j in range(n) if i != j])
    assert parecidas > 1.5 * azar


def test_explicar_usa_peliculas_vistas(vecinos):
    pelicula = vecinos.recomendar(3, 1)[0][0]
    motivos = vecinos.explicar(3, pelicula)
    assert motivos
    assert all(vecinos.M[3, i] and vecinos.R[3, i] == nota and a > 0 for i, nota, a in motivos)


def test_usuario_nuevo_igual_que_uno_entrenado(vecinos):
    # Con las notas de un usuario del train debe salir casi lo mismo que entrenado.
    notas = {int(i): float(vecinos.R[3, i]) for i in np.flatnonzero(vecinos.M[3])}
    nuevas = dict(vecinos.recomendar_nuevo(notas, 200))
    assert not set(nuevas) & set(notas)
    for i, nota in vecinos.recomendar(3, 200):
        assert nuevas[i] == pytest.approx(nota, abs=0.02)


@pytest.mark.parametrize("notas", [{}, {999: 5}, {1: 9}])
def test_usuario_nuevo_notas_invalidas(vecinos, notas):
    with pytest.raises(ValueError):
        vecinos.recomendar_nuevo(notas)


def test_parametros_invalidos():
    with pytest.raises(ValueError):
        Vecinos("series")
    with pytest.raises(ValueError):
        Vecinos(k=0)


# --- CLI ---

def test_cli(capsys):
    assert main.main(["recomendar", "--usuario", "7", "--n", "3"]) == 0
    assert "porque viste" in capsys.readouterr().out
    assert main.main(["nuevo", "--notas", "4:5,14:4"]) == 0
    assert main.main(["nuevo", "--notas", "hola"]) == 1
    assert main.main(["similares", "--pelicula", "999"]) == 1
    assert "Error" in capsys.readouterr().err
