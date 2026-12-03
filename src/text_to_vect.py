"""Extract, chunk and embed corpus documents."""
from functools import lru_cache
from hashlib import file_digest, sha256
from pathlib import Path

from .config import BATCH_SIZE, DB_PATH, MODEL_NAME, MODEL_REVISION, PDF_PATH
from .indexing import (
    INDEX_LOCK,
    IndexNotFoundError,
    get_document_rows,
    open_index,
    serialize_metadata,
    version_key,
)


@lru_cache(maxsize=1)
def get_embedding_model():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(
        MODEL_NAME,
        revision=MODEL_REVISION,
        model_kwargs={"use_safetensors": False},
    )


def _source_revision(pdf_path: Path) -> str:
    with pdf_path.open("rb") as pdf:
        return file_digest(pdf, "sha256").hexdigest()


def is_indexed(pdf_path: str | Path, db_path: str | Path = DB_PATH) -> bool:
    """Check whether the index contains the current contents of this PDF."""
    path = Path(pdf_path).expanduser().resolve(strict=True)
    with INDEX_LOCK:
        try:
            collection = open_index(db_path)
        except IndexNotFoundError:
            return False

        rows = collection.get(where={"source_file": str(path)}, include=["metadatas"])
        if not rows["ids"]:
            return False

        revision = _source_revision(path)
        return all(meta.get("source_revision") == revision for meta in rows["metadatas"])


def extract_chunks(pdf_path=PDF_PATH, *, source_file=None, strict=False):
    """Extrae un PDF y usa su ruta definitiva en las citas si se está preparando una copia."""
    from .chunking import TextChunker
    from .ingest import PDFIngestor

    pdf_path = Path(pdf_path).expanduser().resolve(strict=True)
    source = pdf_path if source_file is None else Path(source_file)
    revision = _source_revision(pdf_path)
    preserve_headers = strict or pdf_path != PDF_PATH.resolve()
    pages = PDFIngestor(str(pdf_path), preserve_headers=preserve_headers).extract_pages()
    chunker = TextChunker()
    if strict:
        from .document_validation import validate_documents

        docs = validate_documents(chunker, pages)
        chunks = chunker.emit_documents(docs, str(source))
        emitted = {chunk["metadata"]["doc_id"] for chunk in chunks}
        for doc in docs:
            if doc.doc_id not in emitted:
                raise ValueError(f"{doc.doc_id}: no se pudieron generar fragmentos.")
    else:
        chunks = chunker.create_chunks(pages, source_file=str(source))
        if not chunks:
            from .document_validation import normalize_document_pages

            try:
                normalized_pages = normalize_document_pages(pages)
            except ValueError:
                normalized_pages = []
            chunks = chunker.create_chunks(normalized_pages, source_file=str(source))
        if not chunks:
            chunks = create_generic_chunks(pages, source)
    if not chunks:
        raise ValueError(f"No se pudo extraer texto de {pdf_path}.")
    file_id = sha256(str(source).encode()).hexdigest()[:16]
    for chunk in chunks:
        chunk["chunk_id"] = f"{file_id}:{revision[:16]}::{chunk['chunk_id']}"
        chunk["metadata"]["file_id"] = file_id
        chunk["metadata"]["source_revision"] = revision
    return pages, chunks


def create_generic_chunks(pages, pdf_path):
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    from .chunk_utils import ALL_VERSIONS, extract_refs
    from .config import MAX_CHARS, CHUNK_OVERLAP

    splitter = RecursiveCharacterTextSplitter(chunk_size=MAX_CHARS, chunk_overlap=CHUNK_OVERLAP)
    chunks = []
    for page in pages:
        page_number = page["page_number"]
        for i, text in enumerate(splitter.split_text(page["text"]), start=1):
            unit = f"p{page_number}::{i}"
            chunks.append({
                "chunk_id": unit,
                "text": text,
                "embedding_text": f"{pdf_path.stem}\n{text}",
                "metadata": {
                    "doc_id": pdf_path.name,
                    "doc_type": "generico",
                    "doc_title": pdf_path.stem,
                    "status": "current",
                    "applicable_versions": list(ALL_VERSIONS),
                    "unit_type": "page",
                    "unit_id": unit,
                    "citation": f"{pdf_path.name}, pág. {page_number}",
                    "source_file": str(pdf_path),
                    "page_start": page_number,
                    "page_end": page_number,
                    "refs": extract_refs(text),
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

    with INDEX_LOCK:
        embeddings = embed_chunks(chunks, show_progress=progress)
        collection = open_index(db_path, create=True)
        # Remove obsolete chunks only from the PDFs being indexed.
        previous_ids = set()
        for source in {chunk["metadata"]["source_file"] for chunk in chunks}:
            previous_ids.update(collection.get(where={"source_file": source}, include=[])["ids"])
        metadatas = [serialize_metadata(chunk["metadata"]) for chunk in chunks]
        original = PDF_PATH.resolve()
        original_rows = [meta for meta in metadatas if meta["source_file"] == str(original)]
        if original_rows:
            codes = {meta["doc_id"] for meta in original_rows}
            latest_uploads = {}
            for meta in get_document_rows(collection, codes).values():
                if not Path(meta["source_file"]).is_relative_to(original.parent) and meta["status"] == "current":
                    code = meta["doc_id"]
                    latest_uploads[code] = max(latest_uploads.get(code, ()), version_key(meta.get("doc_version")))
            for meta in original_rows:
                if latest_uploads.get(meta["doc_id"], ()) > version_key(meta.get("doc_version")):
                    meta["status"] = "replaced"
        collection.upsert(
            ids=ids,
            documents=[chunk["text"] for chunk in chunks],
            embeddings=embeddings,
            metadatas=metadatas,
        )
        obsolete_ids = previous_ids.difference(ids)
        if obsolete_ids:
            collection.delete(ids=sorted(obsolete_ids))
    return len(ids)


def build_vector_database(pdf_path=PDF_PATH, db_path=DB_PATH):
    _, chunks = extract_chunks(pdf_path)
    return index_chunks(chunks, db_path)
