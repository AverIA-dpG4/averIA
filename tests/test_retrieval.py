import numpy as np

from src import main, search, text_to_vect
from src.chunking import TextChunker
from src.chunk_utils import extract_refs
from src.config import PDF_PATH
from src.indexing import open_index, serialize_metadata


def test_extracts_sections_and_abbreviated_references():
    assert extract_refs("DIA-001 > 4.3; HTM240-MAN-001 §9; PRC-002 a PRC-004") == [
        "HTM240-DIA-001>4.3", "HTM240-MAN-001>9",
        "HTM240-PRC-002", "HTM240-PRC-003", "HTM240-PRC-004",
    ]
    assert extract_refs("HTM0142 y CMP02") == ["HTM-0142", "CMP-02"]


def test_split_fragment_page_numbers():
    pages = [
        {"page_number": 2, "text": "## HTM240-MAN-001 — Manual\n### 1 Intervalos\n" + "Motor caliente. " * 6},
        {"page_number": 3, "text": "Batería fría. " * 6},
    ]

    chunks = TextChunker(max_chars=100, overlap=0).create_chunks(pages, "/manual.pdf")

    assert [(m["page_start"], m["page_end"]) for m in (c["metadata"] for c in chunks)] == [(2, 2), (3, 3)]


def test_standalone_pdf_keeps_procedure_code():
    pdf = next(PDF_PATH.parent.rglob("HTM240-PRC-002*.pdf"))
    _, chunks = text_to_vect.extract_chunks(pdf)

    assert {c["metadata"]["doc_id"] for c in chunks} == {"HTM240-PRC-002"}
    assert {c["metadata"]["unit_id"] for c in chunks} == {"ficha", "pasos", "resultado"}


def test_indexes_and_retrieves_code_procedure_and_bulletin(tmp_path, monkeypatch):
    class FakeModel:
        def encode(self, texts, **kwargs):
            if isinstance(texts, str):
                return np.array([1.0, 0.0])
            return np.tile([1.0, 0.0], (len(texts), 1))

    model = FakeModel()
    monkeypatch.setattr(text_to_vect, "get_embedding_model", lambda: model)
    monkeypatch.setattr(search, "get_embedding_model", lambda: model)
    pdf = tmp_path / "Manual de diagnóstico.pdf"
    pages = [
        {"page_number": 4, "text": "## HTM240-DTC-001 — Códigos\n### Subsistema: Batería\n"
         "#### HTM-0142 — Sensor\n- **Procedimiento recomendado:** HTM240-DIA-001 > 4.3"},
        {"page_number": 8, "text": "## HTM240-DIA-001 — Diagnóstico\n"
         "### 4.3 Temperatura baja\nComprobación del sensor de batería."},
        {"page_number": 10, "text": "## HTM240-BOL-003 — Cambio de significado\n"
         "**Versiones afectadas:** V2.0\n\n"
         "**Documento(s) sustituido(s) o afectado(s):** HTM240-DIA-001 > 4.3\n\n"
         "### Contenido\nEn V2.0, HTM-0142 se refiere al sensor combinado."},
        {"page_number": 12, "text": "## DOCUMENTO SUSTITUIDO — HTM240-DTC-001 — Catálogo antiguo\n"
         "**Versión:** 1.0\n\n### Contenido\nSignificado obsoleto de HTM-0142."},
    ]
    chunks = TextChunker().create_chunks(pages, str(pdf))
    index_path = tmp_path / "chroma"
    assert text_to_vect.index_chunks(chunks, index_path) == 4

    results = search.hybrid_search("HTM-0142", db_path=index_path, version="V2.0", top_k=3)
    assert [r["relation"] for r in results] == [
        "question_reference", "related_bulletin", "document_reference",
    ]
    assert [r["source"]["page_start"] for r in results] == [4, 10, 8]
    assert results[0]["source"]["url"] == f"{pdf.as_uri()}#page=4"

    results = search.hybrid_search("DIA-001 > 4.9", db_path=index_path, top_k=1)
    assert results[0]["relation"] == "general_document_reference"
    assert results[0]["source"]["doc_code"] == "HTM240-DIA-001"

    results = search.hybrid_search("HTM-0142", db_path=index_path, version="V1.1")
    assert {r["source"]["page_start"] for r in results} == {4, 8}

    # Una reindexación elimina los chunks que ya no están en el corpus.
    text_to_vect.index_chunks(chunks[:2], index_path)
    results = search.hybrid_search("HTM-0142", db_path=index_path, include_replaced=True)
    assert {r["source"]["page_start"] for r in results} == {4, 8}


def test_uses_supplied_collection_and_model_with_vehicle_version(tmp_path, monkeypatch):
    class FakeModel:
        def encode(self, text, **kwargs):
            return [1.0, 0.0]

    def unexpected_model_load():
        raise AssertionError("La búsqueda debe usar el modelo recibido.")

    monkeypatch.setattr(search, "get_embedding_model", unexpected_model_load)
    collection = open_index(tmp_path / "indice", create=True)
    pages = [
        {"page_number": 1, "text": "## HTM240-DTC-001 — Códigos\n"
         "### Subsistema: Circuito motor de combustión\n#### HTM-0101 — Falla\nRevisa la bomba."},
        {"page_number": 2, "text": "### Subsistema: Circuito de batería de alta tensión\n"
         "#### HTM-0142 — Falla\nRevisa la bomba."},
    ]
    chunks = TextChunker().create_chunks(pages, str(tmp_path / "manual.pdf"))
    collection.add(
        ids=[chunk["chunk_id"] for chunk in chunks],
        documents=[chunk["text"] for chunk in chunks],
        embeddings=[[1.0, 0.0]] * len(chunks),
        metadatas=[
            serialize_metadata({
                **chunk["metadata"],
                "applicable_versions": ["V1.0" if chunk["metadata"]["page_start"] == 1 else "V2.0"],
            })
            for chunk in chunks
        ],
    )
    results = search.hybrid_search(
        "Falla de bomba", collection=collection, model=FakeModel(),
        db_path=tmp_path / "unused", version="V2.0",
    )
    assert [result["source"]["page_start"] for result in results] == [2]


