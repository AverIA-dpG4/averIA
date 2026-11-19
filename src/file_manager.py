"""Gestión de PDFs individuales y de sus fragmentos en Chroma."""
from contextlib import contextmanager
from os import PathLike
from pathlib import Path
from shutil import copyfile
from tempfile import NamedTemporaryFile
from threading import Lock
from uuid import uuid4

from .config import DB_PATH, PROJECT_ROOT
from .indexing import IndexNotFoundError, open_index, serialize_metadata
from .text_to_vect import embed_chunks, extract_chunks

RAW_DIR = PROJECT_ROOT / "data/raw"
STORAGE_DIR = PROJECT_ROOT / "data/app/documents"
_WRITE_LOCK = Lock()
_CHUNK_FIELDS = ("documents", "embeddings", "metadatas")


def _managed_path(root, file_id):
    relative = Path(file_id)
    target = root / relative
    if (relative.is_absolute() or not relative.parts or ".." in relative.parts
            or target.resolve() != target):
        raise ValueError("file_id debe ser una ruta relativa dentro del almacenamiento gestionado.")
    if target.exists() and not target.is_file():
        raise ValueError(f"file_id no identifica un archivo: {file_id}")
    return target


def _existing_chunks(collection, target):
    if collection is None:
        return {"ids": []}
    rows = collection.get(where={"source_file": str(target)}, include=list(_CHUNK_FIELDS))
    return {key: rows[key] for key in ("ids", *_CHUNK_FIELDS)}


@contextmanager
def _change_chunks(collection, previous, new=None):
    """Compensa las escrituras iniciadas si falla Chroma o la operación sobre el PDF."""
    deleting_previous = False
    try:
        if new is not None:
            collection.upsert(**new)
        if previous["ids"]:
            deleting_previous = True
            collection.delete(ids=previous["ids"])
        yield
    except BaseException as error:
        rollback_errors = []
        if deleting_previous:
            try:
                collection.upsert(**previous)
            except BaseException as rollback_error:
                rollback_errors.append(rollback_error)
        if new is not None:
            try:
                collection.delete(ids=new["ids"])
            except BaseException as rollback_error:
                rollback_errors.append(rollback_error)
        if rollback_errors:
            raise BaseExceptionGroup(
                "El PDF original se conserva, si existía, y Chroma puede haber quedado incompleto.",
                [error, *rollback_errors],
            ) from None
        raise


def _index_document(pdf_path, target, file_id, db_path):
    _, chunks = extract_chunks(pdf_path, source_file=target)
    revision = uuid4().hex
    new = {
        "ids": [f"managed:{revision}:{i}:{chunk['chunk_id']}" for i, chunk in enumerate(chunks)],
        "documents": [chunk["text"] for chunk in chunks],
        "embeddings": embed_chunks(chunks),
        "metadatas": [
            serialize_metadata({**chunk["metadata"], "file_id": file_id})
            for chunk in chunks
        ],
    }
    collection = open_index(db_path, create=True)
    previous = _existing_chunks(collection, target)
    with _change_chunks(collection, previous, new):
        if pdf_path != target:
            pdf_path.replace(target)
    return {"file_id": file_id, "source_file": str(target), "chunk_count": len(chunks)}


def _store_document(pdf_path, target, file_id, db_path):
    with NamedTemporaryFile(dir=target.parent, suffix=".pdf", delete=False) as temp_file:
        staged = Path(temp_file.name)
    try:
        copyfile(pdf_path, staged)
        return _index_document(staged, target, file_id, db_path)
    finally:
        staged.unlink(missing_ok=True)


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


def add_document(file, db_path=DB_PATH, *, raw_dir=RAW_DIR, storage_dir=STORAGE_DIR):
    """Copia e indexa un PDF desde una ruta o una subida con name/getvalue()."""
    if isinstance(file, (str, PathLike)):
        return _add_document_from_path(Path(file).expanduser(), storage_dir, db_path)

    root = Path(raw_dir).expanduser().resolve()
    with _WRITE_LOCK:
        path = save_file(file.name, file.getvalue(), root)
        try:
            result = _index_document(path, path, path.name, db_path)
        except BaseException:
            path.unlink()
            raise
    return {
        "nombre": path.name,
        "ruta": result["source_file"],
        "formato": "pdf",
        "chunks": result["chunk_count"],
        "estado": "indexado",
        **result,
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


def _add_document_from_path(pdf_path, storage_dir, db_path):
    root = Path(storage_dir).expanduser().resolve()
    with _WRITE_LOCK:
        directory = root / uuid4().hex
        directory.mkdir(parents=True)
        target = directory / pdf_path.name
        try:
            return _store_document(pdf_path, target, target.relative_to(root).as_posix(), db_path)
        except BaseException:
            if not any(directory.iterdir()):
                directory.rmdir()
            raise


def replace_document(file_id, pdf_path, *, storage_dir=STORAGE_DIR, db_path=DB_PATH):
    """Sustituye un PDF existente, conserva su file_id y su ruta y renueva sus chunks."""
    root = Path(storage_dir).expanduser().resolve()
    with _WRITE_LOCK:
        target = _managed_path(root, file_id)
        if not target.is_file():
            raise FileNotFoundError(f"No existe el PDF gestionado: {target}")
        return _store_document(Path(pdf_path).expanduser(), target, target.relative_to(root).as_posix(), db_path)


def delete_document(file_id, *, storage_dir=STORAGE_DIR, db_path=DB_PATH):
    """Borra el PDF y sus chunks por ruta e indica qué se eliminó, incluso si ya faltaba."""
    root = Path(storage_dir).expanduser().resolve()
    with _WRITE_LOCK:
        target = _managed_path(root, file_id)
        collection = None
        if Path(db_path).exists():
            try:
                collection = open_index(db_path)
            except IndexNotFoundError:
                pass
        previous = _existing_chunks(collection, target)
        deleted_file = target.is_file()
        with _change_chunks(collection, previous):
            if deleted_file:
                target.unlink()
        return {
            "file_id": target.relative_to(root).as_posix(),
            "source_file": str(target),
            "deleted_file": deleted_file,
            "deleted_chunks": len(previous["ids"]),
        }
