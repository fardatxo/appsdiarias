"""Tests del día 1: datos, k-means, métricas y selección de k."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agrupamiento.datos import CONJUNTOS, Estandarizador, cargar
from agrupamiento.kmeans import KMeans, distancias_cuadrado, inercia, inicio_kmeanspp
from agrupamiento.metricas import ari, contingencia, nmi, pureza, resumen, silueta, siluetas
from agrupamiento.seleccion import barrido_k, codo, comparar_inicios, mejor_por_silueta
import main


# ---------- datos ----------

@pytest.mark.parametrize("nombre", list(CONJUNTOS))
def test_conjuntos_tienen_forma_coherente(nombre):
    d = cargar(nombre)
    assert d.X.ndim == 2 and len(d.X) == len(d.y)
    assert d.n_grupos >= 2
    assert np.isfinite(d.X).all()


def test_sinteticos_reproducibles_con_semilla():
    a, b, c = cargar("manchas", 5), cargar("manchas", 5), cargar("manchas", 6)
    assert np.array_equal(a.X, b.X)
    assert not np.array_equal(a.X, c.X)


def test_conjunto_desconocido():
    with pytest.raises(ValueError, match="desconocido"):
        cargar("nada")


def test_estandarizador_media_cero_desviacion_uno():
    X = cargar("vino").X
    Z = Estandarizador().ajustar_transformar(X)
    assert np.allclose(Z.mean(0), 0, atol=1e-10)
    assert np.allclose(Z.std(0), 1)


def test_estandarizador_rasgo_constante_no_divide_por_cero():
    X = np.c_[np.arange(5.0), np.full(5, 3.0)]
    Z = Estandarizador().ajustar_transformar(X)
    assert np.isfinite(Z).all() and np.allclose(Z[:, 1], 0)


# ---------- k-means ----------

def test_distancias_cuadrado_igual_que_bucle():
    rng = np.random.default_rng(1)
    X, C = rng.normal(size=(20, 3)), rng.normal(size=(4, 3))
    esperado = np.array([[((x - c) ** 2).sum() for c in C] for x in X])
    assert np.allclose(distancias_cuadrado(X, C), esperado)


def test_kmeans_recupera_manchas_separadas():
    d = cargar("manchas")
    m = KMeans(4).ajustar(d.X)
    assert ari(d.y, m.etiquetas_) > 0.98


def test_kmeans_reproducible():
    X = cargar("iris").X
    a = KMeans(3, semilla=7).ajustar(X)
    b = KMeans(3, semilla=7).ajustar(X)
    assert np.array_equal(a.etiquetas_, b.etiquetas_)
    assert a.inercia_ == b.inercia_


def test_centros_son_medias_de_sus_puntos():
    X = cargar("iris").X
    m = KMeans(3).ajustar(X)
    for j in range(3):
        assert np.allclose(m.centros_[j], X[m.etiquetas_ == j].mean(0))


def test_inercia_coincide_con_la_funcion():
    X = cargar("vino").X
    m = KMeans(3).ajustar(X)
    assert m.inercia_ == pytest.approx(inercia(X, m.etiquetas_, m.centros_))


def test_inercia_no_sube_en_lloyd():
    d = cargar("manchas")
    m = KMeans(4, inicio="aleatorio", n_inicios=1, semilla=3, guardar_historia=True).ajustar(d.X)
    inercias = [h[2] for h in m.historia_]
    assert all(b <= a + 1e-9 for a, b in zip(inercias, inercias[1:]))


def test_mas_inicios_nunca_empeora():
    X = cargar("rejilla").X
    uno = KMeans(15, n_inicios=1, semilla=0).ajustar(X).inercia_
    diez = KMeans(15, n_inicios=10, semilla=0).ajustar(X).inercia_
    assert diez <= uno


def test_igual_inercia_que_sklearn():
    from sklearn.cluster import KMeans as SK
    X = Estandarizador().ajustar_transformar(cargar("vino").X)
    propia = KMeans(3, n_inicios=10).ajustar(X).inercia_
    sk = SK(3, n_init=10, random_state=0).fit(X).inertia_
    assert propia == pytest.approx(sk, rel=1e-6)


def test_predecir_asigna_al_centro_mas_cercano():
    X = np.array([[0.0, 0], [0.1, 0], [10, 10], [10.1, 10]])
    m = KMeans(2).ajustar(X)
    nuevos = m.predecir([[0.05, 0.02], [9.9, 10.2]])
    assert nuevos[0] == m.etiquetas_[0] and nuevos[1] == m.etiquetas_[2]


def test_kmeanspp_elige_puntos_distintos_y_repartidos():
    X = np.r_[np.zeros((50, 2)), np.full((50, 2), 100.0)]
    C = inicio_kmeanspp(X, 2, np.random.default_rng(0))
    assert np.abs(C[0] - C[1]).sum() > 100  # uno en cada montón


def test_kmeanspp_con_puntos_repetidos():
    X = np.ones((10, 2))
    C = inicio_kmeanspp(X, 3, np.random.default_rng(0))
    assert C.shape == (3, 2)


def test_grupo_vacio_no_rompe():
    # Puntos repetidos: algunos centros se quedarían sin puntos.
    X = np.r_[np.zeros((20, 2)), np.ones((2, 2))]
    m = KMeans(4, inicio="aleatorio", n_inicios=3).ajustar(X)
    assert np.isfinite(m.centros_).all()


def test_k_uno():
    X = cargar("iris").X
    m = KMeans(1).ajustar(X)
    assert np.allclose(m.centros_[0], X.mean(0))


@pytest.mark.parametrize("kwargs, mensaje", [({"k": 0}, "al menos"), ({"inicio": "x"}, "inicio")])
def test_parametros_invalidos(kwargs, mensaje):
    with pytest.raises(ValueError, match=mensaje):
        KMeans(**kwargs)


def test_mas_grupos_que_puntos():
    with pytest.raises(ValueError, match="puntos"):
        KMeans(5).ajustar(np.zeros((3, 2)))


# ---------- métricas ----------

def test_contingencia():
    t = contingencia([0, 0, 1, 1], [5, 5, 5, 7])
    assert t.tolist() == [[2, 0], [1, 1]]


def test_ari_invariante_a_renombrar():
    y = np.array([0, 0, 1, 1, 2, 2])
    assert ari(y, [2, 2, 0, 0, 1, 1]) == pytest.approx(1)
    assert nmi(y, [2, 2, 0, 0, 1, 1]) == pytest.approx(1)


def test_metricas_externas_como_sklearn():
    from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score
    rng = np.random.default_rng(0)
    a, b = rng.integers(0, 4, 300), rng.integers(0, 5, 300)
    b[:150] = a[:150]
    assert ari(a, b) == pytest.approx(adjusted_rand_score(a, b))
    assert nmi(a, b) == pytest.approx(normalized_mutual_info_score(a, b))


def test_ari_del_azar_cerca_de_cero():
    rng = np.random.default_rng(0)
    assert abs(ari(rng.integers(0, 3, 3000), rng.integers(0, 3, 3000))) < 0.01


def test_pureza():
    assert pureza([0, 0, 1, 1], [0, 0, 0, 1]) == pytest.approx(0.75)


def test_silueta_como_sklearn():
    from sklearn.metrics import silhouette_samples
    X = cargar("iris").X
    e = KMeans(3).ajustar(X).etiquetas_
    assert np.allclose(siluetas(X, e), silhouette_samples(X, e))


def test_silueta_grupo_de_un_punto_vale_cero():
    X = np.array([[0.0], [0.1], [0.2], [10.0]])
    s = siluetas(X, np.array([0, 0, 0, 1]))
    assert s[3] == 0


def test_silueta_necesita_dos_grupos():
    with pytest.raises(ValueError):
        silueta(np.zeros((4, 2)), np.zeros(4, dtype=int))


def test_resumen_incluye_todo():
    d = cargar("manchas")
    m = KMeans(4).ajustar(d.X)
    r = resumen(d.X, m.etiquetas_, d.y, m.inercia_)
    assert set(r) == {"grupos", "inercia", "silueta", "ari", "nmi", "pureza"}


# ---------- selección de k ----------

def test_codo_y_silueta_eligen_4_en_manchas():
    d = cargar("manchas")
    filas = barrido_k(d.X, range(2, 9))
    assert codo(range(2, 9), [f["inercia"] for f in filas]) == 4
    assert mejor_por_silueta(filas) == 4


def test_codo_curva_en_l():
    assert codo([1, 2, 3, 4, 5], [100, 20, 15, 12, 10]) == 2


def test_inercia_baja_al_subir_k():
    d = cargar("iris")
    inercias = [f["inercia"] for f in barrido_k(d.X, range(2, 7))]
    assert all(b < a for a, b in zip(inercias, inercias[1:]))


def test_kmeanspp_cae_menos_en_malos_minimos():
    r = comparar_inicios(cargar("rejilla").X, 15, repeticiones=20)
    assert r["kmeans++"]["malos"] < r["aleatorio"]["malos"]
    assert r["kmeans++"]["inercias"].mean() < r["aleatorio"]["inercias"].mean()


# ---------- línea de comandos ----------

def test_cli_agrupar(capsys):
    assert main.main(["agrupar", "iris", "--estandarizar", "--centros"]) == 0
    salida = capsys.readouterr().out
    assert "ari=" in salida and "grupo 0:" in salida


def test_cli_elegir_k(capsys):
    assert main.main(["elegir-k", "manchas", "--hasta", "6"]) == 0
    assert "codo: k=4" in capsys.readouterr().out


def test_cli_error_controlado(capsys):
    assert main.main(["agrupar", "iris", "-k", "500"]) == 1
    assert "error" in capsys.readouterr().err
