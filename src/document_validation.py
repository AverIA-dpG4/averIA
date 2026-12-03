"""Validación de las altas con los formatos del corpus ThermoDrive."""
import re
from datetime import date
from functools import lru_cache

from .chunking import DOC_RE, HEADING_RE, TERM_RE, TextChunker, _clean_title
from .chunk_utils import ALL_VERSIONS, bullet_fields, parse_versions
from .config import PDF_PATH

REPEATED_SECTIONS = {
    "CAT": r"CMP-\d{2}\s*[—-]\s*\S.*",
    "DIA": r"4\.\d+\s+\S.*",
    "DTC": r"Subsistema:\s*\S.*",
    "HIS": r"HTM-CASO-\d{3}\s*[—-]\s*.*\(V\d\.\d,.*\)",
}
TITLE_WITHOUT_HEADING = re.compile(r"(?:DOCUMENTO SUSTITUIDO\s*[—-]\s*)?HTM240-[A-Z]+-\d{3}\s*[—-]\s*\S")


@lru_cache(maxsize=1)
def reference_documents():
    from .ingest import PDFIngestor

    pages = PDFIngestor(str(PDF_PATH)).extract_pages()
    docs = {doc.doc_id: doc for doc in TextChunker().read_documents(pages)
            if doc.meta["status"] == "current"}
    if not docs:
        raise ValueError("No se pudieron leer los formatos y versiones del PDF original.")
    return docs


def normalize_document_pages(pages):
    """Adapta títulos de PDF individuales (#) a la jerarquía del corpus (##)."""
    normalized = []
    title_level = None
    front_matter = False
    for page in pages:
        output = []
        for line in page["text"].splitlines():
            heading = HEADING_RE.match(line)
            if heading:
                marks, title = heading.groups()
                level = len(marks)
                clean_title = _clean_title(title)
                if DOC_RE.match(clean_title):
                    if level > 2:
                        raise ValueError(f"Pág. {page['page_number']}: cabecera documental mal formada: {title}.")
                    title_level = level
                    line = f"## {title}"
                elif title_level is not None and level > title_level:
                    line = f"{'#' * min(6, level + 2 - title_level)} {title}"
                elif title_level is None and clean_title in {"ThermoDrive HTM-240", "Contents", "Índice"}:
                    front_matter = True
                    continue
                else:
                    raise ValueError(f"Pág. {page['page_number']}: encabezado sin documento: {title}.")
            elif TITLE_WITHOUT_HEADING.match(_clean_title(line)):
                # El extractor puede etiquetar un título breve como cabecera de página.
                title_level = title_level or 1
                line = f"## {line}"
            elif title_level is None and line.strip():
                if not front_matter:
                    raise ValueError(f"Pág. {page['page_number']}: contenido sin cabecera documental HTM240.")
                continue
            output.append(line)
        normalized.append({**page, "text": "\n".join(output)})
    return normalized


def _required_fields(fields, required, description):
    missing = sorted(key for key in required if not fields.get(key))
    if missing:
        raise ValueError(f"{description}: faltan campos: {', '.join(missing)}.")


def _table_headers(lines):
    rows = [re.sub(r"[\s*]", "", text) for text, _ in lines]
    return {rows[i - 1] for i in range(1, len(rows) - 1)
            if rows[i].startswith("|---") and rows[i - 1].startswith("|") and rows[i + 1].startswith("|")}


