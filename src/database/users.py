"""Manage AverIA accounts and sessions in SQLite."""

import hashlib
import secrets
from contextlib import closing
from datetime import datetime, timedelta, timezone

from argon2 import PasswordHasher, Type
from argon2.exceptions import VerifyMismatchError

from .db import DEFAULT_DB_PATH, connect

MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128
SESSION_DURATION = timedelta(days=7)
UTC_DATETIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"

PASSWORD_HASHER = PasswordHasher(type=Type.ID)


class PasswordTooShortError(ValueError):
    """The new password is below the minimum length."""


class PasswordTooLongError(ValueError):
    """The new password exceeds the maximum length."""


class EmailAlreadyExistsError(ValueError):
    """An account already uses this email address."""


def _normalize_email(email: str) -> str:
    return email.strip().lower()


def _password_matches(password: str, stored_hash: str) -> bool:
    try:
        return PASSWORD_HASHER.verify(stored_hash, password)
    except VerifyMismatchError:
        return False


def _hash_token(token: str) -> str:
    """Hash a random session token before writing it to SQLite."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()



def create_user(email: str, name: str, password: str, *, role: str = "technician", path=DEFAULT_DB_PATH) -> int:
    """Validate the password and create an account."""
    if len(password) < MIN_PASSWORD_LENGTH:
        raise PasswordTooShortError(f"Password must have at least {MIN_PASSWORD_LENGTH} characters.")
    if len(password) > MAX_PASSWORD_LENGTH:
        raise PasswordTooLongError(f"Password must have at most {MAX_PASSWORD_LENGTH} characters.")

    password_hash = PASSWORD_HASHER.hash(password)
    with closing(connect(path)) as db, db:
        row = db.execute(
            """INSERT INTO users (email, name, password_hash, role)
                VALUES (?, ?, ?, ?)
                ON CONFLICT (email) DO NOTHING
                RETURNING id""",
            (_normalize_email(email), name, password_hash, role),
        ).fetchone()
        if row is None:
            raise EmailAlreadyExistsError("An account already uses this email address.")
        return row["id"]


def start_session(email: str, password: str, *, duration: timedelta = SESSION_DURATION, path=DEFAULT_DB_PATH) -> str | None:
    """Return a new token if the credentials belong to an active account."""
    with closing(connect(path)) as db, db:
        user = db.execute(
            "SELECT id, password_hash FROM users WHERE email = ? AND is_active = 1",
            (_normalize_email(email),),
        ).fetchone()
        if user is None or not _password_matches(password, user["password_hash"]):
            return None

        token = secrets.token_urlsafe(32)
        expires_at = (datetime.now(timezone.utc) + duration).strftime(UTC_DATETIME_FORMAT)

        # Recheck the account in case it changed while Argon2id verified the password.
        cursor = db.execute(
            """INSERT INTO sessions (user_id, token_hash, expires_at)
                SELECT id, ?, ?
                FROM users WHERE id = ? AND is_active = 1 AND password_hash = ?""",
            (_hash_token(token), expires_at, user["id"], user["password_hash"]),
        )
        if cursor.rowcount == 0:
            return None

    return token


def get_user_from_session_token(token: str, *, path=DEFAULT_DB_PATH) -> dict | None:
    """Return the account for a valid session token."""
    now = datetime.now(timezone.utc).strftime(UTC_DATETIME_FORMAT)
    with closing(connect(path)) as db:
        row = db.execute(
            """SELECT u.id, u.email, u.name, u.role
                FROM sessions AS s JOIN users AS u ON u.id = s.user_id
                WHERE s.token_hash = ? AND s.is_revoked = 0 AND s.expires_at > ?
                    AND u.is_active = 1""",
            (_hash_token(token), now),
        ).fetchone()
    return dict(row) if row else None


def revoke_session(token: str, *, path=DEFAULT_DB_PATH) -> None:
    """Revoke the session identified by this token."""
    with closing(connect(path)) as db, db:
        db.execute(
            "UPDATE sessions SET is_revoked = 1 WHERE token_hash = ?",
            (_hash_token(token),),
        )


def promote_to_admin(email: str, *, path=DEFAULT_DB_PATH) -> bool:
    """Grant administrator access to an active account from a trusted caller."""
    with closing(connect(path)) as db, db:
        cursor = db.execute(
            "UPDATE users SET role = 'admin' WHERE email = ? AND is_active = 1",
            (_normalize_email(email),),
        )
        return cursor.rowcount == 1