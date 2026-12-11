"""Tests del día 2: regresión, validación cruzada, rejilla, poda, importancias y JSON."""

import sys
from pathlib import Path

import numpy as np
import pytest
from sklearn import datasets as skd
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from arboles.arbol import (ArbolClasificacion, ArbolRegresion,  # noqa: E402
                           cargar_arbol, mejor_corte_regresion)
from arboles.datos import cargar, dividir  # noqa: E402
from arboles.metricas import mae, mse, r2  # noqa: E402
from arboles.validacion import (busqueda_rejilla, elegir_alfa,  # noqa: E402
                                indices_kfold, validacion_cruzada)
import main  # noqa: E402


def datos_seno():
    d = cargar("seno")
    return d.X, d.y


# ---------- regresión ----------
def test_corte_regresion_separa_dos_escalones():
    X = np.array([[1.0], [2.0], [3.0], [10.0], [11.0], [12.0]])
    y = np.array([5.0, 5.0, 5.0, 20.0, 20.0, 20.0])
    j, umbral, gan = mejor_corte_regresion(X, y)
    assert j == 0 and umbral == pytest.approx(6.5)
    assert gan == pytest.approx(np.var(y))          # deja dos grupos sin varianza


def test_hoja_de_regresion_predice_la_media():
    X = np.zeros((4, 1))
    y = np.array([1.0, 2.0, 3.0, 6.0])
    arbol = ArbolRegresion().entrenar(X, y)
    assert arbol.n_hojas == 1
    assert arbol.predecir([[7.0]])[0] == pytest.approx(3.0)
    assert arbol.raiz.impureza == pytest.approx(np.var(y))


def test_regresion_igual_que_scikit_learn():
    X, y = skd.load_diabetes(return_X_y=True)
    for prof in (2, 4, None):
        a = ArbolRegresion(profundidad_max=prof).entrenar(X, y)
        s = DecisionTreeRegressor(max_depth=prof, random_state=0).fit(X, y)
        assert a.predecir(X) == pytest.approx(s.predict(X))
        assert a.n_hojas == s.get_n_leaves()


def test_regresion_sin_limite_memoriza_y_r2():
    X, y = datos_seno()
    arbol = ArbolRegresion().entrenar(X, y)
    assert arbol.puntuar(X, y) == pytest.approx(1.0)
    Xtr, Xte, ytr, yte = dividir(X, y, semilla=0)
    a3 = ArbolRegresion(profundidad_max=3).entrenar(Xtr, ytr)
    assert a3.puntuar(Xte, yte) > 0.6            # el seno se aproxima bien con 8 escalones


def test_dividir_no_estratifica_en_regresion():
    X, y = datos_seno()
    Xtr, Xte, ytr, yte = dividir(X, y, 0.25, semilla=1)
    assert len(Xte) == 60 and len(Xtr) == 180


def test_regresion_errores():
    with pytest.raises(ValueError):
        ArbolRegresion(criterio="gini")
    with pytest.raises(ValueError):
        ArbolRegresion().entrenar([[0.0], [1.0]], [1.0, np.nan])


def test_metricas_regresion():
    y = np.array([1.0, 2.0, 3.0])
    assert mse(y, [1, 2, 5]) == pytest.approx(4 / 3)
    assert mae(y, [1, 2, 5]) == pytest.approx(2 / 3)
    assert r2(y, y) == 1.0
    assert r2(y, [2, 2, 2]) == pytest.approx(0.0)


# ---------- importancias ----------
def test_importancias_suman_uno_y_coinciden_con_sklearn():
    # Datos continuos y poca profundidad: en nodos diminutos dos variables pueden
    # separar igual de bien y scikit-learn elige al azar entre ellas (el árbol
    # predice igual, pero la importancia se reparte distinto).
    X, y = skd.make_classification(n_samples=300, n_features=6, n_informative=3,
                                   random_state=1)
    a = ArbolClasificacion(profundidad_max=3).entrenar(X, y)
    s = DecisionTreeClassifier(max_depth=3, random_state=0).fit(X, y)
    assert a.importancias_.sum() == pytest.approx(1.0)
    assert a.importancias_ == pytest.approx(s.feature_importances_)
    Xr, yr = skd.make_regression(n_samples=200, n_features=5, noise=5, random_state=2)
    ar = ArbolRegresion(profundidad_max=3).entrenar(Xr, yr)
    sr = DecisionTreeRegressor(max_depth=3, random_state=0).fit(Xr, yr)
    assert ar.importancias_ == pytest.approx(sr.feature_importances_)