def _validate_structure(chunker, doc, reference):
    code = doc.doc_id
    sections = chunker._sections(doc)
    titles = [title for title, _ in sections]
    if len(titles) != len(set(titles)):
        raise ValueError(f"{code}: hay secciones repetidas.")
    for title, lines in sections:
        if not any(text.strip() and not HEADING_RE.match(text) for text, _ in lines):
            raise ValueError(f"{code}: la sección «{title}» está vacía.")

    pattern = REPEATED_SECTIONS.get(doc.doc_type)
    if pattern:
        for title in titles:
            if not re.fullmatch(pattern, title):
                raise ValueError(f"{code}: la sección «{title}» no sigue el formato de {doc.doc_type}.")
    elif doc.doc_type != "DIC":
        reference_sections = dict(chunker._sections(reference))
        expected = list(reference_sections)
        if titles != expected:
            missing = [title for title in expected if title not in titles]
            detail = f"faltan secciones: {', '.join(missing)}" if missing else "hay secciones adicionales o fuera de orden"
            raise ValueError(f"{code}: {detail}.")
        for title, lines in sections:
            if not _table_headers(reference_sections[title]).issubset(_table_headers(lines)):
                raise ValueError(f"{code}: la tabla de «{title}» no sigue el formato original.")

    units = chunker._units(doc)
    if not units or any(not any(text.strip() for text, _ in unit.lines) for unit in units):
        raise ValueError(f"{code}: hay unidades sin contenido reconocible.")
    if len({unit.unit_id for unit in units}) != len(units):
        raise ValueError(f"{code}: se repiten identificadores dentro del documento.")
    if doc.doc_type == "DTC":
        for title, lines in sections:
            entries = [m.group(2) for text, _ in lines if (m := HEADING_RE.match(text)) and len(m.group(1)) == 4]
            if not entries or any(not re.match(r"HTM-\d{4}\s*[—-]\s*\S", _clean_title(entry)) for entry in entries):
                raise ValueError(f"{code}: códigos DTC mal formados en «{title}».")
    if pattern:
        reference_fields = [set(bullet_fields([line for line, _ in unit.lines]))
                            for unit in chunker._units(reference)]
        required = set.intersection(*reference_fields)
        for unit in units:
            _required_fields(bullet_fields([line for line, _ in unit.lines]), required, f"{code}, {unit.unit_id}")
    if doc.doc_type == "PRC":
        bodies = dict(sections)
        if not any(re.match(r"\s*1[.)]\s+\S", text) for text, _ in bodies["Pasos"]):
            raise ValueError(f"{code}: la sección «Pasos» debe contener una lista numerada.")
        if not set(parse_versions(" ".join(text for text, _ in bodies["Aplicabilidad"]))) & set(ALL_VERSIONS):
            raise ValueError(f"{code}: la sección «Aplicabilidad» no indica versiones del vehículo.")
    if doc.doc_type == "ADV":
        if not any(unit.unit_type == "indicator" for unit in units):
            raise ValueError(f"{code}: falta una fila de testigo con el formato esperado.")
    if doc.doc_type == "ESQ":
        for title, lines in sections:
            fences = sum(text.startswith("```") for text, _ in lines)
            if not fences or fences % 2:
                raise ValueError(f"{code}: falta un bloque de diagrama completo en «{title}».")
    count_fields = {"CAT": "Total de componentes", "DIC": "Total de términos",
                    "DTC": "Total de códigos", "HIS": "Total de casos"}
    if count_field := count_fields.get(doc.doc_type):
        if doc.fields[count_field] != str(len(units)):
            raise ValueError(f"{code}: {count_field} no coincide con las {len(units)} entradas reconocidas.")
    if doc.doc_type == "DIC":
        for text, _ in doc.lines:
            if text.lstrip().startswith("- ") and not TERM_RE.match(text):
                raise ValueError(f"{code}: hay un término sin el formato «término: definición».")


def validate_documents(chunker, pages):
    docs = chunker.read_documents(normalize_document_pages(pages))
    if not docs:
        raise ValueError("El PDF no contiene documentos HTM240 con texto extraíble.")
    seen = set()
    for doc in docs:
        if doc.doc_type == "BOL":
            raise ValueError(f"{doc.doc_id}: no se permite añadir boletines.")
        if doc.doc_id in seen:
            raise ValueError(f"{doc.doc_id}: el código está repetido en el PDF.")
        seen.add(doc.doc_id)

    references = reference_documents()
    by_type = {doc.doc_type: doc for doc in references.values()}
    for doc in docs:
        reference = references.get(doc.doc_id) or by_type.get(doc.doc_type)
        if reference is None:
            raise ValueError(f"{doc.doc_id}: tipo documental no admitido.")
        if not doc.title or doc.meta["status"] != "current":
            raise ValueError(f"{doc.doc_id}: se requiere un título y un documento vigente.")
        _required_fields(doc.fields, reference.fields, doc.doc_id)
        code = doc.fields.get("Código") or doc.fields.get("Documento")
        if code and code != doc.doc_id:
            raise ValueError(f"{doc.doc_id}: el código de la cabecera no coincide con el título.")
        version = doc.fields.get("Versión") or doc.fields.get("Versión del procedimiento")
        if version is not None and not re.fullmatch(r"\d+\.\d+", version):
            raise ValueError(f"{doc.doc_id}: la versión debe tener el formato número.número.")
        if state := doc.fields.get("Estado"):
            if state.casefold() != "vigente":
                raise ValueError(f"{doc.doc_id}: el campo «Estado» debe ser «Vigente».")
        if value := doc.fields.get("Fecha"):
            try:
                if date.fromisoformat(value).isoformat() != value:
                    raise ValueError
            except ValueError:
                raise ValueError(f"{doc.doc_id}: la fecha debe tener el formato AAAA-MM-DD.") from None
        if applicability := doc.fields.get("Aplicable a"):
            if not set(parse_versions(applicability)) & set(ALL_VERSIONS):
                raise ValueError(f"{doc.doc_id}: «Aplicable a» no indica versiones del vehículo.")
        _validate_structure(chunker, doc, reference)
    return docs
