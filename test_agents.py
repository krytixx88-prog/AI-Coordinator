"""Agent layer: spending guards, process control and selection. No real AI call."""
import json
import os
import sys
import threading
import time

import pytest

import agents
import ai_provider
from agents import (AgentError, AgentPool, AgentStatus, ClaudeAgent, CodexAgent, OllamaAgent, OpenCodeAgent,
                    check_schema, child_env, extract_object, run_process)
from test_orchestrator import Scripted


def limits(used, *, credits=False, allowed=True):
    return {'ordinaryUsageAllowed': allowed, 'rateLimits': {
        'primary': {'usedPercent': 1, 'windowDurationMins': 300, 'resetsAt': 1798054421},
        'secondary': {'usedPercent': used, 'windowDurationMins': 10080, 'resetsAt': 1798324766},
        'credits': {'hasCredits': credits, 'unlimited': False}}}


def test_codex_quota_and_paid_credits():
    read = CodexAgent.read_limits
    assert read(limits(40)).ready and read(limits(40)).paid_credits is False
    assert read(limits(100, allowed=False)).state == 'quota'
    assert read(limits(95)).ready  # no credit on the account: nothing can be billed
    assert read(limits(95, credits=True)).state == 'quota'
    assert read({}).state == 'unknown'
    unknown = limits(95)
    del unknown['rateLimits']['credits']
    assert read(unknown).state == 'quota'


def test_children_never_receive_billing_keys(monkeypatch):
    for name in ('ANTHROPIC_API_KEY', 'OPENAI_API_KEY', 'CODEX_API_KEY', 'GITHUB_TOKEN',
                 'CLAUDE_CODE_SESSION_ID', 'ANTHROPIC_BASE_URL'):
        monkeypatch.setenv(name, 'x')
    env = child_env()
    assert not [k for k in env if k.startswith(('ANTHROPIC', 'OPENAI', 'CODEX', 'CLAUDE', 'GITHUB_T'))]
    assert 'PATH' in {k.upper() for k in env}


def test_only_free_opencode_models():
    with pytest.raises(ValueError):
        OpenCodeAgent('x', model='opencode/claude-opus')


def opencode(monkeypatch, *events, code=0):
    text = '\n'.join(json.dumps(e) for e in events)
    monkeypatch.setattr(agents, 'run_process', lambda *a, **k: (code, text, ''))
    return OpenCodeAgent('x')


def test_reported_cost_is_an_error(monkeypatch, tmp_path):
    finish = {'type': 'step_finish', 'part': {'cost': 0.01, 'tokens': {}}}
    with pytest.raises(AgentError) as caught:
        opencode(monkeypatch, finish).run('x', cwd=tmp_path)
    assert caught.value.kind == 'cost'


def test_opencode_answer_and_limit(monkeypatch, tmp_path):
    schema = {'type': 'object', 'required': ['n'], 'properties': {'n': {'type': 'integer'}}}
    text = {'type': 'text', 'part': {'messageID': 'm', 'text': 'Voici :\n```json\n{"n": 3}\n```'}}
    assert opencode(monkeypatch, text).run('x', cwd=tmp_path, schema=schema).data == {'n': 3}
    error = {'type': 'error', 'error': {'message': 'Free usage limit reached'}}
    with pytest.raises(AgentError) as caught:
        opencode(monkeypatch, error, code=1).run('x', cwd=tmp_path)
    assert caught.value.kind == 'quota'


@pytest.mark.parametrize('info,state', [
    ({'loggedIn': False}, 'signed_out'),
    ({'loggedIn': True, 'authMethod': 'claude.ai'}, 'ready'),
    ({'loggedIn': True, 'authMethod': 'api_key'}, 'unavailable')])
def test_claude_requires_a_subscription(monkeypatch, info, state):
    monkeypatch.setattr(agents, 'run_process', lambda *a, **k: (0, json.dumps(info), ''))
    assert ClaudeAgent('x').status().state == state


