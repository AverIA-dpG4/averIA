"""Tests del chunker. Sin red ni PDFs."""
from src.chunking import TextChunker

PAGINAS = [{"page_number": 1, "text": "# Título\n\nTexto de la página uno."}]


def test_chunk_id_unico_entre_documentos():
    chunker = TextChunker()
    ids = [
        c["chunk_id"]
        for fichero in ("HTM240-MNT-001_Plan_mantenimiento.pdf", "HTM240-MNT-001_Plan_mantenimiento_v1.0_SUSTITUIDO.pdf")
        for c in chunker.create_chunks(PAGINAS, fichero)
    ]
    assert ids == ["HTM240-MNT-001_Plan_mantenimiento_p1_c0", "HTM240-MNT-001_Plan_mantenimiento_v1.0_SUSTITUIDO_p1_c0"]


def test_acepta_rutas_completas():
    chunk = TextChunker().create_chunks(PAGINAS, "data/raw/x/HTM240-BOL-001.pdf")[0]
    assert chunk["chunk_id"] == "HTM240-BOL-001_p1_c0"
    assert chunk["metadata"]["source_file"] == "data/raw/x/HTM240-BOL-001.pdf"
