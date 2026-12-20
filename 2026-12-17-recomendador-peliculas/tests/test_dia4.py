"""Tests del día 4: contenido, híbrido, arranque en frío y demo web."""

import json
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import main
from recomendador.basicos import Sesgos
from recomendador.contenido import Contenido, Hibrido, cargar, rasgos_de_genero
from recomendador.datos import GENEROS, generar_mundo, partir
from recomendador.factorizacion import ALS, entrenar_con_parada
from recomendador.frio import arranque_en_frio, separar
from recomendador.metricas import evaluar
from web.servidor import Demo, crear_servidor


@pytest.fixture(scope="module")
def mundo():
    return generar_mundo()


@pytest.fixture(scope="module")
def G(mundo):
    return rasgos_de_genero(mundo.peliculas)


@pytest.fixture(scope="module")
def particion(mundo):
    return partir(mundo.valoraciones, 0.2, 0)


@pytest.fixture(scope="module")
def hibrido(particion, G):
    return entrenar_con_parada(Hibrido(G), particion[0])[0]


@pytest.fixture(scope="module")
def contenido(particion, G):
    return entrenar_con_parada(Contenido(G), particion[0])[0]


@pytest.fixture(scope="module")
def sin_una(mundo):
    """Las valoraciones como si la película 4 se estrenara hoy."""
    v = mundo.valoraciones
    return v.filtrar(v.peliculas != 4)


# --- Modelos ---

def test_rasgos_de_genero(mundo, G):
    assert np.allclose(np.linalg.norm(G, axis=1), 1)
    for p in mundo.peliculas[:20]:
        assert {GENEROS[g] for g in np.flatnonzero(G[p.id])} == set(p.generos)


def test_el_hibrido_gana_al_resto_en_test(hibrido, contenido, particion):
    train, test = particion
    errores = [evaluar(m, test)["rmse"] for m in
               (hibrido, contenido, entrenar_con_parada(ALS(), train)[0],
                Sesgos().entrenar(train))]
    assert errores[0] < min(errores[1:]) - 0.02
    assert errores[1] < errores[3]


def test_el_objetivo_del_hibrido_nunca_sube(particion, G):
    valores = [Hibrido(G, 5, vueltas=n).entrenar(particion[0]).objetivo() for n in range(1, 9)]
    assert all(b <= a + 1e-6 for a, b in zip(valores, valores[1:]))


def test_sin_pistas_en_los_generos_el_hibrido_es_als(particion):
    """Con todos los géneros a 0 el centro es 0 y debe salir exactamente lo mismo que ALS."""
    train = particion[0]
    ciego = Hibrido(np.zeros((200, 10)), 6, vueltas=5).entrenar(train)
    als = ALS(6, vueltas=5).entrenar(train)
    assert np.allclose(ciego.puntuaciones, als.puntuaciones)


def test_pelicula_sin_notas_usa_solo_sus_generos(sin_una, G):
    modelo = Hibrido(G, vueltas=10).entrenar(sin_una)
    # Tras la última vuelta W cambia un poco más que Q; se compara contra los rasgos finales.
    assert np.allclose(modelo.Q[4], G[4] @ modelo.W[:, 1:], atol=0.05)
    assert np.linalg.norm(modelo.Q[4]) > 0.1
    als = ALS(vueltas=10).entrenar(sin_una)
    assert np.allclose(als.Q[4], 0)  # para ALS es una película sin nada que decir


def test_el_estreno_acierta_a_quien_le_gustara(sin_una, mundo, G):
    """Se compara con la nota real esperada, que conocemos por ser datos inventados."""
    modelo = Hibrido(G, vueltas=10).entrenar(sin_una)
    prevista = modelo.estreno(mundo.peliculas[4].generos)
    real = mundo.esperada[:, 4]
    assert np.corrcoef(prevista, real)[0, 1] > 0.5
    avisados = np.argsort(-prevista)[:50]
    assert real[avisados].mean() > real.mean() + 0.5


def test_estreno_errores_claros(hibrido):
    with pytest.raises(ValueError, match="musical"):
        hibrido.estreno(["drama", "musical"])
    with pytest.raises(ValueError, match="ninguno"):
        hibrido.estreno([])


def test_parametros_no_validos(particion, G):
    with pytest.raises(ValueError, match="fila de géneros"):
        Hibrido(G[:50]).entrenar(particion[0])
    with pytest.raises(ValueError, match="regularización"):
        Hibrido(G, reg_generos=0)


def test_perfil_de_gustos(contenido, mundo):
    notas = {p.id: 5 if p.generos[0] == "fantasia" else 1 for p in mundo.peliculas
             if p.generos in (["fantasia"], ["terror"])}
    perfil = contenido.perfil(notas)
    assert list(perfil) == GENEROS
    assert max(perfil, key=perfil.get) == "fantasia" and min(perfil, key=perfil.get) == "terror"


def test_explicar_nuevo_reparte_la_prediccion(hibrido):
    notas = {4: 5, 14: 5, 8: 1}
    total = hibrido.puntuar_nuevo(notas)[30]
    vistas, W, residuos = hibrido._usuario_nuevo(notas)
    aporta = (np.concatenate([[1.0], hibrido.Q[30]]) @ W) * residuos
    assert total == pytest.approx(hibrido.mu + hibrido.b_pelicula[30] + aporta.sum())
    explicadas = hibrido.explicar_nuevo(notas, 30, 3)
    assert all(a > 0 and notas[i] == nota for i, nota, a in explicadas)


