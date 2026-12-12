import pytest
from fastapi.testclient import TestClient

from src import api, file_manager, search, text_to_vect
from src.chat_context import resolve_question
from src.config import PDF_PATH


PUMP = "Mi bomba auxiliar A consume 5,5 A a 12 V. ¿Es normal en mi ThermoDrive?"


@pytest.mark.parametrize("confirmation", ["V1.0", "1.0", "Es la versión 1.0.", "¿Y en V1.0?"])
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
    assert resolve_question("¿Qué dice la revisión V3.0 de PRC-012 en V2.0?", [], None).versions == ("V2.0",)
    assert resolve_question("PRC-012@V3.0 para mi coche V2.0", [], None).versions == ("V2.0",)
    assert resolve_question("¿Qué cambia en V1.0 y V1.1?", [], None).versions == ("V1.0", "V1.1")
    assert resolve_question("¿Es normal en V1.1?", [], "V1.0").clarification
    assert resolve_question("¿Es normal en V3.0?", [], None).clarification
    assert resolve_question("¿Qué significa 5.5 A?", [], None).versions == ()


def test_explicit_reference_carries_previous_question():
    earlier = {"sender": "user", "content": "¿Qué significa HTM-0142 en V2.0?"}
    turn = resolve_question("¿Qué testigo tiene ese código?", [earlier], None)
    assert "HTM-0142" in turn.question
    assert turn.versions == ("V2.0",)


def test_version_follow_up_overrides_the_previous_vehicle_version():
    history = [{"sender": "user", "content": "¿Qué indica PRC-012 para V1.1?"}]
    turn = resolve_question("¿y V2.0?", history, None)
    assert turn.versions == ("V2.0",)
    assert "PRC-012" in turn.question
    assert "Versión del vehículo para esta consulta: V2.0." in turn.question


def test_chat_resolves_version_and_component_before_retrieval(tmp_path, monkeypatch):
    queries = []
    versions = []

    def find(content, *, vehicle_version, **_):
        queries.append((content, vehicle_version))
        return [{"chunk_id": "test-evidence", "doc_code": "HTM240-TEST-001"}]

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
        greeting = send(path, "hola")
        assert greeting["status"] == "answered"
        assert greeting["assistant_message"]["content"].startswith("¡Hola!")
        assert greeting["assistant_message"]["sources"] == []
        assert greeting["assistant_message"]["model"] is None
        assert send(path, "Hola, AverIA")["status"] == "answered"
        capabilities = send(path, "AverIA, ¿qué puedes hacer?")
        assert capabilities["status"] == "answered"
        assert "ThermoDrive HTM-240" in capabilities["assistant_message"]["content"]
        assert not queries and not versions
        assert send(path, PUMP)["status"] == "needs_clarification"
        assert send(path, "Gracias por tu ayuda")["status"] == "answered"
        assert len(queries) == len(versions) == 1
        assert send(path, "1.0")["status"] == "answered"
        assert send(path, "V1.1")["status"] == "answered"
        assert queries[:3] == [(PUMP, None), (PUMP, "V1.0"), (PUMP, "V1.1")]
        assert versions[:3] == [None, "V1.0", "V1.1"]

        path = new_chat()
        assert send(path, "La bomba no funciona.")["status"] == "needs_clarification"
        assert send(path, "hola")["status"] == "answered"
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

        mixed = "Hola, ¿qué significa HTM-0405?"
        assert send(new_chat(), mixed)["status"] == "answered"
        assert queries[-1][0] == mixed


