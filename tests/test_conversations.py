"""Tests de conversaciones, mensajes, fuentes y valoraciones."""
import sqlite3

import pytest

from src.database import conversations as chats
from src.database.db import connect, initialize_database
from src.database.users import create_user

SOURCES = [
    {"chunk_id": "HTM240-MAN-001::4", "doc_code": "HTM240-MAN-001", "page_start": 4, "score": 0.91},
    {"chunk_id": "HTM240-CAT-001::CMP-08", "doc_code": "HTM240-CAT-001"},
]


@pytest.fixture
def path(tmp_path):
    path = initialize_database(tmp_path / "averia.db")
    create_user("ana@taller.es", "Ana", "clave-prueba", path=path)
    create_user("luis@taller.es", "Luis", "clave-prueba", path=path)
    create_user("admin@taller.es", "Admin", "clave-prueba", role="admin", path=path)
    return path


def test_historial_con_fuentes(path):
    chat = chats.create_conversation(1, vehicle_version="V2.0", path=path)
    question = chats.save_user_message(chat, 1, "¿A qué temperatura abre?", path=path)
    reply = chats.save_assistant_response(
        chat, 1, question["id"], "A 92 °C ± 2 °C.", sources=SOURCES, model="llm",
        latency_ms=1840, path=path,
    )
    question, answer = chats.get_history(chat, user_id=1, path=path)
    assert question["sender"] == "user"
    assert answer["id"] == reply["id"] and answer["latency_ms"] == 1840
    assert answer["reply_to_message_id"] == question["id"]
    assert [source["doc_code"] for source in answer["sources"]] == [
        "HTM240-MAN-001", "HTM240-CAT-001",
    ]
    assert answer["sources"][1]["page_start"] is None
    assert chats.get_history(chat, user_id=2, path=path) is None


def test_respuesta_con_error_y_sin_fuentes(path):
    chat = chats.create_conversation(1, path=path)
    question = chats.save_user_message(chat, 1, "Consulta", path=path)
    chats.save_assistant_response(chat, 1, question["id"], "", error="TimeoutError", path=path)
    answer = chats.get_history(chat, user_id=1, path=path)[1]
    assert answer["sources"] == []
    assert answer["error"] == "TimeoutError"


def test_si_falla_una_fuente_no_se_guarda_la_respuesta(path):
    chat = chats.create_conversation(1, path=path)
    question = chats.save_user_message(chat, 1, "Consulta", path=path)
    with pytest.raises(KeyError):
        chats.save_assistant_response(
            chat, 1, question["id"], "texto", sources=[{"chunk_id": "c1"}], path=path,
        )
    assert [item["id"] for item in chats.get_history(chat, user_id=1, path=path)] == [question["id"]]


def test_lista_solo_los_chats_visibles_del_usuario_por_actividad(path):
    old = chats.create_conversation(1, title="antiguo", path=path)
    recent = chats.create_conversation(1, title="reciente", path=path)
    archive = chats.create_conversation(1, path=path)
    deleted = chats.create_conversation(1, path=path)
    chats.create_conversation(2, title="de Luis", path=path)
    chats.update_conversation(archive, 1, is_archived=True, path=path)
    chats.update_conversation(deleted, 1, is_deleted=True, path=path)
    with connect(path) as db:
        db.execute("UPDATE conversations SET last_activity_at = '2020-01-01T00:00:00Z' WHERE id = ?", (old,))
        db.execute("UPDATE conversations SET last_activity_at = '2020-06-01T00:00:00Z' WHERE id = ?", (recent,))
    assert [c["title"] for c in chats.list_conversations(1, path=path)] == ["reciente", "antiguo"]
    chats.save_user_message(old, 1, "nueva pregunta", path=path)
    assert [c["title"] for c in chats.list_conversations(1, path=path)] == ["antiguo", "reciente"]


def test_borrado_logico_y_auditoria(path):
    chat = chats.create_conversation(1, title="borrada", path=path)
    chats.save_user_message(chat, 1, "antes de borrar", path=path)
    chats.update_conversation(chat, 1, is_deleted=True, path=path)
    assert chats.list_conversations(1, path=path) == []
    assert chats.get_history(chat, user_id=1, path=path) is None
    assert chats.list_all_conversations(2, path=path) is None
    assert chats.list_all_conversations(3, path=path)[0]["is_deleted"] == 1
    assert chats.get_admin_history(chat, admin_id=3, path=path)[0]["content"] == "antes de borrar"


def test_validar_version_y_usuario(path):
    chat = chats.create_conversation(1, vehicle_version="V2.0", path=path)
    assert chats.get_visible_conversation(chat, 1, path=path)["vehicle_version"] == "V2.0"
    with pytest.raises(sqlite3.IntegrityError):
        chats.create_conversation(1, vehicle_version="V3.0", path=path)
    with pytest.raises(sqlite3.IntegrityError):
        chats.create_conversation(99, path=path)


def test_valorar_y_cambiar_valoracion(path):
    chat = chats.create_conversation(1, path=path)
    question = chats.save_user_message(chat, 1, "hola", path=path)
    reply = chats.save_assistant_response(chat, 1, question["id"], "respuesta", path=path)
    assert not chats.rate_response(question["id"], 1, True, path=path)
    assert not chats.rate_response(reply["id"], 2, True, path=path)
    assert chats.rate_response(reply["id"], 1, True, path=path)
    assert chats.rate_response(reply["id"], 1, False, comment="versión antigua", path=path)
    with connect(path) as db:
        assert [tuple(row) for row in db.execute("SELECT is_useful, comment FROM feedback")] == [
            (0, "versión antigua"),
        ]
