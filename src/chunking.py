from langchain_text_splitters import RecursiveCharacterTextSplitter, MarkdownHeaderTextSplitter
import re

class TextChunker:

    def __init__(self, chunk_size=1000, chunk_overlap=150):
        self.header_splitter = MarkdownHeaderTextSplitter(
            headers_to_split_on=[
                ("#", "document"),
                ("##", "section"),
                ("###", "subsection")
            ],
            strip_headers=True
        )

        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap
        )

    def create_chunks(self, pages, source_file):
        chunks = []
        active_headers = {}

        for page in pages:
            page_number = page["page_number"]
            markdown_text = page["text"]

            #añadir encabezados de las anteriores páginas al texto actual
            previous_headers = "\n".join(
                f"{'#' * level} {title}"
                for level, title in sorted(active_headers.items())
            )

            text_with_context = previous_headers + "\n\n" + markdown_text

            sections = self.header_splitter.split_text(text_with_context)
            parts = self.text_splitter.split_documents(sections)

            for index, part in enumerate(parts):
                metadata = {
                    **part.metadata, #encabezados de la sección actual
                    "page": page_number,
                    "source_file": source_file
                }
                #texto con los encabezados
                embedding_text = "\n".join(
                    [metadata[key] for key in ("document", "section", "subsection")
                    if metadata.get(key)]
                    + [part.page_content]
                )

                chunk = {
                    "chunk_id": f"p{page_number}_c{index}",
                    "text": part.page_content,
                    "embedding_text": embedding_text,
                    "metadata": metadata
                }

                chunks.append(chunk)

            #encabezados activos para la siguiente página
            for line in markdown_text.splitlines():
                match = re.match(r"^(#{1,3})[ \t]+(.+)$", line.strip())

                if match:
                    level = len(match.group(1))
                    title = match.group(2).strip()

                    active_headers = {
                        old_level: old_title
                        for old_level, old_title in active_headers.items()
                        if old_level < level
                    }

                    active_headers[level] = title

        return chunks
