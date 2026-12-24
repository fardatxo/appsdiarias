"""Tests del día 1: gramática, corpus, n-gramas con suavizado, generación y CLI."""

import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import main
from lenguaje.corpus import (a_simbolos, cargar, corpus_gramatica, corpus_readmes,
                             corpus_texto, partir, partir_en_frases, tokenizar, unir)
from lenguaje.evaluar import calidad_generacion, elegir_k
from lenguaje.generar import ajustar, generar
from lenguaje.gramatica import (es_gramatical, generar_frases, logprob,
                                perplejidad_real)
from lenguaje.ngramas import DESCONOCIDO, FIN, INICIO, NGramas, Vocabulario


@pytest.fixture(scope="module")
def gramatica():
    return corpus_gramatica(n_train=2000, n_val=300, n_test=300)


@pytest.fixture(scope="module")
def trigramas(gramatica):
    return NGramas(3, "addk", 0.01).entrenar(gramatica.train)


MINI = [["a", "b"], ["a", "c"], ["a", "b"]]


# --- Gramática ---------------------------------------------------------------------------

def test_frases_reproducibles_con_semilla():
    assert generar_frases(20, 3)[0] == generar_frases(20, 3)[0]
    assert generar_frases(20, 3)[0] != generar_frases(20, 4)[0]


def test_reconocedor_da_la_misma_probabilidad_que_el_generador():
    frases, logps = generar_frases(500, 7)
    for frase, lp in zip(frases, logps):
        assert logprob(frase) == pytest.approx(lp)


def test_reconocedor_rechaza_errores_de_concordancia():
    assert es_gramatical("los gatos comen el pan .".split())
    assert not es_gramatical("los gatos comen pan .".split())        # objeto sin artículo
    assert not es_gramatical("los gato comen pan .".split())        # artículo-nombre
    assert not es_gramatical("los gatos come pan .".split())        # sujeto-verbo
    assert not es_gramatical("la niña negro canta .".split())       # adjetivo
    assert not es_gramatical("los gatos que duerme comen pan .".split())
    assert not es_gramatical("los gatos comen pan".split())         # sin punto
    assert not es_gramatical("los gatos comen pan . .".split())
    assert not es_gramatical([])


def test_logprobs_negativas_y_finitas():
    _, logps = generar_frases(200)
    assert np.all(logps < 0) and np.all(np.isfinite(logps))


def test_perplejidad_real_de_una_fuente_trivial():
    # Dos frases de 1 palabra, cada una con prob 1/2: 2 símbolos (palabra + fin) por frase,
    # y log p = log(1/2) → perplejidad = exp(log 2 / 2) = raíz de 2
    frases = [["a"], ["b"]]
    assert perplejidad_real(frases, np.log([0.5, 0.5])) == pytest.approx(math.sqrt(2))


def test_fuente_tiene_relativas_y_plurales():
    frases, _ = generar_frases(300)
    assert any("que" in f for f in frases)
    assert any(f[0] in ("los", "las", "unos", "unas") for f in frases)
    assert all(f[-1] == "." for f in frases)


# --- Corpus ------------------------------------------------------------------------------

def test_tokenizar_separa_signos_y_pasa_a_minusculas():
    assert tokenizar("¡Hola, Mundo! Año 2026.") == ["¡", "hola", ",", "mundo", "!", "año",
                                                    "2026", "."]


def test_partir_en_frases():
    assert partir_en_frases("Uno dos. Tres cuatro?\n\nCinco") == ["Uno dos.", "Tres cuatro?",
                                                                 "Cinco"]


def test_simbolos_y_unir_son_inversos():
    assert unir(a_simbolos("Hola, qué tal.", "caracteres"), "caracteres") == "Hola, qué tal."
    assert unir(["¿", "qué", "tal", "?"], "palabras") == "¿qué tal?"
    with pytest.raises(ValueError):
        a_simbolos("x", "silabas")


def test_partir_no_pierde_ni_repite_frases():
    frases = [[str(i)] for i in range(100)]
    train, val, test = partir(frases, 0.1, 0.2, semilla=1)
    assert (len(train), len(val), len(test)) == (70, 10, 20)
    assert sorted(train + val + test) == sorted(frases)


def test_corpus_gramatica_sin_mezclar_partes(gramatica):
    assert len(gramatica.train) == 2000 and len(gramatica.test) == 300
    assert gramatica.logps_test is not None and len(gramatica.logps_test) == 300
    assert gramatica.train[:50] != gramatica.test[:50]


