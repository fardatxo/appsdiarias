"""Tests del día 2: SARSA, Expected SARSA, exploraciones, acantilado y `comparar`."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from main import main  # noqa: E402
from rl.agentes import (AgenteExpectedSarsa, AgenteQLearning, AgenteSarsa,  # noqa: E402
                        crear_agente)
from rl.entorno import DERECHA, Cuadricula  # noqa: E402
from rl.entrenamiento import camino_optimo_bfs, entrenar, evaluar  # noqa: E402
from rl.experimentos import comparar, configuraciones, recorrido_greedy, resumen  # noqa: E402
from rl.exploracion import (EpsilonConstante, EpsilonExponencial,  # noqa: E402
                            EpsilonLineal, Softmax, crear_exploracion)


# --- exploración ---------------------------------------------------------
def test_probabilidades_epsilon_greedy_con_empates():
    p = EpsilonConstante(0.2).probabilidades(np.array([1.0, 3.0, 3.0, 0.0]))
    # 0.2/4 = 0.05 para todas, y el 0.8 restante se reparte entre las dos mejores.
    assert np.allclose(p, [0.05, 0.45, 0.45, 0.05]) and p.sum() == pytest.approx(1)


def test_epsilon_constante_no_cambia():
    e = EpsilonConstante(0.1)
    for _ in range(50):
        e.fin_episodio()
    assert e.valor == pytest.approx(0.1)


def test_epsilon_lineal_baja_en_recta_y_se_para():
    e = EpsilonLineal(1.0, 0.1, episodios=10)
    valores = []
    for _ in range(15):
        e.fin_episodio()
        valores.append(e.valor)
    assert valores[4] == pytest.approx(0.55)      # a mitad de camino
    assert valores[9:] == pytest.approx([0.1] * 6)


def test_epsilon_exponencial():
    e = EpsilonExponencial(1.0, 0.2, 0.5)
    e.fin_episodio()
    assert e.valor == pytest.approx(0.5)
    e.fin_episodio()
    e.fin_episodio()
    assert e.valor == pytest.approx(0.2)


def test_softmax_probabilidades():
    s = Softmax(temperatura=1.0)
    p = s.probabilidades(np.array([0.0, np.log(3.0)]))
    assert np.allclose(p, [0.25, 0.75])
    # Valores enormes no desbordan gracias a restar el máximo.
    assert np.isfinite(s.probabilidades(np.array([1000.0, 999.0]))).all()


def test_softmax_temperatura_controla_la_exploracion():
    q = np.array([0.0, 1.0, 0.0, 0.0])
    caliente = Softmax(temperatura=100.0).probabilidades(q)
    fria = Softmax(temperatura=0.05).probabilidades(q)
    assert caliente.max() < 0.26 and fria[1] > 0.99


def test_softmax_elige_segun_probabilidades():
    rng = np.random.default_rng(0)
    s = Softmax(temperatura=1.0)
    elegidas = [s.elegir(np.array([0.0, np.log(3.0)]), rng) for _ in range(4000)]
    assert np.mean(elegidas) == pytest.approx(0.75, abs=0.03)


def test_crear_exploracion_y_errores():
    assert isinstance(crear_exploracion("lineal", episodios=100), EpsilonLineal)
    assert isinstance(crear_exploracion("softmax"), Softmax)
    with pytest.raises(ValueError):
        crear_exploracion("nada")
    with pytest.raises(ValueError):
        EpsilonConstante(1.5)
    with pytest.raises(ValueError):
        Softmax(temperatura=0)


# --- actualizaciones a mano ----------------------------------------------
def test_actualizacion_sarsa_usa_la_accion_que_se_hara():
    ag = AgenteSarsa(2, 2, alfa=0.5, gamma=0.9, exploracion=EpsilonConstante(0.0))
    ag.q[1] = [2.0, 4.0]
    ag.aprender(0, 1, -1.0, 1, terminado=False)
    # Con epsilon 0, a' = 1 (la mejor): objetivo = -1 + 0.9 * 4 = 2.6 -> Q = 1.3
    assert ag.q[0, 1] == pytest.approx(1.3)
    # Y la acción decidida se ejecuta de verdad en el siguiente paso.
    assert ag._pendiente == (1, 1)
    assert ag.elegir_accion(1) == 1 and ag._pendiente is None


def test_sarsa_aprende_de_una_accion_exploratoria():
    # Con epsilon = 1 a' es al azar; si sale la acción mala (0), el objetivo la usa.
    ag = AgenteSarsa(2, 2, alfa=1.0, gamma=1.0, exploracion=EpsilonConstante(1.0), semilla=3)
    ag.q[1] = [-10.0, 5.0]
    objetivos = set()
    for _ in range(30):
        ag.q[0, 0] = 0.0
        ag.aprender(0, 0, 0.0, 1, terminado=False)
        objetivos.add(float(ag.q[0, 0]))
        ag.fin_episodio()
    assert objetivos == {-10.0, 5.0}   # Q-learning siempre daría 5


def test_actualizacion_expected_sarsa_a_mano():
    ag = AgenteExpectedSarsa(2, 2, alfa=1.0, gamma=1.0, exploracion=EpsilonConstante(0.5))
    ag.q[1] = [0.0, 4.0]
    ag.aprender(0, 0, 1.0, 1, terminado=False)
    # pi = [0.25, 0.75] -> esperado = 3 -> objetivo = 1 + 3 = 4
    assert ag.q[0, 0] == pytest.approx(4.0)
    ag.aprender(0, 1, 7.0, 1, terminado=True)
    assert ag.q[0, 1] == pytest.approx(7.0)


def test_sarsa_terminal_y_fin_de_episodio_limpian_lo_pendiente():
    ag = AgenteSarsa(3, 2, exploracion=EpsilonConstante(0.0))
    ag.aprender(0, 0, -1.0, 1, terminado=False)
    ag.fin_episodio()
    assert ag._pendiente is None
    ag.aprender(0, 0, 5.0, 2, terminado=True)
    assert ag._pendiente is None


def test_crear_agente_por_nombre():
    assert isinstance(crear_agente("q-learning", 4, 4), AgenteQLearning)
    assert isinstance(crear_agente("expected-sarsa", 4, 4), AgenteExpectedSarsa)
    with pytest.raises(ValueError):
        crear_agente("dqn", 4, 4)


# --- mapa del acantilado -------------------------------------------------
def test_acantilado_castiga_con_100():
    e = Cuadricula("acantilado")
    assert e.recompensas["trampa"] == -100
    e.reiniciar()
    _, r, terminado, _ = e.paso(DERECHA)
    assert r == -100 and terminado
    assert camino_optimo_bfs(e) == 13
    # Unas recompensas explícitas mandan sobre las del mapa.
    assert Cuadricula("acantilado", recompensas={"trampa": -5}).recompensas["trampa"] == -5


def test_dibujar_recorrido():
    e = Cuadricula(["S..", "..G"])
    texto = e.dibujar(recorrido=[(0, 0), (0, 1), (0, 2), (1, 2)])
    assert texto.splitlines() == ["S * *", ". . G"]


@pytest.mark.parametrize("nombre", ["sarsa", "expected-sarsa"])
def test_agentes_on_policy_resuelven_el_laberinto(nombre):
    e = Cuadricula("laberinto", semilla=42)
    ag = crear_agente(nombre, e.n_estados, e.n_acciones, semilla=42)
    entrenar(e, ag, 500)
    res = evaluar(e, ag, 3)
    assert res["tasa_exito"] == 1.0 and res["pasos_medios"] == camino_optimo_bfs(e)


def test_sarsa_va_por_el_camino_seguro_y_q_learning_por_el_borde():
    """El experimento clásico: con epsilon constante, SARSA se aleja del borde y
    gana más mientras aprende; Q-learning va pegado al acantilado."""
    res = comparar("acantilado", ["q-learning", "sarsa"], ["constante"], [0, 1, 2], 400,
                   alfa=0.1)
    medias = {k: m for k, (m, _) in resumen(res).items()}
    assert medias["sarsa"][0] > medias["q-learning"][0] + 5      # online: SARSA sufre menos
    assert medias["q-learning"][5] == 13                          # camino más corto
    assert medias["sarsa"][5] > 13                                # rodeo seguro
    entorno, agente = res["sarsa"]["ejemplo"]
    filas_pisadas = {f for f, _ in recorrido_greedy(entorno, agente)}
    assert 1 in filas_pisadas      # sube al menos dos filas por encima del acantilado


def test_comparar_formas_y_reproducible():
    a = comparar("pequeno", ["q-learning"], ["constante", "softmax"], [0, 1], 50)
    b = comparar("pequeno", ["q-learning"], ["constante", "softmax"], [0, 1], 50)
    assert list(a) == ["q-learning+constante", "q-learning+softmax"]
    assert a["q-learning+softmax"]["metricas"].shape == (2, 6)
    assert a["q-learning+softmax"]["curvas"].shape == (2, 50)
    for k in a:
        assert np.array_equal(a[k]["metricas"], b[k]["metricas"])


def test_configuraciones_etiquetas():
    assert configuraciones(["sarsa"], ["lineal"]) == [("sarsa", "sarsa", "lineal")]
    assert [c[0] for c in configuraciones(["a", "b"], ["x", "y"])] == ["a+x", "a+y", "b+x", "b+y"]


# --- CLI -----------------------------------------------------------------
def test_cli_comparar(capsys, tmp_path, monkeypatch):
    import main as modulo
    monkeypatch.setattr(modulo, "CARPETA_GRAFICAS", tmp_path)
    main(["comparar", "--mapa", "pequeno", "--episodios", "60", "--semillas", "2", "--grafica"])
    salida = capsys.readouterr().out
    assert all(n in salida for n in ["q-learning", "sarsa", "expected-sarsa", "pasos greedy"])
    assert (tmp_path / "comparar_agentes_pequeno.png").exists()


def test_cli_entrenar_con_otro_agente_y_exploracion(capsys):
    main(["entrenar", "--mapa", "pequeno", "--agente", "expected-sarsa",
          "--exploracion", "softmax", "--episodios", "200"])
    salida = capsys.readouterr().out
    assert "expected-sarsa" in salida and "temperatura final" in salida and "100%" in salida


def test_cli_comparar_rechaza_valores_raros():
    with pytest.raises(SystemExit):
        main(["comparar", "--agentes", "q-learning,inventado"])
