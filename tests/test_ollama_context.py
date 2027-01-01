"""Targeted tests for adaptive Ollama context sizing, chunking, consolidation, and recovery."""
from __future__ import annotations

import io
import json
import urllib.error

import pytest

import agents
import ai_provider
import mxc
from agents import READ, WRITE, AgentError, AgentPool, OllamaAgent
from coordinator import Store
from framing import analyze
from framing_sources import selectionner_sources, utile_a


class _Answer:
    def __init__(self, body: bytes):
        self.body = body

    def read(self, n=-1):
        return self.body if n == -1 else self.body[:n]

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def _http_error(code: int, body: bytes, headers=None):
    return urllib.error.HTTPError(
        'http://127.0.0.1:11434/api/chat', code, 'bad request',
        headers or {}, io.BytesIO(body))


def _framing_response(**overrides):
    data = {field: [] for field in Store.FRAMING_FIELDS}
    data['objective'] = 'Synthèse valide'
    data.update(overrides)
    return json.dumps(data, ensure_ascii=False)


def test_hardware_model_context_caps_for_rtx4060_8gb():
    hw = {'cpu_threads': 8, 'ram_gb': 16.0, 'gpu_vram_gb': 8.0}
    p_9b = OllamaAgent._context_plan('qwen3.5:9b', hw, READ, prompt_tokens=1000)
    p_8b = OllamaAgent._context_plan('qwen3:8b', hw, READ, prompt_tokens=1000)
    p_7b = OllamaAgent._context_plan('qwen2.5-coder:7b', hw, READ, prompt_tokens=1000)
    p_4b = OllamaAgent._context_plan('qwen3.5:4b', hw, READ, prompt_tokens=1000)

    assert p_9b['max_num_ctx'] == 16384
    assert OllamaAgent._context_plan('qwen3.5:9b', hw, READ, prompt_tokens=12000)['num_ctx'] == 16384
    assert p_8b['max_num_ctx'] <= 6144
    assert p_7b['max_num_ctx'] <= 8192
    assert p_4b['max_num_ctx'] <= 12288
    for plan in (p_9b, p_8b, p_7b, p_4b):
        assert plan['num_predict'] < plan['num_ctx']
        assert plan['max_input_tokens'] >= 512
        assert plan['num_ctx'] <= plan['max_num_ctx']

    # High prompt forces adaptive step-up within cap, never beyond.
    up_7b = OllamaAgent._context_plan('qwen2.5-coder:7b', hw, READ, prompt_tokens=5000)
    assert up_7b['num_ctx'] == 8192
    # Low free VRAM reduces ceiling defensively.
    tight_hw = {**hw, 'gpu_vram_free_gb': 0.5}
    tight = OllamaAgent._context_plan('qwen3:8b', tight_hw, READ, prompt_tokens=3000)
    assert tight['max_num_ctx'] == 4096
    # Write mode still reserves input space.
    w_plan = OllamaAgent._context_plan('qwen3:8b', hw, WRITE, prompt_tokens=1000)
    assert w_plan['num_predict'] + w_plan['max_input_tokens'] < w_plan['num_ctx']


def test_ollama_http_400_context_overflow_classified_without_leaking_body():
    secret = 'sk-should-never-leak'

    def opener(request, timeout=None):
        raise _http_error(
            400,
            json.dumps({'error': f'prompt exceeds the available context size {secret}'}).encode(),
        )

    provider = ai_provider.OpenAICompatibleProvider(
        opener=opener, model='qwen3:8b', base_url='http://127.0.0.1:11434/v1',
        native_ollama=True, num_ctx=4096, num_predict=512)
    with pytest.raises(ai_provider.ProviderError) as caught:
        provider('Réponds en JSON.', 'data')
    assert caught.value.context_limit is True
    assert caught.value.status_code == 400
    assert 'context length exceeded' in str(caught.value)
    assert secret not in str(caught.value)


def test_ollama_records_local_usage_metrics():
    def opener(request, timeout=None):
        return _Answer(json.dumps({
            'model': 'qwen3.5:4b',
            'message': {'role': 'assistant', 'content': '{"ok": true}'},
            'prompt_eval_count': 420,
            'eval_count': 88,
            'total_duration': 1_500_000_000,
            'load_duration': 200_000_000,
            'prompt_eval_duration': 500_000_000,
            'eval_duration': 700_000_000,
            'done_reason': 'length',
        }).encode())

    provider = ai_provider.OpenAICompatibleProvider(
        opener=opener, model='qwen3.5:4b', base_url='http://127.0.0.1:11434/v1',
        native_ollama=True, num_ctx=6144, num_predict=512)
    assert json.loads(provider('Réponds en JSON.', 'ping')) == {'ok': True}
    u = provider.last_usage
    assert u['input_tokens'] == 420
    assert u['output_tokens'] == 88
    assert u['num_ctx'] == 6144
    assert u['num_predict'] == 512
    assert u['prompt_tokens_estimated'] > 0
    assert u['prompt_eval_duration_ms'] == 500.0
    assert u['eval_duration_ms'] == 700.0
    assert u['done_reason'] == 'length'
    assert u['truncated'] is True


def test_ollama_skips_duplicate_bounded_context_on_framing_prompt(monkeypatch, tmp_path):
    (tmp_path / 'AGENTS.md').write_text('Règle projet ' * 200, encoding='utf-8')
    seen_prompts = []

    class FakeProvider:
        def __init__(self, **kw):
            self.last_usage = {'model': kw['model'], 'input_tokens': 10, 'output_tokens': 5}

        def __call__(self, rules, data):
            seen_prompts.append(data)
            return '{"ok": true}'

        def structured(self, rules, data, schema):
            seen_prompts.append(data)
            return '{"ok": true}'

    monkeypatch.setattr(ai_provider, 'OpenAICompatibleProvider', FakeProvider)
    agent = OllamaAgent('qwen3:8b')
    monkeypatch.setattr(agent, '_hardware_profile', lambda: {'cpu_threads': 8, 'ram_gb': 16.0, 'gpu_vram_gb': 8.0})
    prompt = 'Règles\n\n--- DONNÉES ---\n{"idea": "test"}'
    agent._run(prompt, str(tmp_path), READ, None, 10, None)
    assert seen_prompts == [prompt]


def test_ollama_write_with_brief_gets_actual_named_source_once(monkeypatch, tmp_path):
    agent = OllamaAgent('qwen2.5-coder:7b')
    monkeypatch.setattr(mxc, 'enabled', lambda: False)
    monkeypatch.setattr(agent, '_hardware_profile', lambda: {'cpu_threads': 8, 'ram_gb': 16.0, 'gpu_vram_gb': 8.0})
    content = 'def add(a,b):\n    return a-b\n'
    (tmp_path / 'calc.py').write_text(content, encoding='utf-8')
    prompts = []
    class Provider:
        last_usage = {'model': agent.model, 'input_tokens': 100, 'output_tokens': 5}
        def __call__(self, _rules, prompt):
            prompts.append(prompt)
            return '{}'
    monkeypatch.setattr(ai_provider, 'OpenAICompatibleProvider', lambda **kw: Provider())
    brief = 'Corrige calc.py.\n\n--- DONNÉES ---\n' + json.dumps({'lot': 'Corriger calc.py'})
    agent._run(brief, str(tmp_path), WRITE, None, 10, None)
    assert content in prompts[0]
    embedded = brief + '\n' + json.dumps({'calc.py':content}, ensure_ascii=False)
    agent._run(embedded, str(tmp_path), WRITE, None, 10, None)
    assert prompts[1] == embedded
    assert agent.key == 'ollama/qwen2.5-coder:7b'
    assert agent.levels() == [agents.STANDARD]


