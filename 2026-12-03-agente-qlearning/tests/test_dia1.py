"""Tests del día 1: entorno, Q-learning y CLI."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from main import main  # noqa: E402
from rl.agentes import AgenteAleatorio, AgenteQLearning, argmax_aleatorio  # noqa: E402
from rl.entorno import ABAJO, ARRIBA, DERECHA, IZQUIERDA, Cuadricula  # noqa: E402
from rl.entrenamiento import (camino_optimo_bfs, entrenar, evaluar,  # noqa: E402
                              jugar_episodio, media_movil)
from rl.mapas import MAPAS, obtener_mapa  # noqa: E402

MINI = ["S.#", "..G"]


# --- entorno -------------------------------------------------------------
def test_estado_y_posicion_son_inversos():
    e = Cuadricula("laberinto")
    for estado in range(e.n_estados):
        assert e.a_estado(e.a_posicion(estado)) == estado


def test_muros_y_bordes_no_se_atraviesan():
    e = Cuadricula(MINI)
    e.reiniciar()
    estado, r, terminado, _ = e.paso(ARRIBA)        # borde
    assert e.a_posicion(estado) == (0, 0) and r == -1 and not terminado
    estado, *_ = e.paso(DERECHA)                     # libre
    assert e.a_posicion(estado) == (0, 1)
    estado, *_ = e.paso(DERECHA)                     # muro
    assert e.a_posicion(estado) == (0, 1)


def test_meta_da_recompensa_y_termina():
    e = Cuadricula(MINI)
    e.reiniciar()
    e.paso(ABAJO)
    e.paso(DERECHA)
    _, r, terminado, truncado = e.paso(DERECHA)
    assert r == 20 and terminado and not truncado


def test_trampa_castiga_y_termina():
    e = Cuadricula(["ST", ".G"])
    e.reiniciar()
    _, r, terminado, _ = e.paso(DERECHA)
    assert r == -20 and terminado


def test_truncado_por_limite_de_pasos():
    e = Cuadricula(MINI, max_pasos=3)
    e.reiniciar()
    resultados = [e.paso(IZQUIERDA) for _ in range(3)]
    assert [t for *_, t in resultados] == [False, False, True]
    assert not any(term for _, _, term, _ in resultados)


def test_reiniciar_vuelve_al_inicio():
    e = Cuadricula(MINI)
    e.reiniciar()
    e.paso(ABAJO)
    assert e.reiniciar() == 0 and e.pasos == 0


def test_mapas_mal_formados():
    with pytest.raises(ValueError):
        Cuadricula(["S..", ".G"])          # filas de distinto ancho
    with pytest.raises(ValueError):
        Cuadricula(["...", "..G"])         # sin salida
    with pytest.raises(KeyError):
        obtener_mapa("no-existe")


def test_resbalar_desvia_en_perpendicular():
    e = Cuadricula(["...", ".S.", "..G"], prob_resbalar=1.0, semilla=0)
    destinos = set()
    for _ in range(50):
        e.reiniciar()
        estado, *_ = e.paso(ARRIBA)
        destinos.add(e.a_posicion(estado))
    # Si siempre resbala, al pedir "arriba" acaba a la izquierda o a la derecha.
    assert destinos == {(1, 0), (1, 2)}


def test_todos_los_mapas_tienen_solucion():
    for nombre in MAPAS:
        assert camino_optimo_bfs(Cuadricula(nombre)) is not None


def test_dibujar_con_politica_y_agente():
    e = Cuadricula(MINI)
    texto = e.dibujar(posicion_agente=(0, 0), politica=np.full(e.n_estados, DERECHA))
    assert texto.splitlines() == ["@ → #", "→ → G"]


# --- agentes -------------------------------------------------------------
def test_argmax_aleatorio_reparte_empates():
    rng = np.random.default_rng(0)
    elegidos = {argmax_aleatorio(np.array([1.0, 3.0, 3.0, 0.0]), rng) for _ in range(50)}
    assert elegidos == {1, 2}


def test_actualizacion_q_learning_a_mano():
    ag = AgenteQLearning(2, 2, alfa=0.5, gamma=0.9)
    ag.q[1] = [2.0, 4.0]
    error = ag.aprender(0, 1, -1.0, 1, terminado=False)
    # objetivo = -1 + 0.9 * 4 = 2.6 ; Q = 0 + 0.5 * 2.6 = 1.3
    assert error == pytest.approx(2.6)
    assert ag.q[0, 1] == pytest.approx(1.3)
    ag.aprender(0, 0, 20.0, 1, terminado=True)     # terminal: no se mira el futuro
    assert ag.q[0, 0] == pytest.approx(10.0)


def test_epsilon_decae_hasta_el_minimo():
    ag = AgenteQLearning(1, 4, epsilon=1.0, epsilon_min=0.1, decaimiento=0.5)
    for _ in range(10):
        ag.fin_episodio()
    assert ag.epsilon == pytest.approx(0.1)


def test_sin_explorar_elige_la_mejor_accion():
    ag = AgenteQLearning(1, 4, epsilon=1.0, semilla=1)
    ag.q[0] = [0, 0, 5, 0]
    assert all(ag.elegir_accion(0, explorar=False) == 2 for _ in range(20))


def test_hiperparametros_invalidos():
    with pytest.raises(ValueError):
        AgenteQLearning(1, 4, alfa=0)
    with pytest.raises(ValueError):
        AgenteQLearning(1, 4, gamma=1.5)


# --- entrenamiento -------------------------------------------------------
@pytest.mark.parametrize("mapa", ["pequeno", "laberinto", "trampas"])
def test_q_learning_encuentra_el_camino_optimo(mapa):
    e = Cuadricula(mapa, semilla=42)
    ag = AgenteQLearning(e.n_estados, e.n_acciones, semilla=42)
    entrenar(e, ag, 500)
    res = evaluar(e, ag, 5)
    assert res["tasa_exito"] == 1.0
    assert res["pasos_medios"] == camino_optimo_bfs(e)


def test_q_learning_supera_al_aleatorio():
    e = Cuadricula("pequeno", semilla=1)
    ag = AgenteQLearning(e.n_estados, e.n_acciones, semilla=1)
    hist = entrenar(e, ag, 300)
    base = evaluar(e, AgenteAleatorio(4, semilla=1), 100)
    assert evaluar(e, ag, 10)["recompensa_media"] > base["recompensa_media"]
    # Al final del entrenamiento se gana más que al principio.
    assert hist["recompensa"][-50:].mean() > hist["recompensa"][:50].mean()


def test_entrenamiento_reproducible_con_semilla():
    def ejecutar():
        e = Cuadricula("laberinto", semilla=7)
        ag = AgenteQLearning(e.n_estados, e.n_acciones, semilla=7)
        return entrenar(e, ag, 100)["recompensa"], ag.q
    r1, q1 = ejecutar()
    r2, q2 = ejecutar()
    assert np.array_equal(r1, r2) and np.array_equal(q1, q2)


def test_jugar_episodio_devuelve_recorrido_coherente():
    e = Cuadricula("pequeno")
    ag = AgenteQLearning(e.n_estados, e.n_acciones, semilla=0)
    entrenar(e, ag, 300)
    total, pasos, exito, recorrido = jugar_episodio(e, ag, explorar=False, aprender=False)
    assert exito and recorrido[0] == e.inicio and e.casilla(recorrido[-1]) == "G"
    assert len(recorrido) == pasos + 1


def test_media_movil():
    assert np.allclose(media_movil([1, 2, 3, 4], 2), [1.5, 2.5, 3.5])
    assert np.allclose(media_movil([2, 4], 10), [3])


# --- CLI -----------------------------------------------------------------
def test_cli_entrenar_y_jugar(capsys):
    main(["entrenar", "--mapa", "pequeno", "--episodios", "300"])
    salida = capsys.readouterr().out
    assert "q-learning" in salida and "100%" in salida
    main(["jugar", "--mapa", "pequeno", "--episodios", "300", "--retardo", "0"])
    assert "¡Meta!" in capsys.readouterr().out


def test_cli_mapas(capsys):
    main(["mapas"])
    salida = capsys.readouterr().out
    assert all(nombre in salida for nombre in MAPAS)
