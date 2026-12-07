"""Gestión de PDFs individuales y de sus fragmentos en Chroma."""
from collections import Counter
from contextlib import contextmanager
from os import PathLike
from pathlib import Path
from shutil import copyfile
from tempfile import NamedTemporaryFile
from uuid import uuid4

from .config import DB_PATH, DOCUMENTS_PATH, PDF_PATH, PROJECT_ROOT
from .indexing import (
    INDEX_LOCK,
    IndexNotFoundError,
    get_document_rows,
    open_index,
    serialize_metadata,
    version_key,
)
from .text_to_vect import embed_chunks, extract_chunks

RAW_DIR = PROJECT_ROOT / "data/raw"
STORAGE_DIR = DOCUMENTS_PATH
_CHUNK_FIELDS = ("documents", "embeddings", "metadatas")


def _managed_path(root, file_id):
    relative = Path(file_id)
    target = root / relative
    if (relative.is_absolute() or not relative.parts or ".." in relative.parts
            or target.resolve() != target):
        raise ValueError("file_id debe ser una ruta relativa dentro del almacenamiento gestionado.")
    if target.exists() and not target.is_file():
        raise ValueError(f"file_id no identifica un archivo: {file_id}")
    if target.is_relative_to(PDF_PATH.resolve().parent):
        raise ValueError("Los PDF del corpus original no se pueden sustituir ni eliminar.")
    return target


def list_documents(*, storage_dir=STORAGE_DIR, db_path=DB_PATH):
    """List managed PDFs and count their fragments in the index."""
    root = Path(storage_dir).expanduser().resolve()
    with INDEX_LOCK:
        documents = []
        for path in sorted(root.rglob("*")):
            if path.suffix.lower() != ".pdf" or not path.is_file():
                continue
            file_id = path.relative_to(root).as_posix()
            try:
                _managed_path(root, file_id)
            except ValueError:
                continue
            documents.append({"file_id": file_id, "name": path.name, "chunk_count": 0})

        if documents:
            try:
                collection = open_index(db_path)
            except IndexNotFoundError:
                return documents
            paths = [str(root / document["file_id"]) for document in documents]
            rows = collection.get(where={"source_file": {"$in": paths}}, include=["metadatas"])
            counts = Counter(meta["source_file"] for meta in rows["metadatas"])
            for document, path in zip(documents, paths, strict=True):
                document["chunk_count"] = counts[path]
    return documents


def read_cited_pdf(chunk_id: str, *, db_path=DB_PATH, storage_dir=STORAGE_DIR) -> bytes:
    """Read the exact PDF associated with an indexed citation."""
    with INDEX_LOCK:
        try:
            rows = open_index(db_path).get(ids=[chunk_id], include=["metadatas"])
        except IndexNotFoundError as error:
            raise FileNotFoundError from error
        if not rows["ids"]:
            raise FileNotFoundError

        source_file = rows["metadatas"][0].get("source_file")
        if not source_file:
            raise FileNotFoundError
        pdf = Path(source_file).resolve(strict=True)
        roots = (RAW_DIR.resolve(), Path(storage_dir).expanduser().resolve())
        if (
            pdf.suffix.lower() != ".pdf"
            or not any(pdf.is_relative_to(root) for root in roots)
            or not pdf.is_file()
        ):
            raise FileNotFoundError
        return pdf.read_bytes()


def read_managed_pdf(file_id: str, *, storage_dir=STORAGE_DIR) -> bytes:
    """Read an uploaded PDF from managed storage."""
    root = Path(storage_dir).expanduser().resolve()
    with INDEX_LOCK:
        try:
            pdf = _managed_path(root, file_id)
        except ValueError as error:
            raise FileNotFoundError from error
        if pdf.suffix.lower() != ".pdf":
            raise FileNotFoundError
        return pdf.read_bytes()


def _existing_chunks(collection, target, file_id):
    if collection is None:
        return {"ids": [], "metadatas": []}
    source = {"source_file": str(target)}
    rows = collection.get(where={"$and": [source, {"file_id": file_id}]}, include=list(_CHUNK_FIELDS))
    if not rows["ids"]:  # Compatibilidad con índices anteriores al gestor.
        rows = collection.get(where=source, include=list(_CHUNK_FIELDS))
    return {key: rows[key] for key in ("ids", *_CHUNK_FIELDS)}


