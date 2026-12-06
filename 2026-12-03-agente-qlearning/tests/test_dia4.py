"""Tests del día 4: llave y puerta, Double Q-learning, sesgo de maximización y demo web."""

import json
import sys
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import numpy as np
import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "web"))

from main import main  # noqa: E402
from rl.agentes import AgenteDobleQ, crear_agente  # noqa: E402
from rl.entorno import ABAJO, DERECHA, Cuadricula  # noqa: E402
from rl.entrenamiento import (camino_optimo_bfs, entrenar, estados_alcanzables,  # noqa: E402
                              evaluar)
from rl.experimentos import COLUMNAS_SESGO, sesgo  # noqa: E402
from rl.llave import CuadriculaLlave, SoloPosicion, crear_entorno  # noqa: E402
from rl.maximizacion import A, B, FIN, IZQUIERDA as IZQ_AB  # noqa: E402
from rl.maximizacion import EntornoMaximizacion, experimento_maximizacion  # noqa: E402
from rl.persistencia import cargar_q, guardar_q  # noqa: E402
from rl.planificacion import iteracion_valores  # noqa: E402

import servidor  # noqa: E402

# S . K       La puerta D separa la meta: hay que ir a por la llave (2 pasos),
# . # #       volver y bajar (2 + 2) y cruzar la puerta hasta G (2): 8 pasos.
# . D G
MINI = ["S.K", ".##", ".DG"]


# --- entorno con llave y puerta ---------------------------------------------
def test_llave_duplica_los_estados_y_crear_entorno_elige_la_clase():
    e = crear_entorno(MINI)
    assert isinstance(e, CuadriculaLlave)
    assert e.n_estados == 2 * 9 and e.n_posiciones == 9
    assert type(crear_entorno("pequeno")) is Cuadricula
    assert isinstance(crear_entorno("llave"), CuadriculaLlave)


def test_codificacion_del_estado_con_llave():
    e = crear_entorno(MINI)
    s = e.a_estado((2, 1), llave=True)
    assert s == 9 + 7
    assert e.a_posicion(s) == (2, 1) and e.tiene_llave(s)
    assert not e.tiene_llave(e.a_estado((2, 1)))


def test_puerta_cerrada_sin_llave_y_abierta_con_ella():
    e = crear_entorno(MINI)
    e.reiniciar()
    e.paso(ABAJO)
    e.paso(ABAJO)                       # (2, 0), sin llave
    s, *_ = e.paso(DERECHA)             # la puerta no deja pasar
    assert e.a_posicion(s) == (2, 0)
    s2, _, _ = e.transicion(e.a_estado((2, 0), llave=True), DERECHA)
    assert e.a_posicion(s2) == (2, 1) and e.tiene_llave(s2)


def test_coger_la_llave_cambia_de_capa_y_reiniciar_la_quita():
    e = crear_entorno(MINI)
    e.reiniciar()
    e.paso(DERECHA)
    s, *_ = e.paso(DERECHA)             # pisa la K
    assert e.llave and e.tiene_llave(s)
    assert not e.tiene_llave(e.reiniciar()) and not e.llave


def test_mapa_con_llave_mal_formado():
    with pytest.raises(ValueError):
        CuadriculaLlave(["S.K", "..G"])          # falta la puerta
    with pytest.raises(ValueError):
        CuadriculaLlave(["SKK", ".DG"])          # dos llaves


def test_bfs_por_estados_y_alcanzables():
    assert camino_optimo_bfs(crear_entorno(MINI)) == 8
    assert camino_optimo_bfs(crear_entorno("llave")) == 30
    assert camino_optimo_bfs(Cuadricula("pequeno")) == 8   # los mapas de antes no cambian
    e = crear_entorno("llave")
    alcanzables = estados_alcanzables(e)
    meta_sin_llave = e.a_estado((1, 7), llave=False)
    assert meta_sin_llave not in alcanzables               # sin llave no se llega a la meta
    assert e.a_estado((1, 7), llave=True) in alcanzables


def test_programacion_dinamica_resuelve_la_llave():
    e = crear_entorno("llave")
    vi = iteracion_valores(e, gamma=0.95)
    estado = e.reiniciar()
    for _ in range(100):
        estado, _, terminado, _ = e.paso(int(vi["politica"][estado]))
        if terminado:
            break
    assert terminado and e.pasos == 30


def test_q_learning_aprende_la_llave_y_sin_verla_no():
    con = crear_entorno("llave", semilla=0)
    agente = crear_agente("q-learning", con.n_estados, 4, semilla=0)
    entrenar(con, agente, 600)
    r = evaluar(con, agente, 1)
    assert r["tasa_exito"] == 1.0 and r["pasos_medios"] == 30

    sin = SoloPosicion(crear_entorno("llave", semilla=0))
    agente = crear_agente("q-learning", sin.n_estados, 4, semilla=0)
    entrenar(sin, agente, 600)
    assert evaluar(sin, agente, 1)["tasa_exito"] == 0.0


