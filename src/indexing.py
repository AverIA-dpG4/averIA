"""Persistencia y formato de los metadatos del índice documental."""
import json

from .chunk_utils import ALL_VERSIONS
from .config import COLLECTION_NAME

LIST_FIELDS = {"applicable_versions", "refs", "amends_documents"}


class IndexNotFoundError(ValueError):
    pass


def open_index(db_path, *, create=False):
    import chromadb

    client = chromadb.PersistentClient(path=str(db_path))
    if create:
        return client.get_or_create_collection(
            name=COLLECTION_NAME, metadata={"hnsw:space": "cosine"}, embedding_function=None,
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
