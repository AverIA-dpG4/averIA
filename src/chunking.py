
import re
from langchain_text_splitters import RecursiveCharacterTextSplitter


class TextChunker:

    def __init__(self, chunk_size=1000, chunk_overlap=150):
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap
        )

    def create_chunks(self, pages, source_file):
        chunks = []
        headers = {}
        doc_metadata = {}
        section_lines = []

        #recorrer todas las paginas sin cortar el texto entre ellas
        for page in pages:
            page_number = page["page_number"]

            for line in page["text"].splitlines():
                line = line.strip()
                if not line:
                    continue

                #comprobar si la linea es un encabezado markdown
                heading = re.match(r"^(#{1,3})[ \t]+(.+)$", line)

                if heading:
                    #guardar la seccion anterior antes de empezar otra
                    chunks.extend(self._make_chunks(
                        section_lines, headers, doc_metadata, source_file, len(chunks)
                    ))
                    section_lines = []

                    level = len(heading.group(1))
                    title = heading.group(2)

                    #actualizar los titulos y quitar los niveles anteriores que ya no tocan
                    headers = {
                        key: value for key, value in headers.items()
                        if key < level
                    }
                    headers[level] = title

                    #si empieza otro documento, reiniciar sus metadatos
                    doc_id = re.search(r"HTM240-[A-Z]+-\d{3}", title)

                    if level == 1 and doc_id:
                        doc_metadata = {
                            "document": doc_id.group(),
                            "document_type": doc_id.group().split("-")[1]
                        }

                        if "SUSTITUIDO" in title.upper():
                            doc_metadata["status"] = "obsolete"

                else:
                    #buscar los metadatos que aparecen en el texto
                    doc_id = re.search(r"Documento:\s*(HTM240-[A-Z]+-\d{3})", line)
                    version = re.search(r"Versión:\s*(\d+\.\d+)", line)
                    status = re.search(r"Estado:\s*(Vigente|Obsoleto)", line, re.I)
                    date = re.search(r"Fecha:\s*(\d{4}-\d{2}-\d{2})", line)
                    applicability = re.search(
                        r"(Aplicable a|Aplicabilidad histórica):\s*([^|]+)",
                        line, re.I
                    )

                    #guardar los metadatos en el diccionario de metadatos del documento
                    if doc_id:
                        doc_metadata["document"] = doc_id.group(1)
                        doc_metadata["document_type"] = doc_id.group(1).split("-")[1]

                    if version:
                        doc_metadata["document_version"] = version.group(1)

                    if status:
                        doc_metadata["status"] = (
                            "current" if status.group(1).lower() == "vigente"
                            else "obsolete"
                        )

                    if version and "obsoleta" in line.lower():
                        doc_metadata["status"] = "obsolete"

                    if date:
                        doc_metadata["date"] = date.group(1)

                    if applicability:
                        versions = re.findall(r"V\d+\.\d+", applicability.group(2))
                        if versions:
                            doc_metadata["applicable_versions"] = versions
                            doc_metadata["applicability_type"] = (
                                "historical" if "histórica" in applicability.group(1).lower()
                                else "general"
                            )

                    #añadir la linea junto con su pagina a la seccion actual
                    section_lines.append((line, page_number))

        #guardar la ultima seccion que haya quedado pendiente
        chunks.extend(self._make_chunks(
            section_lines, headers, doc_metadata, source_file, len(chunks)
        ))

        return chunks

    def _make_chunks(self, lines, headers, doc_metadata, source_file, start_id):
        if not lines:
            return []

        #juntar el texto de la seccion aunque ocupe varias paginas
        text = "\n".join(line for line, page in lines)
        pages = [page for line, page in lines]

        #dividir la seccion en chunks del tamaño configurado
        parts = self.text_splitter.split_text(text)
        chunks = []

        for index, part in enumerate(parts):
            #guardar los datos del documento, la seccion y las paginas
            metadata = {
                **doc_metadata,
                "section": headers.get(2),
                "subsection": headers.get(3),
                "page_start": min(pages),
                "page_end": max(pages),
                "source_file": source_file
            }

            #prepparar el texto con titulos para el indexing
            titles = [
                metadata.get("document", ""),
                headers.get(1, ""),
                metadata.get("section", ""),
                metadata.get("subsection", "")
            ]

            embedding_text = "\n".join(
                title for title in titles if title
            ) + "\n" + part

            chunks.append({
                "chunk_id": f"c{start_id + index}",
                "text": part,
                "embedding_text": embedding_text,
                "metadata": metadata
            })

        return chunks