def test_solo_posicion_esconde_la_llave():
    sin = SoloPosicion(crear_entorno(MINI))
    assert sin.n_estados == 9
    sin.reiniciar()
    sin.paso(DERECHA)
    s, *_ = sin.paso(DERECHA)
    assert s == 2 and sin.llave            # el agente ve la casilla 2, el mundo sabe que la lleva
    assert sin.casilla((0, 2)) == "K"      # el resto se delega en el entorno


# --- Double Q-learning -------------------------------------------------------
def test_doble_q_actualiza_solo_una_tabla():
    ag = AgenteDobleQ(3, 2, alfa=0.5, gamma=0.9, semilla=1)
    ag.aprender(0, 1, 10.0, 1, terminado=True)
    cambios = [ag.qa[0, 1], ag.qb[0, 1]]
    assert sorted(cambios) == [0.0, 5.0]
    assert ag.q[0, 1] == pytest.approx(2.5)  # q es la media de las dos


def test_doble_q_una_tabla_elige_y_la_otra_evalua():
    ag = AgenteDobleQ(2, 2, alfa=1.0, gamma=1.0, semilla=0)
    ag.qa[1] = [5.0, 0.0]   # QA cree que la acción 0 es la mejor en s'=1
    ag.qb[1] = [-1.0, 7.0]  # pero QB la valora en -1

    class Fijo:  # "azar" controlado: siempre actualiza QA y no hay empates que romper
        def random(self):
            return 0.0

        def choice(self, candidatos):
            return candidatos[0]

    ag.rng = Fijo()
    ag.aprender(0, 0, 0.0, 1, terminado=False)
    assert ag.qa[0, 0] == pytest.approx(-1.0)  # usa QB[s', argmax QA] = -1, no max = 7
    assert ag.qb[0, 0] == 0.0


def test_doble_q_setter_y_persistencia(tmp_path):
    e = Cuadricula("pequeno")
    ag = crear_agente("doble-q", e.n_estados, 4, semilla=0)
    entrenar(e, ag, 300)
    assert evaluar(e, ag, 1)["tasa_exito"] == 1.0
    ruta = guardar_q(ag, e, tmp_path / "q.json", mapa="pequeno")
    q, datos = cargar_q(ruta, e)
    assert datos["agente"] == "doble-q"
    nuevo = crear_agente("doble-q", e.n_estados, 4)
    nuevo.q = q
    assert np.allclose(nuevo.qa, nuevo.qb) and np.allclose(nuevo.q, q, atol=1e-5)


# --- sesgo de maximización ----------------------------------------------------
def test_entorno_maximizacion():
    e = EntornoMaximizacion(n_acciones=4, semilla=0)
    assert e.reiniciar() == A
    assert e.paso(IZQ_AB) == (B, 0.0, False, False)
    s, r, fin, _ = e.paso(3)
    assert s == FIN and fin and isinstance(r, float)
    e.reiniciar()
    assert e.paso(2) == (FIN, 0.0, True, False)   # en A cualquier otra acción es "derecha"
    recompensas = []
    for _ in range(3000):  # en B la recompensa media es -0.1
        e.reiniciar()
        e.paso(IZQ_AB)
        recompensas.append(e.paso(1)[1])
    assert np.mean(recompensas) == pytest.approx(-0.1, abs=0.06)


def test_doble_q_va_menos_a_la_izquierda_que_q_learning():
    curvas, optimo = experimento_maximizacion(["q-learning", "doble-q"], repeticiones=60,
                                              episodios=100)
    assert optimo == pytest.approx(0.1 / 8)
    assert curvas["q-learning"].max() > 0.5
    assert curvas["doble-q"].max() < curvas["q-learning"].max() - 0.2
    assert curvas["doble-q"][:50].mean() < curvas["q-learning"][:50].mean()


def test_sesgo_en_mapa_resbaladizo():
    v_opt, res = sesgo("pequeno", ["q-learning", "doble-q"], [0, 1], 150, resbalar=0.2)
    assert v_opt == pytest.approx(5.01, abs=0.01)
    assert res["q-learning"].shape == (2, len(COLUMNAS_SESGO))
    # V(salida) = V*(salida) + sesgo
    assert np.allclose(res["doble-q"][:, 0] - v_opt, res["doble-q"][:, 1])