def test_claude_command_has_no_shell_and_reads_structured_output(monkeypatch, tmp_path):
    seen = {}
    def fake(argv, **k):
        seen['argv'] = argv
        return 0, json.dumps({'type': 'result', 'result': '', 'structured_output': {'n': 1}}), ''
    monkeypatch.setattr(agents, 'run_process', fake)
    result = ClaudeAgent('x').run('x', cwd=tmp_path, mode='write', schema={'type': 'object'})
    assert result.data == {'n': 1} and result.cost is None
    assert seen['argv'][seen['argv'].index('--tools') + 1] == 'Read,Grep,Glob,Edit,Write'


def claude_answer(monkeypatch, **info):
    info = {'status': 'allowed', 'overageStatus': 'rejected', 'isUsingOverage': False,
            'resetsAt': time.time() + 600, **info}
    messages = [{'type': 'rate_limit_event', 'rate_limit_info': info},
                {'type': 'result', 'result': 'ok', 'is_error': info['status'] == 'rejected',
                 'modelUsage': {'petit': {'outputTokens': 1}, 'grand': {'outputTokens': 9}}}]
    monkeypatch.setattr(agents, 'run_process', lambda argv, **k: (
        0, json.dumps({'loggedIn': True, 'authMethod': 'claude.ai'}) if 'auth' in argv else '\n'.join(map(json.dumps, messages)), ''))
    return ClaudeAgent('x')


def test_claude_proves_no_extra_billing_and_reports_model_and_quota(monkeypatch, tmp_path):
    windows = {'five_hour': {'utilization': 0.41, 'resetsAt': time.time() + 600}}
    agent = claude_answer(monkeypatch, unifiedWindows=windows)
    result = agent.run('x', cwd=tmp_path)
    assert result.cost == 0.0 and result.model == 'grand'
    assert agent.status().quota.startswith('5 h : 41 % utilisé (renouvellement le ') and agent.status().paid_credits is False


def test_claude_quota_survives_a_restart_and_a_disabled_agent_is_named(monkeypatch, tmp_path):
    windows = {'five_hour': {'utilization': 0.5, 'resetsAt': time.time() + 600}}
    agent = claude_answer(monkeypatch, unifiedWindows=windows)
    AgentPool(tmp_path / 'agents.json', [agent])
    agent.run('x', cwd=tmp_path)
    again = AgentPool(tmp_path / 'agents.json', [ClaudeAgent('x')])
    assert again.status('claude').quota.startswith('5 h : 50 % utilisé (renouvellement le ')
    again.set_enabled('claude', False)
    with pytest.raises(AgentError, match='désactivé dans Agents'):
        again.coordinator()


@pytest.mark.parametrize('info,kind', [({'isUsingOverage': True}, 'cost'), ({'status': 'rejected'}, 'quota')])
def test_claude_refuses_paid_credits_and_exhausted_plan(monkeypatch, tmp_path, info, kind):
    agent = claude_answer(monkeypatch, **info)
    with pytest.raises(AgentError) as caught:
        agent.run('x', cwd=tmp_path)
    assert caught.value.kind == kind
    if kind == 'quota':
        assert caught.value.reset_at and agent.status().state == 'quota'


def test_claude_stops_before_paid_credits(monkeypatch, tmp_path):
    windows = {'five_hour': {'utilization': 0.93, 'resetsAt': time.time() + 600}}
    agent = claude_answer(monkeypatch, overageStatus='allowed', unifiedWindows=windows)
    agent.run('x', cwd=tmp_path)
    with pytest.raises(AgentError) as caught:
        agent.run('x', cwd=tmp_path)
    assert caught.value.kind == 'quota'


def test_process_timeout_kills_the_whole_tree(tmp_path):
    mark = tmp_path / 'vivant'
    child = f'import time,pathlib\ntime.sleep(3)\npathlib.Path({str(mark)!r}).write_text("x")'
    parent = f'import subprocess,sys,time\nsubprocess.Popen([sys.executable,"-c",{child!r}])\ntime.sleep(30)'
    start = time.monotonic()
    with pytest.raises(AgentError) as caught:
        run_process([sys.executable, '-c', parent], timeout=1.5)
    assert caught.value.kind == 'timeout' and time.monotonic() - start < 10
    time.sleep(3)
    assert not mark.exists()


