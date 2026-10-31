
import re
from langchain_text_splitters import RecursiveCharacterTextSplitter
from typing import List, Tuple


Line = Tuple[str, int] #(texto de la línea, nº de página del PDF)

HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")

DOC_RE = re.compile(
    r"^(?:DOCUMENTO SUSTITUIDO\s*[—-]\s*)?" #prefijo opcional de los documentos sustituidos
    r"(HTM240-([A-Z]+)-(\d{3}))" #id completo, tipo (PRC), número (001)
    r"\s*(?:[—-]\s*)?(.*)$" #resto del título
)


#quita los ** y espacios sobrantes que deja el markdown en los títulos.
def _clean_title(t: str) -> str:
    return re.sub(r"\s+", " ", t.replace("**", "")).strip(" *")


class RawDoc:
    """Un documento completo (cabecera + todas sus líneas), todavía sin trocear."""

    def __init__(self, doc_id, doc_type, title, superseded):
        self.doc_id = doc_id
        self.doc_type = doc_type
        self.title = title
        self.superseded = superseded
        self.lines: List[Line] = []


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

        for page in pages:
            page_number = page["page_number"]

            for line in page["text"].splitlines():
                line = line.rstrip()

                heading = re.match(r"^(#{1,6})\s+(.+)$", line)

                if heading:
                    chunks.extend(self._make_chunks(
                        section_lines, headers, doc_metadata,
                        source_file, len(chunks)
                    ))
                    section_lines = []

                    headers, doc_metadata = self._process_heading(
                        heading, headers, doc_metadata
                    )

                else:
                    self._extract_metadata(line, doc_metadata)
                    section_lines.append((line, page_number))

        chunks.extend(self._make_chunks(
            section_lines, headers, doc_metadata,
            source_file, len(chunks)
        ))

        return chunks

    def _split_documents(self, lines: List[Line]) -> List[RawDoc]:
        docs = []
        cur = None
        for text, page in lines:
            m = HEADING_RE.match(text)
            if m and len(m.group(1)) <= 2: #título de nivel 1 o 2
                title = _clean_title(m.group(2))
                dm = DOC_RE.match(title) if len(m.group(1)) == 2 else None
                if dm: #si es el inicio de un documento, se crea un nuevo RawDoc          
                    cur = RawDoc(
                        dm.group(1), dm.group(2), dm.group(4),
                        title.upper().startswith("DOCUMENTO SUSTITUIDO"),
                    )
                    docs.append(cur)
                else:  #portada e índice no son documentos
                    cur = None
                continue
            if cur is not None: #si es una línea normal, va al documento actual
                cur.lines.append((text, page))
        return docs

    def _process_heading(self, heading, headers, doc_metadata):
        level = len(heading.group(1))
        title = heading.group(2).strip("* ")

        doc_id = re.match(
            r"(?:DOCUMENTO SUSTITUIDO\s*[—-]\s*)?"
            r"(HTM240-[A-Z]+-\d{3})",
            title
        )

        if doc_id:
            headers = {}
            doc_metadata = {
                "document": doc_id.group(1),
                "document_type": doc_id.group(1).split("-")[1]
            }

            if "SUSTITUIDO" in title.upper():
                doc_metadata["status"] = "obsolete"

        headers = {
            key: value for key, value in headers.items()
            if key < level
        }
        headers[level] = title

        return headers, doc_metadata

    def _extract_metadata(self, line, doc_metadata):
        line = line.replace("**", "")

        patterns = {
            "document_version": (
                r"Versión(?: del procedimiento)?:\s*(\d+\.\d+)"
            ),
            "date": r"Fecha:\s*(\d{4}-\d{2}-\d{2})",
            "status": r"Estado:\s*(Vigente|Sustituido|Obsoleto)"
        }

        for key, pattern in patterns.items():
            match = re.search(pattern, line, re.I)
            if match:
                value = match.group(1)

                if key == "status":
                    value = (
                        "current" if value.lower() == "vigente"
                        else "obsolete"
                    )

                doc_metadata[key] = value

        applicability = re.search(
            r"(Aplicable a|Aplicabilidad histórica|Versiones afectadas)"
            r":\s*([^|]+)",
            line, re.I
        )

        if applicability:
            value = applicability.group(2)

            if re.search(r"todas", value, re.I):
                versions = ["V1.0", "V1.1", "V2.0"]
            else:
                versions = re.findall(
                    r"V\d+\.\d+",
                    value.split("Para V1.0")[0]
                )

            if versions:
                doc_metadata["applicable_versions"] = versions
                doc_metadata["applicability_type"] = (
                    "historical"
                    if "histórica" in applicability.group(1).lower()
                    else "general"
                )

    def _make_chunks(
        self, lines, headers, doc_metadata, source_file, start_id
    ):
        if not lines:
            return []

        text = "\n".join(line for line, _ in lines)
        pages = [page for _, page in lines]

        parts = self.text_splitter.split_text(text)
        chunks = []

        for index, part in enumerate(parts):
            metadata = {
                **doc_metadata,
                "section": headers.get(3),
                "subsection": headers.get(4),
                "page_start": min(pages),
                "page_end": max(pages),
                "source_file": source_file
            }

            titles = [
                doc_metadata.get("document", ""),
                *[headers[k] for k in sorted(headers)]
            ]

            chunks.append({
                "chunk_id": f"c{start_id + index}",
                "text": part,
                "embedding_text": "\n".join(titles + [part]),
                "metadata": metadata
            })

        return chunks
