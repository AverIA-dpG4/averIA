"""Test SQLite schema creation and constraints."""

import sqlite3
from contextlib import closing

import pytest

from src.config import PROJECT_ROOT
from src.database.db import connect, get_default_db_path, initialize_database

TABLES = {"users", "sessions", "conversations", "messages", "sources", "feedback"}


@pytest.fixture
def database(tmp_path):
    path = initialize_database(tmp_path / "averia.db")
    with closing(connect(path)) as connection, connection:
        connection.execute("INSERT INTO users (email, name, password_hash) VALUES ('a@b.es', 'Ana', 'x')")
        connection.execute("INSERT INTO conversations (user_id, vehicle_version) VALUES (1, 'V2.0')")
        connection.execute(
            "INSERT INTO messages (conversation_id, sender, content) VALUES (1, 'user', '¿HTM-0142?')"
        )
        connection.execute(
            "INSERT INTO messages (conversation_id, sender, content, reply_to_message_id, model, latency_ms, created_at) "
            "VALUES (1, 'assistant', 'Respuesta', 1, 'llm', 120, '2030-01-01T00:00:00Z')"
        )
        yield connection


def test_initialize_database_is_idempotent(tmp_path):
    path = initialize_database(tmp_path / "averia.db")
    initialize_database(path)
    with closing(connect(path)) as connection:
        tables = {row["name"] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert TABLES <= tables


def test_foreign_keys_are_enforced(database):
    with pytest.raises(sqlite3.IntegrityError):
        database.execute("INSERT INTO conversations (user_id) VALUES (99)")


def test_deleting_conversation_cascades_to_messages_sources_and_feedback(database):
    database.execute(
        "INSERT INTO sources (message_id, chunk_id, doc_code, page_start, position) "
        "VALUES (2, 'c1', 'HTM240-DTC-001', 3, 1)"
    )
    database.execute("INSERT INTO feedback (message_id, is_useful) VALUES (2, 1)")
    database.execute("DELETE FROM conversations WHERE id = 1")
    for table in ("messages", "sources", "feedback"):
        assert database.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0


def test_sources_and_feedback_only_attach_to_assistant_messages(database):
    with pytest.raises(sqlite3.IntegrityError):
        database.execute("INSERT INTO sources (message_id, chunk_id, doc_code, position) VALUES (1, 'c1', 'HTM240-DTC-001', 1)")
    with pytest.raises(sqlite3.IntegrityError):
        database.execute("INSERT INTO feedback (message_id, is_useful) VALUES (1, 0)")


def test_rejects_invalid_values(database):
    with pytest.raises(sqlite3.IntegrityError):
        database.execute("INSERT INTO conversations (user_id, vehicle_version) VALUES (1, 'V3.0')")
    with pytest.raises(sqlite3.IntegrityError):
        database.execute("INSERT INTO conversations (user_id, is_deleted) VALUES (1, 2)")
    with pytest.raises(sqlite3.IntegrityError):
        database.execute("INSERT INTO users (email, name, password_hash) VALUES ('A@B.es', 'Otra', 'y')")
    with pytest.raises(sqlite3.IntegrityError):
        database.execute("INSERT INTO messages (conversation_id, sender, content, model) VALUES (1, 'user', 'x', 'llm')")


def test_new_message_updates_conversation_activity(database):
    assert database.execute("SELECT last_activity_at FROM conversations").fetchone()[0] == "2030-01-01T00:00:00Z"


def test_default_database_path_is_independent_of_working_directory(tmp_path, monkeypatch):
    monkeypatch.delenv("AVERIA_DB", raising=False)
    monkeypatch.chdir(tmp_path)
    assert get_default_db_path() == PROJECT_ROOT / "data" / "app" / "averia.db"
    assert (PROJECT_ROOT / "src" / "database" / "db.py").exists()


def test_database_path_can_be_configured_through_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("AVERIA_DB", str(tmp_path / "server.db"))
    assert get_default_db_path() == tmp_path / "server.db"


def test_schema_upgrade_preserves_earlier_messages(tmp_path):
    from src.database.db import SCHEMA_PATH

    path = tmp_path / "legacy.db"
    old_schema = "\n".join(
        line for line in SCHEMA_PATH.read_text(encoding="utf-8").splitlines()
        if not line.strip().startswith(("status              TEXT", "document_version TEXT"))
    )
    with connect(path) as connection:
        connection.executescript(old_schema)
        connection.execute("INSERT INTO users (id, name, email, password_hash) VALUES (1, 'Ana', 'ana@example.com', 'old')")
        connection.execute("INSERT INTO conversations (id, user_id) VALUES (1, 1)")
        connection.execute("INSERT INTO messages (conversation_id, sender, content) VALUES (1, 'user', 'V1.0')")

    initialize_database(path)
    initialize_database(path)
    with connect(path) as connection:
        row = connection.execute("SELECT content, status FROM messages").fetchone()
        assert tuple(row) == ("V1.0", None)
