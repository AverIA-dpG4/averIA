from io import BytesIO
from pathlib import Path

import numpy as np
import pymupdf
import pytest

from src import text_to_vect
from src.file_manager import add_document, delete_document, process_files, replace_document
from src.chunking import TextChunker
from src.indexing import open_index
from src.ingest import PDFIngestor


OLD_CONTENT = (
    "## HTM240-MAN-001 — Manual\n### 1 Temperatura\nTemperatura anterior.\n"
    "## HTM240-MAN-002 — Apuntes\n### 1 Presión\nApuntes anteriores."
)
NEW_CONTENT = "## HTM240-MAN-001 — Manual\n### 1 Temperatura\nTemperatura nueva."


class TestEmbeddings:
    def encode(self, texts, **kwargs):
        return np.tile([1.0, 0.0], (len(texts), 1))


@pytest.fixture
def documents(tmp_path, monkeypatch):
    def extract_pages(ingestor):
        return [{"page_number": 1, "text": Path(ingestor.pdf_path).read_text()}]

    monkeypatch.setattr(PDFIngestor, "extract_pages", extract_pages)
    monkeypatch.setattr(text_to_vect, "get_embedding_model", TestEmbeddings)
    old = tmp_path / "manual.pdf"
    old.write_text(OLD_CONTENT)
    new = tmp_path / "edicion-nueva.pdf"
    new.write_text(NEW_CONTENT)
    paths = {"storage_dir": tmp_path / "storage", "db_path": tmp_path / "chroma"}
    return old, new, paths


def stored_rows(db_path, source_file):
    rows = open_index(db_path).get(
        where={"source_file": source_file},
        include=["documents", "metadatas", "embeddings"],
    )
    return {
        chunk_id: (text, metadata, embedding.tolist())
        for chunk_id, text, metadata, embedding in zip(
            rows["ids"], rows["documents"], rows["metadatas"],
            rows["embeddings"] if rows["embeddings"] is not None else [],
        )
    }


def test_replaces_only_selected_pdf_with_fewer_chunks(documents):
    old, new, paths = documents
    selected = add_document(old, **paths)
    other = add_document(old, **paths)
    before = stored_rows(paths["db_path"], selected["source_file"])
    other_rows = stored_rows(paths["db_path"], other["source_file"])
    assert Path(selected["source_file"]).name == Path(other["source_file"]).name
    assert before.keys().isdisjoint(other_rows.keys())
    assert {row[1]["doc_id"] for row in before.values()} == {
        "HTM240-MAN-001", "HTM240-MAN-002",
    }

    result = replace_document(selected["file_id"], new, **paths)

    assert result == {**selected, "chunk_count": 1}
    assert Path(result["source_file"]).read_text() == NEW_CONTENT
    after = stored_rows(paths["db_path"], result["source_file"])
    assert len(after) == 1
    assert before.keys().isdisjoint(after.keys())
    text, metadata, _ = next(iter(after.values()))
    assert "Temperatura nueva." in text
    assert metadata["file_id"] == selected["file_id"]
    assert metadata["source_file"] == selected["source_file"]
    assert metadata["doc_id"] == "HTM240-MAN-001"
    assert stored_rows(paths["db_path"], other["source_file"]) == other_rows
    assert Path(other["source_file"]).read_text() == OLD_CONTENT


@pytest.mark.parametrize("failure", ["extract", "embedding", "index", "file"])
def test_failed_replacement_preserves_pdf_and_rows(documents, monkeypatch, failure):
    old, new, paths = documents
    selected = add_document(old, **paths)
    target = Path(selected["source_file"])
    before = stored_rows(paths["db_path"], str(target))

    def fail(*args, **kwargs):
        raise RuntimeError("fallo simulado")

    if failure == "extract":
        monkeypatch.setattr(PDFIngestor, "extract_pages", fail)
    elif failure == "embedding":
        monkeypatch.setattr(TestEmbeddings, "encode", fail)
    elif failure == "index":
        collection_type = type(open_index(paths["db_path"]))
        upsert = collection_type.upsert

        def write_then_fail(collection, **rows):
            upsert(collection, **rows)
            raise RuntimeError("fallo simulado")

        monkeypatch.setattr(collection_type, "upsert", write_then_fail)
    else:
        monkeypatch.setattr(Path, "replace", fail)

    with pytest.raises(RuntimeError, match="fallo simulado"):
        replace_document(selected["file_id"], new, **paths)

    assert target.read_text() == OLD_CONTENT
    assert set(target.parent.iterdir()) == {target}
    assert stored_rows(paths["db_path"], str(target)) == before


def test_deletes_only_selected_pdf_and_all_its_chunks(documents):
    old, _, paths = documents
    selected = add_document(old, **paths)
    other = add_document(old, **paths)
    other_rows = stored_rows(paths["db_path"], other["source_file"])

    by_code = delete_document("HTM240-MAN-001", **paths)
    assert not by_code["deleted_file"] and by_code["deleted_chunks"] == 0
    result = delete_document(selected["file_id"], **paths)

    assert result == {
        "file_id": selected["file_id"],
        "source_file": selected["source_file"],
        "deleted_file": True,
        "deleted_chunks": 2,
    }
    assert not Path(selected["source_file"]).exists()
    assert stored_rows(paths["db_path"], selected["source_file"]) == {}
    assert Path(other["source_file"]).exists()
    assert stored_rows(paths["db_path"], other["source_file"]) == other_rows
    assert delete_document(selected["file_id"], **paths) == {
        **result, "deleted_file": False, "deleted_chunks": 0,
    }


