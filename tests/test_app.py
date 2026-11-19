import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from src.main import create_app


def metadata_for(document, page, page_end, *, status='current'):
    return {
        'doc_id': document, 'doc_type': 'MAN', 'unit_id': 'seccion', 'unit_type': 'section',
        'citation': document, 'source_file': document, 'status': status,
        'page_start': page, 'page_end': page_end,
    }


def seed(app, document='manual.pdf', text='La bomba necesita revision.', embedding=(1.0, 0.0)):
    app.state.collection.add(
        ids=['fragmento'],
        documents=[text],
        embeddings=[list(embedding)],
        metadatas=[metadata_for(document, 1, 2)],
    )


class FakeEmbeddings:
    def encode(self, text, **kwargs):
        return [1.0, 0.0]


@pytest.fixture
def app(tmp_path):
    return create_app(tmp_path, FakeEmbeddings(), lambda q, c, h, session: 'Respuesta basada en el documento.')


def test_consult_main_collection_and_persistence(app, tmp_path):
    seed(app)
    client = TestClient(app)
    answer = client.post('/api/query', json={'question': 'bomba'})
    assert answer.status_code == 200, answer.text
    assert answer.json()['sources'][0]['document'] == 'manual.pdf'
    assert answer.json()['sources'][0]['page'] == 1
    assert answer.json()['sources'][0]['page_end'] == 2
    restarted = TestClient(create_app(tmp_path, FakeEmbeddings(), lambda q, c, h, session: 'respuesta'))
    assert restarted.post('/api/query', json={'question': 'bomba'}).json()['sources'][0]['page'] == 1


def test_query_renders_markdown_and_escapes_model_html(tmp_path):
    markdown = '## Pasos\n\n**Importante**\n\n| Nivel | Estado |\n| --- | --- |\n| MIN | Bajo |\n\n<script>alert(1)</script>'
    app = create_app(tmp_path, FakeEmbeddings(), lambda *args: markdown)
    seed(app)
    response = TestClient(app).post('/api/query', json={'question': 'bomba'})
    assert response.status_code == 200
    data = response.json()
    assert data['answer'] == markdown
    assert '<h2>Pasos</h2>' in data['answer_html']
    assert '<strong>Importante</strong>' in data['answer_html']
    assert '<table>' in data['answer_html'] and '<th>Nivel</th>' in data['answer_html']
    assert '<script>' not in data['answer_html']
    assert data['sources'][0]['document'] == 'manual.pdf'


@pytest.mark.parametrize('count', [3, 25])
def test_query_returns_up_to_twenty_sources(app, count):
    app.state.collection.add(
        ids=[f'fragmento-{i}' for i in range(count)],
        documents=['La bomba necesita revisión.'] * count,
        embeddings=[[1.0, 0.0]] * count,
        metadatas=[metadata_for('manual.pdf', i, i) for i in range(1, count + 1)],
    )
    response = TestClient(app).post('/api/query', json={'question': 'bomba'})
    assert response.status_code == 200
    assert len(response.json()['sources']) == min(count, 20)


def test_query_excludes_superseded_procedure(app):
    app.state.collection.add(
        ids=['vigente', 'sustituido'],
        documents=['Procedimiento vigente de la bomba.', 'Procedimiento sustituido de la bomba.'],
        embeddings=[[1.0, 0.0]] * 2,
        metadatas=[
            metadata_for('HTM240-PRC-003', 21, 21),
            metadata_for('HTM240-PRC-003', 59, 59, status='replaced'),
        ],
    )
    response = TestClient(app).post('/api/query', json={'question': 'HTM240-PRC-003'})
    assert response.status_code == 200
    assert [source['page'] for source in response.json()['sources']] == [21]


def test_empty_questions_and_index(app):
    client = TestClient(app)
    assert client.post('/api/query', json={'question': '  '}).status_code == 422
    assert client.post('/api/query', json={'question': 'bomba'}).status_code == 409


def test_query_without_relevant_sources_does_not_call_provider(app):
    seed(app, text='motor electrico', embedding=(0.0, 1.0))
    assert TestClient(app).post('/api/query', json={'question': 'bomba'}).json()['sources'] == []


def test_cross_origin_query_is_rejected(app):
    assert TestClient(app).post('/api/query', headers={'Origin': 'https://evil.example'}, json={'question': 'bomba'}).status_code == 403


def test_home_shows_query_not_upload(app):
    page = TestClient(app).get('/')
    assert page.status_code == 200
    assert 'Preguntar' in page.text and 'Subir PDF' not in page.text


@pytest.mark.parametrize('missing', ['AVERIA_API_KEY', 'AVERIA_MODEL', 'AVERIA_API_URL'])
def test_provider_missing_configuration_returns_clear_error(monkeypatch, missing):
    import httpx
    from src.main import generate_answer
    monkeypatch.setenv('AVERIA_API_KEY', 'test-key')
    monkeypatch.setenv('AVERIA_MODEL', 'test-model')
    monkeypatch.setenv('AVERIA_API_URL', 'https://provider.example/v1/chat/completions')
    monkeypatch.delenv(missing)

    def unexpected_request(*args, **kwargs):
        pytest.fail('No se debe contactar al proveedor sin configuración completa.')

    monkeypatch.setattr(httpx, 'post', unexpected_request)
    with pytest.raises(HTTPException) as exc:
        generate_answer('pregunta', [{'document': 'a.pdf', 'page': 1, 'text': 'contenido'}])
    assert exc.value.status_code == 503
    assert missing in exc.value.detail