def test_ollama_retries_with_higher_num_ctx_then_raises_context_limit_without_blacklisting(monkeypatch, tmp_path):
    calls = []

    class GrowingProvider:
        def __init__(self, **kw):
            self.num_ctx = kw['num_ctx']
            self.last_usage = {'model': kw['model'], 'input_tokens': 500, 'output_tokens': 50}

        def __call__(self, rules, data):
            calls.append(self.num_ctx)
            if len(calls) == 1:
                raise ai_provider.ProviderError(
                    'AI provider refused the request (HTTP 400): context length exceeded',
                    status_code=400, context_limit=True)
            return '{"ok": true}'

        def structured(self, rules, data, schema):
            return self(rules, data)

    monkeypatch.setattr(ai_provider, 'OpenAICompatibleProvider', GrowingProvider)
    agent = OllamaAgent('qwen3:8b')
    monkeypatch.setattr(agent, '_hardware_profile', lambda: {'cpu_threads': 8, 'ram_gb': 16.0, 'gpu_vram_gb': 8.0})
    text, _, cost, usage = agent._run('rules\n\n--- DONNÉES ---\n{}', '.', READ, None, 10, None)
    assert json.loads(text) == {'ok': True}
    assert cost == 0.0
    assert calls == [4096, 6144]
    assert usage['recovery'] == 'num_ctx_up'
    assert usage['attempts'] == 2
    assert usage['num_ctx_initial'] == 4096
    assert usage['num_ctx'] == 6144

    # Context limit is NOT cached as unavailable in AgentPool.
    pool = AgentPool(tmp_path / 'agents.json', [agent])
    monkeypatch.setattr(agent, 'status', lambda: agents.AgentStatus('ready', 'prêt'))
    pool.report_failure(agent.id, AgentError('context_limit', 'trop grand'))
    assert pool.status(agent.id).ready is True


def test_ollama_mxc_context_limit_retries_and_stays_loopback(monkeypatch):
    monkeypatch.setattr(mxc, 'enabled', lambda: True)
    agent = OllamaAgent('qwen3:8b')
    monkeypatch.setattr(agent, '_hardware_profile', lambda: {'cpu_threads': 8, 'ram_gb': 16.0, 'gpu_vram_gb': 8.0})
    ctxs = []

    def process(argv, **options):
        sent = json.loads(options['stdin'])
        ctxs.append(sent['num_ctx'])
        assert 'http://ollama.local:443/api/chat' in argv[-1]
        if len(ctxs) == 1:
            return 0, json.dumps({
                'ok': False, 'status': 400,
                'error': 'HTTP 400:prompt exceeds the available context size',
            }), ''
        return 0, json.dumps({
            'ok': True, 'text': '{"ok": true}', 'model': 'qwen3:8b',
            'usage': {'input_tokens': 300, 'output_tokens': 20},
        }), ''

    monkeypatch.setattr(agent, '_process', process)
    text, _, cost, usage = agent._run('rules\n\n--- DONNÉES ---\n{}', '.', READ, None, 10, None)
    assert json.loads(text) == {'ok': True}
    assert cost == 0.0
    assert ctxs == [4096, 6144]
    assert usage['mxc'] is True
    assert usage['recovery'] == 'num_ctx_up'
    assert agent.hosts == ('ollama.local',)
    assert agent.routes['ollama.local'] == ('127.0.0.1', 11434)


def test_selectionner_sources_prioritizes_relevance_and_reports_omissions():
    sources = {
        'rev:AGENTS.md': 'Règle sécurité obligatoire. ' * 20,
        'rev:docs/AUTRE.md': 'Texte sans rapport sur les icônes. ' * 120,
        'rev:ai_provider.py': 'def ollama_complete(): num_ctx context limit. ' * 20,
    }
    kept, omitted = selectionner_sources('Corrige le contexte Ollama dans ai_provider.py', sources, max_chars=1400)
    assert 'rev:ai_provider.py' in kept
    assert 'rev:AGENTS.md' in kept
    assert omitted  # nothing dropped silently
    compact = utile_a('num_ctx', '# A\n' + 'x ' * 300 + '\n# B\nnum_ctx important\n' + 'y ' * 300,
                      texte_entier=200, part_utile=400, max_titres=100)
    assert 'num_ctx' in compact
    assert len(compact) <= 750


def test_analyze_chunks_consolidates_and_preserves_free_policy(tmp_path):
    store = Store(tmp_path / 'state.db')
    pid = store.add_project('AIC', 'owner/aic')
    calls = []

    class LocalProvider:
        subscription = False
        context_budget = {'max_input_chars': 2200}

        def structured(self, rules, data, schema):
            calls.append((rules, json.loads(data), schema))
            if 'chunk' in json.loads(data):
                chunk_sources = json.loads(data)['sources']
                s_id = next(iter(chunk_sources))
                return json.dumps({
                    'sources': [s_id],  # only verified notes can be consolidated
                    'requirements': [f'Exigence issue de {s_id}'],
                    'assumptions': ['Hypothèse vérifiée'],
                    'exclusions': [],
                    'risks': ['Risque contexte local'],
                    'dependencies': [],
                    'questions': [],
                    'missing_sources': [],
                }, ensure_ascii=False)
            idx = json.loads(data)['sources_index']
            return _framing_response(
                sources=list(idx),
                requirements=json.loads(data)['extracted']['requirements'],
                assumptions=json.loads(data)['extracted']['assumptions'],
                risks=json.loads(data)['extracted']['risks'],
            )

    sources = {
        'rev:AGENTS.md': 'Règle confidentialité locale.\n' * 60,
        'rev:TASKS.md': 'Exigence contexte Ollama adaptatif.\n' * 60,
        'rev:docs/ROADMAP.md': 'Politique de gratuité stricte.\n' * 60,
    }
    fid = analyze(store, pid, 'Rendre Ollama compatible cadrage (uniquement gratuit)', sources, [], LocalProvider())
    row = store.framings(pid)[0]
    assert row['id'] == fid
    assert len(calls) >= 3  # >=2 chunk calls + 1 consolidation call
    assert set(row['payload']['sources']).issubset(set(sources))
    assert any('lots bornés' in a for a in row['payload']['assumptions'])
    assert store.missions(pid) == []


