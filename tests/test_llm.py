import json

import httpx
import pytest

from src import llm


SOURCE = {
    "doc_code": "HTM240-PRC-003",
    "document_version": "1.0",
    "document_status": "replaced",
    "applicable_versions": ["V1.0"],
    "excerpt": "Corriente esperada: 3-5 A a 12V.",
}


@pytest.fixture
def groq_config(monkeypatch):
    monkeypatch.setenv("AVERIA_LLM_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "local-test-key")
    monkeypatch.setenv("AVERIA_GROQ_MODEL", "openai/gpt-oss-20b")


@pytest.fixture
def ollama_config(monkeypatch):
    monkeypatch.setenv("AVERIA_LLM_PROVIDER", "ollama")
    monkeypatch.setenv("AVERIA_OLLAMA_URL", "http://ollama.internal:11434/")
    monkeypatch.delenv("AVERIA_OLLAMA_MODEL", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)


def test_groq_request_carries_vehicle_and_document_versions(monkeypatch, groq_config):
    def post(url, **kwargs):
        body = kwargs["json"]
        sent = json.loads(body["messages"][1]["content"])
        assert sent["vehicle_version"] == "V1.0"
        assert sent["fragments"][0]["document_version"] == "1.0"
        assert sent["fragments"][0]["document_status"] == "replaced"
        assert sent["fragments"][0]["applicable_vehicle_versions"] == ["V1.0"]
        assert body["response_format"]["json_schema"]["strict"]
        model_reply = {"text": "El rango es 3-5 A.", "status": "answered", "citations": [1]}
        return httpx.Response(
            200, request=httpx.Request("POST", url),
            json={"choices": [{"message": {"content": json.dumps(model_reply)}}]},
        )

    monkeypatch.setattr(llm.httpx, "post", post)
    reply = llm.generate_answer("¿Qué rango se aplica?", [SOURCE], [], vehicle_version="V1.0")
    assert reply["status"] == "answered"
    assert reply["sources"] == [SOURCE]


@pytest.mark.parametrize("http_status,code", [
    (429, "provider_rate_limited"),
    (504, "provider_timeout"),
    (401, "provider_configuration_rejected"),
    (500, "provider_unavailable"),
])
def test_provider_failure_has_stable_code(monkeypatch, groq_config, http_status, code):
    def post(url, **kwargs):
        return httpx.Response(http_status, request=httpx.Request("POST", url), json={})

    monkeypatch.setattr(llm.httpx, "post", post)
    with pytest.raises(llm.ModelProviderError) as error:
        llm.generate_answer("¿Qué rango se aplica?", [SOURCE], [])
    assert error.value.code == code


@pytest.mark.parametrize("configured_model,expected_model", [
    ("", "qwen2.5:7b"),
    ("qwen2.5:3b", "qwen2.5:3b"),
])
def test_ollama_chat_returns_structured_answer_with_sources(
    monkeypatch, ollama_config, configured_model, expected_model,
):
    monkeypatch.setenv("AVERIA_OLLAMA_MODEL", configured_model)

    def post(url, **kwargs):
        assert url == "http://ollama.internal:11434/api/chat"
        assert not kwargs.get("headers")
        assert kwargs["follow_redirects"] is False
        body = kwargs["json"]
        assert body["model"] == expected_model
        assert body["stream"] is False
        assert body["format"] == llm.ANSWER_SCHEMA
        assert body["messages"][0] == {"role": "system", "content": llm.SYSTEM_INSTRUCTIONS}
        sent = json.loads(body["messages"][1]["content"])
        assert sent["vehicle_version"] == "V1.0"
        assert sent["fragments"][0]["document_version"] == "1.0"
        assert sent["fragments"][0]["text"] == SOURCE["excerpt"]
        answer = {"status": "answered", "text": "El rango es 3-5 A.", "citations": [1]}
        return httpx.Response(
            200, request=httpx.Request("POST", url),
            json={"message": {"role": "assistant", "content": json.dumps(answer)}, "done": True},
        )

    monkeypatch.setattr(llm.httpx, "post", post)
    assert llm.generate_answer("¿Qué rango se aplica?", [SOURCE], [], vehicle_version="V1.0") == {
        "status": "answered", "text": "El rango es 3-5 A.", "sources": [SOURCE], "model": expected_model,
    }


@pytest.mark.parametrize("url", ["", "ollama.internal:11434", "http://ollama.internal:abc"])
def test_ollama_requires_a_valid_base_url(monkeypatch, ollama_config, url):
    monkeypatch.setenv("AVERIA_OLLAMA_URL", url)
    with pytest.raises(llm.ModelConfigurationError, match="AVERIA_OLLAMA_URL"):
        llm.generate_answer("¿Qué rango se aplica?", [SOURCE], [])


@pytest.mark.parametrize("failure,code", [
    (404, "provider_configuration_rejected"),
    (httpx.ReadTimeout, "provider_timeout"),
    (httpx.ConnectError, "provider_unavailable"),
    (200, "provider_invalid_response"),
])
def test_ollama_failure_has_stable_code(monkeypatch, ollama_config, failure, code):
    def post(url, **kwargs):
        request = httpx.Request("POST", url)
        if isinstance(failure, int):
            return httpx.Response(failure, request=request, json={})
        raise failure("Ollama no responde", request=request)

    monkeypatch.setattr(llm.httpx, "post", post)
    with pytest.raises(llm.ModelProviderError) as error:
        llm.generate_answer("¿Qué rango se aplica?", [SOURCE], [])
    assert error.value.code == code


@pytest.mark.parametrize("response", [
    "respuesta sin JSON",
    '{"status":"answered","text":"Resultado","citations":[2]}',
    '{"status":"answered","text":"Resultado","citations":[]}',
    '{"status":"needs_clarification","text":"¿Qué versión?","citations":[1]}',
])
def test_rejects_malformed_or_unsupported_citations(response):
    with pytest.raises(llm.ModelProviderError) as error:
        llm._parse_model_answer(response, [SOURCE])
    assert error.value.code == "provider_invalid_response"
