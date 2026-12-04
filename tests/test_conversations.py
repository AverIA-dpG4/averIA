"""Test conversation persistence, history and feedback."""

import sqlite3
from contextlib import closing

import pytest

from src.database.conversations import (
    create_conversation,
    get_admin_history,
    get_history,
    get_visible_conversation,
    list_all_conversations,
    list_conversations,
    rate_response,
    save_assistant_response,
    save_user_message,
    update_conversation,
)
from src.database.db import connect, initialize_database
from src.database.users import create_user

SOURCES = [
    {"chunk_id": "HTM240-MAN-001::4", "doc_code": "HTM240-MAN-001", "page_start": 4, "score": 0.91},
    {"chunk_id": "HTM240-CAT-001::CMP-08", "doc_code": "HTM240-CAT-001"},
]


@pytest.fixture
def path(tmp_path):
    path = initialize_database(tmp_path / "averia.db")
    create_user("ana@taller.es", "Ana", "secreta123", path=path)
    create_user("luis@taller.es", "Luis", "secreta456", role="admin", path=path)
    create_user("eva@taller.es", "Eva", "secreta789", path=path)
    return path


def test_history_keeps_reply_and_its_sources(path):
    chat = create_conversation(1, vehicle_version="V2.0", path=path)
    question = save_user_message(chat, 1, "¿A qué temperatura abre el termostato?", path=path)
    reply = save_assistant_response(
        chat, 1, question["id"], "A 92 °C ± 2 °C.", sources=SOURCES, model="llm", latency_ms=1840, path=path,
    )

    first, second = get_history(chat, user_id=1, path=path)
    assert first["sender"] == "user" and "sources" not in first
    assert second["id"] == reply["id"] and second["latency_ms"] == 1840
    assert second["reply_to_message_id"] == first["id"]
    assert [source["doc_code"] for source in second["sources"]] == ["HTM240-MAN-001", "HTM240-CAT-001"]
    assert second["sources"][1] == {
        **SOURCES[1], "document_version": None, "page_start": None, "page_end": None, "excerpt": None, "score": None, "position": 2,
    }
    assert get_history(chat, user_id=3, path=path) is None


def test_failed_reply_is_saved_without_sources(path):
    chat = create_conversation(1, path=path)
    question = save_user_message(chat, 1, "¿Qué ocurre?", path=path)
    save_assistant_response(
        chat, 1, question["id"], "", model="llm", latency_ms=30000, error="provider_timeout", path=path,
    )
    _, reply = get_history(chat, user_id=1, path=path)
    assert reply["sources"] == []
    assert reply["error"] == "provider_timeout"


def test_failed_source_insert_rolls_back_the_reply_and_keeps_the_question(path):
    chat = create_conversation(1, path=path)
    question = save_user_message(chat, 1, "¿Qué ocurre?", path=path)
    with pytest.raises(KeyError):
        save_assistant_response(chat, 1, question["id"], "Texto", sources=[{"chunk_id": "c1"}], path=path)
    assert get_history(chat, user_id=1, path=path) == [question]


def test_lists_only_visible_chats_for_the_owner_and_sorts_by_activity(path):
    older = create_conversation(1, title="antiguo", path=path)
    newer = create_conversation(1, title="reciente", path=path)
    archived = create_conversation(1, path=path)
    deleted = create_conversation(1, path=path)
    create_conversation(2, title="de Luis", path=path)
    update_conversation(archived, 1, is_archived=True, path=path)
    update_conversation(deleted, 1, is_deleted=True, path=path)
    with closing(connect(path)) as db, db:
        db.executemany(
            "UPDATE conversations SET last_activity_at = ? WHERE id = ?",
            [("2000-01-01T00:00:00Z", older), ("2000-06-01T00:00:00Z", newer)],
        )
    assert [chat["title"] for chat in list_conversations(1, path=path)] == ["reciente", "antiguo"]

    save_user_message(older, 1, "Nueva pregunta", path=path)
    assert [chat["title"] for chat in list_conversations(1, path=path)] == ["antiguo", "reciente"]


def test_soft_delete_hides_the_chat_and_keeps_messages_for_audit(path):
    chat = create_conversation(1, path=path)
    save_user_message(chat, 1, "Hola", path=path)
    update_conversation(chat, 1, is_deleted=True, path=path)
    assert list_conversations(1, path=path) == []
    assert get_history(chat, user_id=1, path=path) is None
    assert len(get_admin_history(chat, admin_id=2, path=path)) == 1


def test_admin_lists_all_conversations_including_deleted_chats(path):
    visible = create_conversation(1, title="de Ana", path=path)
    deleted = create_conversation(1, title="borrada", path=path)
    create_conversation(2, title="de Luis", path=path)
    save_user_message(deleted, 1, "Pregunta antes de borrar", path=path)
    update_conversation(deleted, 1, is_deleted=True, path=path)

    chats = {chat["title"]: chat for chat in list_all_conversations(2, path=path)}
    assert set(chats) == {"de Ana", "borrada", "de Luis"}
    assert chats["borrada"]["is_deleted"] == 1 and chats["de Luis"]["email"] == "luis@taller.es"
    assert get_admin_history(deleted, admin_id=2, path=path)[0]["content"] == "Pregunta antes de borrar"
    assert list_all_conversations(1, path=path) is None
    assert [chat["id"] for chat in list_conversations(1, path=path)] == [visible]


def test_vehicle_version_can_be_omitted_and_rejects_unknown_values(path):
    known = create_conversation(1, vehicle_version="V2.0", path=path)
    unspecified = create_conversation(1, path=path)
    assert get_visible_conversation(known, 1, path=path)["vehicle_version"] == "V2.0"
    versions = {chat["id"]: chat["vehicle_version"] for chat in list_conversations(1, path=path)}
    assert versions == {known: "V2.0", unspecified: None}
    with pytest.raises(sqlite3.IntegrityError):
        create_conversation(1, vehicle_version="V3.0", path=path)


def test_feedback_can_be_updated(path):
    chat = create_conversation(1, path=path)
    question = save_user_message(chat, 1, "Hola", path=path)
    reply = save_assistant_response(chat, 1, question["id"], "Respuesta", sources=SOURCES, path=path)
    assert not rate_response(reply["id"], 3, True, path=path)
    assert rate_response(reply["id"], 1, True, path=path)
    assert rate_response(reply["id"], 1, False, comment="Versión antigua", path=path)
    with closing(connect(path)) as db:
        assert [tuple(row) for row in db.execute("SELECT is_useful, comment FROM feedback")] == [(0, "Versión antigua")]


def test_cannot_rate_a_user_message(path):
    chat = create_conversation(1, path=path)
    question = save_user_message(chat, 1, "Hola", path=path)
    assert not rate_response(question["id"], 1, True, path=path)


def test_cannot_create_a_conversation_for_an_unknown_user(path):
    with pytest.raises(sqlite3.IntegrityError):
        create_conversation(99, path=path)
