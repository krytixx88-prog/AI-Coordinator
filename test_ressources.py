"""The AI referential is valid, is the only list, and its observations age."""
import copy
import json
import time
from datetime import date, timedelta

import pytest

import agents
import ressources
from agents import AgentError, AgentPool, AgentStatus, AntigravityAgent, ClaudeAgent, Model, OllamaAgent, OpenCodeAgent
from ai_coordinator_gui.services.coordination import CoordinationService
from test_agents import agent_workspace  # noqa: F401
from test_orchestrator import Scripted, world  # noqa: F401


def test_the_referential_is_sourced_and_broken_ones_are_refused():
    data = ressources.referentiel()
    assert len(data['acces']) >= 35 and all(s.startswith('https://') or s for a in data['acces'] for s in a['sources'])
    for spoil in (lambda d: d['acces'].append(d['acces'][0]), lambda d: d['acces'][0].update(agent='inconnu'),
                  lambda d: d['acces'][0].update(etat='prêt'), lambda d: d['acces'][0].update(sources=[]),
                  lambda d: next(a for a in d['acces'] if a.get('adaptateur')).update(mode='payant')):
        broken = copy.deepcopy(data)
        spoil(broken)
        with pytest.raises(ValueError, match='Référentiel'):
            ressources.verifier(broken)
    assert ressources.ancien('subq') == 'SubQ'
    assert not ressources.perimees(date(2026, 12, 25)) and ressources.perimees(date(2026, 12, 25) + timedelta(days=200))


def test_the_agents_have_no_second_list():
    listed = {a['adaptateur']: [m['nom'] for m in a['modeles']] for a in ressources.raccordes()}
    assert set(listed) == set(agents.ADAPTERS)
    for ident, adapter in agents.ADAPTERS.items():
        assert [m.name for m in adapter.models] == listed[ident]
    assert [a.id for a in agents.default_agents()] == [a['id'] for a in ressources.raccordes()]


def test_nothing_but_a_subscription_is_allowed_by_default(tmp_path):
    pool = AgentPool(tmp_path / 'agents.json')
    assert {i for i, on in pool.settings()['enabled'].items() if on} == {'claude', 'codex'}


class Pair(Scripted):
    models = (Model('un', 2, '', '', '', ''), Model('deux', 2, '', '', '', ''))
    model = 'un'


def test_a_model_of_the_same_level_replaces_one_that_fails_or_disappears(tmp_path):
    agent = Pair('duo')
    pool = AgentPool(tmp_path / 'agents.json', [agent])
    assert pool.select(level=2).agent.model == 'un'
    assert pool.select(level=2, exclude=('duo/un',)).agent.model == 'deux'
    agent.withdrawn = {'un'}
    assert pool.select(level=2).agent.model == 'deux'


def test_old_results_and_those_of_an_earlier_version_no_longer_weigh(tmp_path):
    pool = AgentPool(tmp_path / 'agents.json', [Pair('duo')])
    now, day = time.time(), 86400
    rows = [{'ok': False, 'at': now - 90 * day, 'duration_s': 9, 'model': 'v2'}, {'ok': False, 'at': now - 5 * day, 'duration_s': 9, 'model': 'v1'},
            {'ok': True, 'at': now - day, 'duration_s': 3, 'model': 'v2'}]
    pool._save_results({'duo/un:read': rows})
    assert pool.observed('duo') == {'un': (1, 1, 3)}
    assert len(pool._results()['duo/un:read']) == 3   # kept on record


def test_antigravity_quota_and_connection_are_read_without_a_call():
    read = AntigravityAgent.read_limits
    full = {'status': 'SUCCESS', 'command': {'data': {'groups': [{'name': 'Gemini Models', 'buckets': [
        {'remaining_fraction': 0, 'reset_time': '2026-12-28T20:08:19Z'}]}]}}}
    state = read(full)
    assert state.state == 'quota' and state.reset_at == 1798488499 and '100 % utilisé' in state.quota
    full['command']['data']['groups'][0]['buckets'][0]['remaining_fraction'] = 0.4
    assert read(full).ready and read(full).used == pytest.approx(0.6)
    assert read({'status': 'ERROR', 'error': 'Please sign in'}).state == 'signed_out'
    assert read({'status': 'SUCCESS'}).state == 'unknown'


