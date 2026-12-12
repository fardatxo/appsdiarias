"""Tests del día 3: subconjunto de características, predicción vectorizada,
bootstrap, bagging, random forest, OOB e importancia por permutación."""

import sys
from pathlib import Path

import numpy as np
import pytest
from sklearn.ensemble import RandomForestClassifier

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from arboles.arbol import (ArbolClasificacion, ArbolRegresion,  # noqa: E402
                           cargar_arbol, resolver_max_caracteristicas)
from arboles.bosque import (BosqueClasificacion, BosqueRegresion,  # noqa: E402
                            comparar_modelos, importancia_permutacion, muestra_bootstrap)
from arboles.datos import cargar, dividir  # noqa: E402
import main  # noqa: E402


def particion(nombre, semilla=0):
    d = cargar(nombre, semilla)
    return dividir(d.X, d.y, 0.25, semilla)


# ---------- max_caracteristicas en el árbol ----------
@pytest.mark.parametrize("valor, d, esperado", [
    (None, 30, 30), ("sqrt", 30, 5), ("log2", 30, 4), (3, 30, 3), (50, 30, 30),
    (0.5, 10, 5), (0.01, 10, 1), ("sqrt", 1, 1), ("log2", 1, 1),
])
def test_resolver_max_caracteristicas(valor, d, esperado):
    assert resolver_max_caracteristicas(valor, d) == esperado


@pytest.mark.parametrize("malo", [0, -1, 0.0, 1.5, "raiz", True])
def test_max_caracteristicas_invalido(malo):
    with pytest.raises(ValueError):
        ArbolClasificacion(max_caracteristicas=malo)


def test_arbol_con_subconjunto_es_reproducible_y_distinto():
    Xtr, Xte, ytr, yte = particion("cancer")
    completo = ArbolClasificacion().entrenar(Xtr, ytr)
    a1 = ArbolClasificacion(max_caracteristicas="sqrt", semilla=1).entrenar(Xtr, ytr)
    a2 = ArbolClasificacion(max_caracteristicas="sqrt", semilla=1).entrenar(Xtr, ytr)
    a3 = ArbolClasificacion(max_caracteristicas="sqrt", semilla=2).entrenar(Xtr, ytr)
    assert a1.texto() == a2.texto()                     # misma semilla → mismo árbol
    assert a1.texto() != a3.texto() or a1.texto() != completo.texto()
    # aunque solo mire 5 variables por nodo, sigue separando todo el entrenamiento
    assert a1.puntuar(Xtr, ytr) == 1.0
    # con todas las características la semilla no cambia nada
    assert ArbolClasificacion(max_caracteristicas=None, semilla=7).entrenar(Xtr, ytr).texto() \
        == completo.texto()


def test_subconjunto_sigue_buscando_si_las_elegidas_son_constantes():
    # 9 columnas constantes y 1 útil: con m=1 el árbol debe encontrar la útil igualmente
    rng = np.random.default_rng(0)
    X = np.zeros((60, 10))
    X[:, 7] = rng.normal(size=60)
    y = (X[:, 7] > 0).astype(int)
    arbol = ArbolClasificacion(max_caracteristicas=1, semilla=0).entrenar(X, y)
    assert arbol.raiz.caracteristica == 7
    assert arbol.puntuar(X, y) == 1.0


@pytest.mark.parametrize("nombre", ["iris", "cancer", "diabetes", "seno"])
def test_prediccion_vectorizada_igual_que_ejemplo_a_ejemplo(nombre):
    Xtr, Xte, ytr, yte = particion(nombre)
    Clase = ArbolRegresion if cargar(nombre).es_regresion else ArbolClasificacion
    arbol = Clase(profundidad_max=6).entrenar(Xtr, ytr)
    uno_a_uno = np.array([np.asarray(arbol.hoja_de(x).valor, dtype=float) for x in Xte])
    assert np.allclose(arbol._valores_hoja(Xte), uno_a_uno)
    # y una copia podada usa su propia estructura, no la del árbol original
    podado = arbol.podar(1e9)
    assert podado.n_hojas == 1
    assert len(np.unique(podado._valores_hoja(Xte), axis=0)) == 1


