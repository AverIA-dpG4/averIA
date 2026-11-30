from fastapi.testclient import TestClient

from src import api


def test_chat_con_citas_y_control_de_acceso(tmp_path, monkeypatch):
    def reply(*args, **kwargs):
        return {
            "text": "Consulta el catálogo de diagnóstico.",
            "status": "answered",
            "sources": [{
                "chunk_id": "c1", "doc_code": "HTM240-DTC-001",
                "page_start": 46, "page_end": 46, "excerpt": "Catálogo de diagnóstico.",
            }],
        }, 201

    monkeypatch.setattr(api, "_prepare_reply", reply)
    monkeypatch.setenv("AVERIA_ALLOWED_HOSTS", "testserver")
    app = api.create_app(app_db=tmp_path / "averia.db", index_path=tmp_path / "index")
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
        history = client.get(url, headers=owner).json()
        assert [m["sender"] for m in history] == ["user", "assistant"]
        assert history[1]["sources"][0]["doc_code"] == "HTM240-DTC-001"
