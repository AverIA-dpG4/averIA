"""Extracción, fragmentación y vectorización del corpus."""
from functools import lru_cache
from hashlib import sha256
from pathlib import Path

from .config import BATCH_SIZE, DB_PATH, MODEL_NAME, PDF_PATH
from .indexing import open_index, serialize_metadata


@lru_cache(maxsize=1)
def get_embedding_model():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(MODEL_NAME)


def extract_chunks(pdf_path=PDF_PATH):
    from .chunking import TextChunker
    from .ingest import PDFIngestor

    pdf_path = Path(pdf_path).expanduser().resolve(strict=True)
    pages = PDFIngestor(str(pdf_path)).extract_pages()
    chunks = TextChunker().create_chunks(pages, source_file=str(pdf_path))
    if not chunks:
        chunks = create_generic_chunks(pages, pdf_path)
    if not chunks:
        raise ValueError(f"No se pudo extraer texto de {pdf_path}.")
    file_id = sha256(str(pdf_path).encode()).hexdigest()[:16]
    for chunk in chunks:
        chunk["chunk_id"] = f"{file_id}::{chunk['chunk_id']}"
        chunk["metadata"]["file_id"] = file_id
    return pages, chunks


<<<<<<< HEAD
def embed_chunks(chunks, *, show_progress=False):
    return modelo_embeddings().encode(
        [chunk["embedding_text"] for chunk in chunks],
        batch_size=BATCH_SIZE,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=show_progress,
    ).tolist()


def indexar_fragmentos(chunks, db_path=DB_PATH, *, progreso=False):
=======
def create_generic_chunks(pages, pdf_path):
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    from .chunk_utils import ALL_VERSIONS, extract_refs
    from .config import MAX_CHARS, CHUNK_OVERLAP

    splitter = RecursiveCharacterTextSplitter(chunk_size=MAX_CHARS, chunk_overlap=CHUNK_OVERLAP)
    chunks = []
    for page in pages:
        numero = page["page_number"]
        for i, texto in enumerate(splitter.split_text(page["text"]), start=1):
            unidad = f"p{numero}::{i}"
            chunks.append({
                "chunk_id": unidad,
                "text": texto,
                "embedding_text": f"{pdf_path.stem}\n{texto}",
                "metadata": {
                    "doc_id": str(pdf_path),
                    "doc_type": "generico",
                    "doc_title": pdf_path.stem,
                    "status": "current",
                    "applicable_versions": list(ALL_VERSIONS),
                    "unit_type": "page",
                    "unit_id": unidad,
                    "citation": f"{pdf_path.name}, pág. {numero}",
                    "source_file": str(pdf_path),
                    "page_start": numero,
                    "page_end": numero,
                    "refs": extract_refs(texto),
                },
            })
    return chunks


def index_chunks(chunks, db_path=DB_PATH, *, progress=False):
>>>>>>> 15e96266f70bfbd4b8374b285c99babe8cdb7a35
    ids = [chunk["chunk_id"] for chunk in chunks]
    if not ids or len(ids) != len(set(ids)):
        raise ValueError("El índice necesita fragmentos con identificadores únicos.")

<<<<<<< HEAD
    embeddings = embed_chunks(chunks, show_progress=progreso)
    collection = abrir_indice(db_path, crear=True)
    anteriores = set(collection.get(include=[])["ids"])
=======
    embeddings = get_embedding_model().encode(
        [chunk["embedding_text"] for chunk in chunks],
        batch_size=BATCH_SIZE,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=progress,
    ).tolist()
    collection = open_index(db_path, create=True)
    # Solo retirar fragmentos antiguos de los PDF que se están indexando.
    anteriores = set()
    for source in {chunk["metadata"]["source_file"] for chunk in chunks}:
        anteriores.update(collection.get(where={"source_file": source}, include=[])["ids"])
>>>>>>> 15e96266f70bfbd4b8374b285c99babe8cdb7a35
    collection.upsert(
        ids=ids,
        documents=[chunk["text"] for chunk in chunks],
        embeddings=embeddings,
        metadatas=[serialize_metadata(chunk["metadata"]) for chunk in chunks],
    )
    obsoletos = anteriores.difference(ids)
    if obsoletos:
        collection.delete(ids=sorted(obsoletos))
    return len(ids)


def build_vector_database(pdf_path=PDF_PATH, db_path=DB_PATH):
    _, chunks = extract_chunks(pdf_path)
    return index_chunks(chunks, db_path)
