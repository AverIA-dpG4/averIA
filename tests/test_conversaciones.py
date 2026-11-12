"""Tests de conversaciones, mensajes, fuentes y valoraciones."""
import sqlite3

import pytest

from src.database.conversaciones import (
    archivar_conversacion, borrar_conversacion, crear_conversacion, guardar_pregunta,
    guardar_respuesta, historial, listar_conversaciones, listar_todas_las_conversaciones, valorar_respuesta,
)
from src.database.db import conectar, crear
from src.database.usuario import crear_usuario

FUENTES = [
    {"chunk_id": "HTM240-MAN-001::4", "doc_code": "HTM240-MAN-001", "pagina": 4, "score": 0.91},
    {"chunk_id": "HTM240-CAT-001::CMP-08", "doc_code": "HTM240-CAT-001"},
]


@pytest.fixture
def ruta(tmp_path):
    ruta = crear(tmp_path / "averia.db")
    crear_usuario("ana@taller.es", "Ana", "x", ruta=ruta)
    crear_usuario("luis@taller.es", "Luis", "x", ruta=ruta)
    return ruta


def test_pregunta_y_respuesta_con_fuentes_en_el_historial(ruta):
    chat = crear_conversacion(1, "V2.0", ruta=ruta)
    guardar_pregunta(chat, "¿A qué temperatura abre el termostato?", ruta=ruta)
    respuesta = guardar_respuesta(chat, "A 92 °C ± 2 °C.", FUENTES, "llm", 1840, ruta=ruta)

    pregunta, contestacion = historial(chat, ruta=ruta)
    assert pregunta["rol"] == "usuario" and "fuentes" not in pregunta
    assert contestacion["id"] == respuesta and contestacion["latencia_ms"] == 1840
    assert [f["doc_code"] for f in contestacion["fuentes"]] == ["HTM240-MAN-001", "HTM240-CAT-001"]
    assert contestacion["fuentes"][1] == {"chunk_id": "HTM240-CAT-001::CMP-08", "doc_code": "HTM240-CAT-001", "pagina": None, "score": None}


def test_respuesta_con_error_y_sin_fuentes(ruta):
    chat = crear_conversacion(1, ruta=ruta)
    guardar_respuesta(chat, "", [], "llm", 30000, error="TimeoutError", ruta=ruta)
    assert historial(chat, ruta=ruta)[0]["fuentes"] == []
    assert historial(chat, ruta=ruta)[0]["error"] == "TimeoutError"


def test_si_falla_una_fuente_no_se_guarda_la_respuesta(ruta):
    chat = crear_conversacion(1, ruta=ruta)
    with pytest.raises(KeyError):
        guardar_respuesta(chat, "texto", [{"chunk_id": "c1"}], "llm", 10, ruta=ruta)  # falta doc_code
    assert historial(chat, ruta=ruta) == []


def test_lista_solo_los_chats_visibles_del_usuario_por_actividad(ruta):
    antiguo = crear_conversacion(1, titulo="antiguo", ruta=ruta)
    reciente = crear_conversacion(1, titulo="reciente", ruta=ruta)
    archivado = crear_conversacion(1, ruta=ruta)
    borrado = crear_conversacion(1, ruta=ruta)
    crear_conversacion(2, titulo="de Luis", ruta=ruta)
    archivar_conversacion(archivado, ruta=ruta)
    borrar_conversacion(borrado, ruta=ruta)
    with conectar(ruta) as db:
        db.execute("UPDATE conversacion SET actualizada_en = '2026-01-01T00:00:00Z' WHERE id = ?", (antiguo,))
        db.execute("UPDATE conversacion SET actualizada_en = '2026-06-01T00:00:00Z' WHERE id = ?", (reciente,))
    assert [c["titulo"] for c in listar_conversaciones(1, ruta=ruta)] == ["reciente", "antiguo"]

    guardar_pregunta(antiguo, "nueva pregunta", ruta=ruta)  # el trigger lo sube arriba
    assert [c["titulo"] for c in listar_conversaciones(1, ruta=ruta)] == ["antiguo", "reciente"]


def test_borrar_conserva_los_mensajes(ruta):
    chat = crear_conversacion(1, ruta=ruta)
    guardar_pregunta(chat, "hola", ruta=ruta)
    borrar_conversacion(chat, ruta=ruta)
    assert listar_conversaciones(1, ruta=ruta) == []
    assert len(historial(chat, ruta=ruta)) == 1


def test_el_administrador_ve_todas_incluidas_borradas(ruta):
    de_ana = crear_conversacion(1, titulo="de Ana", ruta=ruta)
    borrada = crear_conversacion(1, titulo="borrada", ruta=ruta)
    crear_conversacion(2, titulo="de Luis", ruta=ruta)
    borrar_conversacion(borrada, ruta=ruta)
    guardar_pregunta(borrada, "pregunta antes de borrar", ruta=ruta)

    todas = {c["titulo"]: c for c in listar_todas_las_conversaciones(ruta=ruta)}
    assert set(todas) == {"de Ana", "borrada", "de Luis"}
    assert todas["borrada"]["borrado"] == 1 and todas["de Luis"]["email"] == "luis@taller.es"
    assert historial(borrada, ruta=ruta)[0]["contenido"] == "pregunta antes de borrar"
    assert [c["id"] for c in listar_conversaciones(1, ruta=ruta)] == [de_ana]


def test_subsistema_de_la_conversacion(ruta):
    chat = crear_conversacion(1, "V2.0", subsistema="CIR-02", ruta=ruta)
    assert listar_conversaciones(1, ruta=ruta)[0]["subsistema"] == "CIR-02"
    assert listar_todas_las_conversaciones(ruta=ruta)[0]["id"] == chat
    crear_conversacion(1, ruta=ruta)  # sin subsistema: se busca en todos
    with pytest.raises(sqlite3.IntegrityError):
        crear_conversacion(1, subsistema="CIR-09", ruta=ruta)


def test_valorar_y_cambiar_valoracion(ruta):
    chat = crear_conversacion(1, ruta=ruta)
    respuesta = guardar_respuesta(chat, "r", FUENTES, "llm", 5, ruta=ruta)
    valorar_respuesta(respuesta, True, ruta=ruta)
    valorar_respuesta(respuesta, False, "versión antigua", ruta=ruta)
    with conectar(ruta) as db:
        assert [tuple(f) for f in db.execute("SELECT util, comentario FROM feedback")] == [(0, "versión antigua")]


def test_no_se_valora_una_pregunta(ruta):
    chat = crear_conversacion(1, ruta=ruta)
    pregunta = guardar_pregunta(chat, "hola", ruta=ruta)
    with pytest.raises(sqlite3.IntegrityError):
        valorar_respuesta(pregunta, True, ruta=ruta)


def test_conversacion_de_usuario_inexistente(ruta):
    with pytest.raises(sqlite3.IntegrityError):
        crear_conversacion(99, ruta=ruta)