def test_json_antiguo_sin_parametros_nuevos(tmp_path):
    Xtr, Xte, ytr, yte = particion("iris")
    arbol = ArbolClasificacion(profundidad_max=3).entrenar(Xtr, ytr)
    d = arbol.a_dict()
    del d["parametros"]["max_caracteristicas"], d["parametros"]["semilla"]   # formato del día 2
    assert np.array_equal(cargar_arbol(d).predecir(Xte), arbol.predecir(Xte))


# ---------- bootstrap ----------
def test_bootstrap_y_fraccion_oob():
    rng = np.random.default_rng(0)
    idx, fuera = muestra_bootstrap(20000, rng)
    assert len(idx) == 20000
    assert not np.any(fuera[idx])                       # lo que sale no está fuera
    # la probabilidad de no salir nunca es (1 - 1/n)^n ≈ 1/e ≈ 0.368
    assert abs(fuera.mean() - np.exp(-1)) < 0.01


# ---------- bosques ----------
def test_bosque_de_un_arbol_sin_bootstrap_es_el_arbol():
    Xtr, Xte, ytr, yte = particion("vino")
    bosque = BosqueClasificacion(n_arboles=1, max_caracteristicas=None,
                                 bootstrap=False).entrenar(Xtr, ytr)
    arbol = ArbolClasificacion().entrenar(Xtr, ytr)
    assert np.array_equal(bosque.predecir(Xte), arbol.predecir(Xte))
    assert np.allclose(bosque.importancias_, arbol.importancias_)
    with pytest.raises(ValueError):
        bosque.puntuacion_oob()                         # sin bootstrap no hay OOB


def test_bosque_regresion_sin_azar_no_discrepa():
    Xtr, Xte, ytr, yte = particion("diabetes")
    bosque = BosqueRegresion(n_arboles=3, max_caracteristicas=None, bootstrap=False,
                             profundidad_max=4).entrenar(Xtr, ytr)
    arbol = ArbolRegresion(profundidad_max=4).entrenar(Xtr, ytr)
    assert np.allclose(bosque.predecir(Xte), arbol.predecir(Xte))
    assert np.allclose(bosque.dispersion(Xte), 0)


def test_bosque_reproducible_y_mejor_que_un_arbol():
    Xtr, Xte, ytr, yte = particion("cancer")
    b1 = BosqueClasificacion(n_arboles=30, semilla=3).entrenar(Xtr, ytr)
    b2 = BosqueClasificacion(n_arboles=30, semilla=3).entrenar(Xtr, ytr)
    assert np.allclose(b1.predecir_proba(Xte), b2.predecir_proba(Xte))
    assert b1.puntuacion_oob() == b2.puntuacion_oob()
    arbol = ArbolClasificacion().entrenar(Xtr, ytr)
    assert b1.puntuar(Xte, yte) > arbol.puntuar(Xte, yte)
    # y anda cerca de scikit-learn (no idéntico: el azar es distinto)
    sk = RandomForestClassifier(n_estimators=30, random_state=3).fit(Xtr, ytr)
    assert abs(b1.puntuar(Xte, yte) - sk.score(Xte, yte)) < 0.04


def test_probabilidades_con_clase_ausente_en_un_bootstrap():
    # una clase con un solo ejemplo falta en muchas muestras bootstrap
    rng = np.random.default_rng(0)
    X = rng.normal(size=(40, 3))
    y = np.array(["a"] * 20 + ["b"] * 19 + ["raro"])
    bosque = BosqueClasificacion(n_arboles=25, semilla=0).entrenar(X, y)
    assert any(len(a.clases_) < 3 for a in bosque.arboles_)
    proba = bosque.predecir_proba(X)
    assert proba.shape == (40, 3)
    assert np.allclose(proba.sum(axis=1), 1)
    assert set(bosque.predecir(X)) <= {"a", "b", "raro"}
    assert bosque.votos(X[0]).sum() == 25
    # una etiqueta desconocida al puntuar cuenta como fallo, no rompe
    assert 0 <= bosque.puntuar(X[:2], np.array(["a", "otra"])) <= 0.5


def test_oob_se_parece_al_test():
    Xtr, Xte, ytr, yte = particion("diabetes")
    bosque = BosqueRegresion(n_arboles=60, semilla=0).entrenar(Xtr, ytr)
    oob, cobertura = bosque.puntuacion_oob()
    assert cobertura == 1.0
    assert abs(oob - bosque.puntuar(Xte, yte)) < 0.1
    # en entrenamiento el bosque "hace trampa" (ha visto esos datos): mucho mejor que OOB
    assert bosque.puntuar(Xtr, ytr) > oob + 0.3


