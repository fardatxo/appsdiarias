"""Tests del día 2: interpolación con EM, backoff, descuento absoluto, Kneser-Ney y JSON."""

import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import main
from lenguaje.corpus import corpus_gramatica
from lenguaje.evaluar import calidad_generacion, comparar_suavizados, crear_modelo
from lenguaje.ngramas import DESCONOCIDO, FIN, INICIO, NGramas
from lenguaje.persistencia import a_dict, cargar_modelo, desde_dict, guardar
from lenguaje.suavizado import (Backoff, DescuentoAbsoluto, Interpolado, KneserNey,
                                _descuento)

CLASES = (Interpolado, Backoff, DescuentoAbsoluto, KneserNey)
MINI = [["san", "francisco", "es", "bonito"], ["san", "francisco", "es", "grande"],
        ["san", "francisco"], ["el", "perro", "es", "grande"], ["el", "gato", "es", "bonito"]]


@pytest.fixture(scope="module")
def gramatica():
    return corpus_gramatica(n_train=2000, n_val=300, n_test=300)


def entrenado(clase, n, frases, val=None):
    modelo = clase(n)
    return modelo.entrenar(frases, val) if clase is Interpolado else modelo.entrenar(frases)


# --- Propiedades comunes: son distribuciones de verdad --------------------------------------

@pytest.mark.parametrize("clase", CLASES)
@pytest.mark.parametrize("n", (1, 2, 3, 4))
def test_distribucion_suma_uno_y_coincide_con_prob(clase, n):
    modelo = entrenado(clase, n, MINI, MINI[:2])
    for previos in ([], ["san"], ["el", "perro"], ["nunca", "visto"], ["san", "francisco", "es"]):
        ctx = modelo.contexto_de(previos)
        p = modelo.distribucion(ctx)
        assert p.sum() == pytest.approx(1)
        assert np.all(p > 0)  # nada vale 0: siempre se acaba en la uniforme
        for i, simbolo in enumerate(modelo.vocab.simbolos):
            assert modelo.prob(simbolo, ctx) == pytest.approx(p[i])


@pytest.mark.parametrize("clase", CLASES)
def test_perplejidad_finita_con_palabras_nuevas(clase):
    modelo = entrenado(clase, 3, MINI, MINI)
    assert np.isfinite(modelo.perplejidad([["un", "dragón", "es", "bonito"]]))


@pytest.mark.parametrize("clase", CLASES)
def test_prob_de_simbolo_desconocido_es_la_de_unk(clase):
    modelo = entrenado(clase, 2, MINI, MINI)
    ctx = modelo.contexto_de(["san"])
    assert modelo.prob("dragón", ctx) == modelo.prob(DESCONOCIDO, ctx)


def test_n_invalido():
    with pytest.raises(ValueError):
        KneserNey(0)


# --- Descuento ---------------------------------------------------------------------------

def test_descuento_formula_de_ney():
    # n1 = 4 n-gramas vistos una vez, n2 = 2 vistos dos veces → D = 4 / (4 + 4) = 0,5
    cuentas = {("a",): {"x": 1, "y": 1, "z": 2}, ("b",): {"x": 1, "w": 1, "v": 2}}
    assert _descuento(cuentas) == pytest.approx(0.5)
    assert _descuento({("a",): {"x": 5}}) == 0.75  # sin datos: valor típico


# --- Interpolado con EM --------------------------------------------------------------------

def test_em_sube_la_verosimilitud_y_lambdas_suman_uno(gramatica):
    modelo = Interpolado(3).entrenar(gramatica.train, gramatica.val)
    h = modelo.historial_em
    assert all(b >= a - 1e-12 for a, b in zip(h, h[1:]))
    assert modelo.lambdas.sum() == pytest.approx(1)
    assert np.all(modelo.lambdas >= 0)
    # En la gramática el trigrama es el que más sabe
    assert np.argmax(modelo.lambdas) == 3