def _document_rows(collection, codes):
    original = PDF_PATH.resolve()
    return {
        key: meta for key, meta in get_document_rows(collection, codes).items()
        if meta["source_file"] == str(original) or not Path(meta["source_file"]).is_relative_to(original.parent)
    }


def _check_versions(metadatas, existing):
    from .document_validation import reference_documents

    originals = reference_documents()
    incoming = {meta["doc_id"]: meta.get("doc_version") for meta in metadatas}
    for code, version in incoming.items():
        versions = [meta.get("doc_version") for meta in existing.values() if meta["doc_id"] == code]
        if code in originals:
            versions.append(originals[code].meta["doc_version"])
        if not versions:
            continue
        if not version_key(version) or any(not version_key(value) for value in versions):
            raise ValueError(f"{code}: no se puede comparar la versión con el documento existente.")
        latest = max(versions, key=version_key)
        if version_key(version) <= version_key(latest):
            raise ValueError(f"{code}: la versión {version} debe ser superior a {latest}.")


def _status_changes(existing, removed_ids, added=()):
    """Calcula los cambios de vigencia de las filas que permanecen en Chroma."""
    removed = set(removed_ids)
    remaining = {key: meta for key, meta in existing.items() if key not in removed}
    latest = {}
    for group in (remaining.values(), added):
        for meta in group:
            code = meta["doc_id"]
            latest[code] = max(latest.get(code, ()), version_key(meta.get("doc_version")))
    changes = {}
    for key, meta in remaining.items():
        status = "current" if version_key(meta.get("doc_version")) == latest[meta["doc_id"]] else "replaced"
        if meta["status"] != status:
            changes[key] = (meta["status"], status)
    return changes


@contextmanager
def _change_chunks(collection, previous, new=None, *, changes=None):
    """Compensa las escrituras iniciadas si falla Chroma o la operación sobre el PDF."""
    deleting_previous = False
    updating_status = False
    try:
        if new is not None:
            collection.upsert(**new)
        if previous["ids"]:
            deleting_previous = True
            collection.delete(ids=previous["ids"])
        if changes:
            updating_status = True
            collection.update(ids=list(changes), metadatas=[{"status": after} for _, after in changes.values()])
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
        if updating_status:
            try:
                collection.update(ids=list(changes), metadatas=[{"status": before} for before, _ in changes.values()])
            except BaseException as rollback_error:
                rollback_errors.append(rollback_error)
        if rollback_errors:
            raise BaseExceptionGroup(
                "El PDF original se conserva, si existía, y Chroma puede haber quedado incompleto.",
                [error, *rollback_errors],
            ) from None
        raise


def _index_document(pdf_path, target, file_id, db_path):
    _, chunks = extract_chunks(pdf_path, source_file=target, strict=True)
    metadatas = [serialize_metadata({**chunk["metadata"], "file_id": file_id}) for chunk in chunks]
    collection = open_index(db_path, create=True)
    previous = _existing_chunks(collection, target, file_id)
    codes = {meta["doc_id"] for meta in metadatas + previous["metadatas"]}
    existing = _document_rows(collection, codes)
    _check_versions(metadatas, existing)
    changes = _status_changes(existing, previous["ids"], metadatas)
    revision = uuid4().hex
    new = {
        "ids": [f"managed:{revision}:{i}:{chunk['chunk_id']}" for i, chunk in enumerate(chunks)],
        "documents": [chunk["text"] for chunk in chunks],
        "embeddings": embed_chunks(chunks),
        "metadatas": metadatas,
    }
    with _change_chunks(collection, previous, new, changes=changes):
        pdf_path.replace(target)
    return {"file_id": file_id, "source_file": str(target), "chunk_count": len(chunks)}


