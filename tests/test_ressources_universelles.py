"""Persistent tests for universal resource referential and generic OpenAI-compatible gateway."""
from __future__ import annotations

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

import openai_gateway
import ressources


class _MockGatewayHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        return

    def do_GET(self):
        if self.path == '/api/tags':
            body = json.dumps({'models': [
                {'name': 'qwen3.5:4b'},
                {'name': 'qwen2.5-coder:7b'},
            ]}).encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path == '/v1/models':
            body = json.dumps({'data': [{'id': 'model-b'}, {'id': 'model-a'}, {'id': 'model-a'}]}).encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path == '/v1/limited/models':
            self.send_response(429)
            self.send_header('Retry-After', '37')
            self.send_header('X-RateLimit-Reset', '1798324766')
            self.end_headers()
            return
        self.send_response(404)
        self.end_headers()

    def do_POST(self):
        if self.path == '/api/chat':
            length = int(self.headers.get('Content-Length', '0'))
            req = json.loads(self.rfile.read(length).decode('utf-8'))
            body = json.dumps({
                'model': req['model'],
                'message': {'role': 'assistant', 'content': '{"ok":true}'},
                'prompt_eval_count': 12,
                'eval_count': 4,
            }).encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path == '/v1/chat/completions':
            length = int(self.headers.get('Content-Length', '0'))
            req = json.loads(self.rfile.read(length).decode('utf-8'))
            body = json.dumps({
                'model': req['model'],
                'choices': [{'message': {'content': f"OK:{req['messages'][-1]['content']}"}}],
                'usage': {'prompt_tokens': 12, 'completion_tokens': 4},
            }).encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_response(404)
        self.end_headers()


