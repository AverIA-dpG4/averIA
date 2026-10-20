
import json
from langchain_text_splitters import RecursiveCharacterTextSplitter
from ingest import PDFIngestor

# 1. Extract text from the PDF
pdf_path = "data/HTM240_Documentacion_Completa_Alumnos.pdf"

ingestor = PDFIngestor(pdf_path)
pages = ingestor.extract_pages()

# 2. Configure the text splitter
splitter = RecursiveCharacterTextSplitter(
    chunk_size=1000,
    chunk_overlap=150
)

# 3. Create the chunks
chunks = []

for page in pages:
    page_number = page["page_number"]
    text = page["text"]

    parts = splitter.split_text(text)

    for index, part in enumerate(parts):
        chunk = {
            "chunk_id": f"p{page_number}_c{index}",
            "text": part,
            "metadata": {
                "page": page_number,
                "source_file": "HTM240_Documentacion_Completa_Alumnos.pdf"
            }
        }

        chunks.append(chunk)

# 4. Save the chunks to JSON
with open("chunks.json", "w", encoding="utf-8") as file:
    json.dump(chunks, file, ensure_ascii=False, indent=2)

print(f"Created {len(chunks)} chunks.")
print("Results saved to chunks.json")
