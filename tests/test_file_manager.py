from io import BytesIO
from pathlib import Path

import numpy as np
import pytest

from src import document_validation, file_manager, text_to_vect
from src.file_manager import add_document, delete_document, list_documents, process_files, replace_document
from src.chunking import TextChunker
from src.indexing import open_index
from src.ingest import PDFIngestor


def manual(code, version, body):
    return (
        f"## {code} — Manual\n"
        f"**Documento:** {code} | **Versión:** {version}\n"
        f"### 1 Temperatura\n{body}"
    )


BASE_CONTENT = manual("HTM240-MAN-001", "2.0", "Temperatura del corpus.")
OLD_CONTENT = (
    manual("HTM240-MAN-001", "2.1", "Temperatura anterior.") + "\n"
    + manual("HTM240-MAN-002", "1.0", "Apuntes anteriores.")
)
NEW_CONTENT = manual("HTM240-MAN-001", "2.2", "Temperatura nueva.")
OTHER_CONTENT = manual("HTM240-MAN-004", "1.0", "Contenido independiente.")

class TestEmbeddings:
    def encode(self, texts, **kwargs):
        return np.tile([1.0, 0.0], (len(texts), 1))


@pytest.fixture
def documents(tmp_path, monkeypatch):
    def extract_pages(ingestor):
        return [{"page_number": 1, "text": Path(ingestor.pdf_path).read_text()}]

    monkeypatch.setattr(PDFIngestor, "extract_pages", extract_pages)
    monkeypatch.setattr(text_to_vect, "get_embedding_model", TestEmbeddings)
    base = tmp_path / "original" / "corpus.pdf"
    base.parent.mkdir()
    base.write_text(BASE_CONTENT)
    monkeypatch.setattr(file_manager, "PDF_PATH", base)
    monkeypatch.setattr(text_to_vect, "PDF_PATH", base)
    refs = TextChunker().read_documents([{"page_number": 1, "text": BASE_CONTENT}])
    monkeypatch.setattr(document_validation, "reference_documents", lambda: {doc.doc_id: doc for doc in refs})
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
    other_pdf = old.with_name("otro.pdf")
    other_pdf.write_text(OTHER_CONTENT)
    other = add_document(other_pdf, **paths)
    before = stored_rows(paths["db_path"], selected["source_file"])
    other_rows = stored_rows(paths["db_path"], other["source_file"])
    with pytest.raises(ValueError, match="Ya existe un PDF"):
        add_document(old, **paths)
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
    assert Path(other["source_file"]).read_text() == OTHER_CONTENT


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
    other_pdf = old.with_name("otro.pdf")
    other_pdf.write_text(OTHER_CONTENT)
    other = add_document(other_pdf, **paths)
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
    assert list_documents(**paths) == [
        {"file_id": other["file_id"], "name": "otro.pdf", "chunk_count": other["chunk_count"]},
    ]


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


def test_upload_batch_rejects_whole_pdf_with_unsupported_document(documents):
    old, _, paths = documents
    def upload(name, content):
        file = BytesIO(content.encode())
        file.name = name
        return file

    combined = OLD_CONTENT + "\n## HTM240-BOL-040 — Boletín\n### Contenido\nUn aviso."
    malformed = OLD_CONTENT + "\n" + OTHER_CONTENT.replace("### 1 Temperatura", "### Otro apartado")
    results = process_files([
        upload("con-boletin.pdf", combined),
        upload("seccion-incorrecta.pdf", malformed),
        upload("generico.pdf", "Documento cualquiera."),
        upload("manual.pdf", old.read_text()),
        upload("MANUAL.pdf", OTHER_CONTENT),
        upload("version-igual.pdf", BASE_CONTENT),
    ], **paths)
    assert [r["estado"] for r in results] == ["error", "error", "error", "indexado", "error", "error"]
    assert "BOL-040" in results[0]["motivo"]
    assert "MAN-004" in results[1]["motivo"]
    assert "Ya existe un PDF" in results[4]["motivo"]
    assert "debe ser superior" in results[5]["motivo"]
    assert list(paths["storage_dir"].rglob("*.pdf")) == [Path(results[3]["ruta"])]


def test_deletion_restores_highest_remaining_version(documents):
    old, new, paths = documents
    base = file_manager.PDF_PATH
    _, chunks = text_to_vect.extract_chunks(base)
    text_to_vect.index_chunks(chunks, paths["db_path"])
    prior = add_document(old, **paths)
    latest = add_document(new, **paths)

    def current():
        rows = open_index(paths["db_path"]).get(
            where={"$and": [{"doc_id": "HTM240-MAN-001"}, {"status": "current"}]},
            include=["metadatas"],
        )
        return {row["doc_version"] for row in rows["metadatas"]}

    assert current() == {"2.2"}
    text_to_vect.index_chunks(chunks, paths["db_path"])
    assert current() == {"2.2"}
    delete_document(latest["file_id"], **paths)
    assert current() == {"2.1"}
    delete_document(prior["file_id"], **paths)
    assert current() == {"2.0"}
    with pytest.raises(ValueError, match="corpus original"):
        delete_document(base.name, storage_dir=base.parent, db_path=paths["db_path"])
    assert base.read_text() == BASE_CONTENT
