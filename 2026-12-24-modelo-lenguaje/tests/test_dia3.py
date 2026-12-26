"""Tests del día 3: red neuronal con embeddings, mezcla con Kneser-Ney y concordancia."""

import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import main
from lenguaje.concordancia import VERBOS, pares_minimos, precision
from lenguaje.corpus import corpus_gramatica
from lenguaje.evaluar import categoria, crear_modelo, mapa_embeddings, pureza_vecinos
from lenguaje.generar import generar
from lenguaje.mezcla import Mezcla, perplejidad_de, probs_objetivo
from lenguaje.neuronal import (Adam, Neuronal, cargar_neuronal, gradiente_numerico,
                               softmax)
from lenguaje.ngramas import FIN, INICIO, Vocabulario
from lenguaje.persistencia import cargar_modelo
from lenguaje.suavizado import KneserNey

MINI = [["el", "gato", "come", "pan"], ["los", "gatos", "comen", "pan"],
        ["el", "perro", "come"], ["los", "perros", "comen", "pan"]]


@pytest.fixture(scope="module")
def corpus():
    return corpus_gramatica(n_train=2000, n_val=300, n_test=300)


@pytest.fixture(scope="module")
def red(corpus):
    return Neuronal(contexto=4).entrenar(corpus.train, corpus.val)


@pytest.fixture(scope="module")
def kn(corpus):
    return KneserNey(3).entrenar(corpus.train)


# --- Piezas básicas -----------------------------------------------------------------------

def test_softmax_suma_uno_y_aguanta_numeros_grandes():
    p = softmax(np.array([[1000.0, 1001.0, 999.0], [0.0, 0.0, 0.0]]))
    assert np.allclose(p.sum(axis=1), 1)
    assert np.allclose(p[1], 1 / 3)
    assert p[0, 1] > p[0, 0] > p[0, 2]


def test_adam_minimiza_una_parabola():
    params = {"x": np.array([5.0, -3.0])}
    opt = Adam(params, lr=0.1)
    for _ in range(500):
        opt.paso(params, {"x": 2 * (params["x"] - 1)})
    assert np.allclose(params["x"], 1, atol=1e-2)


@pytest.mark.parametrize("valor", (0, 1e-3))
@pytest.mark.parametrize("clave", ("C", "W1", "b1", "W2", "b2"))
def test_backpropagation_coincide_con_diferencias_finitas(clave, valor):
    modelo = Neuronal(contexto=2, dim=3, oculta=5, l2=valor)
    modelo._preparar_vocab(Vocabulario(MINI))
    X, y = modelo.ejemplos(MINI)
    modelo._iniciar(y)
    # Pesos de salida no tan pequeños para que el gradiente no sea casi cero
    modelo.params["W2"] *= 10
    _, g = modelo.perdida_y_gradientes(X, y)
    rng = np.random.default_rng(0)
    forma = modelo.params[clave].shape
    posiciones = [tuple(int(rng.integers(s)) for s in forma) for _ in range(6)]
    numerico = gradiente_numerico(modelo, X, y, clave, posiciones)
    analitico = np.array([g[clave][p] for p in posiciones])
    assert np.allclose(numerico, analitico, atol=1e-6, rtol=1e-4)


def test_ejemplos_rellena_con_inicio_y_termina_en_fin():
    modelo = Neuronal(contexto=3)
    modelo._preparar_vocab(Vocabulario(MINI))
    X, y = modelo.ejemplos([["el", "gato"]])
    assert X.shape == (3, 3) and len(y) == 3      # "el", "gato" y el fin de frase
    assert (X[0] == modelo.inicio).all()
    assert y[-1] == modelo.vocab.fin
    assert X[2].tolist() == [modelo.inicio, modelo.entrada["el"], modelo.entrada["gato"]]


def test_parametros_incorrectos():
    with pytest.raises(ValueError):
        Neuronal(contexto=0)
    with pytest.raises(ValueError):
        Neuronal(dim=0)
    with pytest.raises(ValueError):
        Neuronal().entrenar([])


# --- El modelo entrenado ------------------------------------------------------------------

