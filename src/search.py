"""Hybrid retrieval and corpus reference resolution."""
import re
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from unicodedata import combining, normalize

from .chunk_utils import ALL_VERSIONS, extract_document_revisions, extract_refs
from .config import DB_PATH
from .indexing import INDEX_LOCK, deserialize_metadata, open_index, version_key
from .text_to_vect import get_embedding_model

ENTITY_TYPES = {"component", "dtc", "indicator", "case"}
SPECIFIC_CATALOGS = {"CAT", "DIA", "DTC", "ADV"}
# Nombre abreviado del CMP-02 y su prueba funcional en el corpus ThermoDrive.
AUXILIARY_PUMP_A = re.compile(r"\bbomba\s+(?:el[eé]ctrica\s+)?auxiliar\s+a\b(?!\s+\d)", re.I)
PROCEDURE_SECTION = re.compile(r"^([^\W\d_][^:\n]+):[^\S\n]*$", re.MULTILINE)


def _reference_keys(metadata):
    doc, unit = metadata["doc_id"], metadata["unit_id"]
    yield f"{doc}>{unit}"
    if metadata["unit_type"] in ENTITY_TYPES:
        yield unit
    if metadata.get("doc_version"):
        yield f"{doc}@{metadata['doc_version']}"
    yield doc


def _source(fragment):
    m = fragment["metadata"]
    source_path = Path(m["source_file"])
    return {
        "chunk_id": fragment["chunk_id"],
        "doc_code": source_path.name if m["doc_type"] == "generico" else m["doc_id"],
        "page_start": m["page_start"],
        "page_end": m["page_end"],
        "citation": m["citation"],
        "document_version": m.get("doc_version"),
        "applicable_versions": m.get("applicable_versions", []),
        "status": m["status"],
        "file_id": m.get("file_id"),
        "source_revision": m.get("source_revision"),
        "url": f"{source_path.resolve().as_uri()}#page={m['page_start']}",
        "score": fragment["rrf_score"],
    }


def _normalize_section(text):
    normalized = normalize("NFD", " ".join(text.casefold().split()))
    return "".join(char for char in normalized if not combining(char))


def _matches_procedure_section(text, question):
    return any(
        re.search(rf"\b{re.escape(_normalize_section(heading))}\b", question)
        for heading in PROCEDURE_SECTION.findall(text)
    )


def _select_fragments(fragments, ranking, references, top_k, *, question, all_vehicle_versions=False):
    # Use the hybrid ranking to break ties between parts of a document.
    rank_by_id = {chunk_id: rank for rank, chunk_id in enumerate(ranking)}
    section_question = _normalize_section(question)
    targets = defaultdict(list)
    bulletins = defaultdict(list)
    for chunk_id, fragment in fragments.items():
        m = fragment["metadata"]
        for key in _reference_keys(m):
            targets[key].append(chunk_id)
        if m["doc_type"] == "BOL":
            refs = set(m.get("refs", ())) | set(m.get("amends_documents", ()))
            for ref in refs:
                bulletins[ref].append(chunk_id)

    def by_relevance(ids):
        return sorted(ids, key=lambda i: (rank_by_id.get(i, len(rank_by_id)), i))

    def resolve(ref):
        if ">" in ref and not targets[ref]:
            return targets[ref.split(">", 1)[0]], True
        return targets[ref], False

    selected = {}

    def add(chunk_id, relation, *, origin=None, reference=None):
        if len(selected) < top_k and chunk_id not in selected:
            item = {
                **fragments[chunk_id], "relation": relation,
                "origin": origin, "reference": reference,
            }
            selected[chunk_id] = {**item, "source": _source(item)}

    for ref in references:
        ids, is_general = resolve(ref)
        direct_matches = by_relevance(ids)
        if ref.startswith("HTM240-PRC-"):
            direct_matches.sort(key=lambda chunk_id: not _matches_procedure_section(
                fragments[chunk_id]["text"], section_question,
            ))
        relation = "general_document_reference" if is_general else "question_reference"
        if all_vehicle_versions and ref.startswith("HTM240-"):
            first_by_revision = {}
            for chunk_id in direct_matches:
                meta = fragments[chunk_id]["metadata"]
                first_by_revision.setdefault((meta["doc_id"], meta.get("doc_version")), chunk_id)
            direct_matches = list(first_by_revision.values())
        else:
            direct_matches = direct_matches[:1]
        for chunk_id in direct_matches:
            add(chunk_id, relation, reference=ref)

    # Expand one hop from each top result, using at most one bulletin and one reference.
    roots = list(dict.fromkeys([*selected, *ranking[:top_k]]))[:top_k]
    for chunk_id in roots:
        add(chunk_id, "search")
        if len(selected) >= top_k:
            break
        m = fragments[chunk_id]["metadata"]
        keys = [
            key for key in _reference_keys(m)
            if key != m["doc_id"] or m["doc_type"] not in SPECIFIC_CATALOGS
        ]
        if m["doc_type"] != "BOL":
            for key in keys:
                related = by_relevance(i for i in bulletins[key] if i not in selected)
                if related:
                    add(related[0], "related_bulletin", origin=chunk_id, reference=key)
                    break

        refs = dict.fromkeys([
            m.get("replaced_by"),
            *extract_refs(m.get("recommended_procedure") or ""),
            *m.get("amends_documents", []),
            *m.get("refs", []),
        ])
        refs.pop(None, None)
        for ref in refs:
            ids, is_general = resolve(ref)
            related = by_relevance(
                i for i in ids if i not in selected
                and (fragments[i]["metadata"]["status"] == "current" or "@" in ref)
            )
            if related:
                relation = "general_document_reference" if is_general else "document_reference"
                add(related[0], relation, origin=chunk_id, reference=ref)
                break
    return list(selected.values())


