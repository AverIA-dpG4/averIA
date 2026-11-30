"""Recuperación híbrida y resolución de referencias del corpus."""
import re
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

from .chunk_utils import ALL_VERSIONS, extract_refs
from .config import DB_PATH
from .indexing import INDEX_LOCK, deserialize_metadata, open_index
from .text_to_vect import get_embedding_model

ENTITY_TYPES = {"component", "dtc", "indicator", "case"}
SPECIFIC_CATALOGS = {"CAT", "DIA", "DTC", "ADV"}
CIRCUIT_RE = {
    "CIR-01": re.compile(r"\bCIR[ -]?01\b|\bcircuito (?:t[eé]rmico )?(?:(?:del|de) )?motor\b", re.I),
    "CIR-02": re.compile(r"\bCIR[ -]?02\b|\bcircuito (?:t[eé]rmico )?(?:de (?:la )?)?bater[ií]a\b", re.I),
    "CIR-03": re.compile(r"\bCIR[ -]?03\b|\belectr[oó]nica de potencia\b", re.I),
}


def _claves(metadata):
    doc, unit = metadata["doc_id"], metadata["unit_id"]
    yield f"{doc}>{unit}"
    if metadata["unit_type"] in ENTITY_TYPES:
        yield unit
    if metadata.get("doc_version"):
        yield f"{doc}@{metadata['doc_version']}"
    yield doc


def _fuente(fragmento):
    m = fragmento["metadata"]
    return {
        "chunk_id": fragmento["chunk_id"],
        "doc_code": Path(m["source_file"]).name if m["doc_type"] == "generico" else m["doc_id"],
        "pagina": m["page_start"],
        "pagina_fin": m["page_end"],
        "cita": m["citation"],
        "version_documento": m.get("doc_version"),
        "versiones_aplicables": m.get("applicable_versions", []),
        "estado": m["status"],
        "file_id": m.get("file_id"),
        "source_revision": m.get("source_revision"),
        "url": f"{Path(m['source_file']).resolve().as_uri()}#page={m['page_start']}",
        "score": fragmento["rrf_score"],
    }


def _seleccionar(fragmentos, ranking, referencias, top_k):
    # El orden híbrido también sirve para desempatar entre partes de un documento.
    orden = {chunk_id: rank for rank, chunk_id in enumerate(ranking)}
    destinos = defaultdict(list)
    boletines = defaultdict(list)
    for chunk_id, fragmento in fragmentos.items():
        m = fragmento["metadata"]
        for clave in _claves(m):
            destinos[clave].append(chunk_id)
        if m["doc_type"] == "BOL":
            refs = set(m.get("refs", ())) | set(m.get("amends_documents", ()))
            for ref in refs:
                boletines[ref].append(chunk_id)

    def por_relevancia(ids):
        return sorted(ids, key=lambda i: (orden.get(i, len(orden)), i))

    def resolver(ref):
        if ">" in ref and not destinos[ref]:
            return destinos[ref.split(">", 1)[0]], True
        return destinos[ref], False

    seleccion = {}

    def agregar(chunk_id, relacion, *, origen=None, referencia=None):
        if len(seleccion) < top_k and chunk_id not in seleccion:
            item = {
                **fragmentos[chunk_id], "relacion": relacion,
                "origen": origen, "referencia": referencia,
            }
            seleccion[chunk_id] = {**item, "fuente": _fuente(item)}

    for ref in referencias:
        ids, general = resolver(ref)
        directos = por_relevancia(ids)
        if directos:
            relacion = "referencia_documental_general" if general else "referencia_en_pregunta"
            agregar(directos[0], relacion, referencia=ref)

    # Expandir un salto desde los resultados principales; cada raíz aporta
    # como máximo un boletín y un destino distinto para limitar el ruido.
    raices = list(dict.fromkeys([*seleccion, *ranking[:top_k]]))[:top_k]
    for chunk_id in raices:
        agregar(chunk_id, "busqueda")
        if len(seleccion) >= top_k:
            break
        m = fragmentos[chunk_id]["metadata"]
        claves = [
            clave for clave in _claves(m)
            if clave != m["doc_id"] or m["doc_type"] not in SPECIFIC_CATALOGS
        ]
        if m["doc_type"] != "BOL":
            for clave in claves:
                relacionados = por_relevancia(i for i in boletines[clave] if i not in seleccion)
                if relacionados:
                    agregar(relacionados[0], "boletin_relacionado", origen=chunk_id, referencia=clave)
                    break

        refs = dict.fromkeys([
            m.get("replaced_by"),
            *extract_refs(m.get("recommended_procedure") or ""),
            *m.get("amends_documents", []),
            *m.get("refs", []),
        ])
        refs.pop(None, None)
        for ref in refs:
            ids, general = resolver(ref)
            relacionados = por_relevancia(
                i for i in ids if i not in seleccion
                and (fragmentos[i]["metadata"]["status"] == "current" or "@" in ref)
            )
            if relacionados:
                relacion = "referencia_documental_general" if general else "referencia_documental"
                agregar(relacionados[0], relacion, origen=chunk_id, referencia=ref)
                break
    return list(seleccion.values())