def test_variable_sin_informacion_tiene_importancia_cero():
    rng = np.random.default_rng(0)
    x_util = rng.uniform(0, 1, 200)
    X = np.c_[x_util, np.zeros(200)]             # la segunda columna es constante
    y = (x_util > 0.5).astype(int)
    imp = ArbolClasificacion().entrenar(X, y).importancias_
    assert imp == pytest.approx([1.0, 0.0])


# ---------- validación cruzada ----------
def test_kfold_particiona_sin_solapes_y_estratifica():
    y = np.array([0] * 30 + [1] * 10)
    folds = indices_kfold(y, k=5, semilla=0)
    vistos = np.concatenate([v for _, v in folds])
    assert sorted(vistos) == list(range(40))        # cada ejemplo valida exactamente una vez
    for entreno, valid in folds:
        assert len(np.intersect1d(entreno, valid)) == 0
        assert np.sum(y[valid] == 1) == 2            # 10 positivos / 5 folds
    with pytest.raises(ValueError):
        indices_kfold(y, k=1)


def test_validacion_cruzada_y_rejilla():
    d = cargar("iris")
    p = validacion_cruzada(lambda: ArbolClasificacion(profundidad_max=3), d.X, d.y, k=5)
    assert p.shape == (5,) and p.mean() > 0.9
    res = busqueda_rejilla(ArbolClasificacion, {"profundidad_max": [0, 1, 3]}, d.X, d.y, k=5)
    assert len(res) == 3
    assert res[0]["parametros"]["profundidad_max"] == 3          # más que 1 nivel ayuda
    assert res[-1]["parametros"]["profundidad_max"] == 0         # solo la raíz: ~1/3
    assert res[0]["media"] >= res[1]["media"] >= res[2]["media"]


# ---------- poda ----------
def test_ruta_de_poda_igual_que_scikit_learn():
    X, y = datos_seno()
    ruta = ArbolRegresion().entrenar(X, y).ruta_poda()
    sk = DecisionTreeRegressor(random_state=0).cost_complexity_pruning_path(X, y)
    assert [r["alfa"] for r in ruta] == pytest.approx(sk.ccp_alphas, abs=1e-12)
    assert [r["riesgo"] for r in ruta] == pytest.approx(sk.impurities, abs=1e-12)
    assert ruta[-1]["hojas"] == 1
    d = cargar("cancer")
    ruta_c = ArbolClasificacion().entrenar(d.X, d.y).ruta_poda()
    sk_c = DecisionTreeClassifier(random_state=0).cost_complexity_pruning_path(d.X, d.y)
    assert [r["alfa"] for r in ruta_c] == pytest.approx(sk_c.ccp_alphas, abs=1e-12)


def test_podar_igual_que_ccp_alpha_de_sklearn():
    X, y = datos_seno()
    completo = ArbolRegresion().entrenar(X, y)
    for alfa in (0.0005, 0.005, 0.05):
        podado = completo.podar(alfa)
        sk = DecisionTreeRegressor(random_state=0, ccp_alpha=alfa).fit(X, y)
        assert podado.n_hojas == sk.get_n_leaves()
        assert podado.predecir(X) == pytest.approx(sk.predict(X))


def test_podar_no_modifica_el_original_y_es_monotono():
    d = cargar("cancer")
    completo = ArbolClasificacion().entrenar(d.X, d.y)
    hojas_antes = completo.n_hojas
    tamanos = [completo.podar(a).n_hojas for a in (0.0, 0.001, 0.01, 0.1, 1.0)]
    assert completo.n_hojas == hojas_antes
    assert tamanos == sorted(tamanos, reverse=True)
    assert tamanos[-1] == 1
    with pytest.raises(ValueError):
        completo.podar(-1)


