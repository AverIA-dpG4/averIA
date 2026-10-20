
from langchain_text_splitters import RecursiveCharacterTextSplitter


class TextChunker:

    def __init__(self, chunk_size=1000, chunk_overlap=150):
        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap
        )

    def create_chunks(self, pages, source_file):
        chunks = []

        for page in pages:
            page_number = page["page_number"]
            text = page["text"]

            parts = self.splitter.split_text(text)

            for index, part in enumerate(parts):
                chunk = {
                    "chunk_id": f"p{page_number}_c{index}",
                    "text": part,
                    "metadata": {
                        "page": page_number,
                        "source_file": source_file
                    }
                }

                chunks.append(chunk)

        return chunks
