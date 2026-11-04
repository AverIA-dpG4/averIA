import chromadb

from pathlib import Path
from sentence_transformers import SentenceTransformer

from ingest_v2 import PDFIngestor
from chunking import TextChunker


# Configuración
PDF_PATH = "../data/raw/HTM240_Documentacion_Completa_Alumnos.pdf"
DB_PATH = "../data/processed/chroma_db"
COLLECTION_NAME = "manual_mecanica"

MODEL_NAME = "paraphrase-multilingual-MiniLM-L12-v2"
BATCH_SIZE = 32


def crear_base_vectorial():
    # 1. Extraer el texto del PDF
    ingestor = PDFIngestor(PDF_PATH)
    pages = ingestor.extract_pages()

    print(f"Páginas procesadas: {len(pages)}")

    # 2. Crear fragmentos
    chunker = TextChunker(
        chunk_size=1000,
        chunk_overlap=150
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

        embeddings = model.encode(
            texts,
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


if __name__ == "__main__":
    crear_base_vectorial()