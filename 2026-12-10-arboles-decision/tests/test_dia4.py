"""Tests del día 4: gradient boosting (regresión y clasificación binaria),
parada temprana, AdaBoost con tocones, CLI nueva y demo web."""

import json
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))

from arboles.boosting import (AdaBoost, GradientBoostingClasificacion,  # noqa: E402
                              GradientBoostingRegresion, Tocon, hojas_de, log_loss, sigmoide)
from arboles.arbol import ArbolRegresion  # noqa: E402
from arboles.datos import cargar, dividir  # noqa: E402
import main  # noqa: E402
import servidor  # noqa: E402


def particion(nombre, semilla=0):
    d = cargar(nombre, semilla)
    return dividir(d.X, d.y, 0.25, semilla)


# ---------------------------------------------------------------- gradient boosting
def test_gb_regresion_identico_a_sklearn_en_seno():
    from sklearn.ensemble import GradientBoostingRegressor
    Xtr, Xte, ytr, yte = particion("seno")
    gb = GradientBoostingRegresion(50, 0.1, 3).entrenar(Xtr, ytr)
    sk = GradientBoostingRegressor(n_estimators=50, learning_rate=0.1, max_depth=3,
                                   random_state=0).fit(Xtr, ytr)
    assert np.allclose(gb.predecir(Xte), sk.predict(Xte), atol=1e-9)


def test_gb_clasificacion_identico_a_sklearn_en_circulos():
    """Mismo F0 (log-odds), mismos residuos y mismo paso de Newton en las hojas."""
    from sklearn.ensemble import GradientBoostingClassifier
    Xtr, Xte, ytr, yte = particion("circulos")
    gb = GradientBoostingClasificacion(30, 0.1, 3).entrenar(Xtr, ytr)
    sk = GradientBoostingClassifier(n_estimators=30, learning_rate=0.1, max_depth=3,
                                    random_state=0).fit(Xtr, ytr)
    assert np.allclose(gb.predecir_proba(Xte), sk.predict_proba(Xte), atol=1e-9)


def test_gb_valor_inicial():
    y = np.array([0, 0, 0, 1])
    X = np.arange(4.0).reshape(-1, 1)
    gb = GradientBoostingClasificacion(1).entrenar(X, y)
    assert gb.inicial_ == pytest.approx(np.log(0.25 / 0.75))
    gr = GradientBoostingRegresion(1).entrenar(X, np.array([1.0, 2, 3, 6]))
    assert gr.inicial_ == pytest.approx(3.0)


def test_gb_perdida_baja_en_entrenamiento():
    Xtr, _, ytr, _ = particion("cancer")
    gb = GradientBoostingClasificacion(40, 0.1, 2).entrenar(Xtr, ytr)
    p = np.array(gb.perdidas_)
    assert np.all(np.diff(p) <= 1e-9)          # con MSE/log-loss y Newton nunca sube en train
    assert p[-1] < p[0] / 3


def test_gb_mejora_al_arbol_en_cancer():
    Xtr, Xte, ytr, yte = particion("cancer")
    gb = GradientBoostingClasificacion(100, 0.1, 3).entrenar(Xtr, ytr)
    assert gb.puntuar(Xte, yte) >= 0.95


def test_gb_puntuaciones_por_etapa_coinciden():
    Xtr, Xte, ytr, yte = particion("diabetes")
    gb = GradientBoostingRegresion(20, 0.2, 2).entrenar(Xtr, ytr)
    etapas = gb.puntuaciones_por_etapa(Xte)
    assert etapas.shape == (20, len(Xte))
    assert np.allclose(etapas[4], gb.predecir(Xte, 5))
    assert np.allclose(etapas[-1], gb.predecir(Xte))
    curva = gb.curva_iteraciones(Xte, yte)
    assert curva[-1] == pytest.approx(gb.puntuar(Xte, yte))


