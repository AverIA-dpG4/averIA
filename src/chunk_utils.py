"""chunk_utils.py: funciones auxiliares de chunking (no dependen de ningún documento concreto)."""
import re
from typing import Dict, List

ALL_VERSIONS = ["V1.0", "V1.1", "V2.0"]


def _ver_key(v: str):
    """'V1.1' -> (1, 1). Para ordenar y comparar versiones."""
    major, minor = v.lstrip("V").split(".")
    return int(major), int(minor)


def parse_fields(text: str) -> Dict[str, str]:
    """'**Clave:** valor | **Otra:** valor'  ->  {'Clave': 'valor', 'Otra': 'valor'}"""
    keys = list(re.finditer(r"\*\*([^*]{2,70}?):\*\*\s*", text))
    fields = {}
    for i, m in enumerate(keys):
        end = keys[i + 1].start() if i + 1 < len(keys) else len(text)
        #cortar el valor en la primera línea en blanco (lo de después es un párrafo, no un campo)
        value = re.split(r"\n\s*\n", text[m.end():end], maxsplit=1)[0]
        fields[m.group(1).strip()] = value.replace("\n", " ").strip().strip("|").strip()
    return fields


def parse_versions(text: str) -> List[str]:
    """Texto libre de aplicabilidad -> lista de versiones ('V1.0', 'V1.1', 'V2.0')."""
    if not text:
        return []
    text = re.split(r"\.\s", text.strip(), maxsplit=1)[0] #solo la primera frase
    parts = re.split(
        r"\b(?:no aplica a|no es aplicable a|no retrocompatible con|excepto|salvo)\b",
        text, maxsplit=1, flags=re.I,
    )
    positive = parts[0]
    negative = parts[1] if len(parts) > 1 else ""

    def expand(chunk: str) -> List[str]:
        if re.search(r"\btodas?\b", chunk, re.I):
            return list(ALL_VERSIONS)
        found = []
        for m in re.finditer(r"V(\d+)\.(x|\d+)", chunk):
            if m.group(2) == "x": #por ejemplo V1.x significa V1.0 y V1.1
                found += [v for v in ALL_VERSIONS if v.startswith(f"V{m.group(1)}.")]
            else:
                found.append(f"V{m.group(1)}.{m.group(2)}")
        if found and re.search(r"posteriores", chunk, re.I): #por ejemplo "V1.1 y posteriores"
            base = min(found, key=_ver_key)
            found += [v for v in ALL_VERSIONS if _ver_key(v) >= _ver_key(base)]
        return found

    versions = set(expand(positive)) - set(expand(negative))
    return sorted(versions, key=_ver_key)


def bullet_fields(lines: List[str]) -> Dict[str, str]:
    """viñetas '- **Campo:** valor' -> {'Campo': 'valor'}"""
    out, cur = {}, None
    for ln in lines:
        m = re.match(r"^\s*-\s+\*\*([^*]{2,70}?):\*\*\s*(.*)$", ln)
        if m:
            cur = m.group(1).strip()
            out[cur] = m.group(2).strip()
        elif cur and ln.strip():
            out[cur] += " " + ln.strip()
    return out


DOC_TYPES = "MAN|CAT|OPE|MNT|PRC|DIA|DTC|ADV|SEG|BOL|HIS|ESQ|DIC"
DOCUMENT_CODE = rf"(?:HTM240-)?(?P<code>(?:{DOC_TYPES})-\d{{3}})\b"
REVISION_LABEL = r"(?:revisi[oó]n|rev\.|versi[oó]n(?:\s+del\s+(?:documento|procedimiento))?)"
REVISION_NUMBER = r"v?(?P<revision>\d+\.\d+)\b"
DOCUMENT_REVISIONS = (
    re.compile(rf"\b{DOCUMENT_CODE}(?:\s*@\s*|[\s,:]+{REVISION_LABEL}[\s:]*){REVISION_NUMBER}", re.I),
    re.compile(
        rf"\b{REVISION_LABEL}[\s:]+{REVISION_NUMBER}\s+"
        rf"(?:de(?:l\s+(?:documento|procedimiento))?\s+){DOCUMENT_CODE}",
        re.I,
    ),
)


def extract_document_revisions(text: str) -> dict[str, set[str]]:
    revisions: dict[str, set[str]] = {}
    for pattern in DOCUMENT_REVISIONS:
        for match in pattern.finditer(text):
            code = f"HTM240-{match['code'].upper()}"
            revisions.setdefault(code, set()).add(match["revision"])
    return revisions


def extract_refs(text: str, exclude=()) -> List[str]:
    """ids a los que apunta un texto: documentos, árboles, códigos DTC, testigos y componentes."""
    docs, trees, codes = [], [], []

    #documentos: HTM240-PRC-001 / HTM240-PRC-001, 005, 008 / PRC-001 a PRC-010
    pat = rf"(?:HTM240-)?\b({DOC_TYPES})-(\d{{3}})((?:\s*,\s*\d{{3}}\b)*)(?:\s+a\s+(?:HTM240-)?\1-(\d{{3}}))?"
    for m in re.finditer(pat, text, re.I):
        kind, first, extra, last = m.groups()
        kind = kind.upper()
        nums = [int(first)] + [int(n) for n in re.findall(r"\d{3}", extra)]
        if last:
            nums = list(range(int(first), int(last) + 1))
        docs += [f"HTM240-{kind}-{n:03d}" for n in nums]

    # La sección explícita tiene prioridad sobre la referencia al documento entero.
    for m in re.finditer(rf"(?:HTM240-)?\b((?:{DOC_TYPES})-\d{{3}})\s*[>§—-]\s*(\d+(?:\.\d+)*)\b", text, re.I):
        doc = f"HTM240-{m.group(1).upper()}"
        trees.append(f"{doc}>{m.group(2)}")
    for m in re.finditer(r"[áa]rbol(?:es)?\s+(4\.\d+(?:\s*(?:,|y)\s*4\.\d+)*)", text, re.I):
        trees += [f"HTM240-DIA-001>{n}" for n in re.findall(r"4\.\d+", m.group(1))]

    #códigos DTC: HTM-0101 / HTM-0101 a HTM-0110
    for m in re.finditer(r"\bHTM-?(\d{4})\b(?:\s+a\s+HTM-?(\d{4})\b)?", text, re.I):
        first, last = int(m.group(1)), int(m.group(2) or m.group(1))
        codes += [f"HTM-{n:04d}" for n in range(first, last + 1)]

    entities = re.findall(r"\b(?:(?:TES|CMP)-?\d{2}|HTM-CASO-\d{3})\b", text.upper())
    entities = [re.sub(r"^(TES|CMP)(\d{2})$", r"\1-\2", entity) for entity in entities]
    qualified = {ref.split(">")[0] for ref in trees}
    refs = dict.fromkeys(trees + codes + entities + [doc for doc in docs if doc not in qualified])
    return [r for r in refs if r not in exclude]


