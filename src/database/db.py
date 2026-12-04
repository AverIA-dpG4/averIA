"""Connect to and initialize AverIA's SQLite database."""

import os
import sqlite3
from contextlib import closing
from pathlib import Path

from ..config import PROJECT_ROOT

SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def get_default_db_path() -> Path:
    """Use AVERIA_DB when set, or the database under the project directory."""
    configured_path = os.environ.get("AVERIA_DB")
    if configured_path:
        return Path(configured_path)
    return PROJECT_ROOT / "data" / "app" / "averia.db"


DEFAULT_DB_PATH = get_default_db_path()


def connect(path: str | Path = DEFAULT_DB_PATH) -> sqlite3.Connection:
    """Open a connection with named rows and foreign key enforcement."""
    database_path = Path(path)
    database_path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(database_path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database(path: str | Path = DEFAULT_DB_PATH) -> Path:
    """Create missing tables, indexes, and triggers from schema.sql."""
    database_path = Path(path)
    schema = SCHEMA_PATH.read_text(encoding="utf-8")

    with closing(connect(database_path)) as connection:
        connection.execute("PRAGMA journal_mode = WAL")
        with connection:
            connection.executescript("BEGIN IMMEDIATE;\n" + schema)
            additions = (
                ("messages", "status",
                 "TEXT CHECK (status IN ('answered', 'needs_clarification', 'insufficient_evidence'))"),
                ("sources", "document_version", "TEXT"),
            )
            for table, field, definition in additions:
                columns = {row["name"] for row in connection.execute(f"PRAGMA table_info({table})")}
                if field not in columns:
                    connection.execute(f"ALTER TABLE {table} ADD COLUMN {field} {definition}")

    return database_path


if __name__ == "__main__":
    print(f"Database ready at {initialize_database()}")