
import re
from bisect import bisect_right
from langchain_text_splitters import RecursiveCharacterTextSplitter
from typing import List, Tuple
from .chunk_utils import parse_fields, parse_versions, bullet_fields, extract_refs, ALL_VERSIONS

from .config import MAX_CHARS, CHUNK_OVERLAP


Line = Tuple[str, int] #(texto de la línea, nº de página del PDF)

HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")

DOC_RE = re.compile(
    r"^(?:DOCUMENTO SUSTITUIDO\s*[—-]\s*)?" #prefijo opcional de los documentos sustituidos
    r"(HTM240-([A-Z]+)-(\d{3}))(?=\s|[—-]|$)" #id completo, tipo (PRC), número (001)
    r"\s*(?:[—-]\s*)?(.*)$" #resto del título
)
TERM_RE = re.compile(r"^\s*-\s+\*\*(.+?)\*\*\s*:\s*(.*)$")


#quita los ** y espacios sobrantes que deja el markdown en los títulos.
def _clean_title(t: str) -> str:
    return re.sub(r"\s+", " ", t.replace("**", "")).strip(" *")


class RawDoc:
    """Un documento completo (cabecera + todas sus líneas), todavía sin trocear."""

    def __init__(self, doc_id, doc_type, title, replaced):
        self.doc_id = doc_id
        self.doc_type = doc_type
        self.title = title
        self.replaced = replaced
        self.lines: List[Line] = []
        self.meta = {}


class Unit:
    def __init__(self, unit_type, unit_id, title, lines, extra=None, parent_id=None):
        self.unit_type = unit_type #qué es, por ejemplo "section"
        self.unit_id = unit_id #cómo se identifica, por ejemplo "9"
        self.title = title
        self.lines = lines
        self.extra = extra or {} #metadatos propios del tipo (de momento vacío)
        self.parent_id = parent_id #unidad mayor a la que pertenece (si no tiene, él mismo)


