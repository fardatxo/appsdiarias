"""Tests del día 3: programación dinámica, comparación con el óptimo, barrido y JSON."""

import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from main import main  # noqa: E402
from rl.agentes import AgenteQLearning  # noqa: E402
from rl.entorno import ABAJO, ARRIBA, DERECHA, IZQUIERDA, Cuadricula  # noqa: E402
from rl.entrenamiento import camino_optimo_bfs, entrenar  # noqa: E402
from rl.experimentos import COLUMNAS_BARRIDO, barrido  # noqa: E402
from rl.persistencia import cargar_q, guardar_q  # noqa: E402
from rl.planificacion import (acciones_optimas, comparar_con_optimo,  # noqa: E402
                              estados_activos, evaluar_politica, iteracion_politica,
                              iteracion_valores, modelo)

PASILLO = ["S.G"]  # S -> . -> G : dos pasos


# --- modelo del entorno ----------------------------------------------------
def test_modelo_determinista_y_probabilidades_suman_uno():
    e = Cuadricula("laberinto")
    mod = modelo(e)
    for s in estados_activos(e):
        for transiciones in mod[s]:
            assert sum(p for p, *_ in transiciones) == pytest.approx(1)
            assert len(transiciones) == 1  # sin resbalar solo hay un destino


def test_modelo_resbaladizo_reparte_la_probabilidad():
    e = Cuadricula(PASILLO, prob_resbalar=0.2)
    mod = modelo(e)
    # En S hacia la derecha: 0.8 avanza; arriba/abajo chocan con el borde (0.1 + 0.1 se queda).
    destinos = {s2: p for p, s2, _, _ in mod[0][DERECHA]}
    assert destinos == pytest.approx({1: 0.8, 0: 0.2})


def test_modelo_terminales_y_muros_sin_transiciones():
    e = Cuadricula(["S#G"])
    mod = modelo(e)
    assert mod[1] == [[], [], [], []] and mod[2] == [[], [], [], []]


def test_modelo_coincide_con_el_entorno_simulado():
    """Las frecuencias al simular paso() deben parecerse a las probabilidades del modelo."""
    e = Cuadricula("pequeno", prob_resbalar=0.3, semilla=0)
    mod = modelo(e)
    s, a = e.a_estado((2, 1)), ARRIBA
    cuentas = {}
    for _ in range(4000):
        e.posicion, e.pasos = e.a_posicion(s), 0
        s2, *_ = e.paso(a)
        cuentas[s2] = cuentas.get(s2, 0) + 1
    for p, s2, _, _ in mod[s][a]:
        assert cuentas.get(s2, 0) / 4000 == pytest.approx(p, abs=0.03)


# --- iteración de valores y de política --------------------------------------
def test_valores_del_pasillo_a_mano():
    # gamma = 0.9: desde '.' se llega a G en un paso -> Q = 20.
    # desde S: -1 + 0.9 * 20 = 17.
    vi = iteracion_valores(Cuadricula(PASILLO), gamma=0.9)
    assert vi["v"][1] == pytest.approx(20)
    assert vi["v"][0] == pytest.approx(17)
    assert vi["politica"][0] == DERECHA and vi["politica"][1] == DERECHA
    # Ir a la izquierda desde '.' vuelve a S: -1 + 0.9 * 17
    assert vi["q"][1, IZQUIERDA] == pytest.approx(-1 + 0.9 * 17)


@pytest.mark.parametrize("mapa,resbalar", [("pequeno", 0), ("laberinto", 0),
                                           ("trampas", 0.2), ("acantilado", 0.2)])
def test_valores_y_politica_llegan_a_la_misma_q(mapa, resbalar):
    e = Cuadricula(mapa, prob_resbalar=resbalar)
    vi = iteracion_valores(e)
    pi = iteracion_politica(e)
    assert np.allclose(vi["q"], pi["q"], atol=1e-5)
    assert pi["cambios"][-1] == 0
    # La política de iteración de política es óptima en todos los estados activos.
    optimas = acciones_optimas(vi["q"], tolerancia=1e-5)
    activos = estados_activos(e)
    assert optimas[activos, pi["politica"][activos]].all()