def test_analyze_deterministic_fallback_when_synthesis_overflows(tmp_path):
    store = Store(tmp_path / 'state.db')
    pid = store.add_project('AIC', 'owner/aic')

    class OverflowAtSynth:
        subscription = False
        context_budget = {'max_input_chars': 1800}

        def structured(self, rules, data, schema):
            parsed = json.loads(data)
            if 'chunk' in parsed:
                s_id = next(iter(parsed['sources']))
                return json.dumps({
                    'sources': [s_id],
                    'requirements': [f'Préserver MXC ({s_id})'],
                    'assumptions': [], 'exclusions': [], 'risks': [],
                    'dependencies': [], 'questions': [], 'missing_sources': [],
                }, ensure_ascii=False)
            raise AgentError('context_limit', 'synthèse trop volumineuse')

    sources = {'rev:a.md': 'ligne A\n' * 150, 'rev:b.md': 'ligne B\n' * 150}
    analyze(store, pid, 'Test fallback', sources, [], OverflowAtSynth())
    payload = store.framings(pid)[0]['payload']
    assert payload['requirements']
    assert any('déterministe' in a for a in payload['assumptions'])
    assert set(payload['sources']).issubset(set(sources))


def test_classer_splits_large_batch_for_local_agent(tmp_path, monkeypatch):
    import reflection

    class LocalBatchAgent(agents.Agent):
        id, label = 'ollama', 'Ollama simulé'
        local = True
        subscription = False
        can_write = False
        models = (agents.Model('qwen3:8b', agents.STANDARD, '', '', '', ''),)

        def __init__(self):
            self.calls = []

        def status(self):
            return agents.AgentStatus('ready', 'ok')

        def context_budget(self, mode=READ):
            return {'max_input_chars': 900, 'num_ctx': 4096, 'num_predict': 1024}

        def _run(self, prompt, cwd, mode, schema, timeout, cancel):
            self.calls.append(1)
            data = json.loads(prompt.rsplit('--- DONNÉES ---\n', 1)[1])
            lines = [ln for ln in data['enonces'].splitlines() if ln.strip()]
            payload = {
                'elements': [{'ref': f'@x{len(self.calls)}_{i}', 'phase': 'exigences', 'texte': ln, 'ids': ln.split()[0]}
                             for i, ln in enumerate(lines, 1)],
                'rattachees': [], 'exclues': [], 'contradictions': [],
            }
            return json.dumps(payload, ensure_ascii=False), payload, 0.0, {'model': 'qwen3:8b'}

    agent = LocalBatchAgent()
    pool = AgentPool(tmp_path / 'agents.json', [agent])
    pool.set_enabled('ollama', True)
    pool.set_coordinator('ollama')
    schema = {
        'type': 'object', 'additionalProperties': False,
        'required': ['elements', 'rattachees', 'exclues', 'contradictions'],
        'properties': {k: {'type': 'array'} for k in ('elements', 'rattachees', 'exclues', 'contradictions')},
    }
    enonces = '\n'.join(f'R{i} Exigence numéro {i} avec texte suffisant pour dépasser le lot.' for i in range(1, 30))
    demander = reflection.classer(pool, gratuit='exigence')
    out = demander('Classe les énoncés.', json.dumps({'enonces': enonces}, ensure_ascii=False), schema, False)
    assert len(agent.calls) > 1
    assert len(out['elements']) == 29


@pytest.mark.parametrize('reactive', [False, True])
def test_classer_split_keeps_sections_and_independent_local_references(tmp_path, monkeypatch, reactive):
    import re
    import exigences
    import reflection

    class BatchAgent(agents.Agent):
        id, label = 'ollama', 'Ollama simulé'
        local = True
        subscription = False
        can_write = False
        models = (agents.Model('qwen3:8b', agents.STANDARD, '', '', '', ''),)

        def __init__(self):
            self.groups = []

        def status(self):
            return agents.AgentStatus('ready', 'ok')

        def context_budget(self, mode=READ):
            return {'max_input_chars': 100000 if reactive else 900, 'num_ctx': 4096, 'num_predict': 1024}

        def _run(self, prompt, cwd, mode, schema, timeout, cancel):
            data = json.loads(prompt.rsplit('--- DONNÉES ---\n', 1)[1])
            rows = re.findall(r'(?m)^R(\d+) ', data['enonces'])
            if reactive and len(rows) > 3:
                raise AgentError('context_limit', 'Réduire le lot')
            self.groups.append((rows, data['enonces']))
            payload = {'elements': [{'ref': '@x1', 'phase': 'exigences', 'texte': 'Groupe classé', 'ids': 'R' + rows[0]}],
                       'rattachees': [{'cible': '@x1', 'ids': ', '.join('R' + i for i in rows[1:])}],
                       'exclues': [], 'contradictions': []}
            return json.dumps(payload, ensure_ascii=False), payload, 0.0, {'model': 'qwen3:8b'}

    agent = BatchAgent()
    pool = AgentPool(tmp_path / 'agents.json', [agent])
    pool.set_enabled('ollama', True)
    pool.set_coordinator('ollama')
    elements = [{'cle': f'e{i}', 'source': 'A.md', 'ligne': i, 'section': 'Contrats',
                 'phase': 'exigences', 'texte': ('Règle ' + str(i) + ' ' + 'x'*120
                                              + ('\nR99 ligne du code' if i == 3 else ''))}
                for i in range(1, 13)]
    result = exigences.lire(elements, [], reflection.classer(pool, gratuit='exigence'))
    assert len(agent.groups) > 1
    assert all(rows and sent.startswith('== A.md > Contrats\n') for rows, sent in agent.groups)
    assert [i for rows, _ in agent.groups for i in rows] == [str(i) for i in range(1, 13)]
    assert sum('R99 ligne du code' in sent for _, sent in agent.groups) == 1
    assert any('R3 Règle 3' in sent and 'R99 ligne du code' in sent for _, sent in agent.groups)
    targets = []
    for rows, _ in agent.groups:
        refs = {result['registre']['e' + i]['cible'] for i in rows}
        assert len(refs) == 1
        targets.extend(refs)
    assert len(set(targets)) == len(targets)


def test_classer_split_cannot_hide_missing_leaf_fields(tmp_path, monkeypatch):
    from types import SimpleNamespace
    import exigences
    import reflection

    class BatchAgent(agents.Agent):
        id, label = 'ollama', 'Ollama simulé'
        local = True
        subscription = False
        can_write = False
        models = (agents.Model('qwen3:8b', agents.STANDARD, '', '', '', ''),)

        def status(self):
            return agents.AgentStatus('ready', 'ok')

        def context_budget(self, mode=READ):
            return {'max_input_chars': 900, 'num_ctx': 4096, 'num_predict': 1024}

    agent = BatchAgent()
    pool = AgentPool(tmp_path / 'agents.json', [agent])
    pool.set_enabled('ollama', True)
    pool.set_coordinator('ollama')
    calls = []

    def provider(selected, gratuit, prompt, **kwargs):
        calls.append(prompt)
        payload = {'elements': [], 'rattachees': [], 'exclues': [], 'contradictions': []}
        if len(calls) == 2:
            payload.pop('contradictions')
        return SimpleNamespace(data=payload)

    monkeypatch.setattr(reflection, 'appel_autorise', provider)
    data = json.dumps({'enonces': '\n'.join(f'R{i} ' + 'x'*140 for i in range(1, 13))})
    with pytest.raises(AgentError, match='Réponse incomplète'):
        reflection.classer(pool, gratuit='exigence')('Règles', data, exigences.SCHEMA, False)
    assert len(calls) == 2


