"""Expose AverIA's account and session routes."""

import argparse
import re
from contextlib import asynccontextmanager
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, SecretStr

from .database.db import get_default_db_path, initialize_database
from .database.usuario import (
    MAX_PASSWORD_LENGTH,
    MIN_PASSWORD_LENGTH,
    EmailAlreadyExistsError,
    PasswordTooLongError,
    PasswordTooShortError,
    create_user,
    get_user_from_session_token,
    promote_to_admin,
    revoke_session,
    start_session,
)

router = APIRouter(prefix="/api", tags=["Cuentas y sesiones"])
bearer = HTTPBearer(auto_error=False)
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class RegisterRequest(BaseModel):
    email: str
    name: str
    password: SecretStr


class LoginRequest(BaseModel):
    email: str = Field(min_length=1, max_length=254)
    password: SecretStr = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)


class RegisterResponse(BaseModel):
    id: int


class PublicUser(BaseModel):
    id: int
    email: str
    name: str
    role: Literal["technician", "admin"]


class LoginResponse(BaseModel):
    token: str
    user: PublicUser


class ErrorResponse(BaseModel):
    detail: str


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(401, detail, headers={"WWW-Authenticate": "Bearer"})


def get_session_token(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> str:
    token = credentials.credentials.strip() if credentials else ""
    if not 16 <= len(token) <= 128:
        raise _unauthorized("Inicia sesión para continuar.")
    return token


SessionToken = Annotated[str, Depends(get_session_token)]


def require_user(request: Request, token: SessionToken) -> dict:
    user = get_user_from_session_token(token, path=request.app.state.app_db)
    if user is None:
        raise _unauthorized("La sesión no es válida. Inicia sesión de nuevo.")
    return user


CurrentUser = Annotated[dict, Depends(require_user)]


def require_admin(user: CurrentUser) -> dict:
    if user["role"] != "admin":
        raise HTTPException(403, "Se requiere una cuenta de administrador.")
    return user


AdminUser = Annotated[dict, Depends(require_admin)]


@router.post(
    "/register",
    status_code=201,
    summary="Registrar una cuenta",
    responses={409: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
def register(data: RegisterRequest, request: Request) -> RegisterResponse:
    email = data.email.strip()
    name = data.name.strip()

    if not name or len(name) > 120:
        raise HTTPException(422, "Introduce un nombre de entre 1 y 120 caracteres.")
    if len(email) > 254 or not EMAIL_PATTERN.fullmatch(email):
        raise HTTPException(422, "Introduce un correo válido.")

    try:
        user_id = create_user(
            email,
            name,
            data.password.get_secret_value(),
            path=request.app.state.app_db,
        )
    except PasswordTooShortError:
        raise HTTPException(
            422, f"La contraseña debe tener al menos {MIN_PASSWORD_LENGTH} caracteres."
        ) from None
    except PasswordTooLongError:
        raise HTTPException(
            422, f"La contraseña no puede superar los {MAX_PASSWORD_LENGTH} caracteres."
        ) from None
    except EmailAlreadyExistsError:
        raise HTTPException(409, "Ya existe una cuenta con ese correo.") from None

    return RegisterResponse(id=user_id)


@router.post(
    "/login",
    summary="Iniciar sesión",
    responses={401: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
def login(data: LoginRequest, request: Request) -> LoginResponse:
    path = request.app.state.app_db
    token = start_session(data.email, data.password.get_secret_value(), path=path)
    if token is None:
        raise _unauthorized("Correo o contraseña incorrectos.")

    user = get_user_from_session_token(token, path=path)
    if user is None:
        raise _unauthorized("La sesión no es válida. Inicia sesión de nuevo.")

    return LoginResponse(token=token, user=PublicUser.model_validate(user))


@router.get(
    "/me",
    summary="Consultar el usuario de la sesión",
    responses={401: {"model": ErrorResponse}},
)
def get_current_user(user: CurrentUser) -> PublicUser:
    return PublicUser.model_validate(user)


@router.post(
    "/logout",
    status_code=204,
    summary="Cerrar sesión",
    responses={401: {"model": ErrorResponse}},
)
def logout(request: Request, token: SessionToken) -> Response:
    revoke_session(token, path=request.app.state.app_db)
    return Response(status_code=204)


async def handle_validation_error(
    _request: Request, _error: RequestValidationError
) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": "Revisa los datos de la petición."})


@asynccontextmanager
async def lifespan(application: FastAPI):
    application.state.app_db = initialize_database(get_default_db_path())
    yield


app = FastAPI(title="AverIA - Accounts", lifespan=lifespan)
app.include_router(router)
app.add_exception_handler(RequestValidationError, handle_validation_error)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Concede el rol admin a una cuenta activa.")
    parser.add_argument("email")
    args = parser.parse_args()

    path = initialize_database(get_default_db_path())
    if not promote_to_admin(args.email, path=path):
        parser.exit(1, "No existe una cuenta activa con ese correo.\n")

    print("Rol de administrador actualizado.")