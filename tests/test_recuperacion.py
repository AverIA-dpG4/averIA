import numpy as np

from src import main, search, text_to_vect
from src.chunking import TextChunker
from src.chunk_utils import extract_refs
from src.config import PDF_PATH
from src.indexing import open_index, serialize_metadata


def test_extrae_secciones_y_referencias_abreviadas():
    assert extract_refs("DIA-001 > 4.3; HTM240-MAN-001 §9; PRC-002 a PRC-004") == [
        "HTM240-DIA-001>4.3", "HTM240-MAN-001>9",
        "HTM240-PRC-002", "HTM240-PRC-003", "HTM240-PRC-004",
    ]
    assert extract_refs("HTM0142 y CMP02") == ["HTM-0142", "CMP-02"]


def test_paginas_del_fragmento_dividido():
    paginas = [
        {"page_number": 2, "text": "## HTM240-MAN-001 — Manual\n### 1 Intervalos\n" + "Motor caliente. " * 6},
        {"page_number": 3, "text": "Batería fría. " * 6},
    ]

    chunks = TextChunker(max_chars=100, overlap=0).create_chunks(paginas, "/manual.pdf")

    assert [(m["page_start"], m["page_end"]) for m in (c["metadata"] for c in chunks)] == [(2, 2), (3, 3)]


def test_pdf_individual_conserva_codigo_del_procedimiento():
    pdf = next(PDF_PATH.parent.rglob("HTM240-PRC-002*.pdf"))
    _, chunks = text_to_vect.extract_chunks(pdf)

    assert {c["metadata"]["doc_id"] for c in chunks} == {"HTM240-PRC-002"}
    assert {c["metadata"]["unit_id"] for c in chunks} == {"ficha", "pasos", "resultado"}


def test_indexa_y_recupera_codigo_arbol_y_boletin(tmp_path, monkeypatch):
    class ModeloDePrueba:
        def encode(self, textos, **kwargs):
            if isinstance(textos, str):
                return np.array([1.0, 0.0])
            return np.tile([1.0, 0.0], (len(textos), 1))

    modelo = ModeloDePrueba()
    monkeypatch.setattr(text_to_vect, "get_embedding_model", lambda: modelo)
    monkeypatch.setattr(search, "get_embedding_model", lambda: modelo)
    pdf = tmp_path / "Manual de diagnóstico.pdf"
    paginas = [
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
    chunks = TextChunker().create_chunks(paginas, str(pdf))
    indice = tmp_path / "chroma"
    assert text_to_vect.index_chunks(chunks, indice) == 4

    resultados = search.buscar_hibrido_sklearn("HTM-0142", db_path=indice, version="V2.0", top_k=3)
    assert [r["relacion"] for r in resultados] == [
        "referencia_en_pregunta", "boletin_relacionado", "referencia_documental",
    ]
    assert [r["fuente"]["pagina"] for r in resultados] == [4, 10, 8]
    assert resultados[0]["fuente"]["url"] == f"{pdf.as_uri()}#page=4"

    resultados = search.buscar_hibrido_sklearn("DIA-001 > 4.9", db_path=indice, top_k=1)
    assert resultados[0]["relacion"] == "referencia_documental_general"
    assert resultados[0]["fuente"]["doc_code"] == "HTM240-DIA-001"

    resultados = search.buscar_hibrido_sklearn("HTM-0142", db_path=indice, version="V1.1")
    assert {r["fuente"]["pagina"] for r in resultados} == {4, 8}

    # Una reindexación elimina los chunks que ya no están en el corpus.
    text_to_vect.index_chunks(chunks[:2], indice)
    resultados = search.buscar_hibrido_sklearn("HTM-0142", db_path=indice, incluir_sustituidos=True)
    assert {r["fuente"]["pagina"] for r in resultados} == {4, 8}


def test_usa_la_coleccion_y_el_modelo_recibidos_y_filtra_el_circuito(tmp_path, monkeypatch):
    class ModeloDePrueba:
        def encode(self, texto, **kwargs):
            return [1.0, 0.0]

    def no_cargar_modelo():
        raise AssertionError("La búsqueda debe usar el modelo recibido.")

    monkeypatch.setattr(search, "get_embedding_model", no_cargar_modelo)
    coleccion = open_index(tmp_path / "indice", create=True)
    paginas = [
        {"page_number": 1, "text": "## HTM240-DTC-001 — Códigos\n"
         "### Subsistema: Circuito motor de combustión\n#### HTM-0101 — Falla\nRevisa la bomba."},
        {"page_number": 2, "text": "### Subsistema: Circuito de batería de alta tensión\n"
         "#### HTM-0142 — Falla\nRevisa la bomba."},
    ]
    chunks = TextChunker().create_chunks(paginas, str(tmp_path / "manual.pdf"))
    coleccion.add(
        ids=[chunk["chunk_id"] for chunk in chunks],
        documents=[chunk["text"] for chunk in chunks],
        embeddings=[[1.0, 0.0]] * len(chunks),
        metadatas=[serialize_metadata(chunk["metadata"]) for chunk in chunks],
    )
    resultados = search.buscar_hibrido_sklearn(
        "Falla de bomba", collection=coleccion, model=ModeloDePrueba(),
        db_path=tmp_path / "incorrecto", subsistema="CIR-02",
    )
    assert [resultado["fuente"]["pagina"] for resultado in resultados] == [2]


def test_indexar_si_falta_no_recalcula_el_mismo_pdf(tmp_path, monkeypatch):
    from src.ingest import PDFIngestor

    def extraer(lector):
        return [{"page_number": 1, "text": tmp_pdf.read_text()}]

    def vectorizar(chunks, **kwargs):
        llamadas.append(len(chunks))
        return [[1.0, 0.0]] * len(chunks)

    tmp_pdf = tmp_path / "manual.pdf"
    tmp_pdf.write_text("## HTM240-MAN-001 — Manual\n### 1 Motor\nVersión inicial.")
    monkeypatch.setattr(PDFIngestor, "extract_pages", extraer)
    monkeypatch.setattr(text_to_vect, "embed_chunks", vectorizar)
    llamadas = []
    db = tmp_path / "chroma"
    args = ["indexar", "--si-falta", "--pdf", str(tmp_pdf), "--db", str(db)]
    assert main.main(args) == main.main(args) == 0
    assert llamadas == [1]

    tmp_pdf.write_text("## HTM240-MAN-001 — Manual\n### 1 Motor\nVersión revisada.")
    assert main.main(args) == 0
    assert llamadas == [1, 1]
    documentos = open_index(db).get(include=["documents"])["documents"]
    assert len(documentos) == 1
    assert "Versión revisada" in documentos[0]