def test_gb_hojas_ajustadas_con_newton():
    """En clasificación, el valor de cada hoja es Σ(y - p) / Σ p(1 - p)."""
    X = np.array([[0.0], [1.0], [2.0], [3.0]])
    y = np.array([0, 0, 1, 1])
    gb = GradientBoostingClasificacion(1, 1.0, 1).entrenar(X, y)
    p = 0.5                                     # F0 = 0 porque hay mitad y mitad
    esperado = (1 - p) * 2 / (2 * p * (1 - p))  # hoja derecha: dos ejemplos con y = 1
    assert gb.arboles_[0].predecir(np.array([[3.0]]))[0] == pytest.approx(esperado)
    assert gb.arboles_[0].predecir(np.array([[0.0]]))[0] == pytest.approx(-esperado)


def test_hojas_de_coincide_con_hoja_de():
    Xtr, _, ytr, _ = particion("diabetes")
    arbol = ArbolRegresion(profundidad_max=4).entrenar(Xtr, ytr)
    nodos = list(arbol._nodos())
    pos = hojas_de(arbol, Xtr[:50])
    assert all(nodos[i] is arbol.hoja_de(x) for i, x in zip(pos, Xtr[:50]))


def test_gb_submuestra_es_reproducible_y_distinta():
    Xtr, Xte, ytr, _ = particion("seno")
    a = GradientBoostingRegresion(20, submuestra=0.5, semilla=1).entrenar(Xtr, ytr)
    b = GradientBoostingRegresion(20, submuestra=0.5, semilla=1).entrenar(Xtr, ytr)
    c = GradientBoostingRegresion(20, submuestra=0.5, semilla=2).entrenar(Xtr, ytr)
    assert np.array_equal(a.predecir(Xte), b.predecir(Xte))
    assert not np.array_equal(a.predecir(Xte), c.predecir(Xte))


def test_gb_parada_temprana():
    Xtr, Xte, ytr, yte = particion("diabetes")
    gb = GradientBoostingRegresion(300, 0.1, 3, validacion=0.2, paciencia=15).entrenar(Xtr, ytr)
    assert gb.mejor_iteracion_ == len(gb.arboles_)
    assert len(gb.curva_validacion_) < 300                 # paró antes
    assert gb.mejor_iteracion_ == int(np.argmin(gb.curva_validacion_)) + 1
    sin_parar = GradientBoostingRegresion(300, 0.1, 3).entrenar(Xtr, ytr)
    assert gb.puntuar(Xte, yte) > sin_parar.puntuar(Xte, yte)


def test_gb_errores():
    with pytest.raises(ValueError):
        GradientBoostingRegresion(0)
    with pytest.raises(ValueError):
        GradientBoostingRegresion(10, tasa=0)
    with pytest.raises(ValueError):
        GradientBoostingRegresion(10, submuestra=1.5)
    with pytest.raises(ValueError):
        GradientBoostingRegresion(10, validacion=1.0)
    d = cargar("iris")
    with pytest.raises(ValueError, match="binario"):
        GradientBoostingClasificacion(5).entrenar(d.X, d.y)
    with pytest.raises(RuntimeError):
        GradientBoostingRegresion(5).predecir(np.zeros((1, 2)))
    gb = GradientBoostingRegresion(3).entrenar(np.arange(10.0).reshape(-1, 1), np.arange(10.0))
    with pytest.raises(ValueError):
        gb.predecir(np.zeros((1, 3)))


def test_gb_etiquetas_de_texto():
    X = np.array([[0.0], [1.0], [2.0], [3.0], [4.0], [5.0]])
    y = np.array(["no", "no", "no", "sí", "sí", "sí"])
    gb = GradientBoostingClasificacion(10, 0.5, 1).entrenar(X, y)
    assert list(gb.predecir(np.array([[0.5], [4.5]]))) == ["no", "sí"]
    assert gb.puntuar(X, y) == 1.0


def test_sigmoide_y_log_loss():
    assert sigmoide(0) == 0.5
    assert np.isfinite(sigmoide(np.array([-1e6, 1e6]))).all()
    assert log_loss(np.array([1, 0]), np.array([0.5, 0.5])) == pytest.approx(np.log(2))
    assert np.isfinite(log_loss(np.array([1]), np.array([0.0])))


