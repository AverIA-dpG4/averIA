import chromadb

from pathlib import Path
from sentence_transformers import SentenceTransformer

from ingest import PDFIngestor
from chunking import TextChunker

from config import (
    PDF_PATH,
    DB_PATH,
    COLLECTION_NAME,
    MODEL_NAME,
    BATCH_SIZE,
    MAX_CHARS,
    CHUNK_OVERLAP,
)


def crear_base_vectorial():
    # 1. Extraer el texto del PDF
    ingestor = PDFIngestor(PDF_PATH)
    pages = ingestor.extract_pages()

    print(f"Páginas procesadas: {len(pages)}")

    # 2. Crear fragmentos
    chunker = TextChunker(
        max_chars=MAX_CHARS,
        overlap=CHUNK_OVERLAP
    )

    chunks = chunker.create_chunks(
        pages=pages,
        source_file=Path(PDF_PATH).name
    )

    if not chunks:
        raise ValueError("No se han generado fragmentos del PDF.")

    print(f"Fragmentos generados: {len(chunks)}")

    # 3. Cargar el modelo de embeddings
    model = SentenceTransformer(MODEL_NAME)

    # 4. Crear cliente persistente de ChromaDB
    client = chromadb.PersistentClient(path=DB_PATH)

    # Obtener o crear la colección
    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"}
    )

    # 5. Generar embeddings y guardar por lotes
    for start in range(0, len(chunks), BATCH_SIZE):
        batch = chunks[start:start + BATCH_SIZE]

        texts = [chunk["text"] for chunk in batch]
        embedding_texts = [chunk["embedding_text"] for chunk in batch]

        embeddings = model.encode(
            embedding_texts,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False
        ).tolist()

        ids = [chunk["chunk_id"] for chunk in batch]

        # Chroma requiere metadatos compatibles con sus tipos admitidos.
        metadatas = []

        for chunk in batch:
            metadata = {}

            for key, value in chunk["metadata"].items():
                if value is None:
                    continue

                if isinstance(value, (str, int, float, bool)):
                    metadata[key] = value
                elif isinstance(value, (list, tuple)):
                    # ChromaDB soporta listas de tipos primitivos. Convertimos a lista 
                    # y filtramos elementos internos si fuera necesario asegurar compatibilidad.
                    metadata[key] = list(value)
                else:
                    metadata[key] = str(value)

            metadatas.append(metadata)

        collection.upsert(
            ids=ids,
            documents=texts,
            embeddings=embeddings,
            metadatas=metadatas
        )

        print(f"Procesados {min(start + len(batch), len(chunks))}"
              f"/{len(chunks)} fragmentos")

    print("Base vectorial creada correctamente.")
    print(f"Total de fragmentos en la colección: {collection.count()}")
    print(f"Directorio de almacenamiento: {DB_PATH}")
