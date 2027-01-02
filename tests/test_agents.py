"""Agent layer: spending guards, process control and selection. No real AI call."""
import json
import os
import sys
import tempfile
from pathlib import Path
import threading
import time

import pytest

import agents
import ai_provider
import mxc
from agents import (ECONOMY, AgentError, AgentPool, AgentStatus, ClaudeAgent, CodexAgent, OllamaAgent, OpenCodeAgent,
                    check_schema, child_env, extract_object, run_process)
from test_orchestrator import Scripted


TOOL = sys.executable      # any real program: these tests never start it


@pytest.fixture
def agent_workspace():
    """A private writable mission folder outside AppData, like a real agent's."""
    with tempfile.TemporaryDirectory(dir=Path.home(), prefix='aic-agent-') as folder:
        yield Path(folder)


def asked(argv, options):
    """The tool's own command, also when it was handed to the enclosure on trial: the same demands apply there."""
    if '--config-env' not in argv:
        return argv
    import base64
    import ctypes
    line = json.loads(base64.b64decode(options['env']['MXC_CONFIG_BASE64']))['process']['commandLine']
    split, count = ctypes.windll.shell32.CommandLineToArgvW, ctypes.c_int()
    split.restype = ctypes.POINTER(ctypes.c_wchar_p)
    words = split(ctypes.c_wchar_p(line), ctypes.byref(count))
    words = [words[i] for i in range(count.value)]
    return words[words.index(TOOL):]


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


@pytest.mark.parametrize("credits, expected", [
    ({}, None), ({"hasCredits": False}, None), ({"unlimited": False}, None),
    ({"hasCredits": 0, "unlimited": False}, None), ({"hasCredits": "false", "unlimited": False}, None),
    ({"hasCredits": None, "unlimited": False}, None), ([], None),
    ({"hasCredits": True}, True), ({"unlimited": True}, True),
    ({"hasCredits": True, "unlimited": "unknown"}, True),
    ({"hasCredits": False, "unlimited": False}, False),
])
def test_codex_billing_flags_need_explicit_booleans_for_no_credits(credits, expected):
    answer = limits(40)
    answer["rateLimits"]["credits"] = credits
    status = CodexAgent.read_limits(answer)
    assert status.ready and status.paid_credits is expected
    answer["rateLimits"]["secondary"]["usedPercent"] = 95
    assert CodexAgent.read_limits(answer).ready is (expected is False)


def test_children_never_receive_billing_keys(monkeypatch):
    for name in ('ANTHROPIC_API_KEY', 'OPENAI_API_KEY', 'CODEX_API_KEY', 'GITHUB_TOKEN',
                 'CLAUDE_CODE_SESSION_ID', 'ANTHROPIC_BASE_URL', 'GITHUB_TEST_TOKEN'):
        monkeypatch.setenv(name, 'x')
    monkeypatch.setenv('GITHUB_TRIGGERING_ACTOR', 'ci-actor')
    env = child_env()
    assert not [k for k in env if k.upper().startswith(('ANTHROPIC', 'OPENAI', 'CODEX', 'CLAUDE'))
                or k.upper().endswith(('_TOKEN', '_API_KEY', '_SECRET'))]
    assert 'PATH' in {k.upper() for k in env}


def test_only_free_opencode_models():
    with pytest.raises(ValueError):
        OpenCodeAgent('x', model='opencode/claude-opus')


def test_opencode_rediscovers_a_model_after_it_returns(monkeypatch):
    offers = iter(['opencode/paid', OpenCodeAgent.models[0].name])
    monkeypatch.setattr(agents, 'run_process', lambda *args, **kwargs: (0, next(offers), ''))
    agent = OpenCodeAgent('opencode')

    assert agent.status().state == 'unavailable'
    assert agent.status().ready
    assert agent.withdrawn == {model.name for model in agent.models[1:]}