def test_politica_optima_sigue_el_camino_mas_corto():
    for mapa in ["pequeno", "laberinto", "trampas", "acantilado"]:
        e = Cuadricula(mapa)
        politica = iteracion_valores(e)["politica"]
        e.reiniciar()
        for _ in range(200):
            _, _, terminado, _ = e.paso(int(politica[e.a_estado(e.posicion)]))
            if terminado:
                break
        assert e.casilla(e.posicion) == "G" and e.pasos == camino_optimo_bfs(e)


def test_ecuacion_de_bellman_se_cumple():
    e = Cuadricula("trampas", prob_resbalar=0.1)
    vi = iteracion_valores(e, gamma=0.9)
    mod = modelo(e)
    for s in estados_activos(e):
        for a in range(4):
            esperado = sum(p * (r + (0 if fin else 0.9 * vi["v"][s2])) for p, s2, r, fin in mod[s][a])
            assert vi["q"][s, a] == pytest.approx(esperado, abs=1e-6)
        assert vi["v"][s] == pytest.approx(vi["q"][s].max(), abs=1e-6)


def test_evaluar_politica_exacta_de_una_politica_mala():
    # Política "siempre a la izquierda" en el pasillo: nunca llega; V = -1 / (1 - gamma).
    e = Cuadricula(PASILLO)
    v = evaluar_politica(e, modelo(e), np.full(e.n_estados, IZQUIERDA), 0.9)
    assert v[0] == pytest.approx(-10) and v[1] == pytest.approx(-10)


def test_iteracion_valores_converge_cada_vez_menos():
    vi = iteracion_valores(Cuadricula("pequeno", prob_resbalar=0.2))
    assert vi["deltas"][-1] < 1e-8 and vi["deltas"][0] > vi["deltas"][-1]


def test_resbalar_cambia_la_politica_optima_del_acantilado():
    e = Cuadricula("acantilado", prob_resbalar=0.2)
    politica = iteracion_valores(e)["politica"]
    # Junto al borde ya no se avanza a la derecha: se sube para alejarse.
    assert all(politica[e.a_estado((2, c))] == ARRIBA for c in range(11))
    # Con suelo firme sí se va por el borde (fila 2 hacia la derecha).
    firme = iteracion_valores(Cuadricula("acantilado"))["politica"]
    assert firme[Cuadricula("acantilado").a_estado((2, 5))] == DERECHA


def test_gamma_1_no_permitido():
    with pytest.raises(ValueError):
        iteracion_valores(Cuadricula(PASILLO), gamma=1.0)
    with pytest.raises(ValueError):
        iteracion_politica(Cuadricula(PASILLO), gamma=1.0)


# --- comparación con el óptimo -------------------------------------------------
def test_acciones_optimas_con_empates():
    q = np.array([[1.0, 1.0, 0.0, -1.0]])
    assert acciones_optimas(q).tolist() == [[True, True, False, False]]


def test_comparar_con_optimo_perfecto_y_malo():
    e = Cuadricula("pequeno")
    q_opt = iteracion_valores(e)["q"]
    perfecto = comparar_con_optimo(e, q_opt, q_opt, recorrido=[e.inicio])
    assert perfecto["acierto"] == 1 and perfecto["error_q"] == 0
    assert perfecto["acierto_camino"] == 1 and perfecto["error_v_inicio"] == 0
    ceros = comparar_con_optimo(e, np.zeros_like(q_opt), q_opt)
    assert ceros["error_q"] > 0 and ceros["acierto"] < 1


