"""Tests del esquema SQLite de la aplicación."""
import sqlite3

import pytest

from src.database.db import PROYECTO, conectar, crear, ruta_por_defecto

TABLAS = {"usuario", "sesion", "conversacion", "mensaje", "fuente", "feedback"}


@pytest.fixture
def bd(tmp_path):
    ruta = crear(tmp_path / "averia.db")
    with conectar(ruta) as conexion:
        conexion.execute("INSERT INTO usuario (email, nombre, password_hash) VALUES ('a@b.es', 'Ana', 'x')")
        conexion.execute("INSERT INTO conversacion (usuario_id, version_sistema) VALUES (1, 'V2.0')")
        conexion.execute("INSERT INTO mensaje (conversacion_id, rol, contenido) VALUES (1, 'usuario', '¿HTM-0142?')")
        conexion.execute(
            "INSERT INTO mensaje (conversacion_id, rol, contenido, modelo, latencia_ms, creado_en) "
            "VALUES (1, 'asistente', 'Respuesta', 'llm', 120, '2030-01-01T00:00:00Z')"
        )
    yield conexion
    conexion.close()


def test_crea_todas_las_tablas_y_es_idempotente(tmp_path):
    ruta = crear(tmp_path / "averia.db")
    crear(ruta)
    with conectar(ruta) as conexion:
        tablas = {f["name"] for f in conexion.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert TABLAS <= tablas


def test_claves_foraneas_activas(bd):
    with pytest.raises(sqlite3.IntegrityError):
        bd.execute("INSERT INTO conversacion (usuario_id) VALUES (99)")


def test_borrar_conversacion_borra_mensajes_fuentes_y_feedback(bd):
    bd.execute("INSERT INTO fuente (mensaje_id, chunk_id, doc_code, pagina, orden) VALUES (2, 'c1', 'HTM240-DTC-001', 3, 1)")
    bd.execute("INSERT INTO feedback (mensaje_id, util) VALUES (2, 1)")
    bd.execute("DELETE FROM conversacion WHERE id = 1")
    for tabla in ("mensaje", "fuente", "feedback"):
        assert bd.execute(f"SELECT COUNT(*) FROM {tabla}").fetchone()[0] == 0


def test_fuentes_y_feedback_solo_en_respuestas(bd):
    with pytest.raises(sqlite3.IntegrityError):
        bd.execute("INSERT INTO fuente (mensaje_id, chunk_id, doc_code, orden) VALUES (1, 'c1', 'HTM240-DTC-001', 1)")
    with pytest.raises(sqlite3.IntegrityError):
        bd.execute("INSERT INTO feedback (mensaje_id, util) VALUES (1, 0)")


def test_valores_no_permitidos(bd):
    with pytest.raises(sqlite3.IntegrityError):
        bd.execute("INSERT INTO conversacion (usuario_id, version_sistema) VALUES (1, 'V3.0')")
    with pytest.raises(sqlite3.IntegrityError):
        bd.execute("INSERT INTO conversacion (usuario_id, borrado) VALUES (1, 2)")
    with pytest.raises(sqlite3.IntegrityError):
        bd.execute("INSERT INTO usuario (email, nombre, password_hash) VALUES ('A@B.es', 'Otra', 'y')")
    with pytest.raises(sqlite3.IntegrityError):
        bd.execute("INSERT INTO mensaje (conversacion_id, rol, contenido, modelo) VALUES (1, 'usuario', 'x', 'llm')")


def test_nuevo_mensaje_actualiza_la_conversacion(bd):
    assert bd.execute("SELECT actualizada_en FROM conversacion").fetchone()[0] == "2030-01-01T00:00:00Z"


def test_ruta_por_defecto_no_depende_de_la_carpeta_actual(tmp_path, monkeypatch):
    monkeypatch.delenv("AVERIA_DB", raising=False)
    monkeypatch.chdir(tmp_path)
    assert ruta_por_defecto() == PROYECTO / "data" / "app" / "averia.db"
    assert (PROYECTO / "src" / "database" / "db.py").exists()


def test_ruta_configurable_con_variable_de_entorno(tmp_path, monkeypatch):
    monkeypatch.setenv("AVERIA_DB", str(tmp_path / "servidor.db"))
    assert ruta_por_defecto() == tmp_path / "servidor.db"