def test_es_una_distribucion_y_prob_coincide(red):
    contexto = red.contexto_de(["los", "gatos"])
    assert len(contexto) == 4 and contexto[:2] == (INICIO, INICIO)
    p = red.distribucion(contexto)
    assert p.shape == (len(red.vocab),) and math.isclose(p.sum(), 1)
    assert math.isclose(red.prob("comen", contexto), p[red.vocab.indice["comen"]])
    # Lo desconocido se trata como <unk>
    assert math.isclose(red.prob("xilófono", contexto), p[red.vocab.desconocido])


def test_perplejidad_coincide_con_logprob_de_las_frases(red, corpus):
    frases = corpus.test[:50]
    logp = n = 0
    for f in frases:
        lp, k = red.logprob_frase(f)
        logp, n = logp + lp, n + k
    assert n == sum(len(f) + 1 for f in frases)
    assert math.isclose(red.perplejidad(frases), math.exp(-logp / n), rel_tol=1e-9)


def test_aprende_y_gana_a_kneser_ney_en_la_gramatica(red, kn, corpus):
    # La primera época ya mejora mucho al unigrama inicial y el final gana a KN
    assert red.historial[-1][1] < red.historial[0][1]
    assert red.perplejidad(corpus.test) < kn.perplejidad(corpus.test)


def test_parada_temprana_se_queda_con_la_mejor_epoca(red, corpus):
    mejor = min(h[2] for h in red.historial)
    assert math.isclose(red.perplejidad(corpus.val), mejor, rel_tol=1e-9)
    assert red.mejor_epoca == min(red.historial, key=lambda h: h[2])[0]


def test_misma_semilla_mismo_resultado():
    a = Neuronal(contexto=2, epocas=2).entrenar(MINI * 10, MINI)
    b = Neuronal(contexto=2, epocas=2).entrenar(MINI * 10, MINI)
    assert a.perplejidad(MINI) == b.perplejidad(MINI)


def test_concordancia_tras_relativa(red):
    # "los gatos que duermen en el parque ___": plural mucho más probable que singular
    p = red.distribucion(red.contexto_de("los gatos que duermen en el parque".split()))
    assert p[red.vocab.indice["comen"]] > 3 * p[red.vocab.indice["come"]]


def test_genera_frases_de_verdad(red):
    rng = np.random.default_rng(0)
    frases = [generar(red, rng) for _ in range(20)]
    assert all(FIN not in f and "<unk>" not in f for f in frases)
    assert sum(f[-1:] == ["."] for f in frases) >= 15


# --- Embeddings ---------------------------------------------------------------------------

def test_vecinos_ordenados_y_sin_la_propia_palabra(red):
    vecinos = red.vecinos("gato", 5)
    assert len(vecinos) == 5 and all(s != "gato" for s, _ in vecinos)
    sims = [s for _, s in vecinos]
    assert sims == sorted(sims, reverse=True)
    with pytest.raises(ValueError):
        red.vecinos("xilófono")


def test_las_palabras_parecidas_quedan_cerca(red):
    # Los vecinos de un sujeto son casi siempre otros nombres de la gramática
    assert categoria(red.vecinos("gato", 1)[0][0]) in ("sujeto", "objeto")
    assert pureza_vecinos(red) > 0.6


def test_categorias_y_mapa_2d(red):
    assert categoria("gato") == "sujeto" and categoria("panes") == "objeto"
    assert categoria("comen") == "verbo plural" and categoria("come") == "verbo sing."
    assert categoria("las") == "artículo" and categoria(".") == "otra"
    puntos = mapa_embeddings(red)
    assert len(puntos) == len(red.vocab) - 2      # sin <unk> ni </s>
    xs = np.array([p[1] for p in puntos])
    assert abs(xs.mean()) < 1e-9                   # PCA: datos centrados


# --- Guardar y cargar ---------------------------------------------------------------------

def test_guardar_y_cargar_npz(red, tmp_path):
    ruta = red.guardar(tmp_path / "red.npz", {"corpus": "gramatica", "nivel": "palabras"})
    otra, extra = cargar_modelo(ruta)
    assert extra == {"corpus": "gramatica", "nivel": "palabras"}
    contexto = red.contexto_de(["la", "niña"])
    assert np.allclose(red.distribucion(contexto), otra.distribucion(contexto))
    assert otra.vocab.simbolos == red.vocab.simbolos


