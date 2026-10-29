from pathlib import Path

from langchain_text_splitters import RecursiveCharacterTextSplitter, MarkdownHeaderTextSplitter

class TextChunker:

    def __init__(self, chunk_size=1000, chunk_overlap=150):
        self.header_splitter = MarkdownHeaderTextSplitter(
            headers_to_split_on=[
                ("#", "document"),
                ("##", "section"),
                ("###", "subsection")
            ],
            strip_headers=False
        )

        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap
        )

    def create_chunks(self, pages, source_file):
        chunks = []
        # El nombre del fichero distingue también las versiones sustituidas de un mismo código.
        document_id = Path(source_file).stem

        for page in pages:
            page_number = page["page_number"]
            markdown_text = page["text"]

            sections = self.header_splitter.split_text(markdown_text)
            parts = self.text_splitter.split_documents(sections)

            for index, part in enumerate(parts):
                chunk = {
                    "chunk_id": f"{document_id}_p{page_number}_c{index}",
                    "text": part.page_content,
                    "metadata": {
                        **part.metadata,
                        "page": page_number,
                        "source_file": source_file
                    }
                }

                chunks.append(chunk)

        return chunks
