import json
import socket
import urllib.error

import pytest

from ai_provider import OpenAICompatibleProvider, ProviderError, provider_from_env
from coordinator import Store
from framing import analyze


class _Answer:
    def __init__(self, body):
        self.body = body

    def read(self, n=-1):
        return self.body if n == -1 else self.body[:n]

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def _envelope(content):
    return json.dumps({'choices': [{'message': {'content': content}}]}).encode()


def _provider(opener, **kw):
    kw.setdefault('model', 'test-model')
    kw.setdefault('base_url', 'http://127.0.0.1:11434/v1')
    return OpenAICompatibleProvider(opener=opener, **kw)


def test_successful_call_returns_json_and_sends_bounded_request():
    seen = {}

    def opener(request, timeout=None):
        seen['request'], seen['timeout'] = request, timeout
        return _Answer(_envelope('{"a": 1}'))

    provider = _provider(opener, api_key='sk-secret', timeout_s=5,
                         max_output_tokens=123)
    assert json.loads(provider('rules', '{"x": 1}')) == {'a': 1}
    assert seen['timeout'] == 5
    assert seen['request'].get_header('Authorization') == 'Bearer sk-secret'
    assert 'sk-secret' not in repr(provider)
    body = json.loads(seen['request'].data)
    assert body['stream'] is False
    assert body['max_tokens'] == 123
    assert body['response_format'] == {'type': 'json_object'}
    assert body['messages'][0]['role'] == 'system'


def test_native_ollama_request_disables_reasoning_and_records_usage(monkeypatch):
    import ai_provider
    monkeypatch.setattr(ai_provider.os, 'cpu_count', lambda: 8)
    seen = {}

    def opener(request, timeout=None):
        seen['request'], seen['timeout'] = request, timeout
        return _Answer(json.dumps({
            'model': 'qwen3.5:4b',
            'message': {'role': 'assistant', 'content': '{"ok": true}'},
            'prompt_eval_count': 34,
            'eval_count': 6,
        }).encode())

    provider = OpenAICompatibleProvider(
        opener=opener, model='qwen3.5:4b', base_url='http://127.0.0.1:11434/v1',
        timeout_s=5, num_ctx=4096, num_predict=128, num_thread=8,
        reasoning_effort='none', think=False, native_ollama=True)
    assert json.loads(provider('Réponds en JSON.', 'ping')) == {'ok': True}
    body = json.loads(seen['request'].data)
    assert seen['request'].full_url.endswith('/api/chat')
    assert body['think'] is False
    assert body['options']['num_ctx'] == 4096
    assert body['options']['num_predict'] == 128
    assert body['options']['num_thread'] == 8
    assert provider.last_usage['input_tokens'] == 34
    assert provider.last_usage['output_tokens'] == 6


def test_native_ollama_thread_limit_respects_small_hosts(monkeypatch):
    import ai_provider
    monkeypatch.setattr(ai_provider.os, 'cpu_count', lambda: 2)
    with pytest.raises(ValueError, match='num_thread'):
        OpenAICompatibleProvider(model='qwen3.5:4b', base_url='http://127.0.0.1:11434/v1',
                                 native_ollama=True, num_thread=8)
    provider = OpenAICompatibleProvider(model='qwen3.5:4b', base_url='http://127.0.0.1:11434/v1',
                                        native_ollama=True, num_thread=2)
    assert provider.num_thread == 2


def test_no_authorization_header_without_key():
    def opener(request, timeout=None):
        assert request.get_header('Authorization') is None
        return _Answer(_envelope('{}'))

    _provider(opener, api_key='')('rules', 'data')


def test_timeout_is_reported_once_without_retry():
    calls = []

    def opener(request, timeout=None):
        calls.append(1)
        raise socket.timeout('slow')

    with pytest.raises(ProviderError, match='timed out'):
        _provider(opener)('rules', 'data')
    assert len(calls) == 1


def test_http_error_hides_secret_and_body():
    def opener(request, timeout=None):
        raise urllib.error.HTTPError(
            'http://provider', 429, 'quota',
            {'Retry-After': '30', 'X-RateLimit-Reset': '1798324766'}, None)

    with pytest.raises(ProviderError) as exc:
        _provider(opener, api_key='sk-secret')('rules', 'data')
    assert '429' in str(exc.value)
    assert 'sk-secret' not in str(exc.value)
    assert exc.value.retry_after == '30'
    assert exc.value.reset_at == '1798324766'


def test_unreachable_provider():
    def opener(request, timeout=None):
        raise urllib.error.URLError('refused')

    with pytest.raises(ProviderError, match='unreachable'):
        _provider(opener)('rules', 'data')


@pytest.mark.parametrize('raw', [b'not json', b'{}', b'{"choices": []}',
                                 b'{"choices": [{"message": {}}]}'])
def test_invalid_envelope_rejected(raw):
    with pytest.raises(ProviderError):
        _provider(lambda request, timeout=None: _Answer(raw))('rules', 'data')


@pytest.mark.parametrize('content', ['not json', '[1, 2]', '"text"'])
def test_non_object_content_rejected(content):
    with pytest.raises(ProviderError):
        _provider(lambda request, timeout=None: _Answer(_envelope(content)))('rules', 'data')


