"""Tests de cuentas y sesiones."""
from datetime import timedelta

import pytest

from src.database.db import conectar, crear
from src.database.usuario import cerrar_sesion, crear_usuario, iniciar_sesion, usuario_de_token


@pytest.fixture
def ruta(tmp_path):
    ruta = crear(tmp_path / "averia.db")
    crear_usuario("ana@taller.es", "Ana", "secreta123", ruta=ruta)
    return ruta


def test_la_contrasena_no_se_guarda_en_claro(ruta):
    with conectar(ruta) as db:
        guardado = db.execute("SELECT password_hash FROM usuario").fetchone()[0]
    assert "secreta123" not in guardado and guardado.startswith("scrypt$")


def test_email_repetido_aunque_cambien_mayusculas(ruta):
    with pytest.raises(ValueError):
        crear_usuario("ANA@taller.es", "Otra Ana", "otra", ruta=ruta)


def test_contrasena_vacia(ruta):
    with pytest.raises(ValueError):
        crear_usuario("luis@taller.es", "Luis", "", ruta=ruta)


def test_login_correcto_devuelve_token_del_usuario(ruta):
    token = iniciar_sesion("Ana@Taller.es", "secreta123", ruta=ruta)
    assert usuario_de_token(token, ruta=ruta) == {"id": 1, "email": "ana@taller.es", "nombre": "Ana", "rol": "tecnico"}
    with conectar(ruta) as db:
        assert db.execute("SELECT ultimo_acceso FROM usuario").fetchone()[0] is not None
        assert db.execute("SELECT token_hash FROM sesion").fetchone()[0] != token


def test_login_incorrecto(ruta):
    assert iniciar_sesion("ana@taller.es", "mala", ruta=ruta) is None
    assert iniciar_sesion("nadie@taller.es", "secreta123", ruta=ruta) is None


def test_token_desconocido(ruta):
    assert usuario_de_token("inventado", ruta=ruta) is None


def test_cerrar_sesion_invalida_el_token(ruta):
    token = iniciar_sesion("ana@taller.es", "secreta123", ruta=ruta)
    otro = iniciar_sesion("ana@taller.es", "secreta123", ruta=ruta)
    cerrar_sesion(token, ruta=ruta)
    assert usuario_de_token(token, ruta=ruta) is None
    assert usuario_de_token(otro, ruta=ruta) is not None  # las demás sesiones siguen abiertas


def test_sesion_caducada(ruta):
    token = iniciar_sesion("ana@taller.es", "secreta123", duracion=timedelta(seconds=-1), ruta=ruta)
    assert usuario_de_token(token, ruta=ruta) is None


def test_usuario_desactivado_no_entra(ruta):
    token = iniciar_sesion("ana@taller.es", "secreta123", ruta=ruta)
    with conectar(ruta) as db:
        db.execute("UPDATE usuario SET activo = 0")
    assert usuario_de_token(token, ruta=ruta) is None
    assert iniciar_sesion("ana@taller.es", "secreta123", ruta=ruta) is None