def test_em_mejora_a_los_pesos_por_defecto(gramatica):
    ajustado = Interpolado(3).entrenar(gramatica.train, gramatica.val)
    por_defecto = Interpolado(3).entrenar(gramatica.train)
    assert ajustado.perplejidad(gramatica.val) < por_defecto.perplejidad(gramatica.val)


def test_interpolado_con_lambdas_dadas():
    modelo = Interpolado(2, lambdas=[0, 0, 1]).entrenar(MINI)
    # Solo el bigrama: P(francisco | san) = 3/3
    assert modelo.prob("francisco", ("san",)) == pytest.approx(1)


# --- Backoff -------------------------------------------------------------------------------

def test_backoff_lo_visto_usa_la_cuenta_descontada():
    modelo = Backoff(2).entrenar(MINI)
    D = modelo.D[2]
    # "es" va seguido de bonito (2), grande (2): total 4
    assert modelo.prob("bonito", ("es",)) == pytest.approx((2 - D) / 4)


def test_backoff_lo_no_visto_sigue_el_orden_inferior():
    modelo = Backoff(2).entrenar(MINI)
    # Tras "es" no se vio ni "perro" ni "gato": su proporción es la de sus unigramas
    ctx = ("es",)
    cociente = modelo.prob("perro", ctx) / modelo.prob("francisco", ctx)
    assert cociente == pytest.approx(modelo.prob("perro", ()) / modelo.prob("francisco", ()))


# --- Kneser-Ney ----------------------------------------------------------------------------

def test_cuentas_de_continuacion():
    modelo = KneserNey(2).entrenar(MINI)
    unigramas = modelo.usadas[1][()]
    # "francisco" sale 3 veces, pero siempre detrás de "san": continuación 1
    assert modelo.crudas[1][()]["francisco"] == 3
    assert unigramas["francisco"] == 1
    # "es" sale detrás de francisco, perro y gato: continuación 3
    assert unigramas["es"] == 3


def test_kneser_ney_castiga_a_francisco_fuera_de_san():
    kn = KneserNey(2).entrenar(MINI)
    absoluto = DescuentoAbsoluto(2).entrenar(MINI)
    ctx = ("bonito",)  # contexto que nunca va antes de nada: se recurre al unigrama
    assert kn.prob("francisco", ctx) < absoluto.prob("francisco", ctx)


def test_contextos_con_inicio_conservan_cuentas_normales():
    modelo = KneserNey(3).entrenar(MINI)
    # P(· | <s>) en el orden 2 usa cuántas frases empiezan por cada palabra
    assert modelo.usadas[2][(INICIO,)]["san"] == 3
    assert modelo.usadas[2][(INICIO,)]["el"] == 2


def test_kneser_ney_mejor_que_addk_en_la_gramatica(gramatica):
    addk = crear_modelo(3, "addk", gramatica.train, gramatica.val)
    kn = crear_modelo(3, "kn", gramatica.train, gramatica.val)
    assert kn.perplejidad(gramatica.test) < addk.perplejidad(gramatica.test)


def test_con_n_grande_los_suavizados_no_se_hunden(gramatica):
    filas = comparar_suavizados(gramatica, ns=(5,))
    for nombre in ("interpolado", "backoff", "absoluto", "kn"):
        assert filas[0][nombre] < 0.6 * filas[0]["addk"]


def test_kneser_ney_n5_no_hace_ensalada(gramatica):
    addk = crear_modelo(5, "addk", gramatica.train, gramatica.val)
    kn = crear_modelo(5, "kn", gramatica.train, gramatica.val)
    calidad_addk = calidad_generacion(addk, gramatica.train, cuantas=150)
    calidad_kn = calidad_generacion(kn, gramatica.train, cuantas=150)
    assert calidad_kn["gramaticales"] > calidad_addk["gramaticales"] + 0.25


def test_crear_modelo_desconocido(gramatica):
    with pytest.raises(ValueError):
        crear_modelo(3, "magia", gramatica.train, gramatica.val)


