"""Tests del día 4: búsqueda en haz, generación con probabilidades y demo web."""

import json
import math
import sys
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from itertools import product
from pathlib import Path

import numpy as np
import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "web"))

import main
from lenguaje.corpus import corpus_gramatica
from lenguaje.evaluar import crear_modelo, experimento_haz, prefijos_de
from lenguaje.generar import generar, generar_con_probs
from lenguaje.haz import busqueda_haz, puntuacion, voraz
from lenguaje.neuronal import Neuronal
from lenguaje.ngramas import FIN, NGramas
from lenguaje.suavizado import KneserNey
from servidor import Demo, crear_manejador

MINI = [["a", "b"], ["a", "b"], ["a", "c", "d"], ["b"]]


@pytest.fixture(scope="module")
def corpus():
    return corpus_gramatica(n_train=2000, n_val=300, n_test=300)


@pytest.fixture(scope="module")
def kn(corpus):
    return KneserNey(3).entrenar(corpus.train)


@pytest.fixture(scope="module")
def demo(corpus, kn):
    red = Neuronal(contexto=4, epocas=3).entrenar(corpus.train, corpus.val)
    car = KneserNey(4).entrenar([list("hola mundo"), list("hola amigo"), list("adiós")])
    return Demo({"red": (red, "palabras", True, "red"),
                 "kn": (kn, "palabras", True, "kn"),
                 "caracteres": (car, "caracteres", False, "car")})


# --- Búsqueda en haz -------------------------------------------------------------------------

def logp_frase(modelo, inicio, resto, sin_desconocidos=True):
    """log P de `resto` (más el fin) tras `inicio`, calculada aparte para comparar
    (quitando <unk> y repartiendo su probabilidad, igual que hace la búsqueda)."""
    total, frase = 0.0, list(inicio)
    for s in list(resto) + [FIN]:
        p = modelo.distribucion(modelo.contexto_de(frase)).copy()
        if sin_desconocidos:
            p[modelo.vocab.desconocido] = 0
        total += math.log(p[modelo.vocab.indice[s]] / p.sum())
        frase.append(s)
    return total


def test_puntuacion_normaliza_por_longitud():
    assert puntuacion(-6.0, 3, 0) == -6.0
    assert puntuacion(-6.0, 3, 1) == -2.0
    assert puntuacion(-8.0, 4, 0.5) == pytest.approx(-4.0)


def test_haz_valida_parametros(kn):
    with pytest.raises(ValueError):
        busqueda_haz(kn, ancho=0)
    with pytest.raises(ValueError):
        busqueda_haz(kn, maximo=0)


def test_haz_logp_coincide_con_la_del_modelo(kn):
    for r in busqueda_haz(kn, ["los", "gatos"], ancho=4):
        assert r["terminada"]
        assert r["logp"] == pytest.approx(logp_frase(kn, ["los", "gatos"], r["frase"][2:]))
        assert r["longitud"] == len(r["frase"]) - 2 + 1   # lo añadido y el fin


def test_haz_resultados_ordenados_y_sin_repetir(kn):
    res = busqueda_haz(kn, ["el"], ancho=6, alfa=1)
    puntos = [r["puntuacion"] for r in res]
    assert puntos == sorted(puntos, reverse=True)
    assert len({tuple(r["frase"]) for r in res}) == len(res) <= 6


def test_haz_empieza_por_el_inicio(kn):
    for r in busqueda_haz(kn, ["unas", "vacas"], ancho=3):
        assert r["frase"][:2] == ["unas", "vacas"]


def test_haz_exacto_frente_a_fuerza_bruta():
    # Con un vocabulario diminuto se pueden probar todas las frases cortas
    modelo = NGramas(2, "addk", k=0.5).entrenar(MINI)
    simbolos = [s for s in modelo.vocab.simbolos if s not in ("<unk>", FIN)]
    mejor = max((logp_frase(modelo, [], f, False), list(f))
                for L in range(0, 4) for f in product(simbolos, repeat=L))
    r = busqueda_haz(modelo, [], ancho=50, maximo=3, sin_desconocidos=False)[0]
    assert r["frase"] == mejor[1]
    assert r["logp"] == pytest.approx(mejor[0])


def test_mas_ancho_encuentra_frases_mas_probables(kn, corpus):
    # En media (no siempre frase a frase: el haz no es una búsqueda exacta)
    prefijos = prefijos_de(corpus.test, 15)
    medias = [np.mean([busqueda_haz(kn, p, b)[0]["logp"] for p in prefijos]) for b in (1, 4, 8)]
    assert medias[0] < medias[1] <= medias[2] + 1e-9