@lru_cache(maxsize=8)
def _indice_lexico(documentos):
    from sklearn.feature_extraction.text import TfidfVectorizer

    vectorizer = TfidfVectorizer(strip_accents="unicode")
    try:
        return vectorizer, vectorizer.fit_transform(documentos)
    except ValueError as error:
        if "empty vocabulary" not in str(error):
            raise
        return None, None


def _coincide_circuito(patron, texto, meta):
    campos = [texto, *(meta.get(campo) or "" for campo in ("doc_title", "unit_title", "circuit", "subsystem"))]
    return any(patron.search(campo) for campo in campos)


def buscar_hibrido_sklearn(pregunta, top_k=5, k_fusion=60, *, db_path=DB_PATH,
                           version=None, incluir_sustituidos=False, collection=None,
                           model=None, max_distance=None, subsistema=None):
    from sklearn.metrics.pairwise import cosine_similarity

    if not pregunta.strip() or top_k < 1 or k_fusion < 1:
        raise ValueError("Indica una pregunta y parámetros de búsqueda positivos.")
    if version is not None and version not in ALL_VERSIONS:
        raise ValueError(f"Versión de vehículo desconocida: {version}")
    if subsistema is not None and subsistema not in CIRCUIT_RE:
        raise ValueError(f"Circuito desconocido: {subsistema}")

    filtros = []
    if not incluir_sustituidos:
        filtros.append({"status": "current"})
    if version:
        filtros.append({f"aplica_{version}": True})
    where = {"$and": filtros} if len(filtros) > 1 else next(iter(filtros), None)

    with INDEX_LOCK:
        if collection is None:
            collection = open_index(db_path)
        data = collection.get(where=where, include=["documents", "metadatas"])
        filas = list(zip(data["ids"], data["documents"], data["metadatas"], strict=True))
        if subsistema:
            patron = CIRCUIT_RE[subsistema]
            filas = [fila for fila in filas if _coincide_circuito(patron, fila[1], fila[2])]
        if not filas:
            return []

        ids, documentos, _ = zip(*filas)
        candidatos = min(top_k * 4, len(ids))
        vectorizer, matriz = _indice_lexico(documentos)
        lexical = []
        if vectorizer is not None:
            similitudes = cosine_similarity(vectorizer.transform([pregunta]), matriz)[0]
            lexical = [ids[i] for i in (-similitudes).argsort(kind="stable")[:candidatos] if similitudes[i] > 0]

        embedding_model = model if model is not None else get_embedding_model()
        embedding = embedding_model.encode(pregunta, convert_to_numpy=True, normalize_embeddings=True)
        matches = collection.query(
            query_embeddings=[list(map(float, embedding))], where=where, n_results=candidatos,
            ids=list(ids) if subsistema else None,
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

    fragmentos = {
        chunk_id: {"chunk_id": chunk_id, "text": text, "metadata": deserialize_metadata(metadata),
                   "rrf_score": scores.get(chunk_id)}
        for chunk_id, text, metadata in filas
    }
    ranking = sorted(scores, key=lambda chunk_id: (-scores[chunk_id], chunk_id))
    return _seleccionar(fragmentos, ranking, extract_refs(pregunta), top_k)


def formatear_resultados(resultados):
    if not resultados:
        return "No se encontraron fragmentos en el índice con esos filtros."
    bloques = []
    for numero, resultado in enumerate(resultados, start=1):
        f = resultado["fuente"]
        paginas = str(f["pagina"])
        if f["pagina_fin"] != f["pagina"]:
            paginas += f"–{f['pagina_fin']}"
        versiones = ", ".join(f["versiones_aplicables"])
        estado = " · sustituido" if f["estado"] == "replaced" else ""
        referencia_general = ""
        if resultado["relacion"] == "referencia_documental_general":
            referencia_general = f"Referencia {resultado['referencia']} resuelta al documento.\n"
        bloques.append(
            f"[{numero}] {f['cita']} · pág. {paginas} · {versiones}{estado}\n"
            f"{f['url']}\n{referencia_general}{resultado['text']}"
        )
    return "\n\n".join(bloques)


def ask(pregunta):
    """Adaptador de evaluación que devuelve evidencia documental citada."""
    return formatear_resultados(buscar_hibrido_sklearn(pregunta))


def question():
    print(ask(input("Pregunta sobre el manual: ")))
