import fitz
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from src.main import create_app, preload_document


def pdf(text):
    doc = fitz.open()
    page = doc.new_page()
    if text:
        page.insert_text((72, 72), text)
    content = doc.tobytes()
    doc.close()
    return content


class FakeEmbeddings:
    def encode(self, texts, **kwargs):
        return [[1.0, 0.0] if 'bomba' in t.lower() else [0.0, 1.0] for t in texts]


@pytest.fixture
def app(tmp_path):
    return create_app(tmp_path, FakeEmbeddings(), lambda q, c, h, session: 'Respuesta basada en el documento.')


def test_preload_consult_and_persistence(app, tmp_path):
    preload_document(app, 'manual.pdf', pdf('La bomba necesita revision.'))
    client = TestClient(app)
    answer = client.post('/api/query', json={'question': 'bomba'})
    assert answer.status_code == 200, answer.text
    assert answer.json()['sources'][0]['document'] == 'manual.pdf'
    assert answer.json()['sources'][0]['page'] == 1
    restarted = TestClient(create_app(tmp_path, FakeEmbeddings(), lambda q, c, h, session: 'respuesta'))
    assert restarted.post('/api/query', json={'question': 'bomba'}).json()['sources'][0]['page'] == 1


@pytest.mark.parametrize('name,content', [('empty.pdf', b''), ('broken.pdf', b'%PDF-broken'), ('empty-text.pdf', pdf('')), ('text.txt', b'hello')])
def test_invalid_files_do_not_modify_store(app, name, content):
    with pytest.raises(HTTPException) as exc:
        preload_document(app, name, content)
    assert exc.value.status_code == 400
    assert app.state.collection.count() == 0


def test_empty_and_irrelevant_questions(app):
    client = TestClient(app)
    assert client.post('/api/query', json={'question': '  '}).status_code == 422
    assert client.post('/api/query', json={'question': 'bomba'}).status_code == 409
    preload_document(app, 'motor.pdf', pdf('motor electrico'))
    assert client.post('/api/query', json={'question': 'bomba'}).json()['sources'] == []


def test_cross_origin_query_is_rejected(app):
    assert TestClient(app).post('/api/query', headers={'Origin': 'https://evil.example'}, json={'question': 'bomba'}).status_code == 403


def test_home_shows_query_not_upload(app):
    page = TestClient(app).get('/')
    assert page.status_code == 200
    assert 'Preguntar' in page.text and 'Subir PDF' not in page.text


def test_provider_missing_credentials_returns_clear_error(monkeypatch):
    from src.main import generate_answer
    monkeypatch.delenv('AVERIA_API_KEY', raising=False)
    monkeypatch.delenv('AVERIA_MODEL', raising=False)
    with pytest.raises(HTTPException) as exc:
        generate_answer('pregunta', [{'document': 'a.pdf', 'page': 1, 'text': 'contenido'}])
    assert exc.value.status_code == 503


def test_provider_error_does_not_expose_credentials(monkeypatch):
    import httpx
    from src.main import generate_answer
    monkeypatch.setenv('AVERIA_API_KEY', 'sensitive-key')
    monkeypatch.setenv('AVERIA_MODEL', 'test-model')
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
    def reply(url, headers, json, **kwargs):
        assert json['model'] == 'test-model'
        assert 'freno' in json['messages'][1]['content']
        assert 'manual.pdf' in json['messages'][1]['content']
        return httpx.Response(200, json={'choices': [{'message': {'content': 'Respuesta'}}]}, request=httpx.Request('POST', url))
    monkeypatch.setattr(httpx, 'post', reply)
    assert generate_answer('freno', [{'document': 'manual.pdf', 'page': 2, 'text': 'Información'}]) == 'Respuesta'


def test_preload_is_repeatable_and_rejects_changed_document(app):
    content = pdf('La bomba necesita revision.')
    preload_document(app, 'manual.pdf', content)
    preload_document(app, 'manual.pdf', content)
    client = TestClient(app)
    assert app.state.collection.count() == 1
    with pytest.raises(ValueError):
        preload_document(app, 'manual.pdf', pdf('Contenido nuevo'))
    assert client.post('/api/query', json={'question': 'bomba'}).json()['sources'][0]['document'] == 'manual.pdf'


def test_browser_cannot_modify_fixed_documents(app):
    client = TestClient(app)
    assert client.post('/api/documents', files={'file': ('manual.pdf', pdf('bomba'), 'application/pdf')}).status_code in (404, 405)
    assert client.delete('/api/documents/abc').status_code in (404, 405)


def test_corpus_discovery_excludes_obsolete_and_combined_documents(tmp_path):
    from src.preparar_indice import corpus_files
    (tmp_path / '00_Documentos_sustituidos').mkdir()
    (tmp_path / 'manual.pdf').write_bytes(b'x')
    (tmp_path / 'HTM240_Documentacion_Completa_Alumnos.pdf').write_bytes(b'x')
    (tmp_path / '00_Documentos_sustituidos' / 'antiguo.pdf').write_bytes(b'x')
    assert [p.name for p in corpus_files(tmp_path)] == ['manual.pdf']


def test_uses_persistent_chroma_collection(app):
    preload_document(app, 'manual.pdf', pdf('La bomba necesita revision.'))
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
    preload_document(app, 'manual.pdf', pdf('La bomba necesita revision.'))
    result = TestClient(app).post('/api/query', json={'question': 'bomba?', 'history': [{'role': 'user', 'content': '¿Qué es una bomba?'}, {'role': 'assistant', 'content': 'Es un componente.'}]})
    assert result.status_code == 200
    assert seen == [{'role': 'user', 'content': '¿Qué es una bomba?'}, {'role': 'assistant', 'content': 'Es un componente.'}]


def test_prevent_mixing_embedding_models(tmp_path, monkeypatch):
    import src.main as main
    app = create_app(tmp_path, FakeEmbeddings(), lambda q, c, h, session: 'respuesta')
    preload_document(app, 'manual.pdf', pdf('La bomba necesita revision.'))
    monkeypatch.setattr(main, 'EMBEDDING_MODEL', 'otro-modelo')
    restarted = create_app(tmp_path, FakeEmbeddings(), lambda q, c, h, session: 'respuesta')
    assert TestClient(restarted).post('/api/query', json={'question': 'bomba'}).status_code == 409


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
    monkeypatch.delenv('AVERIA_API_URL', raising=False)
    def reply(url, headers, json, **kwargs):
        assert json['model'] == 'mimo-v2.6-flash'
        return httpx.Response(200, json={'choices': [{'message': {'content': 'OK'}}]}, request=httpx.Request('POST', url))
    monkeypatch.setattr(httpx, 'post', reply)
    assert generate_answer('pregunta', [{'document': 'ejemplo.pdf', 'page': 1, 'text': 'prueba'}]) == 'OK'