def test_curva_n_arboles_coincide_con_predecir():
    Xtr, Xte, ytr, yte = particion("lunas")
    bosque = BosqueClasificacion(n_arboles=20, semilla=0).entrenar(Xtr, ytr)
    filas = bosque.curva_n_arboles(Xte, yte, [1, 5, 20])
    assert [k for k, *_ in filas] == [1, 5, 20]
    assert filas[-1][1] == pytest.approx(bosque.puntuar(Xte, yte))
    assert filas[1][1] == pytest.approx(np.mean(bosque.predecir(Xte, n_arboles=5) == yte))
    assert filas[-1][2] == pytest.approx(bosque.puntuacion_oob()[0])


def test_bosque_sin_entrenar_y_parametros_malos():
    with pytest.raises(RuntimeError):
        BosqueClasificacion().predecir([[1, 2]])
    with pytest.raises(ValueError):
        BosqueClasificacion(n_arboles=0)


# ---------- importancia por permutación y comparación ----------
def test_importancia_permutacion_detecta_ruido():
    rng = np.random.default_rng(0)
    X = rng.normal(size=(300, 3))
    y = 3 * X[:, 0] + 0.5 * X[:, 1] + rng.normal(scale=0.1, size=300)   # x2 es ruido
    bosque = BosqueRegresion(n_arboles=30, max_caracteristicas=None, semilla=0).entrenar(
        X[:200], y[:200])
    medias, desv = importancia_permutacion(bosque, X[200:], y[200:], 3, semilla=0)
    assert medias[0] > medias[1] > medias[2]
    assert abs(medias[2]) < 0.02
    assert desv.shape == (3,)


def test_comparar_modelos():
    fabricas = {"árbol": lambda s: ArbolClasificacion(profundidad_max=2),
                "bosque": lambda s: BosqueClasificacion(n_arboles=5, semilla=s)}
    res = comparar_modelos(fabricas, lambda s: cargar("iris", s), dividir, [0, 1, 2])
    assert set(res) == {"árbol", "bosque"}
    assert all(len(v) == 3 and np.all((v >= 0) & (v <= 1)) for v in res.values())


# ---------- CLI ----------
def test_cli_bosque(capsys, monkeypatch, tmp_path):
    monkeypatch.setattr(main, "CARPETA_GRAFICAS", tmp_path)
    main.main(["bosque", "--datos", "lunas", "--arboles", "10", "--sklearn"])
    salida = capsys.readouterr().out
    assert "OOB" in salida and "scikit-learn" in salida
    assert (tmp_path / "frontera_lunas_bosque.png").exists()
    main.main(["bosque", "--datos", "iris", "--arboles", "10",
               "--valores", "6.3,2.8,5.0,1.6"])
    assert "votos" in capsys.readouterr().out
    main.main(["bosque", "--datos", "seno", "--arboles", "5", "--valores", "1.0"])
    assert "desviación típica" in capsys.readouterr().out
    assert (tmp_path / "bosque_seno.png").exists()


def test_cli_arboles_comparar_permutacion(capsys, monkeypatch, tmp_path):
    monkeypatch.setattr(main, "CARPETA_GRAFICAS", tmp_path)
    main.main(["arboles", "--datos", "iris", "--max", "8"])
    assert "Un árbol solo" in capsys.readouterr().out
    main.main(["comparar", "--datos", "iris", "--semillas", "2", "--arboles", "5"])
    assert "random forest" in capsys.readouterr().out
    main.main(["permutacion", "--datos", "iris", "--arboles", "10", "--repeticiones", "2"])
    assert "caída al permutar" in capsys.readouterr().out
    for nombre in ("n_arboles_iris", "comparar_iris", "permutacion_iris"):
        assert (tmp_path / f"{nombre}.png").exists()


@pytest.mark.parametrize("args", [
    ["bosque", "--max-carac", "0"],
    ["bosque", "--max-carac", "1.5"],
    ["bosque", "--max-carac", "raiz"],
    ["bosque", "--arboles", "0"],
])
def test_cli_opciones_invalidas(args):
    with pytest.raises(SystemExit):
        main.main(args)
