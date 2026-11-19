"""Extracción, fragmentación y vectorización del corpus."""
from functools import lru_cache
from pathlib import Path

from .config import BATCH_SIZE, DB_PATH, MODEL_NAME, PDF_PATH
from .indexing import abrir_indice, guardar_metadata


@lru_cache(maxsize=1)
def modelo_embeddings():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(MODEL_NAME)


def extraer_fragmentos(pdf_path=PDF_PATH):
    from .chunking import TextChunker
    from .ingest import PDFIngestor

    pdf_path = Path(pdf_path).expanduser().resolve(strict=True)
    pages = PDFIngestor(str(pdf_path)).extract_pages()
    chunks = TextChunker().create_chunks(pages, source_file=str(pdf_path))
    if not chunks:
        raise ValueError(f"No se reconocieron documentos en {pdf_path}.")
    return pages, chunks


def embed_chunks(chunks, *, show_progress=False):
    return modelo_embeddings().encode(
        [chunk["embedding_text"] for chunk in chunks],
        batch_size=BATCH_SIZE,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=show_progress,
    ).tolist()


def indexar_fragmentos(chunks, db_path=DB_PATH, *, progreso=False):
    ids = [chunk["chunk_id"] for chunk in chunks]
    if not ids or len(ids) != len(set(ids)):
        raise ValueError("El índice necesita fragmentos con identificadores únicos.")

    embeddings = embed_chunks(chunks, show_progress=progreso)
    collection = abrir_indice(db_path, crear=True)
    anteriores = set(collection.get(include=[])["ids"])
    collection.upsert(
        ids=ids,
        documents=[chunk["text"] for chunk in chunks],
        embeddings=embeddings,
        metadatas=[guardar_metadata(chunk["metadata"]) for chunk in chunks],
    )
    obsoletos = anteriores.difference(ids)
    if obsoletos:
        collection.delete(ids=sorted(obsoletos))
    return len(ids)


def crear_base_vectorial(pdf_path=PDF_PATH, db_path=DB_PATH):
    _, chunks = extraer_fragmentos(pdf_path)
    return indexar_fragmentos(chunks, db_path)