def test_prioritizes_named_procedure_section_over_introductory_excerpt(tmp_path):
    class FakeModel:
        def encode(self, text, **kwargs):
            return [1.0, 0.0]

    pages = [
        {"page_number": 1, "text": "## HTM240-PRC-012 — Prueba funcional\n"
         "**Versión:** 3.0\n### Aplicabilidad\nV2.0\n"
         "### Objetivo\nVerificación final del vehículo V2.0 tras la prueba funcional."},
        {"page_number": 2, "text": "### Verificación final\nConfirmar AZUR-47 en el registro exportado."},
    ]
    chunks = TextChunker().create_chunks(pages, str(tmp_path / "manual.pdf"))
    collection = open_index(tmp_path / "chroma", create=True)
    collection.add(
        ids=[chunk["chunk_id"] for chunk in chunks],
        documents=[chunk["text"] for chunk in chunks],
        metadatas=[serialize_metadata(chunk["metadata"]) for chunk in chunks],
        embeddings=[[1.0, 0.0], [0.0, 1.0]],
    )

    results = search.hybrid_search(
        "Según PRC-012, ¿qué verificacion final corresponde al vehículo V2.0?",
        collection=collection, model=FakeModel(), version="V2.0", max_distance=0.75, top_k=1,
    )

    assert results[0]["source"]["page_start"] == 2
    assert "Confirmar AZUR-47" in results[0]["text"]


def test_index_if_needed_skips_unchanged_pdf(tmp_path, monkeypatch):
    from src.ingest import PDFIngestor

    def extract(reader):
        return [{"page_number": 1, "text": tmp_pdf.read_text()}]

    def embed(chunks, **kwargs):
        calls.append(len(chunks))
        return [[1.0, 0.0]] * len(chunks)

    tmp_pdf = tmp_path / "manual.pdf"
    tmp_pdf.write_text("## HTM240-MAN-001 — Manual\n### 1 Motor\nVersión inicial.")
    monkeypatch.setattr(PDFIngestor, "extract_pages", extract)
    monkeypatch.setattr(text_to_vect, "embed_chunks", embed)
    calls = []
    db = tmp_path / "chroma"
    args = ["index", "--if-needed", "--pdf", str(tmp_pdf), "--db", str(db)]
    assert main.main(args) == main.main(args) == 0
    assert calls == [1]

    tmp_pdf.write_text("## HTM240-MAN-001 — Manual\n### 1 Motor\nVersión revisada.")
    assert main.main(args) == 0
    assert calls == [1, 1]
    documents = open_index(db).get(include=["documents"])["documents"]
    assert len(documents) == 1
    assert "Versión revisada" in documents[0]

def test_vehicle_filter_uses_latest_explicitly_applicable_historical_revision(tmp_path):
    collection = open_index(tmp_path / "chroma", create=True)
    records = [
        ("1.0", "replaced", ["V1.0"], "declared"),
        ("1.1", "replaced", ["V1.0", "V1.1"], "declared"),
        ("2.0", "replaced", ["V1.0", "V1.1", "V2.0"], "implicit_all"),
        ("3.0", "current", ["V2.0"], "declared"),
    ]
    for revision, status, versions, applicability in records:
        collection.add(
            ids=[revision], documents=["Procedimiento de prueba de la bomba"],
            embeddings=[[1.0, 0.0]],
            metadatas=[serialize_metadata({
                "doc_id": "HTM240-PRC-003",
                "doc_type": "PRC",
                "doc_version": revision,
                "status": status,
                "applicable_versions": versions,
                "applicability_source": applicability,
                "unit_id": "pasos",
                "unit_type": "procedure",
                "citation": "PRC-003",
                "source_file": str(tmp_path / "manual.pdf"),
                "page_start": 1,
                "page_end": 1,
            })],
        )

    class FakeModel:
        def encode(self, text, **kwargs):
            return [1.0, 0.0]

    for version, revision in (("V1.0", "1.1"), ("V1.1", "1.1"), ("V2.0", "3.0")):
        results = search.hybrid_search("PRC-003", version=version, collection=collection, model=FakeModel())
        assert [result["source"]["document_version"] for result in results] == [revision]

    all_versions = search.hybrid_search("PRC-003", collection=collection, model=FakeModel())
    assert {
        r["source"]["document_version"]: (r["source"]["status"], r["source"]["applicable_versions"])
        for r in all_versions
    } == {
        "1.1": ("current", ["V1.0", "V1.1"]),
        "3.0": ("current", ["V2.0"]),
    }

    # La revisión más alta gana incluso si un índice antiguo conserva dos marcas globales de vigencia.
    collection.update(ids=["1.0"], metadatas=[{"status": "current"}])
    active = search.hybrid_search("PRC-003", version="V1.0", collection=collection, model=FakeModel())
    assert {r["source"]["document_version"] for r in active} == {"1.1"}
    collection.update(ids=["1.0"], metadatas=[{"status": "replaced"}])

    historical = search.hybrid_search("PRC-003 revisión 1.0", include_replaced=True,
                                      collection=collection, model=FakeModel())
    assert [(r["source"]["document_version"], r["source"]["status"]) for r in historical] == [
        ("1.0", "replaced"),
    ]
