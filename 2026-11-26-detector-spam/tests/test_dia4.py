"""Tests del día 4: negaciones, análisis de sentimiento, guardar/cargar en JSON y demo web."""

import json
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import main  # noqa: E402
from spam.datos import cargar_csv, dividir_train_test  # noqa: E402
from spam.experimentos import REPRESENTACIONES, REPRESENTACIONES_SPAM, entrenar  # noqa: E402
from spam.persistencia import cargar_modelo, guardar_modelo  # noqa: E402
from spam.sentimiento import (ETIQUETAS_SENTIMIENTO, PARES_PRUEBA, RUTA_RESENAS,  # noqa: E402
                              comparar_sentimiento, generar_resenas, tiene_negacion)
from spam.tareas import cargar_o_entrenar, entrenar_tarea  # noqa: E402
from spam.texto import tokenizar_negaciones  # noqa: E402
from spam.vectorizador import BolsaDePalabras  # noqa: E402
from spam.web import analizar, crear_servidor  # noqa: E402


@pytest.fixture(scope="module")
def spam_split():
    textos, y = cargar_csv()
    return dividir_train_test(textos, y)


@pytest.fixture(scope="module")
def resenas_split():
    textos, y = cargar_csv(RUTA_RESENAS, ETIQUETAS_SENTIMIENTO)
    return dividir_train_test(textos, y)


# --- Negaciones --------------------------------------------------------------

def test_negacion_marca_las_palabras_siguientes():
    assert tokenizar_negaciones("No me gustó la película") == ["no", "no_gusto", "no_pelicula"]


def test_negacion_termina_en_puntuacion_y_en_pero():
    assert tokenizar_negaciones("No es caro, es genial") == ["no", "no_caro", "genial"]
    assert tokenizar_negaciones("no es barato pero mola") == ["no", "no_barato", "mola"]


def test_negacion_tiene_ventana_limitada():
    tokens = tokenizar_negaciones("nunca gatos perros peces loros", ventana=2)
    assert tokens == ["nunca", "no_gatos", "no_perros", "peces", "loros"]


def test_sin_negaciones_coincide_con_tokenizar_normal():
    from spam.texto import tokenizar
    texto = "Me encantó la comida, repetiremos seguro"
    assert tokenizar_negaciones(texto) == tokenizar(texto)


def test_bolsa_con_negaciones_distingue_frases_opuestas():
    bolsa = BolsaDePalabras(analizador="negacion").ajustar(["lo recomiendo", "no lo recomiendo"])
    X = bolsa.transformar(["lo recomiendo", "no lo recomiendo"])
    assert not np.array_equal(X[0], X[1])
    assert "no_recomiendo" in bolsa.vocabulario


def test_analizador_desconocido_da_error():
    with pytest.raises(ValueError):
        BolsaDePalabras(analizador="frases")


# --- Dataset y evaluación de sentimiento -------------------------------------

def test_generador_de_resenas_es_reproducible_y_equilibrado():
    a = generar_resenas(n=300, semilla=3)
    assert a == generar_resenas(n=300, semilla=3)
    assert len(a) == 300 and len({t for t, _ in a}) == 300
    positivas = sum(e == "positivo" for _, e in a) / len(a)
    assert 0.4 < positivas < 0.6
    assert sum(tiene_negacion(t) for t, _ in a) > 100  # muchas reseñas con negaciones


def test_csv_de_resenas_incluido_coincide_con_el_generador():
    textos, y = cargar_csv(RUTA_RESENAS, ETIQUETAS_SENTIMIENTO)
    generadas = generar_resenas()
    assert textos == [t for t, _ in generadas]
    assert list(y) == [ETIQUETAS_SENTIMIENTO.index(e) for _, e in generadas]


def test_las_negaciones_mejoran_el_sentimiento(resenas_split):
    tx_train, tx_test, y_train, y_test = resenas_split
    filas, n_neg = comparar_sentimiento(tx_train, y_train, tx_test, y_test)
    por = {(f["representacion"], f["modelo"]): f for f in filas}
    assert n_neg > 50
    base, neg = por[("bolsa", "bayes")], por[("bolsa-negaciones", "bayes")]
    assert neg["exactitud"] > base["exactitud"] + 0.05
    assert neg["pares"] > base["pares"]
    assert neg["pares"] >= 0.9
    assert neg["exactitud"] > 0.95