def test_opencode_discovery_exposes_only_safe_declared_metadata(monkeypatch):
    configured = [model.name for model in OpenCodeAgent.models]
    listed = [
        {
            'id': 'reviewer',
            'mode': 'subagent',
            'model': {'providerID': 'opencode', 'model': 'free-reviewer-free'},
            'permissions': [
                {'action': 'read', 'resource': '*', 'effect': 'allow'},
                {'action': 'edit', 'resource': '*', 'effect': 'allow'},
                {'action': 'bash', 'resource': '*', 'effect': 'deny'},
                {'action': 'task', 'resource': '*', 'effect': 'allow'},
            ],
            'system': 'private instructions',
            'request': {'headers': {'authorization': 'sensitive'}},
        }
    ]
    calls = []

    def run(argv, **kwargs):
        calls.append(argv[1:])
        if argv[1:] == ['models']:
            return 0, '\n'.join([*configured, 'opencode/new-free', 'opencode/paid']), ''
        if argv[1:] == ['debug', 'agents']:
            return 0, json.dumps(listed), ''
        raise AssertionError(argv)

    monkeypatch.setattr(agents, 'run_process', run)
    agent = OpenCodeAgent('opencode')
    models = agent.offers()
    result = agent.discover_agents()

    assert sorted(set(models)) == sorted([*configured, 'opencode/new-free'])
    assert result == [{
        'id': 'reviewer',
        'mode': 'subagent',
        'model': 'opencode/free-reviewer-free',
        'declared_capabilities': ['délégation', 'lecture', 'écriture'],
        'capability_evidence': 'permissions OpenCode déclarées, non qualifiées',
        'qualified_for': [],
    }]
    assert calls == [['models'], ['debug', 'agents']]
    assert 'private instructions' not in repr(result)
    assert 'sensitive' not in repr(result)


@pytest.mark.parametrize(
    'code,output,kind',
    [(1, '', 'unavailable'), (0, '{', 'failed'), (0, '{}', 'failed'), (0, '[{}]', 'failed')],
)
def test_opencode_discovery_fails_closed_on_missing_or_invalid_agent_inventory(monkeypatch, code, output, kind):
    monkeypatch.setattr(agents, 'run_process', lambda *args, **kwargs: (code, output, ''))
    with pytest.raises(AgentError) as caught:
        OpenCodeAgent('opencode').discover_agents()
    assert caught.value.kind == kind


def opencode(monkeypatch, *events, code=0):
    text = '\n'.join(json.dumps(e) for e in events)
    monkeypatch.setattr(agents, 'run_process', lambda *a, **k: (code, text, ''))
    return OpenCodeAgent(TOOL)


def test_reported_cost_is_an_error(monkeypatch, agent_workspace):
    finish = {'type': 'step_finish', 'part': {'cost': 0.01, 'tokens': {}}}
    with pytest.raises(AgentError) as caught:
        opencode(monkeypatch, finish).run('x', cwd=agent_workspace)
    assert caught.value.kind == 'cost'


def test_opencode_answer_and_limit(monkeypatch, agent_workspace):
    schema = {'type': 'object', 'required': ['n'], 'properties': {'n': {'type': 'integer'}}}
    text = {'type': 'text', 'part': {'messageID': 'm', 'text': 'Voici :\n```json\n{"n": 3}\n```'}}
    assert opencode(monkeypatch, text).run('x', cwd=agent_workspace, schema=schema).data == {'n': 3}
    error = {'type': 'error', 'error': {'message': 'Free usage limit reached'}}
    with pytest.raises(AgentError) as caught:
        opencode(monkeypatch, error, code=1).run('x', cwd=agent_workspace)
    assert caught.value.kind == 'quota'


@pytest.mark.parametrize('info,state', [
    ({'loggedIn': False}, 'signed_out'),
    ({'loggedIn': True, 'authMethod': 'claude.ai'}, 'ready'),
    ({'loggedIn': True, 'authMethod': 'api_key'}, 'unavailable')])
