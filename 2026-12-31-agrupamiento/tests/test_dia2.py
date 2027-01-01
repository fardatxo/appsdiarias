"""Tests del día 2: PCA, blanqueo, k-means tras PCA y k-means mini-batch."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agrupamiento.datos import Estandarizador, cargar, rejilla
from agrupamiento.kmeans import KMeans, KMeansMiniBatch
from agrupamiento.metricas import ari
from agrupamiento.pca import PCA, componentes_para, curva_reconstruccion, error_reconstruccion
from agrupamiento.reduccion import (comparar_minibatch, correlacion_maxima, covarianza,
                                    kmeans_tras_pca)
import main


@pytest.fixture(scope="module")
def vino_est():
    d = cargar("vino")
    return d, Estandarizador().ajustar_transformar(d.X)


@pytest.fixture(scope="module")
def digitos():
    return cargar("digitos")


# ---------- PCA ----------

def test_componentes_ortonormales(vino_est):
    _, X = vino_est
    V = PCA().ajustar(X).componentes_
    assert np.allclose(V @ V.T, np.eye(len(V)), atol=1e-10)


def test_varianzas_ordenadas_y_suman_la_total(vino_est):
    _, X = vino_est
    p = PCA().ajustar(X)
    assert np.all(np.diff(p.varianza_) <= 1e-12)
    # La varianza total no cambia al rotar: suma de varianzas de los rasgos.
    assert p.varianza_.sum() == pytest.approx(X.var(axis=0, ddof=1).sum())
    assert p.ratio_todas_.sum() == pytest.approx(1.0)


def test_proyeccion_sin_correlacion_y_con_su_varianza(digitos):
    p = PCA(10).ajustar(digitos.X)
    Z = p.transformar(digitos.X)
    assert correlacion_maxima(Z) < 1e-8
    assert np.allclose(Z.var(axis=0, ddof=1), p.varianza_)


def test_primera_componente_es_la_de_mas_varianza():
    # Nube muy estirada en la dirección (1, 1): la 1ª componente debe apuntar ahí.
    rng = np.random.default_rng(0)
    t = rng.normal(0, 5, 500)
    X = np.c_[t, t] + rng.normal(0, 0.1, (500, 2))
    c = PCA(1).ajustar(X).componentes_[0]
    assert abs(abs(c @ np.array([1, 1]) / np.sqrt(2)) - 1) < 1e-3


def test_reconstruccion_completa_es_exacta(vino_est):
    _, X = vino_est
    p = PCA().ajustar(X)
    assert np.allclose(p.reconstruir(p.transformar(X)), X)


def test_error_baja_al_subir_q(digitos):
    filas = curva_reconstruccion(digitos.X, [1, 2, 5, 10, 20, 40, 64])
    errores = [f["error"] for f in filas]
    assert all(a > b for a, b in zip(errores, errores[1:]))
    assert errores[-1] == pytest.approx(0, abs=1e-20)
    assert filas[-1]["varianza"] == pytest.approx(1.0)


def test_error_reconstruccion_es_la_varianza_descartada(digitos):
    # Resultado clásico: el error cuadrático total = suma de las varianzas que se tiran.
    X = digitos.X
    p = PCA(10).ajustar(X)
    total = PCA().ajustar(X)
    error_total = error_reconstruccion(X, p.reconstruir(p.transformar(X))) * X.size
    descartada = total.varianza_[10:].sum() * (len(X) - 1)
    assert error_total == pytest.approx(descartada, rel=1e-8)


def test_fraccion_de_varianza(digitos):
    p = PCA(0.9).ajustar(digitos.X)
    assert p.ratio_varianza_.sum() >= 0.9
    assert p.ratio_varianza_[:-1].sum() < 0.9  # una menos ya no llega
    assert componentes_para(digitos.X, 0.9) == p.n_componentes_ == 21


def test_blanqueo_da_covarianza_identidad(vino_est):
    _, X = vino_est
    p = PCA(5, blanquear=True).ajustar(X)
    Z = p.transformar(X)
    assert np.allclose(covarianza(Z), np.eye(5), atol=1e-10)
    # Reconstruir deshace el blanqueo.
    normal = PCA(5).ajustar(X)
    assert np.allclose(p.reconstruir(Z), normal.reconstruir(normal.transformar(X)))


@pytest.mark.parametrize("nombre", ["iris", "vino", "digitos"])
@pytest.mark.parametrize("blanquear", [False, True])
def test_igual_que_sklearn(nombre, blanquear):
    from sklearn.decomposition import PCA as SKPCA
    d = cargar(nombre)
    X = d.X if nombre == "digitos" else Estandarizador().ajustar_transformar(d.X)
    q = min(5, X.shape[1])
    propia = PCA(q, blanquear=blanquear).ajustar(X)
    sk = SKPCA(q, whiten=blanquear).fit(X)
    assert np.allclose(propia.ratio_varianza_, sk.explained_variance_ratio_)
    assert np.allclose(propia.varianza_, sk.explained_variance_)
    # Mismo convenio de signo: las proyecciones coinciden, no solo salvo el signo.
    assert np.allclose(propia.transformar(X), sk.transform(X), atol=1e-8)


def test_pca_errores():
    with pytest.raises(ValueError):
        PCA(0)
    with pytest.raises(ValueError):
        PCA(1.5)
    with pytest.raises(ValueError, match="solo hay"):
        PCA(5).ajustar(np.zeros((10, 3)))
    with pytest.raises(ValueError, match="2 muestras"):
        PCA().ajustar(np.zeros((1, 3)))


def test_rasgo_constante_no_rompe_blanqueo():
    rng = np.random.default_rng(0)
    X = np.c_[rng.normal(size=50), np.zeros(50)]
    Z = PCA(2, blanquear=True).ajustar_transformar(X)
    assert np.isfinite(Z).all()


# ---------- k-means tras PCA ----------

def test_kmeans_tras_pca_vino(vino_est):
    d, X = vino_est
    filas = kmeans_tras_pca(X, d.y, 3, [1, 2, None])
    por_q = {f["q"]: f for f in filas}
    assert por_q[1]["ari"] < 0.6          # una sola componente no basta
    assert por_q[2]["ari"] > 0.85         # con dos ya casi igual que con las 13
    assert por_q[13]["ari"] == pytest.approx(0.897, abs=1e-3) and not por_q[13]["reducido"]


def test_kmeans_tras_pca_digitos_mejora_con_10(digitos):
    filas = kmeans_tras_pca(digitos.X, digitos.y, 10, [2, 10, None])
    por_q = {f["q"]: f["ari"] for f in filas}
    assert por_q[2] < por_q[10]
    assert por_q[10] > 0.6


# ---------- mini-batch ----------

def test_minibatch_cerca_de_kmeans():
    d = rejilla(n=20_000)
    normal = KMeans(15, n_inicios=10).ajustar(d.X)
    mini = KMeansMiniBatch(15).ajustar(d.X)
    assert mini.inercia_ >= normal.inercia_ * 0.999
    assert mini.inercia_ < normal.inercia_ * 1.01
    assert ari(d.y, mini.etiquetas_) > 0.99
    assert np.array_equal(mini.predecir(d.X), mini.etiquetas_)


def test_minibatch_robusto_con_varias_semillas():
    d = rejilla(n=5_000)
    mejor = KMeans(15, n_inicios=10).ajustar(d.X).inercia_
    for s in range(10):
        assert KMeansMiniBatch(15, semilla=s).ajustar(d.X).inercia_ < mejor * 1.01


def test_minibatch_reproducible():
    d = rejilla(n=3_000)
    a = KMeansMiniBatch(15, semilla=4).ajustar(d.X)
    b = KMeansMiniBatch(15, semilla=4).ajustar(d.X)
    assert np.array_equal(a.centros_, b.centros_)


def test_minibatch_errores():
    with pytest.raises(ValueError):
        KMeansMiniBatch(0)
    with pytest.raises(ValueError):
        KMeansMiniBatch(3, tam_lote=0)
    with pytest.raises(ValueError, match="se piden"):
        KMeansMiniBatch(5).ajustar(np.zeros((3, 2)))


def test_comparar_minibatch_filas():
    filas = comparar_minibatch(lambda n, s: rejilla(n=n, semilla=s), [1_000, 4_000], 15)
    assert [f["n"] for f in filas] == [1_000, 4_000]
    for f in filas:
        assert f["t_normal"] > 0 and f["t_mini"] > 0
        assert -0.001 < f["exceso"] < 0.01


# ---------- CLI ----------

@pytest.mark.parametrize("orden", [
    ["pca", "vino", "--estandarizar", "-q", "2"],
    ["pca", "digitos", "--mostrar", "3"],
    ["comprimir", "-q", "1", "10"],
    ["kmeans-pca", "iris", "-q", "1", "2"],
    ["kmeans-pca", "vino", "--estandarizar", "--blanquear", "-q", "2"],
    ["minibatch", "--tamanos", "1000"],
    ["comparar-pca", "iris"],
])
def test_cli_dia2(orden, capsys):
    assert main.main(orden) == 0
    assert capsys.readouterr().out.strip()


def test_cli_pca_demasiadas_componentes(capsys):
    assert main.main(["pca", "iris", "-q", "9"]) == 1
    assert "solo hay" in capsys.readouterr().err