def test_q_learning_se_acerca_al_optimo_entrenando():
    e = Cuadricula("pequeno", semilla=1)
    q_opt = iteracion_valores(e)["q"]
    ag = AgenteQLearning(e.n_estados, 4, semilla=1)
    antes = comparar_con_optimo(e, ag.q, q_opt)["error_q"]
    entrenar(e, ag, 400)
    despues = comparar_con_optimo(e, ag.q, q_opt)
    assert despues["error_q"] < antes / 2 and despues["acierto"] > 0.8


# --- barrido ---------------------------------------------------------------------
def test_barrido_devuelve_una_matriz_por_valor():
    r = barrido("pequeno", "alfa", [0.2, 0.8], semillas=[1, 2], episodios=60)
    assert list(r) == [0.2, 0.8]
    assert all(m.shape == (2, len(COLUMNAS_BARRIDO)) for m in r.values())


def test_barrido_parametro_no_valido():
    with pytest.raises(ValueError):
        barrido("pequeno", "epsilon", [0.1], semillas=[1], episodios=10)


# --- guardar / cargar ------------------------------------------------------------
def test_guardar_y_cargar_q(tmp_path):
    e = Cuadricula("pequeno", semilla=3)
    ag = AgenteQLearning(e.n_estados, 4, alfa=0.3, gamma=0.9, semilla=3)
    entrenar(e, ag, 100)
    ruta = guardar_q(ag, e, tmp_path / "sub" / "q.json", mapa="pequeno", extra={"episodios": 100})
    q, datos = cargar_q(ruta, Cuadricula("pequeno"))
    assert np.allclose(q, ag.q, atol=1e-6)
    assert datos["mapa"] == "pequeno" and datos["gamma"] == 0.9
    assert datos["extra"]["episodios"] == 100


def test_cargar_q_errores(tmp_path):
    with pytest.raises(FileNotFoundError):
        cargar_q(tmp_path / "no-existe.json")
    roto = tmp_path / "roto.json"
    roto.write_text("{esto no es json")
    with pytest.raises(ValueError):
        cargar_q(roto)
    otro = tmp_path / "otro.json"
    otro.write_text(json.dumps({"hola": 1}))
    with pytest.raises(ValueError):
        cargar_q(otro)
    e = Cuadricula("pequeno")
    ruta = guardar_q(AgenteQLearning(e.n_estados, 4), e, tmp_path / "q.json")
    with pytest.raises(ValueError, match="otro mapa"):
        cargar_q(ruta, Cuadricula("laberinto"))


# --- CLI -------------------------------------------------------------------------
def test_cli_optimo(capsys):
    main(["optimo", "--mapa", "pequeno", "--episodios", "100"])
    salida = capsys.readouterr().out
    assert "llegan a la misma solución" in salida and "Frente a la solución óptima" in salida


def test_cli_barrido(capsys):
    main(["barrido", "--parametro", "gamma", "--valores", "0.5,0.9", "--mapa", "pequeno",
          "--semillas", "2", "--episodios", "50"])
    salida = capsys.readouterr().out
    assert "Barrido de gamma" in salida and "0.9" in salida


def test_cli_guardar_cargar_y_jugar(tmp_path, capsys):
    ruta = tmp_path / "q.json"
    main(["entrenar", "--mapa", "pequeno", "--episodios", "300", "--guardar", str(ruta)])
    assert ruta.exists()
    capsys.readouterr()
    main(["jugar", "--mapa", "pequeno", "--cargar", str(ruta), "--retardo", "0"])
    salida = capsys.readouterr().out
    assert "Tabla Q cargada" in salida and "¡Meta! 8 pasos" in salida
    with pytest.raises(SystemExit):
        main(["jugar", "--mapa", "laberinto", "--cargar", str(ruta)])


def test_cli_entrenar_cero_episodios_con_tabla(tmp_path, capsys):
    ruta = tmp_path / "q.json"
    main(["entrenar", "--mapa", "pequeno", "--episodios", "300", "--guardar", str(ruta)])
    capsys.readouterr()
    main(["entrenar", "--mapa", "pequeno", "--episodios", "0", "--cargar", str(ruta)])
    assert "100%" in capsys.readouterr().out
