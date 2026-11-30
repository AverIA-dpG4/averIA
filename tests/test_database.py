"""Tests del esquema SQLite de la aplicación."""
import sqlite3

import pytest

from src.config import PROJECT_ROOT
from src.database.db import connect, initialize_database, get_default_db_path

TABLAS = {"users", "sessions", "conversations", "messages", "sources", "feedback"}


@pytest.fixture
def bd(tmp_path):
    ruta = initialize_database(tmp_path / "averia.db")
    with connect(ruta) as conexion:
        conexion.execute("INSERT INTO users (email, name, password_hash) VALUES ('a@b.es', 'Ana', 'x')")
        conexion.execute("INSERT INTO conversations (user_id, vehicle_version) VALUES (1, 'V2.0')")
        conexion.execute("INSERT INTO messages (conversation_id, sender, content) VALUES (1, 'user', '¿HTM-0142?')")
        conexion.execute(
            "INSERT INTO messages (conversation_id, sender, content, model, latency_ms, created_at, reply_to_message_id) "
            "VALUES (1, 'assistant', 'Respuesta', 'llm', 120, '2030-01-01T00:00:00Z', 1)"
        )
    yield conexion
    conexion.close()


def test_crea_todas_las_tablas_y_es_idempotente(tmp_path):
    ruta = initialize_database(tmp_path / "averia.db")
    initialize_database(ruta)
    with connect(ruta) as conexion:
        tablas = {f["name"] for f in conexion.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert TABLAS <= tablas


def test_claves_foraneas_activas(bd):
    with pytest.raises(sqlite3.IntegrityError):
        bd.execute("INSERT INTO conversations (user_id) VALUES (99)")


def test_borrar_conversacion_borra_mensajes_fuentes_y_feedback(bd):
    bd.execute("INSERT INTO sources (message_id, chunk_id, doc_code, page_start, position) VALUES (2, 'c1', 'HTM240-DTC-001', 3, 1)")
    bd.execute("INSERT INTO feedback (message_id, is_useful) VALUES (2, 1)")
    bd.execute("DELETE FROM conversations WHERE id = 1")
    for tabla in ("messages", "sources", "feedback"):
        assert bd.execute(f"SELECT COUNT(*) FROM {tabla}").fetchone()[0] == 0


def test_fuentes_y_feedback_solo_en_respuestas(bd):
    with pytest.raises(sqlite3.IntegrityError):
        bd.execute("INSERT INTO sources (message_id, chunk_id, doc_code, position) VALUES (1, 'c1', 'HTM240-DTC-001', 1)")
    with pytest.raises(sqlite3.IntegrityError):
        bd.execute("INSERT INTO feedback (message_id, is_useful) VALUES (1, 0)")


def test_valores_no_permitidos(bd):
    with pytest.raises(sqlite3.IntegrityError):
        bd.execute("INSERT INTO conversations (user_id, vehicle_version) VALUES (1, 'V3.0')")
    with pytest.raises(sqlite3.IntegrityError):
        bd.execute("INSERT INTO conversations (user_id, is_deleted) VALUES (1, 2)")
    with pytest.raises(sqlite3.IntegrityError):
        bd.execute("INSERT INTO users (email, name, password_hash) VALUES ('A@B.es', 'Otra', 'y')")
    with pytest.raises(sqlite3.IntegrityError):
        bd.execute("INSERT INTO messages (conversation_id, sender, content, model) VALUES (1, 'user', 'x', 'llm')")


def test_nuevo_mensaje_actualiza_la_conversacion(bd):
    assert bd.execute("SELECT last_activity_at FROM conversations").fetchone()[0] == "2030-01-01T00:00:00Z"


def test_ruta_por_defecto_no_depende_de_la_carpeta_actual(tmp_path, monkeypatch):
    monkeypatch.delenv("AVERIA_DB", raising=False)
    monkeypatch.chdir(tmp_path)
    assert get_default_db_path() == PROJECT_ROOT / "data" / "app" / "averia.db"
    assert (PROJECT_ROOT / "src" / "database" / "db.py").exists()


def test_ruta_configurable_con_variable_de_entorno(tmp_path, monkeypatch):
    monkeypatch.setenv("AVERIA_DB", str(tmp_path / "servidor.db"))
    assert get_default_db_path() == tmp_path / "servidor.db"