def test_elegir_alfa_poda_y_no_empeora_mucho():
    d = cargar("cancer")
    Xtr, Xte, ytr, yte = dividir(d.X, d.y, semilla=0)
    sel = elegir_alfa(ArbolClasificacion, Xtr, ytr, k=5)
    assert sel["candidatos"][0] == 0.0
    assert sel["alfa_1ee"] >= sel["mejor_alfa"]       # 1 EE nunca elige un árbol mayor
    completo = ArbolClasificacion().entrenar(Xtr, ytr)
    podado = completo.podar(sel["mejor_alfa"])
    assert podado.n_hojas < completo.n_hojas
    assert podado.puntuar(Xte, yte) > 0.9


# ---------- guardar / cargar ----------
@pytest.mark.parametrize("nombre", ["iris", "diabetes"])
def test_guardar_y_cargar_json(tmp_path, nombre):
    d = cargar(nombre)
    Clase = ArbolRegresion if d.es_regresion else ArbolClasificacion
    arbol = Clase(profundidad_max=4).entrenar(d.X, d.y)
    ruta = tmp_path / "arbol.json"
    arbol.guardar(ruta)
    copia = cargar_arbol(ruta)
    assert type(copia) is Clase
    assert np.array_equal(copia.predecir(d.X), arbol.predecir(d.X))
    assert copia.texto(d.nombres) == arbol.texto(d.nombres)
    assert copia.importancias_ == pytest.approx(arbol.importancias_)


def test_guardar_clases_de_texto_y_errores(tmp_path):
    arbol = ArbolClasificacion().entrenar([[0.0], [1.0]], ["gato", "perro"])
    arbol.guardar(tmp_path / "a.json")
    assert list(cargar_arbol(tmp_path / "a.json").predecir([[0.9]])) == ["perro"]
    with pytest.raises(ValueError):
        cargar_arbol(tmp_path / "no_existe.json")
    with pytest.raises(ValueError):
        cargar_arbol({"tipo": "bosque"})
    with pytest.raises(RuntimeError):
        ArbolRegresion().guardar(tmp_path / "b.json")


# ---------- CLI ----------
def test_cli_regresion_y_modelo_guardado(tmp_path, capsys):
    ruta = tmp_path / "d.json"
    main.main(["entrenar", "--datos", "diabetes", "--guardar", str(ruta)])
    salida = capsys.readouterr().out
    assert "R²" in salida and ruta.exists()
    main.main(["predecir", "--datos", "diabetes", "--modelo", str(ruta),
               "--valores", ",".join(["0"] * 10)])
    assert "Predicción:" in capsys.readouterr().out
    with pytest.raises(SystemExit):     # modelo de regresión con datos de clasificación
        main.main(["predecir", "--datos", "iris", "--modelo", str(ruta),
                   "--valores", "1,2,3,4"])


def test_cli_criterio_incompatible():
    with pytest.raises(SystemExit):
        main.main(["entrenar", "--datos", "seno", "--criterio", "gini"])
    with pytest.raises(SystemExit):
        main.main(["entrenar", "--datos", "iris", "--criterio", "mse"])


def test_cli_validar_y_podar(capsys, monkeypatch, tmp_path):
    monkeypatch.setattr(main, "CARPETA_GRAFICAS", tmp_path)
    main.main(["validar", "--datos", "iris", "--k", "3", "--profundidades", "1,3",
               "--min-hojas", "1"])
    assert "Mejor combinación" in capsys.readouterr().out
    main.main(["podar", "--datos", "iris", "--k", "3"])
    assert "regla de 1 EE" in capsys.readouterr().out
    assert (tmp_path / "poda_iris.png").exists()
    main.main(["importancia", "--datos", "iris"])
    assert (tmp_path / "importancia_iris.png").exists()