@pytest.mark.parametrize("failure", ["index", "file"])
def test_failed_deletion_preserves_pdf_and_rows(documents, monkeypatch, failure):
    old, _, paths = documents
    selected = add_document(old, **paths)
    target = Path(selected["source_file"])
    before = stored_rows(paths["db_path"], str(target))

    if failure == "index":
        collection_type = type(open_index(paths["db_path"]))
        delete = collection_type.delete

        def delete_then_fail(collection, *, ids):
            delete(collection, ids=ids[:1])
            raise OSError("fallo simulado")

        monkeypatch.setattr(collection_type, "delete", delete_then_fail)
    else:
        def fail_unlink(self, *args, **kwargs):
            raise OSError("fallo simulado")

        monkeypatch.setattr(Path, "unlink", fail_unlink)

    with pytest.raises(OSError, match="fallo simulado"):
        delete_document(selected["file_id"], **paths)

    assert target.read_text() == OLD_CONTENT
    assert stored_rows(paths["db_path"], str(target)) == before


def test_missing_pdf_or_index(documents):
    old, new, paths = documents
    with pytest.raises(FileNotFoundError):
        replace_document("missing.pdf", new, **paths)
    assert delete_document("missing.pdf", **paths)["deleted_chunks"] == 0
    assert not paths["db_path"].exists()

    paths["storage_dir"].mkdir()
    unindexed = paths["storage_dir"] / "unindexed.pdf"
    unindexed.write_text(OLD_CONTENT)
    result = delete_document(unindexed.name, **paths)
    assert result["deleted_file"] and result["deleted_chunks"] == 0
    assert not unindexed.exists()

    selected = add_document(old, **paths)
    Path(selected["source_file"]).unlink()
    result = delete_document(selected["file_id"], **paths)
    assert not result["deleted_file"] and result["deleted_chunks"] == 2
    assert stored_rows(paths["db_path"], selected["source_file"]) == {}


def test_rejects_paths_outside_storage(documents):
    old, new, paths = documents
    root = paths["storage_dir"]
    root.mkdir()
    (root / "link.pdf").symlink_to(old)
    for file_id in (old, "../manual.pdf", "link.pdf"):
        with pytest.raises(ValueError, match="almacenamiento gestionado"):
            delete_document(file_id, **paths)
        with pytest.raises(ValueError, match="almacenamiento gestionado"):
            replace_document(file_id, new, **paths)
    assert old.read_text() == OLD_CONTENT
    assert not paths["db_path"].exists()


def test_replaces_legacy_chunks_identified_by_source_file(documents):
    old, new, paths = documents
    paths["storage_dir"].mkdir()
    legacy = paths["storage_dir"] / old.name
    legacy.write_text(OLD_CONTENT)
    pages = PDFIngestor(str(legacy)).extract_pages()
    chunks = TextChunker().create_chunks(pages, source_file=str(legacy))
    text_to_vect.index_chunks(chunks, paths["db_path"])
    before = stored_rows(paths["db_path"], str(legacy))
    assert len(before) == 2
    assert all("file_id" not in metadata for _, metadata, _ in before.values())

    result = replace_document(legacy.name, new, **paths)

    after = stored_rows(paths["db_path"], str(legacy))
    assert result["source_file"] == str(legacy)
    assert result["file_id"] == legacy.name
    assert len(after) == 1
    assert before.keys().isdisjoint(after.keys())


def test_uploaded_generic_pdf_can_be_replaced_and_deleted(tmp_path, monkeypatch):
    monkeypatch.setattr(text_to_vect, "get_embedding_model", TestEmbeddings)

    def pdf_bytes(text):
        with pymupdf.open() as pdf:
            pdf.new_page().insert_text((60, 80), text)
            return pdf.tobytes()

    uploads = []
    for name, content in (
        ("manual.pdf", pdf_bytes("Temperatura anterior")),
        ("invalido.pdf", b""),
        ("manual.pdf", pdf_bytes("Otro documento")),
    ):
        upload = BytesIO(content)
        upload.name = name
        uploads.append(upload)

    root = tmp_path / "raw"
    db = tmp_path / "chroma"
    selected, invalid, other = process_files(uploads, db, raw_dir=root)
    assert selected["estado"] == other["estado"] == "indexado"
    assert invalid["estado"] == "error"
    assert selected["nombre"] != other["nombre"]
    assert set(root.iterdir()) == {Path(selected["ruta"]), Path(other["ruta"])}
    other_rows = stored_rows(db, other["ruta"])

    replacement = tmp_path / "edicion.pdf"
    replacement.write_bytes(pdf_bytes("Temperatura nueva"))
    updated = replace_document(selected["file_id"], replacement, storage_dir=root, db_path=db)

    assert updated["source_file"] == selected["ruta"]
    rows = stored_rows(db, updated["source_file"])
    assert len(rows) == 1
    text, metadata, _ = next(iter(rows.values()))
    assert "Temperatura nueva" in text
    assert metadata["citation"] == "manual.pdf, pág. 1"
    assert metadata["doc_id"] == selected["ruta"]
    assert metadata["file_id"] == selected["file_id"]

    deleted = delete_document(selected["file_id"], storage_dir=root, db_path=db)
    assert deleted["deleted_file"] and deleted["deleted_chunks"] == 1
    assert stored_rows(db, selected["ruta"]) == {}
    assert stored_rows(db, other["ruta"]) == other_rows