def test_oversized_content_rejected():
    provider = _provider(lambda request, timeout=None: _Answer(_envelope('x' * 11)),
                         max_response_chars=10)
    with pytest.raises(ProviderError, match='too large'):
        provider('rules', 'data')


def test_model_is_required(monkeypatch):
    monkeypatch.delenv('AI_COORDINATOR_MODEL', raising=False)
    with pytest.raises(ValueError, match='MODEL'):
        OpenAICompatibleProvider()


@pytest.mark.parametrize('url', ['ftp://provider', 'http://user:pass@provider'])
def test_unsafe_base_url_rejected(url):
    with pytest.raises(ValueError):
        _provider(lambda request, timeout=None: _Answer(_envelope('{}')), base_url=url)


def test_interruption_propagates_without_retry():
    calls = []

    def opener(request, timeout=None):
        calls.append(1)
        raise KeyboardInterrupt()

    with pytest.raises(KeyboardInterrupt):
        _provider(opener)('rules', 'data')
    assert len(calls) == 1


def test_provider_from_environment(monkeypatch):
    monkeypatch.setenv('AI_COORDINATOR_BASE_URL', 'http://127.0.0.1:11434/v1')
    monkeypatch.setenv('AI_COORDINATOR_MODEL', 'qwen3:1.7b')
    monkeypatch.setenv('AI_COORDINATOR_API_KEY', 'sk-secret')
    provider = provider_from_env()
    assert provider.model == 'qwen3:1.7b'
    assert 'sk-secret' not in repr(provider)


def test_adapter_plugs_into_framing(tmp_path):
    store = Store(tmp_path / 'state.db')
    project = store.add_project('A', 'owner/a')
    payload = {field: [] for field in Store.FRAMING_FIELDS}
    payload['objective'] = 'Clarify the request'

    def opener(request, timeout=None):
        return _Answer(_envelope(json.dumps(payload)))

    key = analyze(store, project, 'Improve it', {'spec@abc': 'Existing scope'},
                  [], _provider(opener))
    assert store.framings(project)[0]['id'] == key
    assert store.missions(project) == []


@pytest.mark.parametrize('kw', [
    {'timeout_s': 0}, {'timeout_s': 301}, {'timeout_s': float('nan')},
    {'max_output_tokens': 0}, {'max_output_tokens': 16001},
    {'max_output_tokens': 1.5}, {'max_response_chars': 24001},
    {'max_response_chars': 0}, {'timeout_s': True},
])
def test_direct_configuration_bounds(kw):
    with pytest.raises(ValueError):
        _provider(None, **kw)


@pytest.mark.parametrize('url', [
    'http://remote.example/v1', 'https://remote.example/v1?key=secret',
    'https://remote.example/v1#fragment',
])
def test_remote_transport_and_url_restrictions(url):
    with pytest.raises(ValueError):
        _provider(None, base_url=url)


def test_default_opener_refuses_redirects():
    from ai_provider import _NoRedirect
    assert _NoRedirect().redirect_request(None, None, 302, '', {}, 'https://other.example') is None


def test_adaptive_num_ctx_and_ollama_ps():
    seen = {}

    def opener(request, timeout=None):
        if request.full_url.endswith('/api/ps'):
            return _Answer(json.dumps({
                'models': [{'name': 'qwen2.5-coder:7b', 'size': 5000, 'size_vram': 4500}]
            }).encode())
        seen['body'] = json.loads(request.data)
        return _Answer(json.dumps({
            'model': 'qwen2.5-coder:7b',
            'message': {'role': 'assistant', 'content': '{"ok": true}'},
        }).encode())

    provider = OpenAICompatibleProvider(
        opener=opener, model='qwen2.5-coder:7b', base_url=OpenAICompatibleProvider.__init__.__defaults__[0] or 'http://' + 'localhost:11434/v1',
        num_predict=512, native_ollama=True)
    large_data = 'x' * 12000  # ~4000 tokens -> doit monter automatiquement a 8192
    assert json.loads(provider('Reponds en JSON.', large_data)) == {'ok': True}
    assert seen['body']['options']['num_ctx'] == 8192
    assert provider.last_usage['num_ctx'] == 8192

    ps = provider.ollama_ps()
    assert ps['available'] is True
    assert ps['vram_spillover'] is True


def test_adaptive_num_ctx_and_ollama_ps():
    seen = {}

    def opener(request, timeout=None):
        if request.full_url.endswith('/api/ps'):
            return _Answer(json.dumps({
                'models': [{'name': 'qwen2.5-coder:7b', 'size': 5000, 'size_vram': 4500}]
            }).encode())
        seen['body'] = json.loads(request.data)
        return _Answer(json.dumps({
            'model': 'qwen2.5-coder:7b',
            'message': {'role': 'assistant', 'content': '{"ok": true}'},
        }).encode())

    provider = OpenAICompatibleProvider(
        opener=opener, model='qwen2.5-coder:7b', base_url=OpenAICompatibleProvider.__init__.__defaults__[0] or 'http://' + 'localhost:11434/v1',
        num_predict=512, native_ollama=True)
    large_data = 'x' * 12000
    assert json.loads(provider('Reponds en JSON.', large_data)) == {'ok': True}
    assert seen['body']['options']['num_ctx'] == 8192
    assert provider.last_usage['num_ctx'] == 8192

    ps = provider.ollama_ps()
    assert ps['available'] is True
    assert ps['vram_spillover'] is True