def test_claude_requires_a_subscription(monkeypatch, info, state):
    monkeypatch.setattr(agents, 'run_process', lambda *a, **k: (0, json.dumps(info), ''))
    assert ClaudeAgent('x').status().state == state


def test_claude_command_has_no_shell_and_reads_structured_output(monkeypatch, agent_workspace):
    seen = {}
    def fake(argv, **k):
        seen['argv'] = asked(argv, k)
        return 0, json.dumps({'type': 'result', 'result': '', 'structured_output': {'n': 1}}), ''
    monkeypatch.setattr(agents, 'run_process', fake)
    result = ClaudeAgent(TOOL).run('x', cwd=agent_workspace, mode='write', schema={'type': 'object'})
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
    return ClaudeAgent(TOOL)


def test_claude_proves_no_extra_billing_and_reports_model_and_quota(monkeypatch, agent_workspace):
    windows = {'five_hour': {'utilization': 0.41, 'resetsAt': time.time() + 600}}
    agent = claude_answer(monkeypatch, unifiedWindows=windows)
    result = agent.run('x', cwd=agent_workspace)
    assert result.cost == 0.0 and result.model == 'grand'
    assert agent.status().quota.startswith('5 h : 41 % utilisé (renouvellement le ') and agent.status().paid_credits is False


def test_claude_quota_survives_a_restart_and_a_disabled_agent_is_named(monkeypatch, agent_workspace):
    windows = {'five_hour': {'utilization': 0.5, 'resetsAt': time.time() + 600}}
    agent = claude_answer(monkeypatch, unifiedWindows=windows)
    AgentPool(agent_workspace / 'agents.json', [agent])
    agent.run('x', cwd=agent_workspace)
    again = AgentPool(agent_workspace / 'agents.json', [ClaudeAgent(TOOL)])
    assert again.status('claude').quota.startswith('5 h : 50 % utilisé (renouvellement le ')
    again.set_enabled('claude', False)
    with pytest.raises(AgentError, match='désactivé dans Agents'):
        again.coordinator()


@pytest.mark.parametrize('info,kind', [({'isUsingOverage': True}, 'cost'), ({'status': 'rejected'}, 'quota')])
def test_claude_refuses_paid_credits_and_exhausted_plan(monkeypatch, agent_workspace, info, kind):
    agent = claude_answer(monkeypatch, **info)
    with pytest.raises(AgentError) as caught:
        agent.run('x', cwd=agent_workspace)
    assert caught.value.kind == kind
    if kind == 'quota':
        assert caught.value.reset_at and agent.status().state == 'quota'


def test_claude_stops_before_paid_credits(monkeypatch, agent_workspace):
    windows = {'five_hour': {'utilization': 0.93, 'resetsAt': time.time() + 600}}
    agent = claude_answer(monkeypatch, overageStatus='allowed', unifiedWindows=windows)
    agent.run('x', cwd=agent_workspace)
    with pytest.raises(AgentError) as caught:
        agent.run('x', cwd=agent_workspace)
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


def test_a_program_starts_only_once_inside_its_job(tmp_path, monkeypatch):
    """Even when joining the job is slow, nothing runs before it: a grandchild cannot stay outside."""
    if os.name != 'nt':
        pytest.skip('Job Object : Windows')
    from ai_coordinator.executor.windows_job import WindowsJobObject
    done, early, assign = tmp_path / 'agi', [], WindowsJobObject.assign_handle

    def slow(self, *args, **options):
        time.sleep(.7)
        early.append(done.exists())
        return assign(self, *args, **options)
    monkeypatch.setattr(WindowsJobObject, 'assign_handle', slow)
    code, out, _ = run_process([sys.executable, '-c', f"open({str(done)!r}, 'w').close(); print(input())"], stdin='ok')
    assert (code, out.strip(), early) == (0, 'ok', [False]) and done.exists()
    monkeypatch.setattr(WindowsJobObject, 'assign_handle', lambda *a, **k: False)
    done.unlink()
    with pytest.raises(AgentError):
        run_process([sys.executable, '-c', f"open({str(done)!r}, 'w').close()"])
    time.sleep(.5)
    assert not done.exists()