def test_process_output_limit_is_typed_even_when_the_child_exits_quickly():
    code = 'import sys; sys.stdout.buffer.write(b"x" * 32000001)'
    with pytest.raises(AgentError) as caught:
        run_process([sys.executable, '-c', code], timeout=10)
    assert caught.value.kind == 'output_limit'


@pytest.mark.parametrize('message,headers,kind', [
    ('AI provider refused the request (HTTP 429)', {'retry_after': '30'}, 'quota'),
    ('AI provider refused the request (HTTP 404)', {}, 'unavailable'),
    ('AI provider timed out', {}, 'timeout'),
    ('AI provider response too large', {}, 'output_limit')])
def test_ollama_preserves_provider_error_types_and_deadlines(monkeypatch, message, headers, kind):
    class FailedProvider:
        def __call__(self, *args):
            raise ai_provider.ProviderError(message, **headers)

        def structured(self, *args):
            return self(*args)

    monkeypatch.setattr(ai_provider, 'OpenAICompatibleProvider',
                        lambda **kwargs: FailedProvider())
    before = time.time()
    with pytest.raises(AgentError) as caught:
        OllamaAgent('model')._run('prompt', '.', 'read', None, 10, None)
    assert caught.value.kind == kind
    if kind == 'quota':
        assert caught.value.reset_at == pytest.approx(before + 30, abs=1)


def test_process_input_output_and_cancel():
    code = 'import sys; d=sys.stdin.buffer.read(); print(len(d)); sys.exit(3)'
    assert run_process([sys.executable, '-c', code], stdin='é' * 100000)[:2] == (3, '200000' + os.linesep)
    cancel = threading.Event()
    threading.Timer(0.4, cancel.set).start()
    with pytest.raises(AgentError) as caught:
        run_process([sys.executable, '-c', 'import time; time.sleep(20)'], cancel=cancel)
    assert caught.value.kind == 'cancelled'


def test_json_extraction_and_schema():
    assert extract_object('avant {pas json} puis {"a": {"b": 1}} fin') == {'a': {'b': 1}}
    schema = {'type': 'object', 'required': ['v'], 'additionalProperties': False,
              'properties': {'v': {'type': 'string', 'enum': ['a']}}}
    check_schema({'v': 'a'}, schema)
    for wrong in ({}, {'v': 'b'}, {'v': 1}, {'v': 'a', 'w': 1}, []):
        with pytest.raises(AgentError):
            check_schema(wrong, schema)


def test_selection_respects_permissions_competence_and_economy(tmp_path):
    strong, weak = Scripted('fort'), Scripted('faible', advanced=False)
    weak.subscription = False
    pool = AgentPool(tmp_path / 'a.json', [strong, weak])
    assert pool.usable() == [strong]  # a third-party free agent is off by default
    pool.set_enabled('faible', True)
    assert pool.choose(complex_task=False) is weak
    assert pool.choose(complex_task=True) is strong
    assert pool.choose(complex_task=True, avoid=('fort',)) is strong
    assert pool.choose(complex_task=True, exclude=('fort',)) is None
    pool.set_coordinator('faible')
    assert pool.coordinator() is weak
    pool.report_failure('faible', AgentError('quota', 'épuisé'))
    assert pool.coordinator() is strong
    pool.set_enabled('faible', False)
    assert pool.settings()['coordinator'] is None
    strong.state = AgentStatus('quota', 'épuisé')
    pool.status('fort', refresh=True)
    with pytest.raises(AgentError):
        pool.coordinator()


def test_complex_selection_does_not_probe_an_incompetent_agent(tmp_path, monkeypatch):
    strong, weak = Scripted('fort'), Scripted('faible', advanced=False)
    pool = AgentPool(tmp_path / 'a.json', [strong, weak])
    pool.set_enabled('faible', True)
    monkeypatch.setattr(weak, 'status', lambda: pytest.fail('weak agent was probed'))
    assert pool.choose(complex_task=True) is strong