def test_usuario_del_train_y_nuevo_dan_lo_mismo(hibrido):
    vistas = np.flatnonzero(hibrido.M[7])
    notas = {int(i): float(hibrido.R[7, i]) for i in vistas}
    assert np.allclose(hibrido.puntuar_nuevo(notas), hibrido.puntuaciones[7])


@pytest.mark.parametrize("nombre", ["hibrido", "contenido"])
def test_guardar_y_cargar(nombre, request, tmp_path):
    modelo = request.getfixturevalue(nombre)
    copia = cargar(modelo.guardar(tmp_path / "m.npz"))
    assert type(copia) is type(modelo)
    assert copia.recomendar(7, 5) == modelo.recomendar(7, 5)
    assert copia.recomendar_nuevo({4: 5}) == modelo.recomendar_nuevo({4: 5})


# --- Experimento ---

@pytest.mark.parametrize("eje", ["peliculas", "usuarios"])
def test_separar_no_mezcla_train_y_test(mundo, eje):
    v = mundo.valoraciones
    frios = [1, 5, 9]
    resto, conocidas, test = separar(v, eje, frios, reserva=6)
    assert not np.isin(getattr(v, eje)[resto], frios).any()
    assert [len(f) for f in conocidas] == [6, 6, 6]
    todas = np.concatenate([resto, *conocidas, test])
    assert np.array_equal(np.sort(todas), np.arange(len(v)))
    with pytest.raises(ValueError):
        separar(v, "directores", frios)


def test_en_frio_los_generos_ayudan(mundo):
    curvas = arranque_en_frio(mundo, "peliculas", niveles=(0, 20), grupos=2)
    for nombre in ("Contenido", "Híbrido"):
        assert curvas[nombre][0] < curvas["ALS"][0] - 0.04
    assert curvas["Híbrido"][1] < curvas["Híbrido"][0]
    assert curvas["(mejor posible)"][0] == curvas["(mejor posible)"][1]


# --- Demo web ---

@pytest.fixture(scope="module")
def demo(mundo):
    return Demo(mundo)


@pytest.fixture(scope="module")
def url(demo):
    servidor = crear_servidor(demo, 0)  # 0 = cualquier puerto libre
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{servidor.server_port}"
    servidor.shutdown()
    servidor.server_close()


def test_demo_sin_notas_ensena_lo_mas_visto(demo):
    r = demo.recomendar({"notas": {}})
    assert not r["personal"] and r["perfil"] == {}
    assert [x["id"] for x in r["lista"]] == [p["id"] for p in demo.catalogo()[:10]]


@pytest.mark.parametrize("modelo", ["hibrido", "als", "contenido"])
def test_demo_recomienda_y_explica(demo, modelo):
    r = demo.recomendar({"notas": {"4": 5, "8": 1}, "modelo": modelo, "n": 5})
    ids = [x["id"] for x in r["lista"]]
    assert len(ids) == 5 and not {4, 8} & set(ids)
    assert all(set(x["motivos"]) <= {4} for x in r["lista"])  # la 8 no gustó
    assert set(r["perfil"]) == set(GENEROS)


@pytest.mark.parametrize("peticion", [
    [], {"notas": []}, {"notas": {"x": 3}}, {"notas": {"4": 9}}, {"notas": {"4": None}},
    {"notas": {"999": 3}}, {"modelo": "magia"}, {"modelo": ["als"]}, {"n": 0}, {"n": "5"}])
def test_demo_rechaza_peticiones_malas(demo, peticion):
    with pytest.raises(ValueError):
        demo.recomendar(peticion)


def test_servidor_por_http(url):
    with urllib.request.urlopen(url) as r:
        assert "Recomendador" in r.read().decode()
    with urllib.request.urlopen(url + "/api/peliculas") as r:
        assert len(json.load(r)) == 200
    with urllib.request.urlopen(url + "/api/recomendar", b'{"notas": {"4": 5}}') as r:
        assert json.load(r)["personal"]
    for ruta, cuerpo, codigo in (("/nada", None, 404), ("/nada", b"{}", 404),
                                 ("/api/recomendar", b"{roto", 400),
                                 ("/api/recomendar", b" " * 100_001, 400)):
        with pytest.raises(urllib.error.HTTPError) as error:
            urllib.request.urlopen(url + ruta, cuerpo)
        assert error.value.code == codigo


# --- CLI ---

def test_cli_modelos_nuevos(capsys, tmp_path):
    assert main.main(["estreno", "--generos", "fantasia, terror", "--n", "3"]) == 0
    assert capsys.readouterr().out.count("usuario ") == 3
    assert main.main(["estreno", "--generos", "musical"]) == 1
    assert "Opciones" in capsys.readouterr().err
    ruta = str(tmp_path / "h.npz")
    assert main.main(["entrenar", "--modelo", "hibrido", "--salida", ruta]) == 0
    assert main.main(["recomendar", "--usuario", "7", "--cargar", ruta]) == 0
    assert "porque viste" in capsys.readouterr().out
    assert main.main(["nuevo", "--notas", "4:5,8:1", "--modelo", "contenido"]) == 0
