"""Agent layer: spending guards, process control and selection. No real AI call."""
import json
import os
import sys
import threading
import time

import pytest

import agents
from agents import (AgentError, AgentPool, AgentStatus, ClaudeAgent, CodexAgent, OpenCodeAgent,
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