# ---------------------------------------------------------------- AdaBoost
def test_tocon_minimiza_error_ponderado():
    X = np.array([[0.0], [1.0], [2.0], [3.0]])
    y = np.array([0, 0, 1, 0])
    # sin pesos el mejor corte deja 1 fallo; si el ejemplo 2 pesa mucho, se aísla
    t = Tocon().entrenar(X, y, np.array([0.1, 0.1, 0.7, 0.1]), 2)
    assert t.predecir(X)[2] == 1
    t2 = Tocon().entrenar(np.ones((3, 1)), np.array([0, 1, 1]), np.ones(3) / 3, 2)
    assert t2.caracteristica is None and list(t2.predecir(np.ones((2, 1)))) == [1, 1]


def test_adaboost_alfa_y_pesos():
    Xtr, _, ytr, _ = particion("lunas")
    ada = AdaBoost(5).entrenar(Xtr, ytr)
    e = ada.errores_[0]
    assert ada.alfas_[0] == pytest.approx(np.log((1 - e) / e))     # K = 2 → log(K-1) = 0
    assert ada.pesos_.sum() == pytest.approx(1.0)
    assert all(err < 0.5 for err in ada.errores_)


def test_adaboost_mejora_a_un_tocon():
    Xtr, Xte, ytr, yte = particion("lunas")
    ada = AdaBoost(200).entrenar(Xtr, ytr)
    uno = AdaBoost(1).entrenar(Xtr, ytr)
    assert ada.puntuar(Xte, yte) > uno.puntuar(Xte, yte) + 0.03
    curva = ada.curva_iteraciones(Xte, yte)
    assert len(curva) == len(ada.tocones_)
    assert curva[0] == pytest.approx(uno.puntuar(Xte, yte))


def test_adaboost_multiclase():
    Xtr, Xte, ytr, yte = particion("vino")
    ada = AdaBoost(50).entrenar(Xtr, ytr)
    assert ada.puntuar(Xte, yte) >= 0.9
    proba = ada.predecir_proba(Xte)
    assert proba.shape == (len(Xte), 3)
    assert np.allclose(proba.sum(axis=1), 1)
    assert ada.importancias_.sum() == pytest.approx(1)


def test_adaboost_para_si_acierta_todo():
    X = np.array([[0.0], [1.0], [2.0], [3.0]])
    ada = AdaBoost(50).entrenar(X, np.array([0, 0, 1, 1]))
    assert len(ada.tocones_) == 1 and ada.errores_ == [0.0]
    assert ada.puntuar(X, np.array([0, 0, 1, 1])) == 1.0


def test_adaboost_errores():
    with pytest.raises(ValueError):
        AdaBoost(0)
    with pytest.raises(ValueError):
        AdaBoost(10).entrenar(np.zeros((3, 1)), np.array([1, 1, 1]))
    with pytest.raises(RuntimeError):
        AdaBoost(3).predecir(np.zeros((1, 2)))


# ---------------------------------------------------------------- CLI
def test_cli_boosting_y_adaboost(capsys, tmp_path, monkeypatch):
    monkeypatch.setattr(main, "CARPETA_GRAFICAS", tmp_path)
    main.main(["boosting", "--datos", "lunas", "--iter", "20"])
    assert "Mejor iteración" in capsys.readouterr().out
    assert (tmp_path / "boosting_lunas.png").exists()
    assert (tmp_path / "frontera_lunas_boosting.png").exists()
    main.main(["boosting", "--datos", "seno", "--iter", "30", "--parada", "0.2",
               "--valores", "1.5"])
    out = capsys.readouterr().out
    assert "Parada temprana" in out and "tras" in out
    main.main(["adaboost", "--datos", "lunas", "--iter", "20"])
    assert "Primeros tocones" in capsys.readouterr().out
    assert (tmp_path / "pesos_adaboost_lunas.png").exists()
    main.main(["tasas", "--datos", "seno", "--iter", "20", "--tasas", "0.5,0.1"])
    assert (tmp_path / "tasas_seno.png").exists()