def test_maximo_limita_los_simbolos_nuevos(kn):
    for r in busqueda_haz(kn, ["el"], ancho=4, maximo=2):
        assert len(r["frase"]) - 1 <= 2


def test_voraz_elige_siempre_la_mas_probable(kn):
    r = voraz(kn, ["los"])
    frase = ["los"]
    for s in r["frase"][1:]:
        assert kn.siguientes([x for x in frase if x != "<unk>"], 2)[0][0] in (s, "<unk>")
        frase.append(s)


def test_haz_no_escribe_desconocidos(kn):
    for r in busqueda_haz(kn, [], ancho=8):
        assert "<unk>" not in r["frase"]


def test_haz_sin_terminar_devuelve_lo_que_hay():
    modelo = NGramas(2, "addk", k=0.01).entrenar([["x"] * 30])
    r = busqueda_haz(modelo, [], ancho=1, maximo=3)   # el fin nunca es lo mejor
    assert r and all(len(x["frase"]) <= 3 for x in r)
    assert all(not x["terminada"] and x["longitud"] == 3 for x in r)


def test_haz_funciona_con_la_red(demo):
    red = demo.modelos["red"][0]
    r = busqueda_haz(red, ["los", "gatos"], ancho=3)[0]
    assert r["logp"] == pytest.approx(logp_frase(red, ["los", "gatos"], r["frase"][2:]), rel=1e-6)


def test_experimento_haz(kn, corpus):
    filas = experimento_haz(kn, prefijos_de(corpus.test, 20), anchos=(1, 4))
    assert [f["ancho"] for f in filas] == [1, 4, "muestreo"]
    assert filas[1]["logp"] >= filas[0]["logp"]
    assert filas[2]["logp"] < filas[1]["logp"]   # muestrear da frases menos probables
    assert all(0 <= f["gramaticales"] <= 1 for f in filas)


def test_prefijos_sin_repetir(corpus):
    p = prefijos_de(corpus.test, 30)
    assert len(p) == 30 and len({tuple(x) for x in p}) == 30
    assert all(len(x) in (2, 3) for x in p)


# --- Generar con probabilidades --------------------------------------------------------------

def test_generar_con_probs_da_la_probabilidad_del_modelo(kn):
    frase, probs = generar_con_probs(kn, np.random.default_rng(4), ["el"])
    assert len(probs) == len(frase) - 1 + 1
    previos = ["el"]
    for s, p in zip(frase[1:] + [FIN], probs):
        dist = kn.distribucion(kn.contexto_de(previos))
        dist[kn.vocab.desconocido] = 0
        assert p == pytest.approx(dist[kn.vocab.indice[s]] / dist.sum())
        previos.append(s)


def test_generar_sigue_igual_que_antes(kn):
    a = generar(kn, np.random.default_rng(1))
    b = generar_con_probs(kn, np.random.default_rng(1))[0]
    assert a == b


def test_generar_con_probs_cortada_por_longitud(kn):
    frase, probs = generar_con_probs(kn, np.random.default_rng(0), maximo=2)
    if len(frase) == 2:
        assert probs[-1] is None


# --- La demo sin HTTP --------------------------------------------------------------------------

def test_demo_lista_modelos(demo):
    nombres = [m["nombre"] for m in demo.lista_modelos()]
    assert nombres == ["red", "kn", "caracteres"]


def test_demo_siguiente_suma_menos_de_uno(demo):
    r = demo.siguiente({"modelo": "kn", "texto": "los gatos que ", "cuantas": 5})
    assert r["parcial"] == "" and len(r["opciones"]) == 5
    ps = [o["p"] for o in r["opciones"]]
    assert ps == sorted(ps, reverse=True) and sum(ps) <= 1 + 1e-9


def test_demo_completa_palabra_a_medias(demo):
    r = demo.siguiente({"modelo": "kn", "texto": "los ga"})
    assert r["parcial"] == "ga"
    assert r["opciones"][0]["simbolo"] == "gatos"
    assert all(o["simbolo"].startswith("ga") for o in r["opciones"])
    assert sum(o["p_condicionada"] for o in r["opciones"]) == pytest.approx(1)


def test_demo_parcial_sin_coincidencias(demo):
    assert demo.siguiente({"modelo": "kn", "texto": "los zzz"})["opciones"] == []


def test_demo_caracteres_no_completa_palabras(demo):
    r = demo.siguiente({"modelo": "caracteres", "texto": "hol"})
    assert r["parcial"] == "" and r["opciones"][0]["simbolo"] == "a"