@pytest.mark.parametrize('reactive', [False, True])
def test_classer_reopens_only_unfinished_subbatches(tmp_path, reactive):
    import inspect
    import re
    import exigences
    import reflection

    class BatchAgent(agents.Agent):
        id, label = 'ollama', 'Ollama simulé'
        local = True
        subscription = False
        can_write = False
        models = (agents.Model('qwen3:8b', agents.STANDARD, '', '', '', ''),)

        def __init__(self):
            self.successes, self.rejections, self.calls = [], [], []
            self.interrupt = True

        def status(self):
            return agents.AgentStatus('ready', 'ok')

        def context_budget(self, mode=READ):
            return {'max_input_chars': 100000 if reactive else 900, 'num_ctx': 4096, 'num_predict': 1024}

        def _run(self, prompt, cwd, mode, schema, timeout, cancel):
            data = json.loads(prompt.rsplit('--- DONNÉES ---\n', 1)[1])
            rows = tuple(re.findall(r'(?m)^R(\d+) ', data['enonces']))
            self.calls.append(rows)
            if reactive and len(rows) > 3:
                self.rejections.append(rows)
                raise AgentError('context_limit', 'Réduire le lot')
            if self.interrupt and self.successes:
                raise AgentError('cancelled', 'Interruption simulée')
            self.successes.append(rows)
            payload = {'elements': [{'ref': '@x1', 'phase': 'exigences', 'texte': 'Groupe classé',
                                     'ids': ', '.join('R' + i for i in rows)}],
                       'rattachees': [], 'exclues': [], 'contradictions': []}
            return json.dumps(payload, ensure_ascii=False), payload, 0.0, {'model': 'qwen3:8b'}

    agent = BatchAgent()
    pool = AgentPool(tmp_path / 'agents.json', [agent])
    pool.set_enabled('ollama', True)
    pool.set_coordinator('ollama')
    path = tmp_path / 'lecture-lots.json'
    data = json.dumps({'enonces': '\n'.join(f'R{i} ' + 'x'*140 for i in range(1, 13))})
    # On the original version, exercise its actual no-checkpoint behavior.
    kwargs = {'checkpoint': path} if 'checkpoint' in inspect.signature(reflection.classer).parameters else {}

    def classify():
        return reflection.classer(pool, gratuit='exigence', **kwargs)('Règles', data, exigences.SCHEMA, False)

    with pytest.raises(AgentError, match='Interruption simulée'):
        classify()
    success, refused = set(agent.successes), set(agent.rejections)
    assert success
    at = len(agent.calls)
    agent.interrupt = False
    result = classify()
    assert not (set(agent.calls[at:]) & (success | refused))
    assert set(i for e in result['elements'] for i in e['ids'].split(', ')) == {f'R{i}' for i in range(1, 13)}
    at = len(agent.calls)
    assert classify() == result and len(agent.calls) == at

    path.write_text('{', encoding='utf-8')
    with pytest.raises(AgentError, match='Point de reprise'):
        classify()
    assert len(agent.calls) == at


@pytest.mark.parametrize('kind', ['invalid', 'duplicate', 'context_limit'])
def test_classer_rejected_call_is_counted_once_with_exact_or_unknown_cost(tmp_path, kind):
    import inspect
    import exigences
    import framing
    import reflection
    from run_store import RunStore

    class BatchAgent(agents.Agent):
        id, label = 'ollama', 'Ollama simulé'
        local = True
        subscription = False
        can_write = False
        models = (agents.Model('qwen3:8b', agents.STANDARD, '', '', '', ''),)

        def status(self):
            return agents.AgentStatus('ready', 'ok')

        def context_budget(self, mode=READ):
            return {'max_input_chars': 100000, 'num_ctx': 4096, 'num_predict': 1024}

        def _run(self, prompt, cwd, mode, schema, timeout, cancel):
            if kind == 'context_limit':
                raise AgentError('context_limit', 'Réduire le lot')
            payload = {'elements': [], 'rattachees': [], 'exclues': [], 'contradictions': []}
            if kind == 'invalid':
                payload.pop('contradictions')
            else:
                example = {'ref': '@x1', 'phase': 'exigences', 'texte': 'Groupe classé', 'ids': 'R1'}
                payload['elements'] = [example, example]
            return json.dumps(payload, ensure_ascii=False), payload, 0.0, {'input_tokens': 77, 'output_tokens': 11, 'model': 'demo'}

    agent = BatchAgent()
    pool = AgentPool(tmp_path / 'agents.json', [agent])
    pool.set_enabled('ollama', True)
    pool.set_coordinator('ollama')
    runs = RunStore(tmp_path / 'runs.db')
    log = runs.begin_framing_calls('p')
    data = json.dumps({'enonces': 'R1 Une seule exigence'})
    kwargs = ({'on_rejected': reflection.rejection_handler(tmp_path, 'p', log)}
              if 'on_rejected' in inspect.signature(reflection.classer).parameters else {})
    with pytest.raises(AgentError):
        reflection.classer(pool, measures=log, gratuit='exigence', **kwargs)('Règles', data, exigences.SCHEMA, False)
    rows = runs.pending_framing_calls('p')
    assert len(rows) == 1 and rows[0]['rejected'] == 1
    if kind == 'context_limit':
        assert rows[0]['cost'] is None and rows[0]['tokens_in'] is None and rows[0]['tokens_out'] is None
    else:
        assert (rows[0]['cost'], rows[0]['tokens_in'], rows[0]['tokens_out']) == (0.0, 77, 11)
    rejected = framing.rejected_costs(tmp_path, 'p')
    assert rejected['appels'] == 1
    assert rejected['inconnus']['cost'] == int(kind == 'context_limit')
    assert rejected['connus']['tokens_in'] == (0 if kind == 'context_limit' else 77)


