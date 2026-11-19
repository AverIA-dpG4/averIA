"""Cuentas de usuario y sesiones."""
import hashlib
import hmac
import secrets
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone

from .db import RUTA, conectar

DURACION_SESION = timedelta(days=7)
FORMATO_FECHA = "%Y-%m-%dT%H:%M:%SZ"  # el mismo que usan los DEFAULT de schema.sql


def _ahora() -> datetime:
    return datetime.now(timezone.utc)


def _hash_password(password: str, sal: bytes | None = None) -> str:
    # scrypt viene en la librería estándar y, como bcrypt, es lento a propósito para frenar ataques.
    sal = sal or secrets.token_bytes(16)
    clave = hashlib.scrypt(password.encode("utf-8"), salt=sal, n=2**14, r=8, p=1)
    return f"scrypt${sal.hex()}${clave.hex()}"


def _password_correcta(password: str, guardado: str) -> bool:
    _, sal, _ = guardado.split("$")
    return hmac.compare_digest(_hash_password(password, bytes.fromhex(sal)), guardado)


def _hash_token(token: str) -> str:
    # El token ya es aleatorio y largo, así que basta con SHA-256 (no hace falta sal).
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def crear_usuario(email, nombre, password, rol="tecnico", ruta=RUTA) -> int:
    if not password:
        raise ValueError("la contraseña no puede estar vacía")
    try:
        with closing(conectar(ruta)) as db, db:
            cursor = db.execute(
                "INSERT INTO usuario (email, nombre, password_hash, rol) VALUES (?, ?, ?, ?)",
                (email.strip(), nombre, _hash_password(password), rol),
            )
            return cursor.lastrowid
    except sqlite3.IntegrityError as error:
        if "usuario.email" in str(error):
            raise ValueError(f"ya existe un usuario con el email {email}") from error
        raise


def iniciar_sesion(email, password, duracion=DURACION_SESION, ruta=RUTA) -> str | None:
    """Devuelve el token de la nueva sesión, o None si el email o la contraseña no son válidos."""
    with closing(conectar(ruta)) as db, db:
        usuario = db.execute(
            "SELECT id, password_hash FROM usuario WHERE email = ? AND activo = 1", (email.strip(),)
        ).fetchone()
        if usuario is None or not _password_correcta(password, usuario["password_hash"]):
            return None

        token = secrets.token_urlsafe(32)
        ahora = _ahora()
        db.execute(
            "INSERT INTO sesion (usuario_id, token_hash, expira_en) VALUES (?, ?, ?)",
            (usuario["id"], _hash_token(token), (ahora + duracion).strftime(FORMATO_FECHA)),
        )
        db.execute(
            "UPDATE usuario SET ultimo_acceso = ? WHERE id = ?", (ahora.strftime(FORMATO_FECHA), usuario["id"])
        )
        return token


def usuario_de_token(token, ruta=RUTA) -> dict | None:
    """Usuario dueño de una sesión válida (no caducada, no cerrada y con la cuenta activa)."""
    with closing(conectar(ruta)) as db:
        fila = db.execute(
            """SELECT u.id, u.email, u.nombre, u.rol
               FROM sesion s JOIN usuario u ON u.id = s.usuario_id
               WHERE s.token_hash = ? AND s.revocada = 0 AND s.expira_en > ? AND u.activo = 1""",
            (_hash_token(token), _ahora().strftime(FORMATO_FECHA)),
        ).fetchone()
    return dict(fila) if fila else None


def cerrar_sesion(token, ruta=RUTA) -> None:
    with closing(conectar(ruta)) as db, db:
        db.execute("UPDATE sesion SET revocada = 1 WHERE token_hash = ?", (_hash_token(token),))