def test_cli_errores_boosting():
    with pytest.raises(SystemExit, match="binario"):
        main.main(["boosting", "--datos", "iris"])
    with pytest.raises(SystemExit, match="clasificación"):
        main.main(["adaboost", "--datos", "seno"])
    with pytest.raises(SystemExit, match="iter"):
        main.main(["boosting", "--iter", "0"])


# ---------------------------------------------------------------- demo web
@pytest.mark.parametrize("modelo", servidor.MODELOS)
def test_demo_entrena_cada_modelo(modelo):
    puntos = servidor.ejemplo("lunas", n=80)
    r = servidor.entrenar_demo({"puntos": puntos, "modelo": modelo, "n": 10,
                                "resolucion": 20, "tasa": 0.3})
    assert len(r["clase"]) == 20 and len(r["clase"][0]) == 20
    assert set(np.unique(r["clase"])) <= {0, 1}
    assert 0.5 <= r["exactitud"] <= 1
    assert r["descripcion"]
    json.dumps(r)                                   # debe ser serializable


def test_demo_tres_clases_y_errores():
    puntos = [[0.1, 0.1, 0], [0.2, 0.1, 0], [0.9, 0.9, 1], [0.8, 0.9, 1], [0.1, 0.9, 2],
              [0.2, 0.8, 2]]
    r = servidor.entrenar_demo({"puntos": puntos, "modelo": "arbol", "resolucion": 10})
    assert set(np.unique(r["clase"])) == {0, 1, 2}
    with pytest.raises(servidor.ErrorPeticion, match="2 clases"):
        servidor.entrenar_demo({"puntos": puntos, "modelo": "boosting"})
    malos = [None, [[0.1, 0.1, 0]], [[0.1, 0.1, 0], [0.2, 0.2, 0]], [[0.1, 2, 0], [0.2, 0.2, 1]],
             [[0.1, 0.1, 5], [0.2, 0.2, 1]], [["a", 0.1, 0], [0.2, 0.2, 1]]]
    for p in malos:
        with pytest.raises(servidor.ErrorPeticion):
            servidor.entrenar_demo({"puntos": p})
    with pytest.raises(servidor.ErrorPeticion):
        servidor.entrenar_demo({"puntos": puntos, "modelo": "red_neuronal"})
    with pytest.raises(servidor.ErrorPeticion):
        servidor.entrenar_demo({"puntos": puntos, "n": 10_000})
    with pytest.raises(servidor.ErrorPeticion):
        servidor.ejemplo("triangulo")


@pytest.mark.parametrize("nombre", servidor.EJEMPLOS)
def test_demo_ejemplos_normalizados(nombre):
    p = np.array(servidor.ejemplo(nombre))
    assert p[:, :2].min() >= 0.05 - 1e-9 and p[:, :2].max() <= 0.95 + 1e-9
    assert set(p[:, 2]) == {0, 1}


def test_demo_servidor_http():
    srv = servidor.crear_servidor(0)
    hilo = threading.Thread(target=srv.serve_forever, daemon=True)
    hilo.start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        with urllib.request.urlopen(base + "/") as r:
            assert "<canvas" in r.read().decode()
        with urllib.request.urlopen(base + "/api/ejemplo?nombre=xor") as r:
            puntos = json.load(r)["puntos"]
        cuerpo = json.dumps({"puntos": puntos, "modelo": "bosque", "n": 5,
                             "resolucion": 10}).encode()
        req = urllib.request.Request(base + "/api/entrenar", cuerpo,
                                     {"Content-Type": "application/json"})
        with urllib.request.urlopen(req) as r:
            assert json.load(r)["resolucion"] == 10
        req = urllib.request.Request(base + "/api/entrenar", b"{no es json",
                                     {"Content-Type": "application/json"})
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(req)
        assert e.value.code == 400
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(base + "/nada")
        assert e.value.code == 404
    finally:
        srv.shutdown()
        srv.server_close()