@pytest.mark.parametrize('with_statements', [False, True])
def test_classer_splits_secondary_comparisons_without_repeating_or_losing_them(tmp_path, with_statements):
    import re
    import exigences
    import reflection

    class BatchAgent(agents.Agent):
        id, label = 'ollama', 'Ollama simulé'
        local = True
        subscription = False
        can_write = False
        models = (agents.Model('qwen3:8b', agents.STANDARD, '', '', '', ''),)

        def __init__(self):
            self.groups = []

        def status(self):
            return agents.AgentStatus('ready', 'ok')

        def context_budget(self, mode=READ):
            return {'max_input_chars': 900, 'num_ctx': 4096, 'num_predict': 1024}

        def _run(self, prompt, cwd, mode, schema, timeout, cancel):
            data = json.loads(prompt.rsplit('--- DONNÉES ---\n', 1)[1])
            self.groups.append(data)
            payload = {'elements': [], 'rattachees': [], 'exclues': [], 'contradictions': []}
            return json.dumps(payload, ensure_ascii=False), payload, 0.0, {'model': 'qwen3:8b'}

    agent = BatchAgent()
    pool = AgentPool(tmp_path / 'agents.json', [agent])
    pool.set_enabled('ollama', True)
    pool.set_coordinator('ollama')
    pairs = [[f'R{i} ' + 'x'*100, f'R{i+1} ' + 'y'*100] for i in range(1, 8)]
    abandons = [f'@e{i} ' + 'z'*180 for i in range(1, 6)]
    data = {'enonces': '\n'.join(f'R{i} ' + 'a'*100 for i in range(1, 9)) if with_statements else '',
            'doutes': {f'R{i}': {'doute': 'À confirmer'} for i in range(1, 9)} if with_statements else {},
            'a_comparer': pairs, 'abandons': abandons, 'reference': 'M1 Référence entière'}
    reflection.classer(pool, gratuit='exigence')('Règles', json.dumps(data), exigences.SCHEMA, False)
    assert len(agent.groups) > 1
    assert [p for g in agent.groups for p in g['a_comparer']] == pairs
    assert [p for g in agent.groups for p in g['abandons']] == abandons
    assert all(g['reference'] == data['reference'] for g in agent.groups)
    got = []
    for group in agent.groups:
        ids = re.findall(r'(?m)^R\d+ ', group['enonces'])
        assert set(group['doutes']) == {i.strip() for i in ids}
        got.extend(group['doutes'])
    assert got == list(data['doutes'])


def test_classer_rejects_classification_of_statement_from_another_split(tmp_path):
    import exigences
    import reflection

    class BatchAgent(agents.Agent):
        id, label = 'ollama', 'Ollama simulé'
        local = True
        subscription = False
        can_write = False
        models = (agents.Model('qwen3:8b', agents.STANDARD, '', '', '', ''),)

        def status(self):
            return agents.AgentStatus('ready', 'ok')

        def context_budget(self, mode=READ):
            return {'max_input_chars': 900, 'num_ctx': 4096, 'num_predict': 1024}

        def _run(self, prompt, cwd, mode, schema, timeout, cancel):
            payload = {'elements': [{'ref': '@x1', 'phase': 'exigences', 'texte': 'Autre lot', 'ids': 'R12'}],
                       'rattachees': [], 'exclues': [], 'contradictions': []}
            return json.dumps(payload, ensure_ascii=False), payload, 0.0, {'model': 'qwen3:8b'}

    agent = BatchAgent()
    pool = AgentPool(tmp_path / 'agents.json', [agent])
    pool.set_enabled('ollama', True)
    pool.set_coordinator('ollama')
    data = json.dumps({'enonces': '\n'.join(f'R{i} ' + 'x'*140 for i in range(1, 13))})
    with pytest.raises(AgentError, match='hors du lot'):
        reflection.classer(pool, gratuit='exigence')('Règles', data, exigences.SCHEMA, False)


@pytest.mark.parametrize('ids,constat,valid', [
    ('R1,R99', 'R1 contredit R99.', False),
    ('R1', 'R1 contredit R99.', False),
    ('R1,R2', 'R1 contredit R2.', True),
])
def test_classer_contradiction_must_cite_statement_or_explicit_comparison_in_batch(tmp_path, ids, constat, valid):
    import exigences
    import reflection

    class BatchAgent(agents.Agent):
        id, label = 'ollama', 'Ollama simulé'
        local = True
        subscription = False
        can_write = False
        models = (agents.Model('qwen3:8b', agents.STANDARD, '', '', '', ''),)

        def status(self):
            return agents.AgentStatus('ready', 'ok')

        def context_budget(self, mode=READ):
            return {'max_input_chars': 100000, 'num_ctx': 4096, 'num_predict': 1024}

        def _run(self, prompt, cwd, mode, schema, timeout, cancel):
            payload = {'elements': [], 'rattachees': [], 'exclues': [], 'contradictions': [
                {'ids': ids, 'constat': constat, 'nature': 'arbitrage', 'conseil': 'Vérifier.'}]}
            return json.dumps(payload, ensure_ascii=False), payload, 0.0, {'model': 'qwen3:8b'}

    agent = BatchAgent()
    pool = AgentPool(tmp_path / 'agents.json', [agent])
    pool.set_enabled('ollama', True)
    pool.set_coordinator('ollama')
    data = json.dumps({'enonces': 'R1 Une obligation', 'a_comparer': [['R1 Une obligation', 'R2 Autre obligation']]})
    classifier = reflection.classer(pool, gratuit='exigence')
    if valid:
        assert classifier('Règles', data, exigences.SCHEMA, False)['contradictions'][0]['ids'] == ids
    else:
        with pytest.raises(AgentError, match='Contradiction hors des sources du lot'):
            classifier('Règles', data, exigences.SCHEMA, False)


def test_ollama_reads_explicit_android_sources_and_manifests(tmp_path):
    files = {
        "app/src/main/Total.kt": "fun total(values: List<Int>) = values.sum()",
        "app/build.gradle.kts": "android { compileSdk = 35 }",
        "app/src/main/AndroidManifest.xml": '<manifest package="example.demo"/>',
    }
    for name, content in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    prompt = "Lis app/src/main/Total.kt, app/build.gradle.kts et app/src/main/AndroidManifest.xml."
    context = OllamaAgent._bounded_context(tmp_path, prompt)
    assert all(f"### {name}\n{content}" in context for name, content in files.items())