def test_all_versions_keeps_partial_revisions_and_follows_up(tmp_path, monkeypatch):
    class FakeEmbeddings:
        def encode(self, text, **kwargs):
            return [1.0, 0.0]

    def embed(chunks, **kwargs):
        return [[1.0, 0.0]] * len(chunks)

    model_calls = []

    def answer(question, sources, history, *, vehicle_version):
        model_calls.append((question, vehicle_version, sources))
        return {"text": "Respuesta de prueba.", "status": "answered", "sources": sources}

    monkeypatch.setattr(file_manager, "embed_chunks", embed)
    monkeypatch.setattr(text_to_vect, "embed_chunks", embed)
    monkeypatch.setattr(search, "get_embedding_model", FakeEmbeddings)
    monkeypatch.setattr(api, "generate_answer", answer)
    monkeypatch.setenv("AVERIA_ALLOWED_HOSTS", "testserver")
    monkeypatch.delenv("AVERIA_WARM_EMBEDDINGS", raising=False)

    code = "HTM240-PRC-012"
    revision = next(PDF_PATH.parent.rglob("HTM240-PRC-012_v3.0*.pdf"))
    index = tmp_path / "index"
    storage = tmp_path / "documents"
    _, chunks = text_to_vect.extract_chunks(PDF_PATH)
    text_to_vect.index_chunks([c for c in chunks if c["metadata"]["doc_id"] == code], index)
    uploaded = file_manager.add_document(revision, storage_dir=storage, db_path=index)

    active = api._find_sources("PRC-012", vehicle_version=None, index_path=index)
    assert {
        source["document_version"]: (source["document_status"], source["applicable_versions"])
        for source in active
    } == {
        "1.0": ("current", ["V1.0", "V1.1"]),
        "3.0": ("current", ["V2.0"]),
    }

    application = api.create_app(app_db=tmp_path / "chat.db", index_path=index, storage_dir=storage)
    with TestClient(application) as client:
        credentials = {"email": "revision@example.com", "password": "clave-de-prueba"}
        assert client.post("/api/register", json={**credentials, "name": "Eval"}).status_code == 201
        token = client.post("/api/login", json=credentials).json()["token"]
        headers = {"Authorization": f"Bearer {token}"}
        chat = client.post("/api/conversations", json={}, headers=headers).json()
        assert chat["vehicle_version"] is None
        path = f"/api/conversations/{chat['id']}/messages"

        def send(question):
            reply = client.post(path, headers=headers, json={"content": question})
            assert reply.status_code == 201
            return reply.json()

        reply = send("PRC-012")
        assert reply["status"] == "needs_clarification"
        assert "rev. 1.0 para V1.0, V1.1" in reply["assistant_message"]["content"]
        assert "rev. 3.0 para V2.0" in reply["assistant_message"]["content"]
        assert reply["assistant_message"]["sources"] == []
        assert model_calls == []

        for follow_up, vehicle, expected in (("y en V2.0?", "V2.0", "3.0"), ("¿y en V1.1?", "V1.1", "1.0")):
            answer_data = send(follow_up)
            assert answer_data["status"] == "answered"
            assert model_calls[-1][:2] == ("PRC-012", vehicle)
            assert {s["document_version"] for s in answer_data["assistant_message"]["sources"]} == {expected}
            assert {s["doc_code"] for s in answer_data["assistant_message"]["sources"]} == {code}

        for comparison in ("Compara PRC-012 en V1.0, V1.1 y V2.0", "¿Qué revisión de PRC-012 aplica a cada versión?"):
            assert send(comparison)["status"] == "answered"
            assert {
                source["document_version"]: source["applicable_versions"]
                for source in model_calls[-1][2]
            } == {"1.0": ["V1.0", "V1.1"], "3.0": ["V2.0"]}

        for request in ("¿Qué dice la revisión 3.0 de PRC-012?", "¿Qué dice PRC-012@3.0?"):
            assert send(request)["status"] == "answered"
            assert {source["document_version"] for source in model_calls[-1][2]} == {"3.0"}
        calls = len(model_calls)
        assert send("PRC-012, revisión 3.0, para V1.0")["status"] == "insufficient_evidence"
        assert len(model_calls) == calls

        file_manager.delete_document(uploaded["file_id"], storage_dir=storage, db_path=index)
        assert send("PRC-012")["status"] == "answered"
        assert {source["document_version"] for source in model_calls[-1][2]} == {"1.0"}