@pytest.fixture()
def mock_gateway_url():
    server = ThreadingHTTPServer(('127.0.0.1', 0), _MockGatewayHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f'http://127.0.0.1:{port}/v1'
    finally:
        server.shutdown()
        server.server_close()


def test_real_referentiel_passes_extended_verifier_and_synthese():
    data = ressources.referentiel()
    summary = ressources.synthese(data)
    assert summary['total_acces'] >= 39
    assert summary['total_fournisseurs'] >= 33
    assert summary['etats']['raccordee'] >= 5


def test_verifier_accepts_new_interfaces_capacites_and_quota_partage():
    data = {
        'version': 1,
        'fournisseurs': {'acme': {'nom': 'Acme'}},
        'modeles': {'m1': {'fournisseur': 'acme', 'niveau': 2}},
        'agents': {'a1': {'fournisseur': 'acme', 'nom': 'Agent 1'}},
        'acces': [
            {
                'id': 'gw-1', 'agent': 'a1', 'etat': 'raccordable', 'mode': 'local',
                'interface': 'gateway', 'priorite': 2, 'raison': 'test', 'cout': '0',
                'sources': ['https://example.com'], 'verifie': '2026-12-28',
                'capacites': ['lecture', 'cadrage'], 'quota_partage': 'pool-x',
                'modeles': [{'nom': 'm1', 'modele': 'm1'}],
            },
            {
                'id': 'mcp-1', 'agent': 'a1', 'etat': 'etude', 'mode': 'gratuit',
                'interface': 'mcp', 'priorite': 1, 'raison': 'test', 'cout': '0',
                'sources': ['https://example.com'], 'verifie': '2026-12-28',
                'capacites': ['outils', 'lecture'], 'quota_partage': 'pool-x',
                'modeles': [],
            },
        ],
    }
    ressources.verifier(data)
    assert [a['id'] for a in ressources.par_capacite('lecture', data=data)] == ['mcp-1', 'gw-1']
    assert [a['id'] for a in ressources.par_capacite('outils', gratuit_ou_local=True, data=data)] == ['mcp-1']
    assert ressources.groupes_quota(data) == {'pool-x': ['gw-1', 'mcp-1']}


def test_verifier_still_rejects_paid_connected_and_invalid_fields():
    base = {
        'version': 1,
        'fournisseurs': {'acme': {'nom': 'Acme'}},
        'modeles': {'m1': {'fournisseur': 'acme', 'niveau': 1}},
        'agents': {'a1': {'fournisseur': 'acme', 'nom': 'Agent 1'}},
        'acces': [{
            'id': 'bad-paid', 'agent': 'a1', 'etat': 'raccordee', 'mode': 'payant',
            'interface': 'api', 'priorite': 1, 'raison': 'test', 'cout': 'payant',
            'sources': ['https://example.com'], 'verifie': '2026-12-28',
            'adaptateur': 'bad', 'installation': {'source': 'https://example.com'},
            'modeles': [{'nom': 'm1', 'modele': 'm1'}],
        }],
    }
    with pytest.raises(ValueError, match='payant'):
        ressources.verifier(base)

    base['acces'][0]['mode'] = 'gratuit'
    base['acces'][0]['capacites'] = ['inconnue']
    with pytest.raises(ValueError, match='capacités'):
        ressources.verifier(base)


def test_gateway_discovers_models_and_chats_from_new_sheet(mock_gateway_url):
    new_provider_sheet = {
        'id': 'new-local-gw',
        'interface': 'gateway',
        'mode': 'local',
    }
    adapter = openai_gateway.from_sheet(new_provider_sheet, base_url=mock_gateway_url, model='model-a')
    assert adapter.discover_models() == ['model-a', 'model-b']

    reply = adapter.chat('Be concise', 'ping')
    assert reply['text'] == 'OK:ping'
    assert reply['model'] == 'model-a'
    assert reply['usage'] == {'input_tokens': 12, 'output_tokens': 4}


def test_native_ollama_gateway_discovers_and_chat(monkeypatch, mock_gateway_url):
    sheet = {'id': 'ollama', 'interface': 'local', 'mode': 'local'}
    adapter = openai_gateway.from_sheet(sheet, base_url=mock_gateway_url,
                                         model='qwen3.5:4b')
    assert adapter.config.native_ollama is True
    assert adapter.discover_models() == ['qwen2.5-coder:7b', 'qwen3.5:4b']
    reply = adapter.chat('', 'ping', json_object=True)
    assert json.loads(reply['text']) == {'ok': True}
    assert reply['usage'] == {'input_tokens': 12, 'output_tokens': 4}


def test_gateway_safety_guards():
    with pytest.raises(openai_gateway.GatewayError, match='payant'):
        openai_gateway.from_sheet({'id': 'paid', 'interface': 'api', 'mode': 'payant'},
                                  base_url='http://127.0.0.1:8000/v1', model='m')

    with pytest.raises(openai_gateway.GatewayError, match='HTTPS'):
        openai_gateway.validate_base_url('http://api.example.com/v1', allow_remote=True)

    with pytest.raises(openai_gateway.GatewayError, match='allow_remote=False'):
        openai_gateway.validate_base_url('https://openrouter.ai/api/v1', allow_remote=False)

    with pytest.raises(openai_gateway.GatewayError, match='non garanti gratuit'):
        openai_gateway.check_free_model('https://openrouter.ai/api/v1', 'anthropic/claude-opus-4', free_only=True)

    # Free OpenRouter variants are allowed
    openai_gateway.check_free_model('https://openrouter.ai/api/v1', 'openrouter/free', free_only=True)
    openai_gateway.check_free_model('https://openrouter.ai/api/v1', 'qwen/qwen3:free', free_only=True)

    # Secret redaction
    err = openai_gateway.GatewayError('auth', 'Authorization: Bearer SECRET_XYZ_999 failed')
    assert 'SECRET_XYZ_999' not in str(err)


def test_real_referentiel_extended_inventory_and_shared_quotas():
    summary = ressources.synthese()
    assert summary['total_acces'] >= 46
    assert summary['total_fournisseurs'] >= 39
    assert 'anthropic-claude' in summary['quotas_partages']
    assert 'openai-chatgpt' in summary['quotas_partages']
    assert summary['quotas_partages']['anthropic-claude'] == ['claude', 'claude-app']
    assert summary['quotas_partages']['openai-chatgpt'] == ['chatgpt', 'codex']


def test_classify_billing_distinguishes_free_unknown_and_s2_capped():
    assert openai_gateway.classify_billing('http://127.0.0.1:11434/v1', 'qwen3:8b')[0] == 'local_free'
    assert openai_gateway.classify_billing('https://openrouter.ai/api/v1', 'openrouter/free')[0] == 'verified_free'
    assert openai_gateway.classify_billing('https://openrouter.ai/api/v1', 'qwen/qwen3:free')[0] == 'verified_free'
    assert openai_gateway.classify_billing('https://api.example.com/v1', 'm')[0] == 'unknown_risk'
    assert openai_gateway.classify_billing('https://api.example.com/v1', 'm', sheet_mode='payant')[0] == 'refused_paid'
    assert openai_gateway.classify_billing(
        'https://api.example.com/v1', 'm', sheet_mode='payant', spend_cap_eur=5.0
    )[0] == 'capped_authorized'

    with pytest.raises(openai_gateway.GatewayError, match='gratuit strict'):
        openai_gateway.check_free_model('https://api.example.com/v1', 'some-model', free_only=True)


def test_gateway_bridge_blocks_unknown_and_unapproved_spend_before_any_call():
    import gateway_agent_bridge

    unknown = openai_gateway.OpenAICompatibleAdapter(
        openai_gateway.GatewayConfig(
            id='unknown', base_url='https://api.example.com/v1',
            model='model-a', allow_remote=True,
        )
    )
    agent = gateway_agent_bridge.GatewayPoolAgent(
        unknown, label='Unknown', level=1,
    )
    with pytest.raises(openai_gateway.GatewayError, match='facturation'):
        agent.run('hello', mode='read')

    capped = openai_gateway.OpenAICompatibleAdapter(
        openai_gateway.GatewayConfig(
            id='capped', base_url='https://api.example.com/v1',
            model='model-a', allow_remote=True,
        )
    )
    blocked = gateway_agent_bridge.GatewayPoolAgent(
        capped, label='Capped', level=1, sheet_mode='payant',
        spend_cap_eur=1.0, authorized_spend=False,
    )
    assert blocked.status().state == 'unavailable'
    with pytest.raises(openai_gateway.GatewayError, match='plafond'):
        blocked.run('hello', mode='read')


def test_discover_and_deduplicate_removes_shared_endpoint_duplicates(mock_gateway_url):
    a1 = openai_gateway.OpenAICompatibleAdapter(
        openai_gateway.GatewayConfig(id='gw-primary', base_url=mock_gateway_url, model='model-a')
    )
    a2 = openai_gateway.OpenAICompatibleAdapter(
        openai_gateway.GatewayConfig(id='gw-alias', base_url=mock_gateway_url, model='model-a')
    )
    res = openai_gateway.discover_and_deduplicate([a1, a2])
    assert len(res['models']) == 2
    assert len(res['duplicates']) == 2
    assert all(d['kept'] == 'gw-primary' for d in res['duplicates'])
    assert res['errors'] == {}


def test_gateway_keeps_retry_and_reset_deadlines(mock_gateway_url):
    adapter = openai_gateway.OpenAICompatibleAdapter(
        openai_gateway.GatewayConfig(id='limited', base_url=mock_gateway_url + '/limited', model='model-a')
    )
    before = time.time()
    with pytest.raises(openai_gateway.GatewayError) as raised:
        adapter.discover_models()
    assert raised.value.kind == 'quota'
    assert raised.value.retry_at is not None and raised.value.retry_at >= before + 36
    assert raised.value.reset_at == 1798324766


def test_releve_tracks_first_offers_as_new(tmp_path):
    releve = ressources.Releve(tmp_path / 'offers.json')
    releve.noter('gateway', ['model-a', 'model-b'])
    first = releve.lire()['gateway']
    assert first['nouveaux'] == ['model-a', 'model-b']
    releve.noter('gateway', ['model-b'])
    second = releve.lire()['gateway']
    assert second['nouveaux'] == []


def test_gateway_pool_agent_bridge_contract(mock_gateway_url):
    import gateway_agent_bridge

    adapter = openai_gateway.OpenAICompatibleAdapter(
        openai_gateway.GatewayConfig(id='local-gw', base_url=mock_gateway_url, model='model-a')
    )
    agent = gateway_agent_bridge.GatewayPoolAgent(adapter, label='Local GW', level=0)
    st = agent.status()
    assert st.ready is True
    assert agent.local is True
    assert agent.can_write is False

    text, structured, cost, usage = agent.run('hello', mode='read')
    assert text == 'OK:hello'
    assert structured is None
    assert cost == 0.0
    assert usage['model'] == 'model-a'

    with pytest.raises(openai_gateway.GatewayError, match='lecture seule'):
        agent.run('modify file', mode='write')


def test_attach_gateways_deduplicates_and_registers_only_free_models(mock_gateway_url, tmp_path):
    import gateway_agent_bridge
    from agents import AgentPool

    first = openai_gateway.OpenAICompatibleAdapter(
        openai_gateway.GatewayConfig(id='gw-primary', base_url=mock_gateway_url, model='model-a')
    )
    second = openai_gateway.OpenAICompatibleAdapter(
        openai_gateway.GatewayConfig(id='gw-alias', base_url=mock_gateway_url, model='model-a')
    )
    pool = AgentPool(tmp_path / 'agents.json', agents=[])
    attached = gateway_agent_bridge.attach_gateways(
        pool, [first, second],
        labels={'gw-primary': 'Local gateway'},
        levels={'gw-primary': 1},
    )
    assert len(attached) == 2
    assert pool.agents['gw-primary'].status().ready
    assert pool.agents['gw-primary/model-b'].status().ready
    assert pool.settings()['enabled']['gw-primary'] is True
    assert pool.settings()['enabled']['gw-primary/model-b'] is True
    assert pool.status('gw-primary').ready
    assert pool.status('gw-primary').ready