def test_minimo_dos_da_ejemplos_de_unk():
    modelo = KneserNey(2, minimo=2).entrenar(MINI)
    # "perro", "gato" y "bonito"... salen poco: pasan a <unk> y el modelo ya sabe dónde va
    assert "perro" not in modelo.vocab
    assert modelo.crudas[1][()][DESCONOCIDO] > 0


# --- Guardar y cargar --------------------------------------------------------------------

@pytest.mark.parametrize("suavizado", ("addk", "laplace", "interpolado", "backoff",
                                       "absoluto", "kn"))
def test_guardar_y_cargar_da_el_mismo_modelo(tmp_path, gramatica, suavizado):
    modelo = crear_modelo(3, suavizado, gramatica.train, gramatica.val)
    ruta = guardar(modelo, tmp_path / "m.json", {"corpus": "gramatica"})
    cargado, extra = cargar_modelo(ruta)
    assert extra == {"corpus": "gramatica"}
    assert type(cargado) is type(modelo)
    assert cargado.perplejidad(gramatica.test) == pytest.approx(modelo.perplejidad(gramatica.test))
    ctx = modelo.contexto_de(["los", "gatos"])
    assert np.allclose(cargado.distribucion(ctx), modelo.distribucion(ctx))


def test_json_estable():
    modelo = KneserNey(2).entrenar(MINI)
    assert a_dict(modelo) == a_dict(desde_dict(json.loads(json.dumps(a_dict(modelo)))))


def test_ficheros_malos(tmp_path):
    with pytest.raises(ValueError):
        cargar_modelo(tmp_path / "no-existe.json")
    roto = tmp_path / "roto.json"
    roto.write_text("{esto no es json", encoding="utf-8")
    with pytest.raises(ValueError):
        cargar_modelo(roto)
    incompleto = tmp_path / "incompleto.json"
    incompleto.write_text(json.dumps({"formato": 1, "suavizado": "kn"}), encoding="utf-8")
    with pytest.raises(ValueError):
        cargar_modelo(incompleto)
    otro = tmp_path / "otro.json"
    otro.write_text(json.dumps({"formato": 99}), encoding="utf-8")
    with pytest.raises(ValueError):
        cargar_modelo(otro)


def test_contexto_de_longitud_incorrecta():
    datos = a_dict(NGramas(3, "addk", 0.1).entrenar(MINI))
    datos["cuentas"][0][0] = ["solo-uno"]
    with pytest.raises(ValueError):
        desde_dict(datos)


# --- CLI -----------------------------------------------------------------------------------

def test_cli_comparar(capsys):
    assert main.main(["comparar", "--n-max", "3"]) == 0
    salida = capsys.readouterr().out
    assert "kn" in salida and "Fuente real" in salida and "Mejor:" in salida


def test_cli_guardar_y_usar(tmp_path, capsys):
    ruta = tmp_path / "kn.json"
    assert main.main(["guardar", "-n", "3", str(ruta)]) == 0
    assert ruta.is_file()
    assert main.main(["generar", "--cargar", str(ruta), "--cuantas", "4"]) == 0
    salida = capsys.readouterr().out
    assert salida.count("✓") + salida.count("✗") == 4
    assert main.main(["siguiente", "--cargar", str(ruta), "los gatos"]) == 0
    assert "KneserNey" in capsys.readouterr().out


def test_cli_cargar_fichero_que_no_existe(tmp_path, capsys):
    assert main.main(["generar", "--cargar", str(tmp_path / "nada.json")]) == 1
    assert "Error" in capsys.readouterr().err


def test_cli_generar_caracteres_largo(capsys):
    assert main.main(["generar", "--corpus", "readmes", "--nivel", "caracteres", "-n", "4",
                      "--cuantas", "2", "--suavizado", "interpolado"]) == 0
    assert "Interpolado(n=4)" in capsys.readouterr().out