def test_authorization_changes_refresh_a_cached_failure(tmp_path):
    agent = Scripted('a')
    probes = []
    status = agent.status
    agent.status = lambda: (probes.append(1), status())[1]
    pool = AgentPool(tmp_path / 'a.json', [agent])
    assert pool.status('a').ready
    pool.report_failure('a', AgentError('auth', 'Connexion requise'))
    assert pool.status('a').state == 'signed_out' and len(probes) == 1
    pool.set_enabled('a', False)
    pool.set_enabled('a', True)
    assert pool.status('a').ready and len(probes) == 2


def test_temporary_failure_cache_honors_provider_retry_after(tmp_path):
    agent = Scripted('a')
    probes = []
    status = agent.status
    agent.status = lambda: (probes.append(time.monotonic()), status())[1]
    pool = AgentPool(tmp_path / 'a.json', [agent])
    assert pool.status('a').ready and len(probes) == 1
    retry_at = time.time() + 0.06
    pool.report_failure('a', AgentError('transient', '429 busy', retry_at=retry_at))
    assert pool.status('a').state == 'unavailable' and len(probes) == 1
    time.sleep(0.07)
    assert pool.status('a').ready and len(probes) == 2


def test_a_long_answer_is_written_once_and_only_an_empty_list_may_be_left_out(monkeypatch, tmp_path):
    schema = {'type': 'object', 'additionalProperties': False, 'required': ['objective', 'risks'],
              'properties': {'objective': {'type': 'string'}, 'risks': {'type': 'array', 'items': {'type': 'string'}}}}
    seen, answer = [], ['{"objective": "x"}']
    monkeypatch.setattr(agents, 'run_process', lambda argv, **k: (
        seen.append(argv), (0, json.dumps({'type': 'result', 'result': answer[0]}), ''))[1])
    agent = ClaudeAgent('x')
    light = agent.lighter()
    assert light.run('x', cwd=tmp_path, schema=schema).data == {'objective': 'x', 'risks': []}
    assert '--json-schema' not in seen[-1] and light.effort == agent.write_effort and not agent.once
    answer[0] = '{"risks": []}'
    with pytest.raises(AgentError, match='objective'):
        light.run('x', cwd=tmp_path, schema=schema)


def test_opencode_free_limit_gives_its_return_date_and_a_readable_message():
    """Refus réel du 24/12/2026 : le délai est en millisecondes, le message est enfoui dans du JSON."""
    from agents import _failure
    refus = json.dumps({'type': 'provider.free-limit', 'message': 'Free usage limit reached. Connect a provider or switch models.', 'status': 429,
                        'response': {'body': '{"type":"error","error":{"type":"FreeUsageLimitError","message":"Free usage limit reached."}}'},
                        'retryAfterMs': 3607000})
    error = _failure(refus, 'x')
    assert error.kind == 'quota' and abs(error.reset_at - time.time() - 3607) < 5
    assert str(error).startswith('Free usage limit reached. Connect a provider or switch models. ')


@pytest.mark.parametrize('blind', (True, False))
def test_a_dated_refusal_survives_a_restart_only_when_the_agent_cannot_know_it(tmp_path, blind):
    def pool():
        agent = Scripted('a')
        agent.blind = blind
        return AgentPool(tmp_path / 'agents.json', [agent])
    before = pool()
    back = time.time() + 3600
    before.report_failure('a', AgentError('quota', 'épuisé', reset_at=back))
    after = pool()      # l'application a été fermée puis rouverte
    assert after.status('a').ready is not blind and after.status('a', refresh=True).ready is not blind
    if blind:
        assert after.status('a').reset_at == back and after.next_reset() == back
        (tmp_path / 'refus-quota.json').write_text(json.dumps({'a': ['épuisé', time.time() - 1]}), encoding='utf-8')
        assert pool().status('a').ready      # l'heure est passée : de nouveau disponible