def test_cargar_fichero_danado(tmp_path):
    malo = tmp_path / "malo.npz"
    np.savez(malo, config=np.array([1, 2, 3, 4, 1]))
    with pytest.raises(ValueError):
        cargar_neuronal(malo)
    with pytest.raises(ValueError):
        cargar_neuronal(tmp_path / "no_existe.npz")


# --- Mezcla -------------------------------------------------------------------------------

def test_mezcla_en_los_extremos_es_cada_modelo(red, kn, corpus):
    frases = corpus.test[:100]
    assert math.isclose(Mezcla(red, kn, 1.0).perplejidad(frases), red.perplejidad(frases))
    assert math.isclose(Mezcla(red, kn, 0.0).perplejidad(frases), kn.perplejidad(frases))


def test_mezcla_ajustada_no_es_peor_en_validacion(red, kn, corpus):
    mezcla = Mezcla(red, kn).ajustar(corpus.val)
    assert mezcla.perplejidad(corpus.val) <= min(red.perplejidad(corpus.val),
                                                 kn.perplejidad(corpus.val)) + 1e-9
    p = mezcla.distribucion(("los", "gatos"))
    assert math.isclose(p.sum(), 1)


def test_probs_objetivo_de_ngramas_coincide_con_perplejidad(kn, corpus):
    p = probs_objetivo(kn, corpus.test[:50])
    assert math.isclose(perplejidad_de(p), kn.perplejidad(corpus.test[:50]))


def test_mezcla_exige_mismo_vocabulario(red):
    otro = KneserNey(2).entrenar(MINI)
    with pytest.raises(ValueError):
        Mezcla(red, otro)


def test_crear_modelo_neuronal_y_mezcla():
    corpus = corpus_gramatica(n_train=300, n_val=60, n_test=60)
    red = crear_modelo(3, "neuronal", corpus.train, corpus.val)
    assert isinstance(red, Neuronal) and red.c == 2
    mezcla = crear_modelo(3, "mezcla", corpus.train, corpus.val)
    assert 0 <= mezcla.peso <= 1 and len(mezcla.curva) == 21


# --- Concordancia -------------------------------------------------------------------------

def test_pares_minimos_bien_formados():
    pares = pares_minimos(100)
    assert len(pares) == 100
    assert {p[3] for p in pares} == {1, 4}
    for prefijo, bien, mal, distancia in pares:
        assert "que" in prefijo and bien != mal
        assert prefijo[-distancia] in {v for par in VERBOS for v in par}


def test_precision_concordancia(red, kn):
    pares = pares_minimos(200)
    r_kn, r_red = precision(kn, pares), precision(red, pares)
    # El trigrama ve el verbo de la relativa si está al lado, pero no tras "en el parque"
    assert r_kn["por_distancia"][1] > 0.85 and r_kn["por_distancia"][4] < 0.75
    assert r_red["por_distancia"][4] > 0.9
    assert sum(r_red["casos"].values()) == 200


# --- Línea de comandos --------------------------------------------------------------------

def test_cli_neuronal_guardar_y_usar(tmp_path, capsys):
    ruta = tmp_path / "red.npz"
    assert main.main(["guardar", "-n", "3", "--suavizado", "neuronal", str(ruta)]) == 0
    assert main.main(["siguiente", "--cargar", str(ruta), "los gatos"]) == 0
    assert main.main(["vecinos", "--cargar", str(ruta), "gato"]) == 0
    salida = capsys.readouterr().out
    assert "Neuronal(contexto=2" in salida and "gato →" in salida


def test_cli_errores(tmp_path, capsys):
    assert main.main(["guardar", "--suavizado", "mezcla", str(tmp_path / "m.npz")]) == 1
    assert main.main(["guardar", "--suavizado", "neuronal", str(tmp_path / "m.json")]) == 1
    json_kn = tmp_path / "kn.json"
    assert main.main(["guardar", "-n", "2", str(json_kn)]) == 0
    assert main.main(["vecinos", "--cargar", str(json_kn), "gato"]) == 1
    assert "Error" in capsys.readouterr().err
