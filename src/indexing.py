"""Persistencia y formato de los metadatos del índice documental."""
import json
import re
from pathlib import Path
from threading import RLock

from .chunk_utils import ALL_VERSIONS
from .config import COLLECTION_NAME

LIST_FIELDS = {"applicable_versions", "refs", "amends_documents"}
INDEX_LOCK = RLock()


class IndexNotFoundError(ValueError):
    pass


def open_index(db_path, *, create=False):
    import chromadb

    path = Path(db_path).expanduser().resolve()
    if not create and not path.is_dir():
        raise IndexNotFoundError("No existe el índice documental. Ejecuta primero `indexar`.")
    client = chromadb.PersistentClient(path=str(path))
    if create:
        return client.get_or_create_collection(
            name=COLLECTION_NAME, configuration={"hnsw": {"space": "cosine"}}, embedding_function=None,
        )
    if not any(collection.name == COLLECTION_NAME for collection in client.list_collections()):
        raise IndexNotFoundError("No existe el índice documental. Ejecuta primero `indexar`.")
    return client.get_collection(name=COLLECTION_NAME, embedding_function=None)


def serialize_metadata(metadata):
    return {
        **{f"aplica_{v}": v in metadata["applicable_versions"] for v in ALL_VERSIONS},
        **{
            key: json.dumps(value, ensure_ascii=False) if key in LIST_FIELDS else value
            for key, value in metadata.items() if value is not None
        },
    }


def deserialize_metadata(metadata):
    return {
        key: json.loads(value) if key in LIST_FIELDS and isinstance(value, str) else value
        for key, value in metadata.items()
    }


def version_key(version):
    if version and re.fullmatch(r"\d+\.\d+", version):
        return tuple(map(int, version.split(".")))
    return ()


def get_document_rows(collection, doc_ids):
    if collection is None or not doc_ids:
        return {}
    rows = collection.get(where={"doc_id": {"$in": sorted(doc_ids)}}, include=["metadatas"])
    return dict(zip(rows["ids"], rows["metadatas"]))
