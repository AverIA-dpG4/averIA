"""Rutas de cuentas y sesiones para la app (FR-18, NFR-5).

Usan las funciones de src/database/usuario.py sobre la base de datos de la aplicación.
Se pueden arrancar solas, sin el motor RAG, para probar la app:

    python -m uvicorn src.api_usuarios:app --host 0.0.0.0 --port 8002

y también se incluyen en la aplicación completa (src/main.py).
"""
import re

from fastapi import APIRouter, FastAPI, Header, HTTPException
from pydantic import BaseModel

from src.database.db import crear
from src.database.usuario import cerrar_sesion, crear_usuario, iniciar_sesion, usuario_de_token

MINIMO_PASSWORD = 5
FORMATO_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class Registro(BaseModel):
    email: str
    nombre: str
    password: str


class Login(BaseModel):
    email: str
    password: str


router = APIRouter(prefix="/api")
_bd_creada = False


def _asegurar_bd():
    """Crea las tablas la primera vez que se usan (no borra datos)."""
    global _bd_creada
    if not _bd_creada:
        crear()
        _bd_creada = True


def _token(authorization: str | None) -> str:
    """Saca el token de la cabecera 'Authorization: Bearer <token>'."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Falta el token de sesión.")
    return authorization.removeprefix("Bearer ").strip()


@router.post("/registro", status_code=201)
def registro(datos: Registro):
    _asegurar_bd()
    email = datos.email.strip()
    nombre = datos.nombre.strip()
    if not nombre:
        raise HTTPException(422, "El nombre no puede estar vacío.")
    if not FORMATO_EMAIL.match(email):
        raise HTTPException(422, "El email no es válido.")
    if len(datos.password) < MINIMO_PASSWORD:
        raise HTTPException(422, f"La contraseña debe tener al menos {MINIMO_PASSWORD} caracteres.")
    try:
        usuario_id = crear_usuario(email, nombre, datos.password)
    except ValueError:
        raise HTTPException(409, "Ya existe una cuenta con ese email.") from None
    return {"id": usuario_id}


@router.post("/login")
def login(datos: Login):
    _asegurar_bd()
    token = iniciar_sesion(datos.email, datos.password)
    if token is None:
        raise HTTPException(401, "Email o contraseña incorrectos.")
    return {"token": token, "usuario": usuario_de_token(token)}


@router.get("/yo")
def yo(authorization: str | None = Header(default=None)):
    _asegurar_bd()
    usuario = usuario_de_token(_token(authorization))
    if usuario is None:
        raise HTTPException(401, "La sesión ha caducado o se ha cerrado.")
    return usuario


@router.post("/logout", status_code=204)
def logout(authorization: str | None = Header(default=None)):
    _asegurar_bd()
    cerrar_sesion(_token(authorization))


app = FastAPI(title="AverIA - usuarios")
app.include_router(router)


@app.get("/health")
def health():
    return {"status": "ok"}