# --- demo web ------------------------------------------------------------------
@pytest.mark.parametrize("filas, mensaje", [
    ([], "lista"),
    (["S.", "G"], "ancho"),
    (["S.X", "..G"], "no válidos"),
    (["...", "..G"], "salida"),
    (["S..", "..."], "meta"),
    (["S.K", "..G"], "puerta"),
    (["S" + "." * 15, "G" * 16], "15"),
])
def test_validar_filas_rechaza_mapas_malos(filas, mensaje):
    with pytest.raises(servidor.ErrorPeticion, match=mensaje):
        servidor.validar_filas(filas)


def test_entrenar_peticion_mapa_normal():
    r = servidor.entrenar_peticion({"filas": ["S..", ".#.", "..G"], "episodios": 200})
    assert r["exito"] and r["pasos"] == r["camino_bfs"] == 4
    assert not r["con_llave"] and len(r["capas"]) == 1
    assert len(r["capas"][0]["valores"]) == 9
    assert r["capas"][0]["valores"][4] is None          # el muro no tiene valor
    assert r["recorrido"][0] == {"f": 0, "c": 0, "llave": False, "accion": None, "recompensa": 0.0}
    assert r["recorrido"][-1]["recompensa"] == 20.0


def test_entrenar_peticion_con_llave_y_sin_verla():
    r = servidor.entrenar_peticion({"filas": MINI, "episodios": 300, "agente": "doble-q"})
    assert r["con_llave"] and len(r["capas"]) == 2 and r["exito"] and r["pasos"] == 8
    assert any(p["llave"] for p in r["recorrido"])
    r = servidor.entrenar_peticion({"filas": MINI, "episodios": 300, "solo_posicion": True})
    assert r["solo_posicion"] and r["capas"][0]["politica"] == r["capas"][1]["politica"]


@pytest.mark.parametrize("datos", [
    {"agente": "otro"}, {"episodios": 0}, {"episodios": 999999}, {"alfa": "mucho"},
    {"gamma": 1.5},
])
def test_entrenar_peticion_parametros_malos(datos):
    with pytest.raises(servidor.ErrorPeticion):
        servidor.entrenar_peticion(dict({"filas": ["S.G"]}, **datos))


@pytest.fixture
def url_servidor():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), servidor.Manejador)
    srv.log_message = lambda *a: None
    servidor.Manejador.log_message = lambda *a: None
    hilo = threading.Thread(target=srv.serve_forever, daemon=True)
    hilo.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()
    srv.server_close()


def _post(url, cuerpo):
    peticion = urllib.request.Request(url, data=cuerpo, method="POST",
                                      headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(peticion) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read())


def test_servidor_http(url_servidor):
    with urllib.request.urlopen(url_servidor + "/") as resp:
        assert b"<canvas" in resp.read()
    with urllib.request.urlopen(url_servidor + "/api/mapas") as resp:
        mapas = json.loads(resp.read())
    assert "llave" in mapas and mapas["llave"]["filas"][0].startswith("S")
    codigo, datos = _post(url_servidor + "/api/entrenar",
                          json.dumps({"filas": ["S.G"], "episodios": 50}).encode())
    assert codigo == 200 and datos["exito"]
    codigo, datos = _post(url_servidor + "/api/entrenar", b"{no es json")
    assert codigo == 400 and "JSON" in datos["error"]
    codigo, datos = _post(url_servidor + "/api/entrenar", json.dumps({"filas": ["..G"]}).encode())
    assert codigo == 400 and "salida" in datos["error"]
    codigo, _ = _post(url_servidor + "/api/otra", b"{}")
    assert codigo == 404


# --- CLI ----------------------------------------------------------------------
def test_cli_entrenar_llave(capsys):
    main(["entrenar", "--mapa", "llave", "--episodios", "400"])
    salida = capsys.readouterr().out
    assert "[sin la llave]" in salida and "[con la llave]" in salida
    assert "Camino más corto posible (BFS): 30 pasos" in salida


def test_cli_solo_posicion(capsys):
    main(["entrenar", "--mapa", "llave", "--episodios", "200", "--solo-posicion"])
    assert "solo ve la casilla" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        main(["entrenar", "--mapa", "pequeno", "--solo-posicion"])


def test_cli_sesgo(capsys):
    main(["sesgo", "--repeticiones", "20", "--episodios-ab", "50", "--semillas", "2",
          "--episodios", "100"])
    salida = capsys.readouterr().out
    assert "doble-q" in salida and "V*(salida) = 5.01" in salida


def test_cli_optimo_llave(capsys):
    main(["optimo", "--mapa", "llave", "--episodios", "300", "--agente", "doble-q"])
    salida = capsys.readouterr().out
    assert "llegan a la misma solución" in salida and "[con la llave]" in salida


def test_jugar_con_llave(capsys):
    main(["jugar", "--mapa", "llave", "--episodios", "400", "--retardo", "0"])
    assert "¡Meta! 30 pasos" in capsys.readouterr().out
