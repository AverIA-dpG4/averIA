from fastapi.testclient import TestClient

from src import api, search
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
    index_path = tmp_path / "index"
    open_index(index_path, create=True).add(
        ids=["c1"],
        documents=["Catálogo de diagnóstico."],
        embeddings=[[1.0, 0.0]],
        metadatas=[serialize_metadata({
            "doc_id": "HTM240-DTC-001", "doc_type": "DTC", "doc_version": "1.0", "unit_id": "HTM-0142",
            "unit_type": "dtc", "status": "current", "applicable_versions": ["V2.0"],
            "source_file": str(tmp_path / "manual.pdf"), "citation": "Catálogo de diagnóstico",
            "page_start": 46, "page_end": 46,
        })],
    )
    app = api.create_app(app_db=tmp_path / "averia.db", index_path=index_path)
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