def test_antigravity_answers_are_accepted_only_when_successful(monkeypatch, agent_workspace):
    from test_agents import TOOL, asked
    agent, answer = AntigravityAgent(TOOL), {'status': 'SUCCESS', 'response': 'ok', 'usage': {'output_tokens': 4}}
    agent.status = lambda: AgentStatus('ready', '')
    seen = []
    monkeypatch.setattr(agents, 'run_process', lambda argv, **k: (
        seen.append((asked(argv, k), k['stdin'])), (0, json.dumps({'event': 'result', 'result': answer}), ''))[1])
    done = agent.run('bonjour', cwd=agent_workspace)
    assert done.text == 'ok' and done.cost is None and '--sandbox' in seen[0][0] and 'bonjour' in seen[0][1]
    answer.update(status='ERROR', error='Individual quota reached. Resets in 108h5m57s')
    with pytest.raises(AgentError) as caught:
        agent.run('bonjour', cwd=agent_workspace)
    assert caught.value.kind == 'quota'
    with pytest.raises(AgentError):
        agent.run('x', cwd=agent_workspace, mode='write')


def test_a_withdrawn_free_model_is_skipped(monkeypatch):
    agent = OpenCodeAgent('x')
    names = [m.name for m in agent.models]
    monkeypatch.setattr(agents, 'run_process', lambda *a, **k: (0, names[1] + '\nopencode/payant\n', ''))
    assert agent.status().ready and agent.withdrawn == {names[0]} and agent.offers() == [names[1]]


def test_offers_are_compared_and_a_new_model_is_only_announced(tmp_path):
    notes = ressources.Releve(tmp_path / 'r.json')
    notes.noter('ollama', ['qwen3:8b'], date(2026, 12, 24))
    assert notes.changements('ollama') == [] and notes.recent('ollama', date(2026, 12, 24))
    notes.noter('ollama', ['autre:1b'], date(2026, 12, 25))
    gone, new = notes.changements('ollama')
    assert 'qwen3:8b' in gone and 'autre:1b' in new and not notes.recent('ollama', date(2026, 12, 26))


def test_a_verification_is_a_real_answer_and_actions_follow_the_state(tmp_path, monkeypatch, world):
    class Sure(Scripted):
        def _run(self, prompt, cwd, mode, schema, timeout, cancel):
            return '', {'defaut': 'liste vide', 'correction': self.fix}, 0.0, {'model': 'm-1'}
    agent = Sure('claude')
    agent.fix = 'return sum(v) / len(v) if v else 0'
    desk = CoordinationService(world.store, tmp_path / 'donnees', [agent])
    row = desk.agents()[0]
    assert row['action']['kind'] == 'verifier' and row['mode'] == 'Abonnement existant'
    assert desk.verify_agent('claude')['ok']
    row = desk.agents()[0]
    assert row['action'] is None and '1 réussite' in row['proof']
    agent.fix = 'return sum(v) / len(v)'
    assert not desk.verify_agent('claude')['ok']
    agent.state = AgentStatus('signed_out', '')
    assert desk.pool.status('claude', refresh=True) and desk.agents()[0]['action']['command'] == 'claude auth login'
    with pytest.raises(ValueError, match='référentiel'):
        desk.open_official('calc.exe')
    ran = []
    monkeypatch.setattr('ai_coordinator_gui.services.coordination.subprocess.Popen', lambda argv, **k: ran.append(argv))
    desk.open_official('claude auth login')
    assert ran[0][-1] == 'claude auth login'


def test_the_user_own_local_model_claims_nothing(monkeypatch):
    monkeypatch.setenv('AI_COORDINATOR_MODEL', 'mien:1b')
    assert OllamaAgent().models == () and OllamaAgent().model == 'mien:1b'
    assert ClaudeAgent('x').using('haiku').model == 'haiku'