def test_provider_error_does_not_expose_credentials(monkeypatch):
    import httpx
    from src.main import generate_answer
    monkeypatch.setenv('AVERIA_API_KEY', 'sensitive-key')
    monkeypatch.setenv('AVERIA_MODEL', 'test-model')
    monkeypatch.setenv('AVERIA_API_URL', 'https://provider.example/v1/chat/completions')
    def fail(*args, **kwargs):
        raise httpx.ConnectError('sensitive-key')
    monkeypatch.setattr(httpx, 'post', fail)
    with pytest.raises(HTTPException) as exc:
        generate_answer('pregunta', [{'document': 'a.pdf', 'page': 1, 'text': 'contenido'}])
    assert exc.value.status_code == 502
    assert 'sensitive-key' not in exc.value.detail


def test_provider_receives_question_and_retrieved_context(monkeypatch):
    import httpx
    from src.main import generate_answer
    monkeypatch.setenv('AVERIA_API_KEY', 'test-key')
    monkeypatch.setenv('AVERIA_MODEL', 'test-model')
    monkeypatch.setenv('AVERIA_API_URL', 'https://provider.example/v1/chat/completions')
    def reply(url, headers, json, **kwargs):
        assert url == 'https://provider.example/v1/chat/completions'
        assert json['model'] == 'test-model'
        assert 'freno' in json['messages'][1]['content']
        assert 'manual.pdf' in json['messages'][1]['content']
        return httpx.Response(200, json={'choices': [{'message': {'content': 'Respuesta'}}]}, request=httpx.Request('POST', url))
    monkeypatch.setattr(httpx, 'post', reply)
    assert generate_answer('freno', [{'document': 'manual.pdf', 'page': 2, 'text': 'Información'}]) == 'Respuesta'


def test_browser_cannot_modify_fixed_documents(app):
    client = TestClient(app)
    assert client.post('/api/documents', files={'file': ('manual.pdf', b'%PDF-example', 'application/pdf')}).status_code in (404, 405)
    assert client.delete('/api/documents/abc').status_code in (404, 405)


def test_uses_persistent_chroma_collection(app):
    seed(app)
    assert app.state.collection.count() > 0
    assert TestClient(app).get('/api/documents').status_code == 404


def test_openapi_documents_query_schemas(app):
    schema = TestClient(app).get('/openapi.json').json()
    operation = schema['paths']['/api/query']['post']
    assert operation['requestBody']['content']['application/json']['schema']['$ref'].endswith('/QueryRequest')
    assert operation['responses']['200']['content']['application/json']['schema']['$ref'].endswith('/QueryResponse')


def test_followup_sends_prior_messages_to_model(tmp_path):
    seen = []
    def respond(question, sources, history, session):
        seen.extend(history)
        return 'respuesta'
    app = create_app(tmp_path, FakeEmbeddings(), respond)
    seed(app)
    result = TestClient(app).post('/api/query', json={'question': 'bomba?', 'history': [{'role': 'user', 'content': '¿Qué es una bomba?'}, {'role': 'assistant', 'content': 'Es un componente.'}]})
    assert result.status_code == 200
    assert seen == [{'role': 'user', 'content': '¿Qué es una bomba?'}, {'role': 'assistant', 'content': 'Es un componente.'}]


def test_load_environment_reads_project_env_without_overriding_existing_values(tmp_path, monkeypatch):
    from src.main import load_environment
    (tmp_path / '.env').write_text('AVERIA_MODEL=modelo_archivo\nAVERIA_API_KEY=clave_prueba\n', encoding='utf-8')
    monkeypatch.setenv('AVERIA_MODEL', 'modelo_entorno')
    monkeypatch.delenv('AVERIA_API_KEY', raising=False)
    load_environment(tmp_path)
    import os
    assert os.environ['AVERIA_MODEL'] == 'modelo_entorno'
    assert os.environ['AVERIA_API_KEY'] == 'clave_prueba'


def test_opencode_request_has_session_header(monkeypatch):
    import httpx
    from src.main import generate_answer
    monkeypatch.setenv('AVERIA_API_KEY', 'clave_prueba')
    monkeypatch.setenv('AVERIA_MODEL', 'mimo-v2.6-flash')
    monkeypatch.setenv('AVERIA_API_URL', 'https://opencode.ai/inference/go/openai/v1/chat/completions')
    def reply(url, headers, json, **kwargs):
        assert headers['x-opencode-session'] == '8e132681-2467-47d2-9f0b-b35a914888de'
        assert headers['User-Agent'].startswith('AverIA/')
        return httpx.Response(200, json={'choices': [{'message': {'content': 'OK'}}]}, request=httpx.Request('POST', url))
    monkeypatch.setattr(httpx, 'post', reply)
    assert generate_answer('pregunta', [{'document': 'ejemplo.pdf', 'page': 1, 'text': 'prueba'}], session_id='8e132681-2467-47d2-9f0b-b35a914888de') == 'OK'


def test_opencode_model_prefix_is_removed_for_go_api(monkeypatch):
    import httpx
    from src.main import generate_answer
    monkeypatch.setenv('AVERIA_API_KEY', 'clave_ficticia')
    monkeypatch.setenv('AVERIA_MODEL', 'opencode-go/mimo-v2.6-flash')
    monkeypatch.setenv('AVERIA_API_URL', 'https://opencode.ai/inference/go/openai/v1/chat/completions')
    def reply(url, headers, json, **kwargs):
        assert json['model'] == 'mimo-v2.6-flash'
        return httpx.Response(200, json={'choices': [{'message': {'content': 'OK'}}]}, request=httpx.Request('POST', url))
    monkeypatch.setattr(httpx, 'post', reply)
    assert generate_answer('pregunta', [{'document': 'ejemplo.pdf', 'page': 1, 'text': 'prueba'}]) == 'OK'
