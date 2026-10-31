
import re
from langchain_text_splitters import RecursiveCharacterTextSplitter
from typing import Any, Dict, List, Optional, Tuple
from chunk_utils import parse_fields, parse_versions, ALL_VERSIONS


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
        self.meta = {}


class Unit:
    def __init__(self, unit_type, unit_id, title, lines, extra=None):
        self.unit_type = unit_type #qué es, por ejemplo "section"
        self.unit_id = unit_id #cómo se identifica, por ejemplo "9"
        self.title = title
        self.lines = lines
        self.extra = extra or {} #metadatos propios del tipo (de momento vacío)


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


    def _parse_doc_header(self, d: RawDoc) -> None:
        #coger solo las líneas anteriores al primer subtítulo (la cabecera)
        head = []
        for text, _ in d.lines:
            if HEADING_RE.match(text):
                break
            head.append(text)
        head_text = "\n".join(head)

        #pasar "**Clave:** valor | ..." a diccionario
        f = parse_fields(head_text)
        m = {}

        #versión: solo el número, a veces viene como "1.0 (obsoleta)"
        ver = f.get("Versión") or f.get("Versión del procedimiento") or ""
        vm = re.match(r"(\d+\.\d+)", ver)
        m["doc_version"] = vm.group(1) if vm else None

        #fecha: los boletines la llaman "Fecha de entrada en vigor"
        m["doc_date"] = f.get("Fecha") or f.get("Fecha de entrada en vigor")

        #estado: current por defecto, superseded si es un documento sustituido
        estado = (f.get("Estado") or "").lower()
        m["status"] = "superseded" if d.superseded or "sustituido" in estado else "current"

        #versiones aplicables: cada tipo usa un nombre distinto para el campo
        #guardar el texto original y la lista limpia, None si no lo declara (en los PRC aparece en el paso 3)
        raw = (f.get("Aplicable a") or f.get("Versiones afectadas") or f.get("Aplicabilidad histórica") or "")
        m["applicability_raw"] = raw or None
        m["applicable_versions"] = (parse_versions(raw) or list(ALL_VERSIONS)) if raw else None

        #solo boletines: fecha efectiva, prioridad y documentos afectados
        if d.doc_type == "BOL":
            m["effective_date"] = f.get("Fecha de entrada en vigor")
            m["priority"] = f.get("Prioridad")
            m["affected_text"] = f.get("Documento(s) sustituido(s) o afectado(s)")

        #documentos sustituidos: apuntar por cuál (por ejemplo, "HTM240-MNT-001@1.1")
        sb = re.search(r"[Ss]ustituido por:\s*\**\s*(HTM240-[A-Z]+-\d{3})\s*v?(\d+\.\d+)", head_text)
        if sb:
            m["superseded_by"] = f"{sb.group(1)}@{sb.group(2)}"

        #guardar en el documento para usarlo al crear los chunks
        d.meta = m


    def _sections(self, d: RawDoc, level: int = 3):
        #trocear el documento en secciones según los subtítulos (###)
        out = []
        for text, page in d.lines:
            m = HEADING_RE.match(text)
            if m and len(m.group(1)) == level:
                out.append((_clean_title(m.group(2)), []))
            elif out:
                out[-1][1].append((text, page))
        return out


    def _units_sections(self, d: RawDoc):
        #una unidad por sección, usando el número del título como id
        units = []
        for title, lines in self._sections(d):
            m = re.match(r"^(\d+(?:\.\d+)*)\.?\s+(.*)$", title)
            number = m.group(1) if m else title
            units.append(Unit("section", number, title, lines))
        return units


    def _emit(self, d: RawDoc, u: Unit, source_file: str):
        #texto de la unidad limpio, sin negritas ni líneas en blanco de más
        body = "\n".join(t for t, _ in u.lines).replace("**", "")
        body = re.sub(r"\n{3,}", "\n\n", body).strip()
        pages = [p for t, p in u.lines if t.strip()]

        #metadatos comunes a todos los chunks + los propios del tipo (u.extra)
        versions = d.meta.get("applicable_versions")
        metadata = {
            "doc_id": d.doc_id,
            "doc_type": d.doc_type,
            "doc_title": d.title,
            "doc_version": d.meta.get("doc_version"),
            "doc_date": d.meta.get("doc_date"),
            "status": d.meta["status"],
            "applicable_versions": versions or list(ALL_VERSIONS),
            "applicability_source": "declared" if versions else "implicit_all",
            "applicability_raw": d.meta.get("applicability_raw"),
            "unit_type": u.unit_type,
            "unit_id": u.unit_id,
            "unit_title": u.title,
            "citation": self._citation(d, u),
            "page_start": min(pages),
            "page_end": max(pages),
            "source_file": source_file,
            **u.extra,
        }

        #text es lo que lee el LLM; embedding_text es lo que se convierte en vector
        embedding_text = "\n".join([
            f"{d.doc_id} — {d.title}",
            u.title,
            f"Versiones: {', '.join(metadata['applicable_versions'])} | Estado: {d.meta['status']}",
            body,
        ])
        return [{
            "chunk_id": f"{d.doc_id}::{u.unit_id}",
            "text": f"[{d.doc_id} — {u.title}]\n{body}",
            "embedding_text": embedding_text,
            "metadata": metadata,
        }]


    @staticmethod
    def _citation(d: RawDoc, u: Unit) -> str:
        #cómo se cita el chunk en la respuesta
        return f"{d.doc_id} §{u.unit_id}" if u.unit_type == "section" else f"{d.doc_id} › {u.unit_id}"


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