def test_entries_saved_at_the_same_time_are_all_kept(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from agents import keep_one, load_kept
    with ThreadPoolExecutor(12) as pool:
        list(pool.map(lambda n: keep_one(tmp_path / 'r.json', str(n), n), range(24)))
    assert len(load_kept(tmp_path / 'r.json')) == 24


def test_process_output_limit_is_typed_even_when_the_child_exits_quickly():
    code = 'import sys; sys.stdout.buffer.write(b"x" * 32000001)'
    with pytest.raises(AgentError) as caught:
        run_process([sys.executable, '-c', code], timeout=10)
    assert caught.value.kind == 'output_limit'


def test_ollama_mxc_uses_only_the_bounded_loopback_route(monkeypatch):
    monkeypatch.setattr(mxc, 'enabled', lambda: True)
    agent = OllamaAgent('qwen3.5:4b')
    seen = {}

    def process(argv, **options):
        seen['argv'] = argv
        seen['options'] = options
        return 0, json.dumps({
            'ok': True, 'text': '{"ok": true}',
            'model': 'qwen3.5:4b',
            'usage': {'input_tokens': 34, 'output_tokens': 6},
        }), ''

    monkeypatch.setattr(agent, '_process', process)
    text, data, cost, usage = agent._run('prompt', '.', 'read', None, 10, None)
    assert json.loads(text) == {'ok': True}
    assert cost == 0.0
    assert usage['mxc'] is True
    assert agent.hosts == ('ollama.local',)
    assert agent.routes['ollama.local'] == ('127.0.0.1', 11434)


def test_ollama_discovers_models_and_transmits_bounded_local_context(monkeypatch, tmp_path):
    (tmp_path / 'sample.py').write_text('def double(x):\n    return x * 2\n', encoding='utf-8')
    (tmp_path / '.env').write_text('PASSWORD=SECRET\n', encoding='utf-8')
    agent = OllamaAgent('qwen2.5-coder:7b')
    monkeypatch.setattr(agent, 'offers', lambda: [
        'qwen3:1.7b', 'qwen3.5:4b', 'qwen2.5-coder:7b', 'qwen3:8b'])
    assert agent.variants(ECONOMY) and {a.model for _, a in agent.variants(ECONOMY)}
    context = agent._bounded_context(str(tmp_path), 'Lis sample.py et corrige double.')
    assert 'sample.py' in context
    assert 'return x * 2' in context
    assert '.env' not in context


@pytest.mark.parametrize('name', ['qwen3:8b', 'qwen3:8b:latest'])
def test_ollama_catalogued_read_only_model_never_enters_writing_or_standard_review(monkeypatch, tmp_path, name):
    monkeypatch.delenv('AI_COORDINATOR_MODEL', raising=False)
    agent = OllamaAgent()
    monkeypatch.setattr(agent, 'offers', lambda: [name])
    monkeypatch.setattr(agent, 'status', lambda: AgentStatus('ready', 'ok'))
    pool = AgentPool(tmp_path / 'agents.json', [agent])
    pool.set_enabled('ollama', True)
    monkeypatch.setattr(pool, 'observed', lambda *_: {name: (25, 25, 1)})
    variant = agent.using(name)
    assert agent._level_for_name(name) == ECONOMY
    assert not variant.can_write
    assert pool.proven(agent, agents.STANDARD) == []
    assert pool.select(level=agents.STANDARD, strict_level=True) is None
    assert pool.select(level=ECONOMY, write=True, strict_level=True) is None
    assert 'ne peut pas écrire' in pool.motifs_gratuits(level=ECONOMY, write=True)
    assert pool.select(level=ECONOMY, strict_level=True).agent.model == name
    monkeypatch.setattr(variant, '_hardware_profile', lambda: pytest.fail('must not contact provider'))
    with pytest.raises(AgentError):
        variant.run('Edit a file.', cwd=tmp_path, mode=agents.WRITE)
    direct = OllamaAgent(name)
    monkeypatch.setattr(direct, '_hardware_profile', lambda: pytest.fail('must not contact provider'))
    with pytest.raises(AgentError):
        direct.run('Edit a file.', cwd=tmp_path, mode=agents.WRITE)


def test_ollama_keeps_other_discovered_writers_available(monkeypatch, tmp_path):
    monkeypatch.delenv('AI_COORDINATOR_MODEL', raising=False)
    agent = OllamaAgent()
    monkeypatch.setattr(agent, 'offers', lambda: ['qwen3:8b', 'qwen2.5-coder:7b', 'qwen3.5:9b'])
    monkeypatch.setattr(agent, 'status', lambda: AgentStatus('ready', 'ok'))
    pool = AgentPool(tmp_path / 'agents.json', [agent])
    pool.set_enabled('ollama', True)
    variants = {a.model: (got, a.can_write) for got, a in agent.variants(ECONOMY)}
    assert variants == {'qwen3:8b': (ECONOMY, False), 'qwen2.5-coder:7b': (agents.STANDARD, True),
                        'qwen3.5:9b': (agents.STANDARD, True)}
    choice = pool.select(level=ECONOMY, write=True, strict_level=True)
    assert choice.agent.model in ('qwen2.5-coder:7b', 'qwen3.5:9b')


def test_ollama_discovery_remains_ready_when_catalogue_default_is_missing(monkeypatch, tmp_path):
    monkeypatch.delenv('AI_COORDINATOR_MODEL', raising=False)
    agent = OllamaAgent()
    monkeypatch.setattr(agent, 'offers', lambda: ['qwen3.5:9b'])
    pool = AgentPool(tmp_path / 'agents.json', [agent])
    pool.set_enabled('ollama', True)
    assert agent.status().ready
    choice = pool.select(level=agents.STANDARD, write=True, strict_level=True)
    assert choice.agent.model == 'qwen3.5:9b' and choice.agent.status().ready
    assert not agent.using('qwen2.5-coder:7b').status().ready


def _local_inventory(monkeypatch, digests):
    import io
    from types import SimpleNamespace
    import urllib.request
    body = json.dumps({'models': [{'name': name, 'digest': digest} for name, digest in digests.items()]}).encode()
    monkeypatch.setattr(urllib.request, 'build_opener', lambda *_: SimpleNamespace(
        open=lambda *a, **k: io.BytesIO(body)))


def test_local_discovery_prefers_current_proven_model_not_alphabetical_custom_model(monkeypatch, tmp_path):
    monkeypatch.delenv('AI_COORDINATOR_MODEL', raising=False)
    a = OllamaAgent()
    writer = 'qwen3.5:9b'
    custom = 'ficsit-agent-9b:latest'
    simple = 'qwen3:8b'
    _local_inventory(monkeypatch, {writer: a.BOUNDED_REVIEW_DIGESTS[writer], custom: 'unverified', simple: 'catalogue'})
    pool = AgentPool(tmp_path / 'agents.json', [a]); pool.set_enabled('ollama', True)
    assert {m.model for _, m in a.variants(ECONOMY)} == {writer, custom, simple}
    for write in (False, True):
        c = pool.select(level=agents.STANDARD, write=write, strict_level=True)
        assert c.agent.model == writer and c.level == agents.STANDARD
    assert pool.select(level=ECONOMY, strict_level=True).agent.model == simple
    assert pool.select(level=ECONOMY, write=True, strict_level=True).agent.model == writer
    assert pool.select(level=agents.STANDARD, write=True, exclude=(f'ollama/{writer}',), strict_level=True).agent.model == custom
    for i in range(pool.STREAK):
        pool.record(f'ollama/{writer}', write=True, error=AgentError('invalid','format'), attempt=('r',8,i+1))
    assert pool.select(level=agents.STANDARD, write=True, strict_level=True).agent.model == custom


def test_local_discovery_does_not_prefer_a_changed_model_revision(monkeypatch, tmp_path):
    monkeypatch.delenv('AI_COORDINATOR_MODEL', raising=False)
    a = OllamaAgent()
    writer = 'qwen3.5:9b'
    custom = 'ficsit-agent-9b:latest'
    _local_inventory(monkeypatch, {writer: a.BOUNDED_REVIEW_DIGESTS[writer], custom: 'unknown'})
    pool = AgentPool(tmp_path / 'agents.json', [a]); pool.set_enabled('ollama', True)
    assert pool.select(level=agents.STANDARD, write=True, strict_level=True).agent.model == writer
    _local_inventory(monkeypatch, {writer: 'changed-revision', custom: 'unknown'})
    c = pool.select(level=agents.STANDARD, write=True, strict_level=True)
    assert c.agent.model == custom


@pytest.mark.parametrize('message,headers,kind', [
    ('AI provider refused the request (HTTP 429)', {'retry_after': '30'}, 'quota'),
    ('AI provider refused the request (HTTP 404)', {}, 'unavailable'),
    ('AI provider timed out', {}, 'timeout'),
    ('AI provider response too large', {}, 'output_limit')])
def test_ollama_preserves_provider_error_types_and_deadlines(monkeypatch, message, headers, kind):
    refused_at = []
    class FailedProvider:
        def __call__(self, *args):
            refused_at.append(time.time())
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
        assert caught.value.reset_at == pytest.approx(refused_at[0] + 30, abs=1)
        assert before + 30 <= caught.value.reset_at <= time.time() + 30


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


def test_shared_quota_blocks_each_peer_without_probing(tmp_path, monkeypatch):
    first, second = Scripted('a'), Scripted('b')
    peer_status = second.status
    probes = []
    second.status = lambda: (probes.append(1), peer_status())[1]
    monkeypatch.setattr(agents.ressources, 'groupes_quota',
                        lambda data=None: {'shared': ['a', 'b']})
    pool = AgentPool(tmp_path / 'a.json', [first, second])
    assert pool.status('a').ready
    reset_at = time.time() + 60
    pool.report_failure('a', AgentError('quota', 'Quota partagé', reset_at=reset_at))
    state = pool.status('b')
    assert state.state == 'quota'
    assert state.reset_at == reset_at
    assert not probes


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


def test_a_long_answer_is_written_once_and_only_an_empty_list_may_be_left_out(monkeypatch, agent_workspace):
    schema = {'type': 'object', 'additionalProperties': False, 'required': ['objective', 'risks'],
              'properties': {'objective': {'type': 'string'}, 'risks': {'type': 'array', 'items': {'type': 'string'}}}}
    seen, answer = [], ['{"objective": "x"}']
    monkeypatch.setattr(agents, 'run_process', lambda argv, **k: (
        seen.append(asked(argv, k)), (0, json.dumps({'type': 'result', 'result': answer[0]}), ''))[1])
    agent = ClaudeAgent(TOOL)
    light = agent.lighter()
    assert light.run('x', cwd=agent_workspace, schema=schema).data == {'objective': 'x', 'risks': []}
    assert '--json-schema' not in seen[-1] and light.effort == agent.write_effort and not agent.once
    answer[0] = '{"risks": []}'
    with pytest.raises(AgentError, match='objective'):
        light.run('x', cwd=agent_workspace, schema=schema)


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


@pytest.mark.parametrize('error, kind, wait', [
    ({'message': 'Rate limit reached', 'status': 429, 'retryAfterMs': 500}, 'quota', .5),
    ({'message': 'Rate limit reached', 'status': 429, 'retry_after': 502}, 'quota', 502),            # an attempt later, not a 502
    ({'message': 'Usage limit reached', 'status': 429, 'requestID': 'req-403-a'}, 'quota', None),    # an identifier, not a 403
    ({'message': 'Usage limit reached', 'status': 429, 'request': {'prompt': 'le timeout de la page 503'}}, 'quota', None),
    ({'error': {'code': 429, 'status': 'RESOURCE_EXHAUSTED', 'message': 'Quota exceeded', 'details': [{'retryDelay': '1h2m3.5s'}]}}, 'quota', 3723.5),
    ({'message': 'Limit', 'status': 429, 'response': {'body': '{"error":{"retryAfterMs":900000}}'}}, 'quota', 900),
    ('unexpected status 429: {"error":{"type":"usage_limit_reached","message":"Limite","resets_in_seconds":900}}', 'quota', 900),
    ({'message': 'Overloaded, rate limited', 'status': 503}, 'transient', None),
    ({'message': 'Unauthorized', 'status': 401}, 'auth', None),
    ('429 {rate limit reached', 'quota', None),
])
def test_a_provider_error_is_read_by_its_fields(error, kind, wait):
    from agents import _failure
    found = _failure(error, 'x')
    when = found.reset_at or found.retry_at
    assert found.kind == kind and (when is None if wait is None else abs(when - time.time() - wait) < 5)
    assert not str(found).startswith(('{', 'HTTP'))


def test_a_return_date_in_milliseconds_or_absurd_never_breaks_the_mission():
    from agents import _failure
    soon = time.time() + 900
    assert abs(_failure({'message': 'quota', 'resetAt': int(soon * 1000)}, 'x').reset_at - soon) < 2
    for absurd in (9e15, 'demain', -1, 1e300):
        assert _failure({'message': 'quota', 'resetAt': absurd}, 'x').reset_at is None


def test_codex_gives_its_return_date_even_when_the_refusal_has_none(monkeypatch):
    agent, back = CodexAgent(executable='x'), time.time() + 5000
    states = iter([AgentStatus('ready', 'ok'), AgentStatus('quota', 'épuisé', reset_at=back)])
    monkeypatch.setattr(agent, 'status', lambda: next(states))
    monkeypatch.setattr(agent, '_check_shield', lambda: None)
    monkeypatch.setattr(agent, '_process', lambda *a, **k: (1, json.dumps({'type': 'turn.failed', 'error': 'usage limit reached'}), ''))
    with pytest.raises(AgentError) as refused:      # the error is a text here: it used to crash
        agent._run('p', '.', 'read', None, 5, None)
    assert refused.value.kind == 'quota' and refused.value.reset_at == back


def test_a_quota_date_that_cannot_be_kept_is_said(tmp_path, monkeypatch):
    agent = Scripted('a')
    agent.blind = True
    pool, seen = AgentPool(tmp_path / 'agents.json', [agent]), []
    monkeypatch.setattr(agents.telemetrie, 'note', lambda kind, **facts: seen.append((kind, facts.get('fichier'))))

    def full(*_args):
        raise OSError(28, 'disque plein')
    monkeypatch.setattr(agents.os, 'replace', full)
    pool.report_failure('a', AgentError('quota', 'épuisé', reset_at=time.time() + 3600))
    assert 'n’a pas pu être enregistrée' in pool.status('a').detail and pool.status('a').state == 'quota'
    assert ('non_enregistre', 'refus-quota.json') in seen and not list(tmp_path.glob('*.tmp'))


def test_an_unreadable_settings_file_never_widens_permissions(tmp_path):
    path = tmp_path / 'agents.json'
    pool = AgentPool(path, [Scripted('a'), Scripted('b')])
    pool.set_enabled('a', True)
    pool.set_enabled('b', False)
    path.write_text('{tronqué', encoding='utf-8')
    assert pool.settings()['enabled'] == {'a': True, 'b': False}                                       # what was last read
    assert AgentPool(path, [Scripted('a'), Scripted('b')]).settings()['enabled'] == {'a': False, 'b': False}   # nothing allowed
    pool.set_enabled('a', False)
    assert json.loads(path.read_text(encoding='utf-8'))['enabled'] == {'a': False, 'b': False}
    assert [p.read_text(encoding='utf-8') for p in tmp_path.glob('agents.json.abime-*')] == ['{tronqué']


@pytest.mark.parametrize('saved', ('{"unifiedWindows": "x"}', '{"unifiedWindows": {"five_hour": 3}}', '{tronqué', '[]'))
def test_a_damaged_claude_memory_is_ignored(tmp_path, saved):
    (tmp_path / 'q.json').write_text(saved, encoding='utf-8')
    agent = ClaudeAgent(executable='x')
    agent.remember_in(tmp_path / 'q.json')
    assert agent.read_limits(agent._limits).ready


def test_one_entry_is_never_kept_at_the_cost_of_the_others(tmp_path, monkeypatch):
    path = tmp_path / 'controles-prevus.json'
    agents.keep_one(path, 'un', 1)
    agents.keep_one(path, 'deux', 2)
    real = agents.Path.read_text
    monkeypatch.setattr(agents.Path, 'read_text', lambda self, *a, **k: (_ for _ in ()).throw(PermissionError()) if self == path else real(self, *a, **k))
    monkeypatch.setattr(agents.Path, 'read_bytes', lambda self: (_ for _ in ()).throw(PermissionError()))
    with pytest.raises(OSError):
        agents.keep_one(path, 'trois', 3)
    monkeypatch.undo()
    assert agents.load_kept(path) == {'un': 1, 'deux': 2}


def test_a_sleeping_computer_is_not_taken_for_a_silent_tool(monkeypatch, tmp_path):
    """On battery this PC sleeps after three minutes: awake again, the tool had « said nothing » for hours."""
    from types import SimpleNamespace

    import ai_coordinator.executor.runner as runner
    import ai_coordinator.executor.windows_job as job
    from ai_coordinator.executor.config import CommandSpec
    started = time.monotonic()
    clock = SimpleNamespace(**{k: getattr(time, k) for k in ('time', 'sleep', 'monotonic', 'strftime', 'localtime')})
    clock.monotonic = lambda: time.monotonic() + (36000 if time.monotonic() - started > 1 else 0)   # ten hours at once
    for module in (agents, runner, job):
        monkeypatch.setattr(module, 'time', clock)
    code = 'import time; time.sleep(2.5); print("fini")'
    assert run_process([sys.executable, '-c', code], timeout=60, watch=lambda said: None, quiet=20)[1].strip() == 'fini'
    started = time.monotonic()
    done = runner.run_allowlisted_command(CommandSpec(id='t', argv=(sys.executable, '-c', code), timeout_s=60),
                                          repo_path=tmp_path, stop_event=threading.Event())
    assert done.status == 'passed'


@pytest.mark.skipif(os.name != 'nt', reason='Windows')
def test_the_computer_stays_awake_only_while_a_tool_works():
    import ctypes

    from ai_coordinator.executor.windows_job import Awake
    asked = lambda: ctypes.windll.kernel32.SetThreadExecutionState(0x80000000) & 1   # what was asked before, then nothing
    with Awake():
        assert asked()
    assert not asked()



def test_ollama_reads_file_before_sentence_dot_and_windows_separator(tmp_path):
    from agents import OllamaAgent
    (tmp_path / "calc.py").write_text("return a - b", encoding="utf-8")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "other.py").write_text("return a + b", encoding="utf-8")
    context = OllamaAgent._bounded_context(tmp_path, r"Lis calc.py. Ensuite lis src\other.py.")
    assert "return a - b" in context and "return a + b" in context
    assert context.index("calc.py") < context.index("src/other.py")
    assert "return a - b" not in OllamaAgent._bounded_context(tmp_path, "Lis calc.py.bak.")
