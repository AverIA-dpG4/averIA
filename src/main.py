
import json
from pathlib import Path

from ingest_v2 import PDFIngestor
from chunking import TextChunker


def main():
    pdf_path = Path("data/raw/HTM240_Documentacion_Completa_Alumnos.pdf")

    # Extract text from the PDF
    ingestor = PDFIngestor(str(pdf_path))
    pages = ingestor.extract_pages()

    print(f"Extracted {len(pages)} pages.")

    # Split extracted text into chunks
    chunker = TextChunker(
        chunk_size=1000,
        chunk_overlap=150
    )

    chunks = chunker.create_chunks(
        pages,
        source_file=pdf_path.name
    )

    print(f"Created {len(chunks)} chunks.")

    # Save chunks to a JSON file
    with open("chunks.json", "w", encoding="utf-8") as file:
        json.dump(chunks, file, ensure_ascii=False, indent=2)

    print("Chunks saved to chunks.json")


if __name__ == "__main__":
    main()
