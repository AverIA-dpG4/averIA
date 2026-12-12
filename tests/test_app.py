from fastapi.testclient import TestClient

from src import api, file_manager, search
from src.config import PDF_PATH
from src.database.users import promote_to_admin
from src.indexing import open_index, serialize_metadata


def test_chat_preserves_citations_and_enforces_access_control(tmp_path, monkeypatch):
    class FakeEmbeddings:
        def encode(self, text, **kwargs):
            return [1.0, 0.0]

    def reply(content, sources, history, *, vehicle_version):
        assert vehicle_version == "V2.0"
        assert [source["doc_code"] for source in sources] == ["HTM240-DTC-001"]
        return {
            "text": "Consulta el catálogo de diagnóstico.",
            "status": "answered",
            "sources": sources,
        }

    monkeypatch.setattr(api, "generate_answer", reply)
    monkeypatch.setattr(search, "get_embedding_model", FakeEmbeddings)
    monkeypatch.setenv("AVERIA_ALLOWED_HOSTS", "testserver")
    monkeypatch.delenv("AVERIA_WARM_EMBEDDINGS", raising=False)
    app_db = tmp_path / "averia.db"
    index_path = tmp_path / "index"
    storage_dir = tmp_path / "documents"
    storage_dir.mkdir()
    pdf = PDF_PATH.read_bytes()
    manual = storage_dir / "manual.pdf"
    manual.write_bytes(pdf)
    open_index(index_path, create=True).add(
        ids=["c1"],
        documents=["Catálogo de diagnóstico."],
        embeddings=[[1.0, 0.0]],
        metadatas=[serialize_metadata({
            "doc_id": "HTM240-DTC-001", "doc_type": "DTC", "doc_version": "1.0", "unit_id": "HTM-0142",
            "unit_type": "dtc", "status": "current", "applicable_versions": ["V2.0"],
            "source_file": str(manual), "citation": "Catálogo de diagnóstico",
            "page_start": 46, "page_end": 46,
        })],
    )
    app = api.create_app(app_db=app_db, index_path=index_path, storage_dir=storage_dir)
    with TestClient(app) as client:
        assert client.get("/health").json() == {"status": "ok"}
        assert client.get("/api/conversations").status_code == 401
        accounts = []
        for name in ("Ana", "Luis"):
            credentials = {"email": f"{name.lower()}@example.com", "password": "clave-de-prueba"}
            assert client.post("/api/register", json={**credentials, "name": name}).status_code == 201
            login = client.post("/api/login", json=credentials)
            assert login.status_code == 200
            accounts.append({"Authorization": f"Bearer {login.json()['token']}"})

        owner, other = accounts
        chat = client.post("/api/conversations", json={"vehicle_version": "V2.0"}, headers=owner)
        assert chat.status_code == 201
        url = f"/api/conversations/{chat.json()['id']}/messages"
        assert client.get(url, headers=other).status_code == 404
        assert client.get("/api/admin/documents", headers=owner).status_code == 403
        result = client.post(url, json={"content": "¿Qué indica HTM-0142?"}, headers=owner)
        assert result.status_code == 201
        assert result.json()["assistant_message"]["sources"][0]["page_start"] == 46
        assert result.json()["assistant_message"]["sources"][0]["document_version"] == "1.0"
        history = client.get(url, headers=owner).json()
        assert [m["sender"] for m in history] == ["user", "assistant"]
        assert history[1]["sources"][0]["doc_code"] == "HTM240-DTC-001"
        assert history[1]["sources"][0]["document_version"] == "1.0"

        cited_pdf_url = f"{url}/{history[1]['id']}/sources/1/pdf"
        assert client.get(cited_pdf_url).status_code == 401
        assert client.get(cited_pdf_url, headers=other).status_code == 404
        download = client.get(cited_pdf_url, headers=owner)
        assert download.status_code == 200
        assert download.headers["content-type"] == "application/pdf"
        assert download.headers["cache-control"] == "private, no-store"
        assert download.content == pdf

        manual.unlink()
        assert client.get(cited_pdf_url, headers=owner).status_code == 404

        unrelated = tmp_path / "unrelated.pdf"
        unrelated.write_bytes(pdf)
        open_index(index_path).update(ids=["c1"], metadatas=[{"source_file": str(unrelated)}])
        assert client.get(cited_pdf_url, headers=owner).status_code == 404

        monkeypatch.setattr(file_manager, "embed_chunks", lambda chunks: [[1.0, 0.0]] * len(chunks))
        assert promote_to_admin("luis@example.com", path=app_db)
        revision = next(PDF_PATH.parent.rglob("HTM240-PRC-012_v3.0*.pdf")).read_bytes()
        files = {"file": ("revision-prueba.pdf", revision, "application/pdf")}
        uploaded = client.post("/api/admin/documents", files=files, headers=other)
        assert uploaded.status_code == 201
        file_id = uploaded.json()["file_id"]
        listed = client.get("/api/admin/documents", headers=other).json()
        assert {document["file_id"] for document in listed} == {file_id}

        managed_url = f"/api/admin/documents/{file_id}/pdf"
        assert client.get(managed_url).status_code == 401
        assert client.get(managed_url, headers=owner).status_code == 403
        opened = client.get(managed_url, headers=other)
        assert opened.status_code == 200
        assert opened.headers["content-type"] == "application/pdf"
        assert opened.headers["cache-control"] == "private, no-store"
        assert opened.content == revision
        assert client.delete(f"/api/admin/documents/{file_id}", headers=other).status_code == 204
        assert client.get(managed_url, headers=other).status_code == 404



def test_chat_abstains_without_sources_even_when_provider_unavailable(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "_retrieve_turn", lambda *args, **kwargs: [])
    monkeypatch.setenv("AVERIA_ALLOWED_HOSTS", "testserver")
    monkeypatch.delenv("AVERIA_WARM_EMBEDDINGS", raising=False)

    def unavailable(*args, **kwargs):
        raise AssertionError("El proveedor no se debe invocar sin fuentes.")

    monkeypatch.setattr(api, "generate_answer", unavailable)
    app = api.create_app(app_db=tmp_path / "averia.db", index_path=tmp_path / "index")
    with TestClient(app) as client:
        credentials = {"email": "taller@example.com", "password": "clave-de-prueba"}
        assert client.post("/api/register", json={**credentials, "name": "Taller"}).status_code == 201
        token = client.post("/api/login", json=credentials).json()["token"]
        headers = {"Authorization": f"Bearer {token}"}
        chat = client.post("/api/conversations", json={}, headers=headers).json()
        url = f"/api/conversations/{chat['id']}/messages"

        reply = client.post(url, json={"content": "¿Qué significa HTM-9999?"}, headers=headers)
        assert reply.status_code == 201
        result = reply.json()
        assert result["status"] == "insufficient_evidence"
        item = result["assistant_message"]
        assert item["sources"] == [] and item["model"] is None and item["error"] is None
        assert client.get(url, headers=headers).json()[-1]["content"] == item["content"]