def test_pares_de_prueba_estan_equilibrados():
    etiquetas = [e for _, e in PARES_PRUEBA]
    assert len(PARES_PRUEBA) % 2 == 0 and sum(etiquetas) == len(etiquetas) // 2


# --- Guardar y cargar en JSON --------------------------------------------------

@pytest.mark.parametrize("representacion", REPRESENTACIONES_SPAM + ("tfidf-negaciones",))
@pytest.mark.parametrize("modelo", ["bayes", "logistica"])
def test_guardar_y_cargar_da_las_mismas_probabilidades(tmp_path, spam_split, representacion,
                                                       modelo):
    tx_train, tx_test, y_train, _ = spam_split
    tx_train, y_train = tx_train[:300], y_train[:300]  # más rápido; basta para comprobarlo
    vec, mod = entrenar(tx_train, y_train, representacion, modelo, C=1.0)
    ruta = guardar_modelo(tmp_path / "m.json", vec, mod, {"tarea": "spam"})
    vec2, mod2, meta = cargar_modelo(ruta)
    assert meta == {"tarea": "spam"}
    assert vec2.palabras == vec.palabras
    p1 = mod.predecir_proba(vec.transformar(tx_test))
    p2 = mod2.predecir_proba(vec2.transformar(tx_test))
    assert np.array_equal(p1, p2)  # exactamente iguales, no "parecidas"


def test_el_json_es_legible(tmp_path, spam_split):
    vec, mod = entrenar(spam_split[0][:200], spam_split[2][:200], "tfidf", "logistica")
    datos = json.loads(guardar_modelo(tmp_path / "m.json", vec, mod).read_text(encoding="utf-8"))
    assert datos["modelo"]["tipo"] == "logistica"
    assert len(datos["modelo"]["w"]) == len(datos["vectorizador"]["bolsa"]["vocabulario"])
    assert len(datos["vectorizador"]["idf"]) == len(datos["modelo"]["w"])


def test_cargar_errores(tmp_path):
    with pytest.raises(FileNotFoundError):
        cargar_modelo(tmp_path / "no_existe.json")
    roto = tmp_path / "roto.json"
    roto.write_text("{esto no es json", encoding="utf-8")
    with pytest.raises(ValueError):
        cargar_modelo(roto)
    otro = tmp_path / "otro.json"
    otro.write_text(json.dumps({"formato": 99}), encoding="utf-8")
    with pytest.raises(ValueError, match="Formato"):
        cargar_modelo(otro)


def test_cargar_detecta_tamanos_incoherentes(tmp_path, spam_split):
    vec, mod = entrenar(spam_split[0][:200], spam_split[2][:200], "bolsa", "logistica")
    ruta = guardar_modelo(tmp_path / "m.json", vec, mod)
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    datos["modelo"]["w"] = datos["modelo"]["w"][:-1]
    ruta.write_text(json.dumps(datos), encoding="utf-8")
    with pytest.raises(ValueError, match="corrupto"):
        cargar_modelo(ruta)


def test_guardar_sin_entrenar_da_error(tmp_path):
    from spam.bayes import NaiveBayesMultinomial
    with pytest.raises(RuntimeError):
        guardar_modelo(tmp_path / "m.json", BolsaDePalabras(), NaiveBayesMultinomial())


def test_entrenar_tarea_guarda_metricas_honestas():
    vec, mod, meta = entrenar_tarea("sentimiento")
    assert meta["etiquetas"] == ["negativo", "positivo"]
    assert meta["n_textos"] == 1000
    assert meta["metricas_test"]["exactitud"] > 0.95


def test_cargar_o_entrenar_crea_el_fichero_y_luego_lo_reutiliza(tmp_path):
    vec, mod, meta = cargar_o_entrenar("sentimiento", tmp_path)
    ruta = tmp_path / "sentimiento.json"
    assert ruta.exists()
    instante = ruta.stat().st_mtime_ns
    vec2, mod2, _ = cargar_o_entrenar("sentimiento", tmp_path)
    assert ruta.stat().st_mtime_ns == instante  # no se ha vuelto a escribir
    texto = ["No lo recomiendo"]
    assert np.array_equal(mod.predecir_proba(vec.transformar(texto)),
                          mod2.predecir_proba(vec2.transformar(texto)))