@lru_cache(maxsize=8)
def _lexical_index(documents):
    from sklearn.feature_extraction.text import TfidfVectorizer

    vectorizer = TfidfVectorizer(strip_accents="unicode")
    try:
        return vectorizer, vectorizer.fit_transform(documents)
    except ValueError as error:
        if "empty vocabulary" not in str(error):
            raise
        return None, None


def _applicable_editions(rows, versions):
    """Resolve the effective coverage from the existing index without rewriting stored status."""
    latest = {}
    candidates = {}
    for chunk_id, meta in rows.items():
        revision = meta.get("doc_version")
        number = version_key(revision)
        if meta["status"] != "current" and not (
            meta["status"] == "replaced" and meta.get("applicability_source") == "declared" and number
        ):
            continue
        priority = (number, revision or "")
        scopes = [(meta["doc_id"], version) for version in versions if meta.get(f"aplica_{version}")]
        candidates[chunk_id] = (priority, scopes)
        for scope in scopes:
            latest[scope] = max(latest.get(scope, priority), priority)
    return {
        chunk_id: [version for code, version in scopes if latest[(code, version)] == priority]
        for chunk_id, (priority, scopes) in candidates.items()
    }


def hybrid_search(
    question_text, top_k=5, k_fusion=60, *, db_path=DB_PATH, version=None,
    include_replaced=False, collection=None, model=None, max_distance=None,
):
    from sklearn.metrics.pairwise import cosine_similarity

    if not question_text.strip() or top_k < 1 or k_fusion < 1:
        raise ValueError("Indica una pregunta y parámetros de búsqueda positivos.")
    if version is not None and version not in ALL_VERSIONS:
        raise ValueError(f"Versión de vehículo desconocida: {version}")

    references = extract_refs(question_text)
    revisions = extract_document_revisions(question_text)
    referenced_documents = {reference.split(">", 1)[0] for reference in references}
    with INDEX_LOCK:
        if collection is None:
            collection = open_index(db_path)
        where = {f"aplica_{version}": True} if version else None
        data = collection.get(where=where, include=["documents", "metadatas"])
        rows = dict(zip(data["ids"], data["metadatas"], strict=True))
        effective = {} if include_replaced else _applicable_editions(rows, (version,) if version else ALL_VERSIONS)
        if revisions:
            rows = {
                chunk_id: meta for chunk_id, meta in rows.items()
                if meta["doc_id"] in referenced_documents and (
                    meta["doc_id"] not in revisions or meta.get("doc_version") in revisions[meta["doc_id"]]
                )
            }
        excerpts = {
            chunk_id: text for chunk_id, text in zip(data["ids"], data["documents"], strict=True)
            if chunk_id in rows and (include_replaced or effective.get(chunk_id))
        }
        if not excerpts:
            return []

        ids = list(excerpts)
        candidate_count = min(top_k * 4, len(ids))
        vectorizer, matrix = _lexical_index(tuple(excerpts.values()))
        lexical = []
        if vectorizer is not None:
            similarities = cosine_similarity(vectorizer.transform([question_text]), matrix)[0]
            lexical = [
                ids[i] for i in (-similarities).argsort(kind="stable")[:candidate_count]
                if similarities[i] > 0
            ]

        embedding_model = model if model is not None else get_embedding_model()
        embedding = embedding_model.encode(
            question_text, convert_to_numpy=True, normalize_embeddings=True,
        )
        matches = collection.query(
            query_embeddings=[list(map(float, embedding))], ids=ids, n_results=candidate_count,
            include=["distances"] if max_distance is not None else [],
        )
    semantic = matches["ids"][0]
    if max_distance is not None:
        semantic = [chunk_id for chunk_id, distance in zip(semantic, matches["distances"][0], strict=True)
                    if distance <= max_distance]

    scores = defaultdict(float)
    for ranking in (semantic, lexical):
        for rank, chunk_id in enumerate(ranking, start=1):
            scores[chunk_id] += 1 / (k_fusion + rank)

    fragments = {
        chunk_id: {
            "chunk_id": chunk_id,
            "text": text,
            "metadata": {
                **deserialize_metadata(rows[chunk_id]),
                **({"applicable_versions": effective[chunk_id], "status": "current"} if not include_replaced else {}),
            },
            "rrf_score": scores.get(chunk_id),
        }
        for chunk_id, text in excerpts.items()
    }
    ranking = sorted(scores, key=lambda chunk_id: (-scores[chunk_id], chunk_id))
    if AUXILIARY_PUMP_A.search(question_text):
        references = list(dict.fromkeys([*references, "HTM240-PRC-003"]))
    return _select_fragments(
        fragments, ranking, references, top_k, question=question_text,
        all_vehicle_versions=not version and not include_replaced,
    )


def format_results(results):
    if not results:
        return "No se encontraron fragmentos en el índice con esos filtros."
    blocks = []
    for number, result in enumerate(results, start=1):
        f = result["source"]
        pages = str(f["page_start"])
        if f["page_end"] != f["page_start"]:
            pages += f"–{f['page_end']}"
        versions = ", ".join(f["applicable_versions"])
        status_label = " · sustituido" if f["status"] == "replaced" else ""
        general_reference = ""
        if result["relation"] == "general_document_reference":
            general_reference = f"Referencia {result['reference']} resuelta al documento.\n"
        blocks.append(
            f"[{number}] {f['citation']} · pág. {pages} · {versions}{status_label}\n"
            f"{f['url']}\n{general_reference}{result['text']}"
        )
    return "\n\n".join(blocks)


def ask(question_text):
    """Return cited document passages for the evaluation tool."""
    return format_results(hybrid_search(question_text))


def question():
    print(ask(input("Pregunta sobre el manual: ")))