def test_corpus_readmes_existe_y_es_razonable():
    corpus = corpus_readmes("palabras")
    assert len(corpus.train) > 500
    caracteres = corpus_readmes("caracteres")
    assert len(caracteres.train) == len(corpus.train)
    assert all(isinstance(s, str) and len(s) == 1 for s in caracteres.train[0])


def test_corpus_texto_demasiado_corto():
    with pytest.raises(ValueError):
        corpus_texto("Solo una frase de prueba.")


def test_cargar_errores():
    with pytest.raises(ValueError):
        cargar("no-existe.txt")
    with pytest.raises(ValueError):
        cargar("gramatica", "caracteres")


def test_cargar_fichero(tmp_path):
    ruta = tmp_path / "cuento.txt"
    ruta.write_text("\n".join(f"Había una vez un gato número {i}." for i in range(30)),
                    encoding="utf-8")
    corpus = cargar(str(ruta))
    assert corpus.nombre == "cuento" and len(corpus.train) == 24


# --- Vocabulario y n-gramas ---------------------------------------------------------------

def test_vocabulario_con_minimo():
    vocab = Vocabulario([["a", "a", "b"]], minimo=2)
    assert "a" in vocab and "b" not in vocab
    assert vocab.normalizar(["a", "b"]) == ["a", DESCONOCIDO]
    assert vocab.simbolos[-1] == FIN and INICIO not in vocab


def test_mle_cuenta_exactamente():
    m = NGramas(2, "mle").entrenar(MINI)
    assert m.prob("a", [INICIO]) == 1
    assert m.prob("b", ["a"]) == pytest.approx(2 / 3)
    assert m.prob("c", ["a"]) == pytest.approx(1 / 3)
    assert m.prob(FIN, ["b"]) == 1
    assert m.prob("a", ["a"]) == 0


def test_laplace_suma_uno():
    m = NGramas(2, "laplace").entrenar(MINI)
    V = len(m.vocab)  # a, b, c, <unk>, </s>
    assert V == 5
    assert m.prob("b", ["a"]) == pytest.approx(3 / (3 + V))
    assert m.prob("a", ["a"]) == pytest.approx(1 / (3 + V))
    assert m.prob("a", ["zzz"]) == pytest.approx(1 / V)  # contexto nunca visto: uniforme


def test_unigramas_ignoran_el_contexto():
    m = NGramas(1, "mle").entrenar(MINI)
    # 3 'a', 2 'b', 1 'c' y 3 fines de frase: 9 símbolos
    assert m.prob("a", ()) == pytest.approx(3 / 9)
    assert m.siguientes(["b", "c"], 1)[0][0] in ("a", FIN)


@pytest.mark.parametrize("suavizado", ["laplace", "addk"])
@pytest.mark.parametrize("n", [1, 2, 3, 4])
def test_distribuciones_suman_uno(gramatica, n, suavizado):
    m = NGramas(n, suavizado, 0.05).entrenar(gramatica.train[:500])
    for contexto in [(), ("los", "gatos"), ("nunca", "visto", "esto")]:
        p = m.distribucion(m.contexto_de(list(contexto)))
        assert p.sum() == pytest.approx(1) and np.all(p > 0)


def test_distribucion_coincide_con_prob(trigramas):
    contexto = trigramas.contexto_de(["los", "gatos"])
    p = trigramas.distribucion(contexto)
    for simbolo in ("comen", "come", FIN):
        assert p[trigramas.vocab.indice[simbolo]] == pytest.approx(
            trigramas.prob(simbolo, contexto))


def test_contexto_rellena_con_inicio(trigramas):
    assert trigramas.contexto_de([]) == (INICIO, INICIO)
    assert trigramas.contexto_de(["los"]) == (INICIO, "los")
    assert trigramas.contexto_de(["a", "los", "gatos"]) == ("los", "gatos")
    assert trigramas.contexto_de(["xyz"])[-1] == DESCONOCIDO


def test_perplejidad_a_mano():
    m = NGramas(2, "mle").entrenar(MINI)
    # ['a','b']: P(a|<s>)=1, P(b|a)=2/3, P(</s>|b)=1 → exp(-log(2/3)/3)
    assert m.perplejidad([["a", "b"]]) == pytest.approx(math.exp(-math.log(2 / 3) / 3))
    assert m.perplejidad([["a", "a"]]) == math.inf
    # P(a|a)=0 y P(</s>|a)=0: dos de los tres símbolos son imposibles para el MLE
    assert m.ceros([["a", "a"]]) == pytest.approx(2 / 3)
    with pytest.raises(ValueError):
        m.perplejidad([])


