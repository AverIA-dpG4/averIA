"""Almacenamiento e incorporación de PDF al índice documental."""
from pathlib import Path
from uuid import uuid4

from .config import DB_PATH, PROJECT_ROOT
from .text_to_vect import extract_chunks, index_chunks

RAW_DIR = PROJECT_ROOT / "data" / "raw"


def save_file(name, content, raw_dir=RAW_DIR):
    """Guarda el PDF sin sobrescribir archivos existentes."""
    raw_dir = Path(raw_dir)
    raw_dir.mkdir(parents=True, exist_ok=True)
    destination = raw_dir / Path(name).name
    while True:
        try:
            with destination.open("xb") as output:
                output.write(content)
            return destination
        except FileExistsError:
            destination = raw_dir / f"{Path(name).stem}_{uuid4().hex}.pdf"


def add_document(file, db_path=DB_PATH, *, raw_dir=RAW_DIR):
    """Recibe un archivo con name/getvalue(), guarda el PDF y lo indexa.

    Admite, por ejemplo, un UploadedFile de Streamlit. Los PDF sin texto
    extraíble producen un error; no se realiza OCR.
    """
    path = save_file(file.name, file.getvalue(), raw_dir)
    try:
        _, chunks = extract_chunks(path)
        count = index_chunks(chunks, db_path)
    except Exception:
        # No conservar una subida que no ha podido incorporarse al índice.
        path.unlink()
        raise
    return {
        "nombre": path.name,
        "ruta": str(path.resolve()),
        "formato": "pdf",
        "chunks": count,
        "estado": "indexado",
    }


def process_files(files, db_path=DB_PATH, *, raw_dir=RAW_DIR):
    """Añade varios PDF sin que un error interrumpa los demás."""
    results = []
    for file in files:
        try:
            results.append(add_document(file, db_path, raw_dir=raw_dir))
        except Exception as error:
            results.append({"nombre": file.name, "estado": "error", "motivo": str(error)})
    return results
