"""Tests del día 1: criterios, búsqueda del corte, árbol, datos, métricas y CLI."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from arboles.arbol import ArbolClasificacion, mejor_corte  # noqa: E402
from arboles.criterios import entropia, error_clasificacion, ganancia, gini  # noqa: E402
from arboles.datos import CONJUNTOS, cargar, dividir  # noqa: E402
from arboles.metricas import (exactitud, informe_por_clase,  # noqa: E402
                              matriz_confusion)
import main  # noqa: E402


# ---------- criterios ----------
def test_impureza_nodo_puro_es_cero():
    for f in (gini, entropia, error_clasificacion):
        assert f([5, 0, 0]) == pytest.approx(0.0)


def test_impureza_maxima_con_clases_equilibradas():
    assert gini([5, 5]) == pytest.approx(0.5)
    assert entropia([5, 5]) == pytest.approx(1.0)
    assert entropia([1, 1, 1, 1]) == pytest.approx(2.0)
    assert error_clasificacion([3, 3, 3]) == pytest.approx(2 / 3)


def test_criterios_vectorizados_por_filas():
    r = gini(np.array([[4, 0], [2, 2], [0, 0]]))
    assert r == pytest.approx([0.0, 0.5, 0.0])   # fila vacía no rompe


def test_ganancia_de_corte_perfecto_y_de_corte_inutil():
    assert ganancia([4, 4], [4, 0], [0, 4], "entropia") == pytest.approx(1.0)
    assert ganancia([4, 4], [2, 2], [2, 2], "gini") == pytest.approx(0.0)


# ---------- búsqueda del corte ----------
def test_mejor_corte_encuentra_umbral_en_punto_medio():
    X = np.array([[1.0, 9], [2.0, 1], [3.0, 8], [10.0, 2], [11.0, 7]])
    y = np.eye(2)[[0, 0, 0, 1, 1]]
    j, umbral, gan = mejor_corte(X, y)
    assert j == 0 and umbral == pytest.approx(6.5)
    assert gan == pytest.approx(gini([3, 2]))


def test_mejor_corte_sin_cortes_posibles():
    X = np.ones((4, 2))
    assert mejor_corte(X, np.eye(2)[[0, 1, 0, 1]]) is None


def test_mejor_corte_respeta_min_muestras_hoja():
    X = np.arange(6, dtype=float).reshape(-1, 1)
    y = np.eye(2)[[1, 0, 0, 0, 0, 0]]
    assert mejor_corte(X, y, min_muestras_hoja=1)[1] == pytest.approx(0.5)
    assert mejor_corte(X, y, min_muestras_hoja=3)[1] == pytest.approx(2.5)


def test_raiz_coincide_con_scikit_learn():
    from sklearn.tree import DecisionTreeClassifier
    d = cargar("cancer")
    arbol = ArbolClasificacion(profundidad_max=1).entrenar(d.X, d.y)
    sk = DecisionTreeClassifier(max_depth=1, random_state=0).fit(d.X, d.y)
    assert arbol.raiz.caracteristica == sk.tree_.feature[0]
    assert arbol.raiz.umbral == pytest.approx(sk.tree_.threshold[0])
    assert arbol.raiz.impureza == pytest.approx(sk.tree_.impurity[0])


# ---------- árbol ----------
def test_sin_limite_memoriza_el_entrenamiento():
    d = cargar("lunas")
    arbol = ArbolClasificacion().entrenar(d.X, d.y)
    assert arbol.puntuar(d.X, d.y) == 1.0
    assert all(n.impureza == 0 for n in arbol._nodos() if n.es_hoja)


def test_profundidad_maxima_se_respeta():
    d = cargar("cancer")
    for p in (0, 1, 2, 4):
        arbol = ArbolClasificacion(profundidad_max=p).entrenar(d.X, d.y)
        assert arbol.profundidad <= p
        assert arbol.n_hojas <= 2 ** p
    assert ArbolClasificacion(profundidad_max=0).entrenar(d.X, d.y).n_nodos == 1


def test_min_muestras_hoja_se_respeta():
    d = cargar("lunas")
    arbol = ArbolClasificacion(min_muestras_hoja=15).entrenar(d.X, d.y)
    assert min(n.n_muestras for n in arbol._nodos() if n.es_hoja) >= 15
    assert arbol.n_nodos == 2 * arbol.n_hojas - 1   # árbol binario completo


def test_etiquetas_de_texto_y_probabilidades():
    X = np.array([[0.0], [1.0], [2.0], [3.0]])
    y = np.array(["gato", "gato", "perro", "perro"])
    arbol = ArbolClasificacion().entrenar(X, y)
    assert list(arbol.predecir([[0.2], [2.7]])) == ["gato", "perro"]
    proba = arbol.predecir_proba([[0.0], [3.0]])
    assert proba.sum(axis=1) == pytest.approx([1, 1])
    assert proba[0, 0] == 1.0


def test_hoja_impura_da_probabilidades_proporcionales():
    X = np.zeros((4, 1))
    y = np.array([0, 0, 0, 1])
    proba = ArbolClasificacion().entrenar(X, y).predecir_proba([[5.0]])
    assert proba[0] == pytest.approx([0.75, 0.25])


def test_errores_claros():
    with pytest.raises(ValueError):
        ArbolClasificacion(criterio="raro")
    with pytest.raises(RuntimeError):
        ArbolClasificacion().predecir([[1.0]])
    arbol = ArbolClasificacion().entrenar([[0.0, 1.0], [1.0, 0.0]], [0, 1])
    with pytest.raises(ValueError):
        arbol.predecir([[1.0, 2.0, 3.0]])
    with pytest.raises(ValueError):
        ArbolClasificacion().entrenar([[np.nan]], [0])


def test_camino_y_texto():
    d = cargar("iris")
    arbol = ArbolClasificacion(profundidad_max=2).entrenar(d.X, d.y)
    pasos = arbol.camino(d.X[0], d.nombres)
    assert pasos and "<=" in pasos[0]
    texto = arbol.texto(d.nombres, d.clases)
    assert texto.startswith("¿") and "setosa" in texto
    assert texto.count("→") == arbol.n_hojas


def test_criterios_dan_buen_resultado_en_iris():
    d = cargar("iris")
    Xtr, Xte, ytr, yte = dividir(d.X, d.y, semilla=0)
    for c in ("gini", "entropia", "error"):
        assert ArbolClasificacion(criterio=c, profundidad_max=4).entrenar(Xtr, ytr) \
            .puntuar(Xte, yte) >= 0.85


# ---------- datos y métricas ----------
def test_todos_los_conjuntos_cargan():
    for nombre in CONJUNTOS:
        d = cargar(nombre)
        assert len(d.X) == len(d.y) and len(d.nombres) == d.X.shape[1]
        if not d.es_regresion:
            assert set(np.unique(d.y)) == set(range(len(d.clases)))


def test_division_estratificada_y_reproducible():
    d = cargar("cancer")
    a = dividir(d.X, d.y, 0.25, semilla=3)
    b = dividir(d.X, d.y, 0.25, semilla=3)
    assert all(np.array_equal(u, v) for u, v in zip(a, b))
    Xtr, Xte, ytr, yte = a
    assert len(Xtr) + len(Xte) == len(d.X)
    assert abs(ytr.mean() - yte.mean()) < 0.01


def test_metricas():
    real = [0, 0, 1, 1, 2]
    pred = [0, 1, 1, 1, 0]
    assert exactitud(real, pred) == pytest.approx(0.6)
    m = matriz_confusion(real, pred, 3)
    assert m.tolist() == [[1, 1, 0], [0, 2, 0], [1, 0, 0]]
    filas = informe_por_clase(m)
    assert filas[1]["precision"] == pytest.approx(2 / 3)
    assert filas[1]["recall"] == pytest.approx(1.0)
    assert filas[2]["f1"] == 0.0


# ---------- CLI ----------
def test_cli_entrenar_y_predecir(capsys):
    main.main(["entrenar", "--datos", "vino", "--sklearn"])
    salida = capsys.readouterr().out
    assert "Exactitud test" in salida and "scikit-learn" in salida
    main.main(["predecir", "--valores", "5.1,3.5,1.4,0.2"])
    assert "Predicción: setosa" in capsys.readouterr().out


def test_cli_valores_incorrectos():
    with pytest.raises(SystemExit):
        main.main(["predecir", "--valores", "1,2"])
    with pytest.raises(SystemExit):
        main.main(["predecir", "--valores", "a,b,c,d"])
