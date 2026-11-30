"""Tests de cuentas y sesiones."""
from datetime import timedelta

import pytest

from src.database.db import connect, initialize_database
from src.database.users import revoke_session, create_user, start_session, get_user_from_session_token


@pytest.fixture
def ruta(tmp_path):
    ruta = initialize_database(tmp_path / "averia.db")
    create_user("ana@taller.es", "Ana", "secreta123", path=ruta)
    return ruta


def test_la_contrasena_no_se_guarda_en_claro(ruta):
    with connect(ruta) as db:
        guardado = db.execute("SELECT password_hash FROM users").fetchone()[0]
    assert "secreta123" not in guardado and guardado.startswith("$argon2")


def test_email_repetido_aunque_cambien_mayusculas(ruta):
    with pytest.raises(ValueError):
        create_user("ANA@taller.es", "Otra Ana", "otra-clave-valida", path=ruta)


def test_contrasena_vacia(ruta):
    with pytest.raises(ValueError):
        create_user("luis@taller.es", "Luis", "", path=ruta)


def test_login_correcto_devuelve_token_del_usuario(ruta):
    token = start_session("Ana@Taller.es", "secreta123", path=ruta)
    assert get_user_from_session_token(token, path=ruta) == {"id": 1, "email": "ana@taller.es", "name": "Ana", "role": "technician"}
    with connect(ruta) as db:
        assert db.execute("SELECT token_hash FROM sessions").fetchone()[0] != token


def test_login_incorrecto(ruta):
    assert start_session("ana@taller.es", "mala", path=ruta) is None
    assert start_session("nadie@taller.es", "secreta123", path=ruta) is None


def test_token_desconocido(ruta):
    assert get_user_from_session_token("inventado", path=ruta) is None


def test_revoke_session_invalida_el_token(ruta):
    token = start_session("ana@taller.es", "secreta123", path=ruta)
    otro = start_session("ana@taller.es", "secreta123", path=ruta)
    revoke_session(token, path=ruta)
    assert get_user_from_session_token(token, path=ruta) is None
    assert get_user_from_session_token(otro, path=ruta) is not None  # las demás sesiones siguen abiertas


def test_sesion_caducada(ruta):
    token = start_session("ana@taller.es", "secreta123", duration=timedelta(seconds=-1), path=ruta)
    assert get_user_from_session_token(token, path=ruta) is None


def test_usuario_desactivado_no_entra(ruta):
    token = start_session("ana@taller.es", "secreta123", path=ruta)
    with connect(ruta) as db:
        db.execute("UPDATE users SET is_active = 0")
    assert get_user_from_session_token(token, path=ruta) is None
    assert start_session("ana@taller.es", "secreta123", path=ruta) is None