def test_ollama_android_files_respect_scope_and_exclude_local_build_caches(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    (tmp_path / "other.kt").write_text("EXTERNE", encoding="utf-8")
    for folder in (".gradle", ".idea", ".kotlin", "build"):
        target = root / folder
        target.mkdir()
        (target / "secret.xml").write_text("CACHE_PRIVE", encoding="utf-8")
    (root / "script.gradle").write_text("plugins { id 'java' }", encoding="utf-8")
    (root / "script.gradle.bak").write_text("FAUX_SCRIPT", encoding="utf-8")
    context = OllamaAgent._bounded_context(
        root, "Lis ../other.kt .gradle/secret.xml .idea/secret.xml .kotlin/secret.xml "
              "build/secret.xml script.gradle et script.gradle.bak.")
    assert "plugins { id 'java' }" in context
    assert "EXTERNE" not in context and "CACHE_PRIVE" not in context and "FAUX_SCRIPT" not in context

@pytest.mark.parametrize('expansion,explicit_limit,missing,expected', [
    (True, False, False, True),
    (False, False, False, False),
    (True, True, False, False),
    (True, False, True, False),
])
def test_synthesis_uses_exact_adaptive_budget_without_repeating_extraction(
        tmp_path, expansion, explicit_limit, missing, expected):
    store = Store(tmp_path / 'state.db')
    pid = store.add_project('AIC', 'owner/aic')
    calls, checks = [], []

    class AdaptiveLocal:
        subscription = False
        context_budget = {'max_input_chars': 1800}

        def can_fit_synthesis(self, rules, data, schema):
            checks.append((rules, json.loads(data), schema))
            assert len(rules) + len(data) > self.context_budget['max_input_chars']
            return expansion

        def structured(self, rules, data, schema):
            parsed = json.loads(data)
            calls.append(parsed)
            if 'chunk' in parsed:
                ident = next(iter(parsed['sources']))
                return json.dumps({
                    'sources': [ident],
                    'requirements': [f'Exigence {ident} : ' + 'preserver les donnees valides; ' * 35],
                    'assumptions': [], 'exclusions': [], 'risks': [],
                    'dependencies': [], 'questions': [],
                    'missing_sources': ['preuve manquante'] if missing else [],
                }, ensure_ascii=False)
            notes = parsed['extracted']
            return _framing_response(
                sources=notes['sources'], requirements=notes['requirements'],
                assumptions=notes['assumptions'], acceptance=['Controle fonctionnel'],
                lots=['Corriger le calcul et verifier les tests.'])

    sources = {'rev:a.md': 'ligne A\n' * 150, 'rev:b.md': 'ligne B\n' * 150}
    analyze(store, pid, 'Corriger le calcul avec preuves', sources, [], AdaptiveLocal(),
            max_input_chars=1800 if explicit_limit else None)
    row = store.framings(pid)[0]['payload']
    synth = [c for c in calls if 'extracted' in c]
    chunks = [c for c in calls if 'chunk' in c]
    assert chunks and len({json.dumps(c, sort_keys=True) for c in chunks}) == len(chunks)
    assert bool(synth) is expected
    assert bool(row['lots']) is expected
    assert row['requirements']
    if expected:
        assert len(synth) == 1
        assert set(row['requirements']) == set(synth[0]['extracted']['requirements'])
        assert set(row['sources']) == set(synth[0]['sources_index'].values())
        assert any('contexte local adapté' in note for note in row['assumptions'])
    else:
        assert not row['lots']
    if explicit_limit or missing:
        assert not checks


def test_read_synthesis_exact_plan_respects_hardware_and_schema(monkeypatch, tmp_path):
    from reflection import _AgentProvider
    agent = OllamaAgent('qwen3.5:9b')
    hw = {'cpu_threads': 8, 'ram_gb': 16.0, 'gpu_vram_gb': 8.0, 'gpu_vram_free_gb': 6.5}
    monkeypatch.setattr(agent, '_hardware_profile', lambda: hw)
    provider = _AgentProvider(agent, tmp_path, None)
    rules = 'Regles de synthese.'
    data = json.dumps({'notes': 'x' * 11150})
    schema = {'type':'object', 'properties': {'lots': {'type': 'array'}}}
    assert len(rules) + len(data) > provider.context_budget['max_input_chars']
    assert provider.can_fit_synthesis(rules, data, schema)
    huge_schema = {'description': 'x' * 150000}
    assert not provider.can_fit_synthesis(rules, data, huge_schema)
    hw['gpu_vram_free_gb'] = 0.5
    assert not provider.can_fit_synthesis(rules, data, schema)

@pytest.mark.parametrize('fits,sensitive,explicit,missing,want', [
    (True, False, False, False, True),
    (False, False, False, False, False),
    (True, True, False, False, False),
    (True, False, True, False, False),
    (True, False, False, True, False),
])
def test_compact_catalogue_retains_authority_and_verified_notes(
        tmp_path, fits, sensitive, explicit, missing, want):
    import framing
    store = Store(tmp_path / 'state.db')
    pid = store.add_project('P', 'repo', 'developpement')
    tools = [
        {'nom': 'Testeur', 'usage': 'verifier Python', 'decision_utilisateur': 'valide',
         'present': True, 'utilisable': True, 'adapte': True, 'pertinence': 'pret',
         'raison': 'Sans envoi de donnees.', 'raison_globale': 'Sans envoi de donnees.',
         'licence': 'MIT', 'couts': 'Gratuit', 'compatible_windows': True,
         'id': 'interne-1', 'url': 'https://exemple.invalid/testeur',
         'analyse': 'verifier Python. Controle existant.'},
        {'nom': 'Outil refuse', 'usage': 'exporter', 'decision_utilisateur': 'rejete',
         'present': True, 'utilisable': False, 'adapte': True, 'pertinence': 'pertinent',
         'raison': 'Refus utilisateur : donnees privees.', 'decision_projet': 'rejete',
         'decision_globale': 'valide', 'portee_decision': 'projet',
         'contrainte_inconnue': 'Ne jamais ouvrir une connexion.'},
        {'nom': 'Outil candidat', 'usage': 'diagnostiquer', 'decision_utilisateur': 'candidat',
         'present': False, 'utilisable': False, 'adapte': True, 'pertinence': 'pertinent',
         'evaluation': {'preuve': 'non qualifie'}, 'version_installee': None},
    ]
    method = {'text': 'Methode : ne jamais publier.', 'items': [], 'lignes': [], 'notes': []}
    snapshot = {'revision': 'abc', 'files': {'a.py': 'x', 'b.py': 'y'}, 'absent': []}
    calls, checks = [], []

    class Local:
        subscription = False
        context_budget = {'max_input_chars': 1800}

        def can_fit_synthesis(self, rules, data, schema):
            obj = json.loads(data)
            checks.append(obj)
            return fits and 'colonnes' in obj.get('offered_tools', {})

        def structured(self, rules, data, schema):
            req = json.loads(data)
            calls.append(req)
            if 'chunk' in req:
                cited = list(req['sources'])
                payload = {field: [] for field in framing.CHUNK_SCHEMA['required']}
                payload.update(sources=cited, requirements=['Exigence exacte ' + s for s in cited],
                               risks=['Risque exact'], missing_sources=['preuve absente'] if missing else [])
                return json.dumps(payload)
            compact = req['offered_tools']
            assert set(compact['lignes']) == {'T1', 'T2', 'T3'}
            restored = {k: dict(zip(compact['colonnes'], v)) | compact['details'].get(k, {})
                        for k, v in compact['lignes'].items()}
            assert restored['T1']['utilisable'] and restored['T1']['raison'] == tools[0]['raison']
            assert restored['T2']['decision_utilisateur'] == 'rejete'
            assert restored['T2']['decision_globale'] == 'valide'
            assert restored['T2']['contrainte_inconnue'] == tools[1]['contrainte_inconnue']
            assert not restored['T3']['utilisable'] and restored['T3']['evaluation'] == tools[2]['evaluation']
            assert req['project_method'] == method['text']
            assert 'verbatim' in rules and 'rejected' in rules and 'utilisable' in rules
            p = {f: [] for f in schema['required']}
            p.update(req['extracted'], objective='Corriger le calcul', acceptance=['Tests verts'],
                     lots=['Corriger uniquement le calcul.'],
                     tools=['T2 | utiliser | mauvaise decision','T3 | utiliser | utile'])
            return json.dumps(p, ensure_ascii=False)

    idea = 'Corrige le paiement dans a.py.' if sensitive else 'Corrige le calcul dans a.py.'
    fid = analyze(store, pid, idea, {'abc:a.py': 'a' * 1800, 'abc:b.py': 'b' * 1800}, [],
                  Local(), snapshot=snapshot, tools=tools, method=method,
                  max_input_chars=1800 if explicit else None)
    payload = next(r['payload'] for r in store.framings(pid) if r['id']==fid)
    synth = [c for c in calls if 'extracted' in c]
    assert bool(synth) is want
    assert bool(payload['lots']) is want
    if want:
        assert len(synth) == 1
        assert payload['requirements'] == synth[0]['extracted']['requirements']
        assert payload['risks'] == synth[0]['extracted']['risks']
        assert any('Outil refuse | écarter' in s for s in payload['tools'])
        assert any('Outil candidat | proposer' in s for s in payload['tools'])
        assert any('Testeur | utiliser' in s for s in payload['tools'])
        assert any('catalogue compact' in s.lower() for s in payload['assumptions'])
    if sensitive or explicit or missing:
        assert not any('colonnes' in c.get('offered_tools', {}) for c in checks)

@pytest.mark.parametrize('bad,fit,scope,expected', [
    ('', True, 'budget.py', True),
    ('missing', True, 'budget.py', False),
    ('conflict', True, 'budget.py', False),
    ('future', True, 'budget.py', True),
    ('', False, 'budget.py', False),
    ('', True, 'autre.py', False),
])
def test_one_bounded_metadata_repair_keeps_plan_and_exact_requirements(
        bad, fit, scope, expected):
    from framing import _repair_bounded_synthesis_metadata, suivre
    from orchestrator import framed_plan
    payload = {'objective': 'Corriger le total', 'requirements': ['Calcul exact', 'Seul budget.py change'],
               'lots': ['Corriger le calcul du total dans budget.py, multiplier quantité par prix.'],
               'proposal': ['Une correction locale'], 'acceptance': ['Tests verts'],
               'coverage': ['1 | lot 1 | suite'], 'etapes': ['1 | standard | simple | budget.py | T1'],
               'questions': [], 'missing_sources': [], 'assumptions': [], 'exclusions': [], 'risks': []}
    calls = []
    def send(rules, data, schema):
        calls.append(json.loads(data))
        req = {'R1': {'kind': 'lot', 'remaining': ''}, 'R2': {'kind': 'règle', 'remaining': ''}}
        if bad == 'missing':
            del req['R2']
        if bad == 'conflict':
            req['R1']['remaining'] = 'Contradiction'
        if bad == 'future':
            req['R1'] = {'kind': 'suite', 'remaining': 'Calcul restant'}
        return {'coverage': req}
    result = _repair_bounded_synthesis_metadata(
        payload, f'Corrige uniquement {scope} : le calcul.', None,
        {'revision': 'abc', 'files': {'budget.py': 'x'}, 'absent': []},
        lambda *_: fit, send)
    assert bool(result) is expected
    assert len(calls) <= 1
    assert payload['coverage'] == ['1 | lot 1 | suite']  # original never rewritten
    if expected:
        assert result['requirements'] == payload['requirements']
        assert result['lots'] == payload['lots'] and result['acceptance'] == payload['acceptance']
        plan = framed_plan(result)
        assert plan and plan[0]['files'] == ['budget.py'] and plan[0]['difficulty'] == 'standard'
        future, gaps = suivre(result, result['coverage'])
        assert not gaps
        assert bool(future) is (bad == 'future')
    if not fit or scope != 'budget.py':
        assert not calls


def test_metadata_repair_never_rewrites_valid_coverage_or_reopens_sensitive_task():
    from framing import _repair_bounded_synthesis_metadata
    base = {'objective': 'Corriger', 'requirements': ['Calcul exact'],
            'lots': ['Corriger le calcul dans budget.py sur les entrées valides existantes.'],
            'proposal': [], 'acceptance': ['Tests verts'], 'questions': [], 'missing_sources': [],
            'assumptions': [], 'exclusions': [], 'risks': [], 'etapes': []}
    snapshot = {'revision': 'abc', 'files': {'budget.py': 'x'}, 'absent': []}
    def never(*args): raise AssertionError('No additional call')
    assert _repair_bounded_synthesis_metadata(base | {'coverage': ['1 | lot 1']},
        'Corrige uniquement budget.py : calcul.', None, snapshot, never, never) is None
    assert _repair_bounded_synthesis_metadata(base | {'coverage': []},
        'Corrige uniquement budget.py : paiement.', None, snapshot, never, never) is None

def test_local_chunked_framing_repairs_only_metadata_via_real_adapter(tmp_path):
    import framing
    from reflection import _AgentProvider
    from agents import AgentResult
    from orchestrator import framed_plan

    store = Store(tmp_path / 'state.db')
    pid = store.add_project('P', 'repo', 'developpement')
    phases = []

    class Local(OllamaAgent):
        def __init__(self):
            super().__init__('qwen3.5:9b')

        def context_budget(self, mode=READ):
            return {'max_input_chars': 1800}

        def read_prompt_fits(self, prompt, schema=None):
            return True

        def run(self, prompt, **kwargs):
            assert kwargs['mode'] == READ
            req = json.loads(prompt.rsplit('--- DONNÉES ---\n', 1)[1])
            schema = kwargs['schema']
            if 'chunk' in req:
                phases.append('extraction')
                cited = list(req['sources'])
                p = {f: [] for f in framing.CHUNK_SCHEMA['required']}
                p.update(sources=cited, requirements=['Exigence exacte ' + s for s in cited])
            elif 'extracted' in req:
                phases.append('synthesis')
                p = {f: [] for f in schema['required']}
                p.update(req['extracted'], objective='Corriger le total', acceptance=['Tests verts'],
                         lots=['Corriger le calcul du total dans budget.py, multiplier quantité par prix.'],
                         coverage=['1 | lot 1 | suite'], etapes=['1 | standard | simple | budget.py | T1'])
            else:
                phases.append('metadata')
                assert 'not to completed implementation' in prompt
                assert 'acceptance tests' in prompt and 'separate later mission' in prompt
                assert set(req) == {'idea','requirements','lot','acceptance','proposal','exclusions','scope'}
                p = {'coverage': {key: {'kind': 'lot', 'remaining': ''} for key in req['requirements']}}
            return AgentResult(self.id, json.dumps(p, ensure_ascii=False), p, 0, 0, {}, self.model)

    provider = _AgentProvider(Local(), tmp_path, None, gratuit='exigence')
    fid = analyze(store, pid, 'Corrige uniquement budget.py : calcul.',
                  {'abc:budget.py': 'a' * 1800, 'abc:test_budget.py': 'b' * 1800}, [],
                  provider, snapshot={'revision':'abc','files':{'budget.py':'x','test_budget.py':'y'},'absent':[]},
                  gratuit='exigence')
    p = next(f['payload'] for f in store.framings(pid) if f['id']==fid)
    assert phases.count('synthesis') == phases.count('metadata') == 1
    assert phases[-2:] == ['synthesis','metadata']
    assert p['requirements'] == ['Exigence exacte S1', 'Exigence exacte S2']
    assert p['acceptance'] == ['Tests verts'] and len(p['lots']) == 1
    assert p['etapes'] == ['1 | standard | budget.py | -']
    assert framed_plan(p)[0]['files'] == ['budget.py']
    assert any('Correspondance des exigences réparée' in note for note in p['assumptions'])
    assert not any('à vérifier avant de valider' in note for note in p['assumptions'])
    assert not store.missions(pid)


def test_founding_document_classifier_names_exact_required_root_keys():
    import exigences

    # The provider schema alone did not prevent a real local response from
    # returning a different object. Explicitly name the protocol in both reads.
    for rules in (exigences.REGLES, exigences.REGLES_DOUTES):
        assert 'All four keys are mandatory arrays' in rules
        assert 'No wrapper object, no additional top-level keys' in rules
        assert 'every supplied\nstatement ID must be accounted for' in rules
        for key in exigences.SCHEMA['required']:
            assert f'"{key}"' in rules
    assert exigences.SCHEMA['additionalProperties'] is False

def test_ollama_python_context_keeps_complete_small_explicit_file_or_marked_tail(tmp_path):
    source = "def first():\n    return 'FIRST'\n" + "    # explanation of routing\n" * 140 + "def end():\n    return 'ENDPOINT_CHECK'\n"
    (tmp_path/'route.py').write_text(source, encoding='utf-8')
    full=OllamaAgent._bounded_context(tmp_path,'Corrige route.py.',limit_chars=6500)
    assert source in full
    shortened=OllamaAgent._bounded_context(tmp_path,'Corrige route.py.',limit_chars=3000)
    assert 'FIRST' in shortened and 'ENDPOINT_CHECK' in shortened
    assert '[Extrait intermediaire omis' in shortened
    assert len(shortened)<=3100


def test_metadata_repair_uses_only_the_approved_continuation_scope():
    from framing import _repair_bounded_synthesis_metadata
    from orchestrator import framed_plan
    part = 'Corriger uniquement report.py : filtrer les lignes non dues.'
    idea = "Suite d'un objectif déjà accepté.\nÀ cadrer maintenant, et seulement cela : " + part + "\nDemande d'origine : corriger uniquement stock.py, puis report.py."
    payload = {'objective': 'Filtrer les lignes', 'requirements': [part],
               'lots': ['Corriger report.py pour filtrer les lignes dues en utilisant le total existant.'],
               'proposal': [], 'acceptance': ['Tests verts'], 'questions': [], 'missing_sources': [],
               'assumptions': [], 'exclusions': [], 'risks': [], 'coverage': [],
               'etapes': ['0 | standard | 1 | report.py | T1']}
    snapshot = {'revision': 'abc', 'files': {'stock.py': 'a', 'report.py': 'b'}, 'absent': []}
    calls = []
    def send(rules, data, schema):
        calls.append(json.loads(data))
        return {'coverage': {'R1': {'kind': 'lot', 'remaining': ''}}}
    result = _repair_bounded_synthesis_metadata(payload, idea, None, snapshot, lambda *_: True, send, partie=part)
    assert framed_plan(result)[0]['files'] == ['report.py']
    assert framed_plan(result)[0]['difficulty'] == 'standard'
    assert calls[0]['idea'] == idea and calls[0]['scope'] == 'report.py'
    assert result['requirements'] == payload['requirements'] and payload['coverage'] == []
    def never(*args): raise AssertionError('No call for invalid/sensitive scope')
    assert _repair_bounded_synthesis_metadata(payload, idea, None, snapshot, never, never,
        partie='Corriger uniquement stock.py : autre.') is None
    assert _repair_bounded_synthesis_metadata(payload, idea + ' et migration', None, snapshot, never, never,
        partie=part) is None


def test_partial_coverage_of_approved_single_file_part_repairs_only_missing_ids():
    from framing import _repair_bounded_synthesis_metadata, suivre
    from orchestrator import framed_plan
    part = 'Corriger uniquement report.py : filtrer les lignes non dues.'
    idea = "Suite d'un objectif déjà accepté.\nÀ cadrer maintenant, et seulement cela : " + part
    payload = {'objective': 'Filtrer les lignes', 'requirements': [part, 'Entrées intactes', 'IA gratuites seulement', 'Exporter plus tard'],
               'lots': ['Corriger report.py pour filtrer les lignes dues en utilisant le total existant.'],
               'proposal': [], 'acceptance': ['Tests verts'], 'questions': [], 'missing_sources': [],
               'assumptions': [], 'exclusions': [], 'risks': [],
               'coverage': ['1 | lot 1', '4 | suite | Exporter plus tard'],
               'etapes': ['0 | standard | 1 | report.py | T1']}
    snapshot = {'revision': 'abc', 'files': {'report.py': 'blob'}, 'absent': []}
    calls=[]
    def send(rules, data, schema):
        calls.append(json.loads(data))
        assert set(schema['properties']['coverage']['required']) == {'R2','R3'}
        assert set(calls[-1]['requirements']) == {'R2','R3'}
        assert calls[-1]['validated_coverage'] == payload['coverage']
        return {'coverage': {'R2': {'kind':'règle','remaining':''}, 'R3': {'kind':'règle','remaining':''}}}
    out = _repair_bounded_synthesis_metadata(payload, idea, None, snapshot, lambda *_: True, send, partie=part)
    assert len(calls) == 1 and out['coverage'][:2] == payload['coverage']
    assert out['requirements'] == payload['requirements']
    assert suivre(out, out['coverage']) == (['route | ajouter | - | Reste à faire : Exporter plus tard'], [])
    assert framed_plan(out)[0]['files'] == ['report.py'] and framed_plan(out)[0]['difficulty'] == 'standard'
    assert payload['etapes'] == ['0 | standard | 1 | report.py | T1']
    def never(*args): raise AssertionError('No call for conflicting assignments or unauthorized metadata')
    conflict = {**payload, 'coverage': [*payload['coverage'], '1 | suite | Relire plus tard']}
    assert _repair_bounded_synthesis_metadata(conflict, idea, None, snapshot, never, never, partie=part) is None
    assert _repair_bounded_synthesis_metadata(payload, part, None, snapshot, never, never) is None
    def invalid(rules, data, schema):
        return {'coverage': {'R1': {'kind':'règle','remaining':''}, 'R2': {'kind':'règle','remaining':''}, 'R3': {'kind':'règle','remaining':''}}}
    assert _repair_bounded_synthesis_metadata(payload, idea, None, snapshot, lambda *_:True, invalid, partie=part) is None