def test_demo_generar(demo):
    r = demo.generar({"modelo": "red", "inicio": "los gatos", "temperatura": 0.5, "semilla": 3})
    assert r["inicio"] == ["los", "gatos"] and r["texto"].startswith("los gatos")
    assert all(0 < p["p"] <= 1 for p in r["pasos"])
    assert r["gramatical"] in (True, False)
    assert demo.generar({"modelo": "red", "semilla": 3}) == demo.generar({"modelo": "red", "semilla": 3})


def test_demo_generar_caracteres_sin_gramatica(demo):
    assert demo.generar({"modelo": "caracteres", "semilla": 1})["gramatical"] is None


def test_demo_puntuar_detecta_la_concordancia(demo):
    bien = demo.puntuar({"modelo": "kn", "texto": "los gatos comen el pan."})
    mal = demo.puntuar({"modelo": "kn", "texto": "los gatos come el pan."})
    assert bien["gramatical"] and not mal["gramatical"]
    assert bien["logp"] > mal["logp"]
    assert bien["pasos"][-1]["simbolo"] == FIN
    assert mal["pasos"][2]["esperado"] != "come"
    assert bien["perplejidad"] == pytest.approx(math.exp(-bien["logp"] / len(bien["pasos"])))


def test_demo_puntuar_palabra_desconocida(demo):
    r = demo.puntuar({"modelo": "kn", "texto": "los dragones comen"})
    assert r["pasos"][1]["conocido"] is False and r["pasos"][1]["p"] > 0


def test_demo_haz(demo):
    r = demo.haz({"modelo": "kn", "inicio": "los gatos", "ancho": 3, "alfa": 1})["resultados"]
    assert len(r) == 3 and all(x["texto"].startswith("los gatos") for x in r)


@pytest.mark.parametrize("metodo,peticion", [
    ("siguiente", {"modelo": "gpt"}),
    ("siguiente", {"texto": 5}),
    ("siguiente", {"texto": "x" * 301}),
    ("siguiente", {"cuantas": 0}),
    ("siguiente", {"cuantas": 2.5}),
    ("generar", {"temperatura": -1}),
    ("generar", {"temperatura": "alta"}),
    ("generar", {"top_k": True}),
    ("puntuar", {"texto": "   "}),
    ("haz", {"ancho": 21}),
    ("haz", {"alfa": 5}),
    ("haz", []),
])
def test_demo_rechaza_peticiones_malas(demo, metodo, peticion):
    with pytest.raises(ValueError):
        getattr(demo, metodo)(peticion)


# --- El servidor HTTP --------------------------------------------------------------------------

@pytest.fixture(scope="module")
def url(demo):
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), crear_manejador(demo))
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    yield f"http://127.0.0.1:{servidor.server_address[1]}"
    servidor.shutdown()
    servidor.server_close()


def pedir(url, ruta, datos=None, crudo=None):
    cuerpo = crudo if crudo is not None else (None if datos is None else json.dumps(datos).encode())
    req = urllib.request.Request(url + ruta, data=cuerpo,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def test_http_pagina_y_modelos(url):
    codigo, cuerpo = pedir(url, "/")
    assert codigo == 200 and b"Mini modelo de lenguaje" in cuerpo
    codigo, cuerpo = pedir(url, "/api/modelos")
    assert codigo == 200 and len(json.loads(cuerpo)["modelos"]) == 3


def test_http_siguiente(url):
    codigo, cuerpo = pedir(url, "/api/siguiente", {"modelo": "kn", "texto": "los ga"})
    assert codigo == 200 and json.loads(cuerpo)["opciones"][0]["simbolo"] == "gatos"


def test_http_errores(url):
    assert pedir(url, "/no-existe")[0] == 404
    assert pedir(url, "/api/otra", {})[0] == 404
    codigo, cuerpo = pedir(url, "/api/haz", {"ancho": 99})
    assert codigo == 400 and "ancho" in json.loads(cuerpo)["error"]
    assert pedir(url, "/api/puntuar", crudo=b"{no es json")[0] == 400
    assert pedir(url, "/api/puntuar", crudo=b"x" * 20_000)[0] == 413


# --- CLI -----------------------------------------------------------------------------------

def test_cli_haz(capsys):
    assert main.main(["haz", "los gatos que", "--ancho", "3"]) == 0
    salida = capsys.readouterr().out
    assert "búsqueda en haz de ancho 3" in salida and salida.count("los gatos que") == 3


def test_cli_haz_normalizado(capsys):
    assert main.main(["haz", "el perro", "--ancho", "2", "--alfa", "1"]) == 0
    assert "normalizada" in capsys.readouterr().out


def test_cli_haz_ancho_malo(capsys):
    assert main.main(["haz", "--ancho", "0"]) == 1
    assert "ancho" in capsys.readouterr().err
