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
        assert body["format"] == llm.OLLAMA_ANSWER_SCHEMA
        assert body["messages"][0] == {"role": "system", "content": llm.OLLAMA_INSTRUCTIONS}
        sent = json.loads(body["messages"][1]["content"])
        assert sent["vehicle_version"] == "V1.0"
        assert sent["fragments"][0]["document_version"] == "1.0"
        assert sent["fragments"][0]["text"] == SOURCE["excerpt"]
        answer = {
            "status": "answered", "text": "El rango es 3-5 A.", "citations": [1],
            "criticality": [], "safety_notices": [],
        }
        return httpx.Response(
            200, request=httpx.Request("POST", url),
            json={"message": {"role": "assistant", "content": json.dumps(answer)}, "done": True},
        )

    monkeypatch.setattr(llm.httpx, "post", post)
    assert llm.generate_answer("¿Qué rango se aplica?", [SOURCE], [], vehicle_version="V1.0") == {
        "status": "answered", "text": "El rango es 3-5 A.", "sources": [SOURCE], "model": expected_model,
    }


@pytest.mark.parametrize("with_amendment", [False, True])
def test_ollama_recovers_documented_dtc_warnings_when_omitted(with_amendment):
    dtc = {
        "doc_code": "HTM240-DTC-001",
        "document_status": "current",
        "applicable_versions": ["V1.0", "V1.1", "V2.0"],
        "excerpt": (
            "[HTM240-DTC-001 — HTM-0101 — Sobretemperatura del motor]\n"
            "- Severidad: Alta\n"
            "- Riesgo de continuar circulando: Alto: detener el vehículo en cuanto sea seguro\n"
            "- Documento de referencia: HTM240-DIA-001"
        ),
    }
    diagnosis = {"doc_code": "HTM240-DIA-001", "excerpt": "Sobretemperatura del motor."}
    sources = [dtc, diagnosis]
    if with_amendment:
        sources.append({
            "doc_code": "HTM240-BOL-001",
            "excerpt": "Corrección del riesgo de circulación para HTM-0101.",
        })
    answer = {
        "status": "answered",
        "text": "Sobretemperatura del motor.",
        "citations": [2],
        "criticality": [],
        "safety_notices": [],
    }

    status, text, cited = llm._parse_model_answer(
        json.dumps(answer), sources, ollama_question="¿Qué significa HTM-0101 y qué hago si aparece?",
    )

    assert status == "answered"
    if with_amendment:
        assert text == "Sobretemperatura del motor."
        assert cited == [diagnosis]
    else:
        assert text == (
            "**Criticidad:** Alta\n\n"
            "**Avisos de seguridad**\n\n"
            "- Alto: detener el vehículo en cuanto sea seguro\n\n"
            "Sobretemperatura del motor."
        )
        assert cited == [dtc, diagnosis]


def test_ollama_places_supported_warnings_first_and_discards_invented_quotes():
    safety = {"doc_code": "HTM240-SEG-001", "excerpt": "Suspender la prueba si aparece humo."}
    answer = {
        "status": "answered",
        "text": "La prueba tiene una condición de parada.",
        "citations": [2],
        "criticality": [{"source": 1, "quote": "Severidad: muy alta"}],
        "safety_notices": [
            {"source": 1, "quote": "Suspender la prueba si aparece humo."},
            {"source": 3, "quote": "Continuar con la prueba."},
        ],
    }

    _, text, cited = llm._parse_model_answer(
        json.dumps(answer), [safety, SOURCE], ollama_question="¿Cuándo suspendo la prueba?",
    )

    assert text == (
        "**Avisos de seguridad**\n\n"
        "- Suspender la prueba si aparece humo.\n\n"
        "La prueba tiene una condición de parada."
    )
    assert cited == [safety, SOURCE]


@pytest.mark.parametrize("sections_before_body", [True, False])
def test_ollama_shows_dtc_sections_once_when_also_generated_in_text(sections_before_body):
    risk = "Alto: seguir criterios de HTM240-ADV-001"
    labeled_risk = f"Riesgo de continuar circulando: {risk}"
    dtc = {
        "doc_code": "HTM240-DTC-001",
        "document_status": "current",
        "applicable_versions": ["V1.0", "V1.1", "V2.0"],
        "excerpt": (
            "[HTM240-DTC-001 — HTM-0405 — Activación simultánea de múltiples testigos térmicos]\n"
            f"- Severidad: Alta\n- {labeled_risk}\n- Documento de referencia: HTM240-ADV-001"
        ),
    }
    extra_notice = "Suspender la prueba si aparece humo."
    procedure = {"doc_code": "HTM240-PRC-012", "excerpt": extra_notice}
    body = (
        "El código HTM-0405 indica la activación simultánea de varios testigos térmicos.\n\n"
        "1. Comprueba los testigos.\n"
        f"2. Si estás realizando la prueba: {extra_notice}"
    )
    duplicated_sections = (
        f"**Criticidad:** Alta\n\n## **Avisos de seguridad**\n\n- {labeled_risk}\n"
        "- No aplica parada inmediata; es una condición de confort y eficiencia."
    )
    answer = {
        "status": "answered",
        "text": f"{duplicated_sections}\n\n{body}" if sections_before_body else f"{body}\n\n{duplicated_sections}",
        "citations": [1],
        "criticality": [{"source": 1, "quote": "Severidad: Alta"}],
        "safety_notices": [
            {"source": 1, "quote": labeled_risk},
            {"source": 2, "quote": extra_notice},
        ],
    }

    status, text, cited = llm._parse_model_answer(
        json.dumps(answer), [dtc, procedure], ollama_question="y htm0405",
    )

    assert status == "answered"
    assert text == (
        f"**Criticidad:** Alta\n\n**Avisos de seguridad**\n\n- {risk}\n- {extra_notice}\n\n{body}"
    )
    assert cited == [dtc, procedure]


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



def test_ollama_keeps_a_distinct_supported_warning_from_the_prose():
    stop = "Suspender la prueba si aparece humo."
    disconnect = "Desconectar la alimentación antes de tocar el conector."
    source = {
        "doc_code": "HTM240-SEG-001",
        "excerpt": f"- {stop}\n- {disconnect}\n- No continuar con la prueba.",
    }
    answer = {
        "status": "answered",
        "text": (
            f"## Avisos de seguridad\n\n- {stop}\n"
            "- Desconectar la alimentación antes de tocar\n  el conector.\n"
            "- Continuar con la prueba.\n\n1. Consulta el manual."
        ),
        "citations": [1],
        "criticality": [],
        "safety_notices": [{"source": 1, "quote": stop}],
    }
    _, rendered, cited = llm._parse_model_answer(
        json.dumps(answer), [source], ollama_question="¿Qué precauciones corresponden?",
    )
    assert rendered.count(stop) == 1
    assert rendered.count(disconnect) == 1
    assert "Continuar con la prueba." not in rendered
    assert "1. Consulta el manual." in rendered
    assert cited == [source]