# --- CLI -----------------------------------------------------------------------

def test_cli_entrenar_y_predecir_con_modelo_guardado(tmp_path, capsys):
    ruta = tmp_path / "s.json"
    assert main.main(["entrenar", "--tarea", "sentimiento", "--salida", str(ruta)]) == 0
    assert main.main(["predecir", "--cargar", str(ruta), "No lo recomiendo",
                      "Lo recomiendo, la comida es excelente"]) == 0
    salida = capsys.readouterr().out
    assert "[negativo]" in salida and "[POSITIVO]" in salida


def test_cli_predecir_con_modelo_inexistente_da_error(tmp_path, capsys):
    assert main.main(["predecir", "--cargar", str(tmp_path / "x.json"), "hola"]) == 1
    assert "No existe el modelo" in capsys.readouterr().err


def test_cli_sentimiento_predecir(capsys):
    assert main.main(["sentimiento", "predecir", "La pantalla no es horrible."]) == 0
    assert "POSITIVO" in capsys.readouterr().out


def test_cli_sentimiento_predecir_sin_texto_da_error(capsys):
    assert main.main(["sentimiento", "predecir"]) == 1


# --- Demo web ------------------------------------------------------------------

@pytest.fixture(scope="module")
def modelos():
    return {t: entrenar_tarea(t) for t in ("spam", "sentimiento")}


def test_analizar_devuelve_explicacion_coherente(modelos):
    r = analizar(modelos, "sentimiento", "No me gustó el final")
    assert r["etiqueta"] == "negativo" and r["etiquetas"] == ["negativo", "positivo"]
    suma = r["constante"] + sum(c["valor"] for c in r["contribuciones"])
    assert suma == pytest.approx(r["log_odds"])
    assert 1 / (1 + np.exp(-r["log_odds"])) == pytest.approx(r["proba"])


@pytest.mark.parametrize("tarea, texto", [("x", "hola"), ("spam", "   "), ("spam", "a" * 5000)])
def test_analizar_valida_la_entrada(modelos, tarea, texto):
    with pytest.raises(ValueError):
        analizar(modelos, tarea, texto)


@pytest.fixture(scope="module")
def servidor(modelos):
    srv = crear_servidor("127.0.0.1", 0, modelos, silencioso=True)  # puerto 0 = uno libre
    hilo = threading.Thread(target=srv.serve_forever, daemon=True)
    hilo.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()
    srv.server_close()


def _post(url, cuerpo: bytes):
    req = urllib.request.Request(url, data=cuerpo, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_servidor_sirve_la_pagina_y_la_info(servidor):
    with urllib.request.urlopen(servidor + "/", timeout=5) as r:
        assert r.status == 200 and "Detector de spam" in r.read().decode("utf-8")
    with urllib.request.urlopen(servidor + "/api/info", timeout=5) as r:
        info = json.loads(r.read())
    assert set(info) == {"spam", "sentimiento"}


def test_servidor_analiza_spam(servidor):
    cuerpo = json.dumps({"tarea": "spam", "texto": "ENHORABUENA has ganado un iPhone GRATIS "
                                                   "en www.premios-ya.com"}).encode()
    estado, datos = _post(servidor + "/api/analizar", cuerpo)
    assert estado == 200 and datos["etiqueta"] == "spam" and datos["proba"] > 0.5


def test_servidor_responde_400_y_404(servidor):
    assert _post(servidor + "/api/analizar", b"no es json")[0] == 400
    assert _post(servidor + "/api/analizar", json.dumps({"tarea": "x", "texto": "a"}).encode())[0] == 400
    assert _post(servidor + "/api/analizar",
                 json.dumps({"texto": "hola", "umbral": 3}).encode())[0] == 400
    assert _post(servidor + "/otra", b"{}")[0] == 404
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(servidor + "/nada", timeout=5)
    assert e.value.code == 404


def test_representaciones_nuevas_registradas():
    assert {"bolsa-negaciones", "tfidf-negaciones"} <= set(REPRESENTACIONES)
