"""Test user accounts and sessions."""

from contextlib import closing
from datetime import timedelta

import pytest

from src.database.db import connect, initialize_database
from src.database.users import (
    EmailAlreadyExistsError,
    PasswordTooShortError,
    create_user,
    get_user_from_session_token,
    revoke_session,
    start_session,
)


@pytest.fixture
def path(tmp_path):
    path = initialize_database(tmp_path / "averia.db")
    create_user("ana@taller.es", "Ana", "secreta123", path=path)
    return path


def test_password_uses_argon2id(path):
    with closing(connect(path)) as db:
        stored_hash = db.execute("SELECT password_hash FROM users").fetchone()[0]
    assert stored_hash.startswith("$argon2id$")
    assert "secreta123" not in stored_hash


def test_duplicate_email_is_case_insensitive(path):
    with pytest.raises(EmailAlreadyExistsError):
        create_user("ANA@taller.es", "Otra Ana", "distinta123", path=path)


def test_rejects_empty_password(path):
    with pytest.raises(PasswordTooShortError):
        create_user("luis@taller.es", "Luis", "", path=path)


def test_login_returns_a_token_for_the_user(path):
    token = start_session("Ana@Taller.es", "secreta123", path=path)
    assert get_user_from_session_token(token, path=path) == {
        "id": 1, "email": "ana@taller.es", "name": "Ana", "role": "technician",
    }
    with closing(connect(path)) as db:
        assert db.execute("SELECT token_hash FROM sessions").fetchone()[0] != token


def test_rejects_invalid_credentials(path):
    assert start_session("ana@taller.es", "mala", path=path) is None
    assert start_session("nadie@taller.es", "secreta123", path=path) is None


def test_rejects_unknown_token(path):
    assert get_user_from_session_token("inventado", path=path) is None


def test_logout_revokes_only_the_selected_session(path):
    token = start_session("ana@taller.es", "secreta123", path=path)
    other_token = start_session("ana@taller.es", "secreta123", path=path)
    revoke_session(token, path=path)
    assert get_user_from_session_token(token, path=path) is None
    assert get_user_from_session_token(other_token, path=path) is not None


def test_rejects_expired_session(path):
    token = start_session("ana@taller.es", "secreta123", duration=timedelta(seconds=-1), path=path)
    assert get_user_from_session_token(token, path=path) is None


def test_disabled_user_cannot_log_in_or_reuse_a_token(path):
    token = start_session("ana@taller.es", "secreta123", path=path)
    with closing(connect(path)) as db, db:
        db.execute("UPDATE users SET is_active = 0")
    assert get_user_from_session_token(token, path=path) is None
    assert start_session("ana@taller.es", "secreta123", path=path) is None
