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


def extract_chunks(pdf_path=PDF_PATH, *, source_file=None):
    """Extrae un PDF y usa su ruta definitiva en las citas si se está preparando una copia."""
    from .chunking import TextChunker
    from .ingest import PDFIngestor

    pdf_path = Path(pdf_path).expanduser().resolve(strict=True)
    source = pdf_path if source_file is None else Path(source_file)
    pages = PDFIngestor(str(pdf_path)).extract_pages()
    chunks = TextChunker().create_chunks(pages, source_file=str(source))
    if not chunks:
        chunks = create_generic_chunks(pages, source)
    if not chunks:
        raise ValueError(f"No se pudo extraer texto de {pdf_path}.")
    file_id = sha256(str(source).encode()).hexdigest()[:16]
    for chunk in chunks:
        chunk["chunk_id"] = f"{file_id}::{chunk['chunk_id']}"
        chunk["metadata"]["file_id"] = file_id
    return pages, chunks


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


def embed_chunks(chunks, *, show_progress=False):
    return get_embedding_model().encode(
        [chunk["embedding_text"] for chunk in chunks],
        batch_size=BATCH_SIZE,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=show_progress,
    ).tolist()


def index_chunks(chunks, db_path=DB_PATH, *, progress=False):
    ids = [chunk["chunk_id"] for chunk in chunks]
    if not ids or len(ids) != len(set(ids)):
        raise ValueError("El índice necesita fragmentos con identificadores únicos.")

    embeddings = embed_chunks(chunks, show_progress=progress)
    collection = open_index(db_path, create=True)
    # Solo retirar fragmentos antiguos de los PDF que se están indexando.
    anteriores = set()
    for source in {chunk["metadata"]["source_file"] for chunk in chunks}:
        anteriores.update(collection.get(where={"source_file": source}, include=[])["ids"])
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