def _store_document(file, target, file_id, db_path):
    with NamedTemporaryFile(dir=target.parent, suffix=".pdf", delete=False) as temp_file:
        staged = Path(temp_file.name)
    try:
        if isinstance(file, Path):
            copyfile(file, staged)
        else:
            staged.write_bytes(file.getvalue())
        return _index_document(staged, target, file_id, db_path)
    finally:
        staged.unlink(missing_ok=True)


def _check_filename(name, roots, *, except_path=None):
    if Path(name).suffix.lower() != ".pdf":
        raise ValueError("Solo se admiten archivos PDF.")
    original = PDF_PATH.resolve()
    if name.casefold() == original.name.casefold() or any(
        path.name.casefold() == name.casefold() and path.is_file()
        and path != except_path and not path.is_relative_to(original.parent)
        for root in roots for path in root.rglob("*")
    ):
        raise ValueError(f"Ya existe un PDF con el nombre «{name}». Se ha cancelado la operación.")


def add_document(file, db_path=DB_PATH, *, raw_dir=None, storage_dir=STORAGE_DIR):
    """Copia e indexa un PDF desde una ruta o una subida con name/getvalue()."""
    from_path = isinstance(file, (str, PathLike))
    if from_path:
        file = Path(file).expanduser()
    name = Path(file.name).name
    storage = Path(storage_dir).expanduser().resolve()
    root = Path(raw_dir).expanduser().resolve() if raw_dir is not None and not from_path else storage
    with INDEX_LOCK:
        _check_filename(name, {root, storage, RAW_DIR.resolve()})
        file_id = f"{uuid4().hex}/{name}"
        path = _managed_path(root, file_id)
        path.parent.mkdir(parents=True)
        try:
            result = _store_document(file, path, file_id, db_path)
        except BaseException:
            path.parent.rmdir()
            raise
    if from_path:
        return result
    return {
        "name": path.name,
        "path": result["source_file"],
        "format": "pdf",
        "chunks": result["chunk_count"],
        "status": "indexed",
        **result,
    }


def process_files(files, db_path=DB_PATH, *, raw_dir=None, storage_dir=STORAGE_DIR):
    """Añade varios PDF sin que un error interrumpa los demás."""
    results = []
    for file in files:
        try:
            results.append(add_document(file, db_path, raw_dir=raw_dir, storage_dir=storage_dir))
        except Exception as error:
            name = Path(file).name if isinstance(file, (str, PathLike)) else file.name
            results.append({"name": name, "status": "error", "reason": str(error)})
    return results


def replace_document(file_id, pdf_path, *, storage_dir=STORAGE_DIR, db_path=DB_PATH):
    """Sustituye un PDF existente, conserva su file_id y su ruta y renueva sus chunks."""
    root = Path(storage_dir).expanduser().resolve()
    with INDEX_LOCK:
        target = _managed_path(root, file_id)
        if not target.is_file():
            raise FileNotFoundError(f"No existe el PDF gestionado: {target}")
        if isinstance(pdf_path, (str, PathLike)):
            pdf_path = Path(pdf_path).expanduser()
        _check_filename(Path(pdf_path.name).name, {root, RAW_DIR.resolve(), STORAGE_DIR.resolve()}, except_path=target)
        return _store_document(pdf_path, target, target.relative_to(root).as_posix(), db_path)


def delete_document(file_id, *, storage_dir=STORAGE_DIR, db_path=DB_PATH):
    """Borra un PDF por file_id y reactiva la mayor versión disponible de cada documento."""
    root = Path(storage_dir).expanduser().resolve()
    with INDEX_LOCK:
        target = _managed_path(root, file_id)
        collection = None
        if Path(db_path).exists():
            try:
                collection = open_index(db_path)
            except IndexNotFoundError:
                pass
        relative_id = target.relative_to(root).as_posix()
        previous = _existing_chunks(collection, target, relative_id)
        existing = _document_rows(collection, {meta["doc_id"] for meta in previous["metadatas"]})
        changes = _status_changes(existing, previous["ids"])
        deleted_file = target.is_file()
        with _change_chunks(collection, previous, changes=changes):
            if deleted_file:
                target.unlink()
        return {
            "file_id": relative_id,
            "source_file": str(target),
            "deleted_file": deleted_file,
            "deleted_chunks": len(previous["ids"]),
        }
