from urllib.parse import unquote, urlsplit

import numpy as np

from src import search, text_to_vect
from src.chunking import TextChunker
from src.chunk_utils import extract_refs


def test_extrae_secciones_y_referencias_abreviadas():
    assert extract_refs("DIA-001 > 4.3; HTM240-MAN-001 §9; PRC-002 a PRC-004") == [
        "HTM240-DIA-001>4.3", "HTM240-MAN-001>9",
        "HTM240-PRC-002", "HTM240-PRC-003", "HTM240-PRC-004",
    ]


def test_paginas_del_fragmento_dividido():
    paginas = [
        {"page_number": 2, "text": "## HTM240-MAN-001 — Manual\n### 1 Intervalos\n" + "Motor caliente. " * 6},
        {"page_number": 3, "text": "Batería fría. " * 6},
    ]

    chunks = TextChunker(max_chars=100, overlap=0).create_chunks(paginas, "/manual.pdf")

    assert [(m["page_start"], m["page_end"]) for m in (c["metadata"] for c in chunks)] == [(2, 2), (3, 3)]


def test_indexa_y_recupera_codigo_arbol_y_boletin(tmp_path, monkeypatch):
    class ModeloDePrueba:
        def encode(self, textos, **kwargs):
            if isinstance(textos, str):
                return np.array([1.0, 0.0])
            return np.tile([1.0, 0.0], (len(textos), 1))

    modelo = ModeloDePrueba()
    monkeypatch.setattr(text_to_vect, "modelo_embeddings", lambda: modelo)
    monkeypatch.setattr(search, "modelo_embeddings", lambda: modelo)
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
    assert text_to_vect.indexar_fragmentos(chunks, indice) == 4

    resultados = search.buscar_hibrido_sklearn("HTM-0142", db_path=indice, version="V2.0", top_k=3)
    assert [r["relacion"] for r in resultados] == [
        "referencia_en_pregunta", "boletin_relacionado", "referencia_documental",
    ]
    assert [r["fuente"]["pagina"] for r in resultados] == [4, 10, 8]
    url = urlsplit(resultados[0]["fuente"]["url"])
    assert url.scheme == "file"
    assert unquote(url.path) == str(pdf)
    assert url.fragment == "page=4"

    resultados = search.buscar_hibrido_sklearn("DIA-001 > 4.9", db_path=indice, top_k=1)
    assert resultados[0]["relacion"] == "referencia_documental_general"
    assert resultados[0]["fuente"]["doc_code"] == "HTM240-DIA-001"

    resultados = search.buscar_hibrido_sklearn("HTM-0142", db_path=indice, version="V1.1")
    assert {r["fuente"]["pagina"] for r in resultados} == {4, 8}

    # Una reindexación elimina los chunks que ya no están en el corpus.
    text_to_vect.indexar_fragmentos(chunks[:2], indice)
    resultados = search.buscar_hibrido_sklearn("HTM-0142", db_path=indice, incluir_sustituidos=True)
    assert {r["fuente"]["pagina"] for r in resultados} == {4, 8}
