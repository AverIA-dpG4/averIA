import pytest
from fastapi.testclient import TestClient

from src import api
from src.chat_context import resolve_question


PUMP = "Mi bomba auxiliar A consume 5,5 A a 12 V. ¿Es normal en mi ThermoDrive?"


@pytest.mark.parametrize("confirmation", ["V1.0", "1.0", "Es la versión 1.0."])
def test_version_reuses_question_after_unsuccessful_attempts(confirmation):
    history = [
        {"sender": "user", "content": PUMP},
        {"sender": "assistant", "content": "¿Qué versión tienes?"},
        {"sender": "user", "content": "1.1"},
        {"sender": "assistant", "content": "No hay evidencia."},
    ]
    turn = resolve_question(confirmation, history, None)
    assert (turn.question, turn.versions, turn.clarification) == (PUMP, ("V1.0",), None)


def test_versions_in_the_question_are_distinguished_from_document_revisions():
    assert resolve_question("¿Qué dice PRC-012 versión V3.0?", [], None).versions == ()
    assert resolve_question("¿Qué cambia en V1.0 y V1.1?", [], None).versions == ("V1.0", "V1.1")
    assert resolve_question("¿Es normal en V1.1?", [], "V1.0").clarification
    assert resolve_question("¿Es normal en V3.0?", [], None).clarification
    assert resolve_question("¿Qué significa 5.5 A?", [], None).versions == ()


def test_explicit_reference_carries_previous_question():
    earlier = {"sender": "user", "content": "¿Qué significa HTM-0142 en V2.0?"}
    turn = resolve_question("¿Qué testigo tiene ese código?", [earlier], None)
    assert "HTM-0142" in turn.question
    assert turn.versions == ("V2.0",)


def test_chat_resolves_version_and_component_before_retrieval(tmp_path, monkeypatch):
    queries = []
    versions = []

    def find(content, *, vehicle_version, **_):
        queries.append((content, vehicle_version))
        return []

    def answer(content, sources, history, *, vehicle_version):
        versions.append(vehicle_version)
        if content == PUMP and vehicle_version is None:
            return {"status": "needs_clarification", "text": "¿Qué versión del vehículo tienes?"}
        if content == "La bomba no funciona.":
            return {"status": "needs_clarification", "text": "¿A qué bomba te refieres?"}
        return {"status": "answered", "text": "Respuesta de prueba."}

    monkeypatch.setattr(api, "_find_sources", find)
    monkeypatch.setattr(api, "generate_answer", answer)
    monkeypatch.setenv("AVERIA_ALLOWED_HOSTS", "testserver")
    monkeypatch.delenv("AVERIA_WARM_EMBEDDINGS", raising=False)
    app = api.create_app(app_db=tmp_path / "chat.db", index_path=tmp_path / "index")
    with TestClient(app) as client:
        credentials = {"email": "eval@example.com", "password": "clave-de-prueba"}
        assert client.post("/api/register", json={**credentials, "name": "Eval"}).status_code == 201
        token = client.post("/api/login", json=credentials).json()["token"]
        headers = {"Authorization": f"Bearer {token}"}

        def new_chat(**data):
            chat = client.post("/api/conversations", json=data, headers=headers).json()
            return f"/api/conversations/{chat['id']}/messages"

        def send(path, content):
            response = client.post(path, json={"content": content}, headers=headers)
            assert response.status_code == 201
            return response.json()

        path = new_chat()
        assert send(path, PUMP)["status"] == "needs_clarification"
        assert send(path, "1.0")["status"] == "answered"
        assert send(path, "V1.1")["status"] == "answered"
        assert queries[:3] == [(PUMP, None), (PUMP, "V1.0"), (PUMP, "V1.1")]
        assert versions[:3] == [None, "V1.0", "V1.1"]

        path = new_chat()
        assert send(path, "La bomba no funciona.")["status"] == "needs_clarification"
        assert send(path, "CMP-02")["status"] == "answered"
        assert queries[-1][0].startswith("La bomba no funciona.\n")
        assert "CMP-02" in queries[-1][0]

        path = new_chat(vehicle_version="V1.0")
        count = len(queries)
        assert send(path, "Tengo V2.0. ¿Qué significa HTM-0142?")["status"] == "needs_clarification"
        assert len(queries) == count
        assert send(path, "V2.0")["status"] == "answered"
        assert queries[-1] == ("Tengo V2.0. ¿Qué significa HTM-0142?", "V2.0")

        path = new_chat()
        assert send(path, "¿Qué cambia en V1.0 y V1.1?")["status"] == "answered"
        assert [version for _, version in queries[-2:]] == ["V1.0", "V1.1"]