def test_trigramas_concuerdan_sujeto_y_verbo(trigramas):
    plural = dict(trigramas.siguientes(["los", "gatos"], 50))
    assert plural.get("comen", 0) > 10 * plural.get("come", 0)


def test_suavizado_vence_a_mle_y_no_baja_de_la_fuente(gramatica):
    real = perplejidad_real(gramatica.test, gramatica.logps_test)
    mle = NGramas(3, "mle").entrenar(gramatica.train).perplejidad(gramatica.test)
    addk = NGramas(3, "addk", 0.01).entrenar(gramatica.train).perplejidad(gramatica.test)
    assert mle == math.inf
    assert real < addk < 8


def test_bigramas_mejor_que_unigramas(gramatica):
    uni = NGramas(1, "addk", 0.01).entrenar(gramatica.train).perplejidad(gramatica.val)
    bi = NGramas(2, "addk", 0.01).entrenar(gramatica.train).perplejidad(gramatica.val)
    assert bi < uni / 3


def test_elegir_k_usa_validacion(gramatica):
    k, resultados = elegir_k(3, gramatica.train, gramatica.val, (1.0, 0.01))
    assert k == 0.01 and len(resultados) == 2


def test_parametros_invalidos():
    with pytest.raises(ValueError):
        NGramas(0)
    with pytest.raises(ValueError):
        NGramas(2, "kneser")
    with pytest.raises(ValueError):
        NGramas(2, "addk", k=0)


# --- Generación ----------------------------------------------------------------------------

def test_ajustar_temperatura_y_top_k():
    p = np.array([0.5, 0.3, 0.2])
    assert ajustar(p, 1.0) == pytest.approx(p)
    assert ajustar(p, 0) == pytest.approx([1, 0, 0])
    frio = ajustar(p, 0.5)
    assert frio[0] > 0.5 and frio.sum() == pytest.approx(1)
    assert ajustar(p, 1.0, top_k=2) == pytest.approx([0.625, 0.375, 0])
    with pytest.raises(ValueError):
        ajustar(p, -1)
    with pytest.raises(ValueError):
        ajustar(p, 1, top_k=0)


def test_generar_es_reproducible_y_respeta_el_inicio(trigramas):
    a = generar(trigramas, np.random.default_rng(5), ["las", "vacas"])
    b = generar(trigramas, np.random.default_rng(5), ["las", "vacas"])
    assert a == b and a[:2] == ["las", "vacas"]
    assert DESCONOCIDO not in a and FIN not in a


def test_generar_con_temperatura_cero_es_determinista(trigramas):
    rngs = [np.random.default_rng(s) for s in (1, 2)]
    assert generar(trigramas, rngs[0], temperatura=0) == generar(trigramas, rngs[1],
                                                                 temperatura=0)


def test_generar_respeta_el_maximo(trigramas):
    assert len(generar(trigramas, np.random.default_rng(0), maximo=3)) <= 3


def test_trigramas_generan_frases_gramaticales_nuevas(gramatica, trigramas):
    calidad = calidad_generacion(trigramas, gramatica.train, cuantas=200)
    assert calidad["gramaticales"] > 0.35
    assert calidad["nuevas_y_correctas"] > 0.25
    unigramas = NGramas(1, "addk", 0.01).entrenar(gramatica.train)
    assert calidad_generacion(unigramas, gramatica.train, 200)["gramaticales"] < 0.05


# --- CLI ----------------------------------------------------------------------------------

def test_cli_corpus_y_generar(capsys):
    assert main.main(["corpus", "--cuantas", "2"]) == 0
    assert "Perplejidad de la propia fuente" in capsys.readouterr().out
    assert main.main(["generar", "-n", "3", "--k", "0.01", "--cuantas", "3"]) == 0
    salida = capsys.readouterr().out
    assert salida.count("✓") + salida.count("✗") == 3


def test_cli_siguiente_caracteres(capsys):
    assert main.main(["siguiente", "el model", "--corpus", "readmes", "--nivel",
                      "caracteres", "-n", "5", "--k", "0.01", "--cuantas", "3"]) == 0
    assert "'o'" in capsys.readouterr().out


def test_cli_error_sin_traza(capsys):
    assert main.main(["corpus", "--corpus", "no-existe"]) == 1
    assert "Error" in capsys.readouterr().err