class TextChunker:

    def __init__(self, max_chars: int = MAX_CHARS, overlap: int = CHUNK_OVERLAP):
        #el splitter solo trocea las unidades que se pasen del máximo
        self.text_splitter = RecursiveCharacterTextSplitter(chunk_size=max_chars, chunk_overlap=overlap)
        self.max_chars = max_chars
        self.overlap = overlap


    def create_chunks(self, pages, source_file):
        return self.emit_documents(self.read_documents(pages), source_file)

    def read_documents(self, pages):
        #aplanar las páginas en una lista de (línea, página)
        lines = [(ln.rstrip(), p["page_number"]) for p in pages for ln in p["text"].splitlines()]

        #leer las cabeceras de todos los documentos y enlazar versiones
        docs = self._split_documents(lines)
        for d in docs:
            self._parse_doc_header(d)
        self._link_versions(docs)
        return docs

    def emit_documents(self, docs, source_file):
        #sacar las unidades y convertirlas en chunks
        chunks = []
        for d in docs:
            for unit in self._units(d):
                chunks.extend(self._emit(d, unit, source_file))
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

        #estado: current por defecto, replaced si es un documento sustituido
        document_status = (f.get("Estado") or "").lower()
        m["status"] = "replaced" if d.replaced or "sustituido" in document_status else "current"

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

        #guardar en el documento para usarlo al crear los chunks
        d.meta = m
        d.fields = f


    def _units_dic(self, d: RawDoc):
        terms = []
        for text, page in d.lines:
            m = TERM_RE.match(text)
            if m:
                terms.append((m.group(1).strip(), [(m.group(2).strip(), page)]))
            elif terms and text.strip():
                terms[-1][1].append((text.strip(), page))
        return [Unit("term", term, term, lines) for term, lines in terms]


    def _link_versions(self, docs):
        #enlazar cada documento sustituido con su versión vigente (mismo id)
        current = {d.doc_id: d for d in docs if d.meta["status"] == "current"}
        for d in docs:
            if d.meta["status"] == "replaced" and d.doc_id in current:
                version = current[d.doc_id].meta["doc_version"]
                d.meta["replaced_by"] = f"{d.doc_id}@{version}" if version else d.doc_id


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


    def _units_cat(self, d: RawDoc):
        #una unidad por componente ("CMP-01 — Bomba mecanica...")
        units = []
        for title, lines in self._sections(d):
            m = re.match(r"^(CMP-\d{2})\s*[—-]\s*(.*)$", title)
            if m:
                f = bullet_fields([t for t, _ in lines])
                units.append(Unit("component", m.group(1), title, lines, {
                    "circuit": f.get("Circuito / ubicación funcional"),
                    "values_version_unspecified": True,
                }))
        return units


    def _units_dtc(self, d: RawDoc):
        #un código por unidad, el subsistema viene del subtítulo ### que lo contiene
        units, subsystem = [], None
        for text, page in d.lines:
            m = HEADING_RE.match(text)
            if m and len(m.group(1)) == 3:
                subsystem = re.sub(r"^Subsistema:\s*", "", _clean_title(m.group(2)))
            elif m and len(m.group(1)) == 4:
                title = _clean_title(m.group(2))
                code = re.match(r"^(HTM-\d{4})\s*[—-]\s*(.*)$", title)
                if code:
                    units.append(Unit("dtc", code.group(1), f"{title} ({subsystem})", [], {"subsystem": subsystem}))
            elif units:
                units[-1].lines.append((text, page))

        #leer los campos de cada código y guardarlos como metadatos
        for u in units:
            f = bullet_fields([t for t, _ in u.lines])
            u.extra.update({
                "severity": f.get("Severidad"),
                "recommended_procedure": f.get("Procedimiento recomendado"),
                "version_dependent": "Nota de compatibilidad de versión" in f,
            })
        return units


    def _units_bol(self, d: RawDoc):
        #el boletín entero es una unidad, con la cabecera dentro del texto
        affected = d.meta.get("affected_text") or ""
        return [Unit("bulletin", d.doc_id, d.title, d.lines, {
            "priority": d.meta.get("priority"),
            "amends_documents": extract_refs(affected),
        })]


    def _units_prc(self, d: RawDoc):
        #un procedimiento = 3 trozos: requisitos, pasos y resultado
        secs = dict(self._sections(d))
        groups = {
            "ficha": ("Requisitos y seguridad", ["Objetivo", "Aplicabilidad", "Perfil autorizado", "Riesgos", "Equipos de protección individual", "Herramientas necesarias", "Condiciones previas"]),
            "pasos": ("Pasos", ["Pasos"]),
            "resultado": ("Resultado y verificación", ["Valores esperados", "Criterios de aceptación", "Acción si el resultado no es correcto", "Verificación final", "Documentos relacionados"]),
        }

        def text_of(name):
            return " ".join(t for t, _ in secs.get(name, []) if t.strip())

        #metadatos que comparten los 3 trozos
        apply_raw = text_of("Aplicabilidad")
        level = re.search(r"nivel\s+(\d)", text_of("Perfil autorizado"))
        common = {
            "applicable_versions": parse_versions(apply_raw) or list(ALL_VERSIONS),
            "applicability_source": "declared",
            "authorized_level": int(level.group(1)) if level else None,
        }

        #crear las 3 unidades, con el título del procedimiento y el subtítulo como título de la unidad
        units = []
        for part, (label, names) in groups.items():
            lines = []
            for name in names:
                if secs.get(name):
                    lines.append((f"### {name}", secs[name][0][1]))
                    lines += secs[name]
            units.append(Unit("procedure_part", part, f"{d.title} — {label}", lines, dict(common), parent_id=d.doc_id))
        return units


    def _units_replaced(self, d: RawDoc):
        #el documento sustituido entero es una unidad; el id lleva la versión para no chocar con el vigente
        return [Unit("replaced_doc", f"v{d.meta['doc_version']}", d.title, d.lines, {"replaced_by": d.meta.get("replaced_by")})] 


    def _units_dia(self, d: RawDoc):
        #cada árbol (4.1 ... 4.12) es una unidad; si se pasa del máximo, _emit la parte
        units = []
        for title, lines in self._sections(d):
            m = re.match(r"^(4\.\d+)\s+(.*)$", title)
            if m:
                units.append(Unit("diagnostic_tree", m.group(1), title, lines))
        return units


    def _units_his(self, d: RawDoc):
        units = []
        for title, lines in self._sections(d):
            m = re.match(r"^(HTM-CASO-\d{3})\s*[—-]\s*.*\((V\d\.\d),", title)
            if m:
                units.append(Unit("case", m.group(1), title, lines, {
                    "applicable_versions": [m.group(2)],
                    "applicability_source": "declared",
                    "historical": True,
                }))
        return units 


    def _units_adv(self, d: RawDoc):
        #secciones normales, menos la 1 (tabla de testigos) que va fila a fila
        units = [u for u in self._units_sections(d) if u.unit_id != "1"]
        table = next((l for t, l in self._sections(d) if t.startswith("1.")), [])
        rows = []
        for text, page in table:
            if not text.startswith("|") or text.startswith("|---") or text.startswith("|ID|"):
                continue
            cells = [c.strip() for c in text[1:-1].split("|")]
            if len(cells) != 5:
                continue
            if cells[0] == "" and rows:
                #fila partida por el salto de página: unir con la anterior
                rows[-1][0] = [f"{a} {b}".strip() for a, b in zip(rows[-1][0], cells)]
                rows[-1][2] = page
            elif re.fullmatch(r"TES-\d{2}", cells[0]):
                rows.append([cells, page, page])
        for (id_, name, color, meaning, urgency), page, last_page in rows:
            body = [(f"- **Color:** {color}", page),
                    (f"- **Significado:** {meaning}", page),
                    (f"- **Urgencia:** {urgency}", last_page)]
            units.append(Unit("indicator", id_, f"{id_} — {name}", body, {"urgency": urgency}))
        return units


    def _units_esq(self, d: RawDoc):
        units = []
        for title, lines in self._sections(d):
            m = re.match(r"^(\d+)\.\s+", title)
            if not m:
                continue
            prose, code, inside = [], [], False
            for text, page in lines:
                if text.startswith("```"):
                    inside = not inside
                elif inside:
                    code.append((text, page))
                elif text.strip():
                    prose.append((text, page))
            if code:
                prose.append(("Diagrama (código mermaid, sin espacios por la extracción):", code[0][1]))
            units.append(Unit("diagram", m.group(1), title, prose + code))
        return units


    def _units(self, d: RawDoc):
        #documentos sustituidos
        if d.meta["status"] == "replaced":
            return self._units_replaced(d)
        #elegir cómo sacar las unidades según el tipo de documento
        builders = {
            "MAN": self._units_sections,
            "OPE": self._units_sections,
            "MNT": self._units_sections,
            "SEG": self._units_sections,
            "CAT": self._units_cat,
            "DTC": self._units_dtc,
            "BOL": self._units_bol,
            "PRC": self._units_prc,
            "DIA": self._units_dia,
            "HIS": self._units_his,
            "ADV": self._units_adv,
            "ESQ": self._units_esq,
            "DIC": self._units_dic,
        }
        builder = builders.get(d.doc_type)
        return (builder or self._units_sections)(d)


    def _emit(self, d: RawDoc, u: Unit, source_file: str):
        # Conservar la posición y la página de cada línea del texto normalizado.
        lines, offsets, pages = [], [], []
        offset = 0
        for text, page in u.lines:
            text = re.sub(r"^#{3,6}\s+(.*?)\s*$", r"\1:", text.replace("**", "")).rstrip()
            if not text and (not lines or not lines[-1]):
                continue
            lines.append(text)
            offsets.append(offset)
            pages.append(page)
            offset += len(text) + 1
        body = "\n".join(lines).rstrip()
        if not body:
            return []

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
            "unit_type": u.unit_type,
            "unit_id": u.unit_id,
            "unit_title": u.title,
            "citation": self._citation(d, u),
            "source_file": source_file,
            **u.extra,
        }

        #si la unidad se pasa del máximo, se parte, y parent_id es común a todos los trozos
        chunk_base = d.doc_id if u.unit_id == d.doc_id else f"{d.doc_id}::{u.unit_id}"
        parts = self.text_splitter.split_text(body) if len(body) > self.max_chars else [body]

        chunks = []
        start = end = 0
        for i, part in enumerate(parts):
            start = body.index(part, max(start, end - self.overlap))
            end = start + len(part)
            part_pages = pages[bisect_right(offsets, start) - 1:bisect_right(offsets, end - 1)]
            meta = {
                **metadata,
                "parent_id": u.parent_id or chunk_base,
                "page_start": min(part_pages),
                "page_end": max(part_pages),
            }
            meta["refs"] = extract_refs(part, exclude={d.doc_id, u.unit_id, f"{d.doc_id}>{u.unit_id}"})

            if len(parts) > 1:
                meta["part"], meta["parts_total"] = i + 1, len(parts)
            #text es lo que lee el LLM; embedding_text es lo que se convierte en vector
            embedding_text = "\n".join([
                f"{d.doc_id} — {d.title}",
                u.title,
                f"Versiones: {', '.join(metadata['applicable_versions'])} | Estado: {d.meta['status']}",
                part,
            ])
            chunks.append({
                "chunk_id": chunk_base if len(parts) == 1 else f"{chunk_base}::p{i + 1}",
                "text": f"[{d.doc_id} — {u.title}]\n{part}",
                "embedding_text": embedding_text,
                "metadata": meta,
            })
        return chunks


    @staticmethod
    def _citation(d: RawDoc, u: Unit) -> str:
        #cómo se cita el chunk en la respuesta
        if u.unit_id == d.doc_id:
            return d.doc_id
        #si es un documento sustituido, se indica que está sustituido
        if d.meta["status"] == "replaced":
            return f"{d.doc_id} v{d.meta['doc_version']} (sustituido)"
        #si es unn documento de tipo DTC
        if u.unit_type == "diagnostic_tree":
            return f"{d.doc_id} > {u.unit_id}"
        
        return f"{d.doc_id} §{u.unit_id}" if u.unit_type in ("section", "diagram") else f"{d.doc_id} › {u.unit_id}"
