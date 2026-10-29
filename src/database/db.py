"""Base de datos SQLite de la aplicación (usuarios, sesiones y chats). Los manuales viven en Qdrant."""
import sqlite3
from contextlib import closing
from pathlib import Path

ESQUEMA = Path(__file__).with_name("schema.sql")
RUTA = Path("data/app/averia.db")


def conectar(ruta=RUTA) -> sqlite3.Connection:
    Path(ruta).parent.mkdir(parents=True, exist_ok=True)
    conexion = sqlite3.connect(ruta)
    conexion.row_factory = sqlite3.Row
    # SQLite ignora las claves foráneas (y los ON DELETE CASCADE) si no se activa en cada conexión.
    conexion.execute("PRAGMA foreign_keys = ON")
    return conexion


def crear(ruta=RUTA) -> Path:
    """Crea las tablas si no existen; se puede ejecutar varias veces sin perder datos."""
    with closing(conectar(ruta)) as conexion:
        conexion.executescript(ESQUEMA.read_text(encoding="utf-8"))
    return Path(ruta)


if __name__ == "__main__":
    print(f"Base de datos lista en {crear()}")
