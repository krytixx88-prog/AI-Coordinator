"""D66: no cost permission or minimum competence is silently relaxed by a relay."""
import json
import pytest
from agents import (ADVANCED, ECONOMY, STANDARD, Agent, AgentError, AgentPool, AgentStatus,
                    appel_autorise, READ)


class Candidate(Agent):
    def __init__(self, ident, subscription, *, local=False, advanced=True, ready=True):
        self.id = self.label = ident
        self.subscription, self.local, self.advanced = subscription, local, advanced
        self.state = AgentStatus('ready' if ready else 'quota', 'test')
        self.called = 0

    def status(self):
        return self.state

    def _run(self, *args):
        self.called += 1
        return 'test', None, 0.0, {}


def pool(tmp_path, *candidates, chosen=None):
    path = tmp_path / 'agents.json'
    path.write_text(json.dumps({'coordinator': chosen, 'enabled': {a.id: True for a in candidates}}))
    return AgentPool(path, list(candidates))


@pytest.mark.parametrize('wish', ['exigence', 'ambigu', 'preference', ''])
def test_d66_unknown_cost_is_not_an_admissible_agent(tmp_path, wish):
    unknown = Candidate('inconnu', None)
    free = Candidate('gratuit', False)
    select = pool(tmp_path, unknown, free, chosen='inconnu')
    assert unknown not in select.eligible(level=ADVANCED, gratuit=wish)
    assert select.select(level=ADVANCED, gratuit=wish).agent is free
    assert select.lead(level=ADVANCED, gratuit=wish).agent is free
    assert 'inconnu' not in select.ligne_gratuites()
    assert 'coût non établi' in select.motifs_gratuits(level=ADVANCED)


@pytest.mark.parametrize('wish', ['exigence', 'ambigu', 'preference', ''])
def test_d66_last_gate_refuses_unknown_cost_before_call(tmp_path, wish):
    unknown = Candidate('inconnu', None)
    with pytest.raises(AgentError, match='[Cc]oût non établi'):
        appel_autorise(unknown, wish, 'test', cwd=tmp_path, mode=READ)
    assert unknown.called == 0


@pytest.mark.parametrize('wish', ['exigence', 'ambigu', 'preference', ''])
def test_d66_local_fallback_does_not_select_paid_or_remote_agents(tmp_path, wish):
    high = Candidate('cloud-en-quota', True, ready=False)
    paid_low = Candidate('abonnement', True, advanced=False)
    remote_free = Candidate('gratuit-distant', False, advanced=False)
    unknown = Candidate('local-inconnu', None, local=True, advanced=False)
    select = pool(tmp_path, high, paid_low, remote_free, unknown, chosen=high.id)
    choice, used = select.select_with_local_fallback(level=ADVANCED, write=True, gratuit=wish)
    assert choice is None and not used


@pytest.mark.parametrize('wish', ['exigence', 'preference', ''])
def test_d66_bounded_write_fallback_is_local_free_and_explains_lower_level(tmp_path, wish):
    high = Candidate('cloud-en-quota', True, ready=False)
    remote = Candidate('gratuit-distant', False, advanced=False)
    local = Candidate('local-gratuit', False, local=True, advanced=False)
    select = pool(tmp_path, high, remote, local, chosen=high.id)
    choice, used = select.select_with_local_fallback(level=ADVANCED, write=True, gratuit=wish)
    assert used and choice.agent is local and choice.level == ECONOMY
    assert 'relais local' in choice.reason.lower() and 'niveau' in choice.reason.lower()
    if wish != 'exigence':
        assert 'exigée par vous' not in choice.reason


def test_local_write_relay_uses_closest_level_before_tiny_models(tmp_path):
    class StandardCandidate(Candidate):
        def levels(self):
            return [STANDARD]

    high = Candidate('cloud-en-quota', True, ready=False)
    small = Candidate('petit-local', False, local=True, advanced=False)
    standard = StandardCandidate('standard-local', False, local=True, advanced=False)
    select = pool(tmp_path, high, small, standard, chosen=high.id)
    choice, used = select.select_with_local_fallback(level=ADVANCED, write=True)
    assert used and choice.agent is standard and choice.level == STANDARD
    assert 'repli' in choice.reason.lower() and 'contrôler' in choice.reason
    standard.state = AgentStatus('unavailable', 'test')
    # New pool avoids cached availability from the first selection.
    select = pool(tmp_path, high, small, standard, chosen=high.id)
    choice, used = select.select_with_local_fallback(level=ADVANCED, write=True)
    assert used and choice.agent is small and choice.level == ECONOMY
    assert select.select_with_local_fallback(level=ADVANCED, write=False) == (None, False)


def test_d66_read_control_never_drops_required_competence_in_fallback(tmp_path):
    high = Candidate('cloud-en-quota', True, ready=False)
    low = Candidate('local-gratuit', False, local=True, advanced=False)
    select = pool(tmp_path, high, low, chosen=high.id)
    assert select.select_with_local_fallback(level=ADVANCED, write=False) == (None, False)


def test_d66_primary_competent_local_read_is_still_available(tmp_path):
    high = Candidate('cloud-en-quota', True, ready=False)
    local = Candidate('local-gratuit', False, local=True, advanced=True)
    select = pool(tmp_path, high, local, chosen=high.id)
    choice, used = select.select_with_local_fallback(level=ADVANCED, write=False, gratuit='exigence')
    assert choice.agent is local and choice.level == ADVANCED and not used


def test_d66_orchestrator_does_not_lower_control_after_provider_quota(world, monkeypatch):
    from orchestrator import Control, Suspended
    from test_orchestrator import Scripted

    def exhausted(*args):
        raise AgentError('quota', 'forfait épuisé')

    high = Scripted('cloud', frame=exhausted)
    low = Candidate('local-low', False, local=True, advanced=False)
    chain, run_id = world(high, low)
    chain.pool.set_enabled(low.id, True)
    monkeypatch.setenv('AI_COORDINATOR_LOCAL_FALLBACK', '1')
    review_step = next(s for s in world.runs.steps(run_id) if s['kind'] == 'review')
    with pytest.raises(Suspended):
        chain._ask(run_id, review_step, 'Contrôle indépendant', world.root, Control(), mode=READ, level=ADVANCED)
    assert high.calls == ['frame'] and low.called == 0


def test_d66_orchestrator_accepts_a_primary_that_recovers_during_fallback(world, monkeypatch):
    from agents import Choice, WRITE
    from orchestrator import Control
    from test_orchestrator import Scripted, good

    def exhausted(*args):
        raise AgentError('quota', 'forfait épuisé')

    high = Scripted('cloud', build=exhausted)
    recovered = Scripted('relève', build=good)
    chain, run_id = world(high, recovered)
    monkeypatch.setenv('AI_COORDINATOR_LOCAL_FALLBACK', '1')
    choices = iter([Choice(high, ADVANCED, 'premier'), None])
    monkeypatch.setattr(chain.pool, 'select', lambda **_: next(choices))
    monkeypatch.setattr(chain.pool, 'select_with_local_fallback', lambda **_: (Choice(recovered, ADVANCED, 'ressource revenue'), False))
    step = next(s for s in world.runs.steps(run_id) if s['kind'] == 'development')
    agent, result = chain._ask(run_id, step, 'Clarifier add', world.root, Control(), mode=WRITE, level=ADVANCED)
    assert agent is recovered and high.calls == ['write'] and recovered.calls == ['write']


def test_d66_local_fallback_prompt_does_not_follow_the_next_cloud_agent(world, monkeypatch):
    from agents import Choice, WRITE, STANDARD
    from orchestrator import Control
    from test_orchestrator import Scripted, good

    def exhausted(*args):
        raise AgentError('quota', 'forfait épuisé')

    local_prompts, recovered_prompts = [], []
    class Local(Candidate):
        def _run(self, prompt, *args):
            local_prompts.append(prompt)
            raise AgentError('invalid', 'réponse locale invalide')

    def repaired(cwd, prompt):
        recovered_prompts.append(prompt)
        return good(cwd, prompt)

    high = Scripted('cloud', build=exhausted)
    local = Local('local-gratuit', False, local=True, advanced=False)
    recovered = Scripted('relève', build=repaired)
    chain, run_id = world(high, local, recovered)
    chain.pool.set_enabled(local.id, True)
    monkeypatch.setenv('AI_COORDINATOR_LOCAL_FALLBACK', '1')
    choices = iter([Choice(high, STANDARD, 'premier'), None, Choice(recovered, ADVANCED, 'ressource revenue')])
    monkeypatch.setattr(chain.pool, 'select', lambda **_: next(choices))
    monkeypatch.setattr(chain.pool, 'select_with_local_fallback', lambda **_: (Choice(local, ECONOMY, 'relais local'), True))
    step = next(s for s in world.runs.steps(run_id) if s['kind'] == 'development')
    agent, _ = chain._ask(run_id, step, 'Clarifier add', world.root, Control(), mode=WRITE, level=STANDARD,
                          local_files=('calc.py',), reset=lambda: None)
    assert agent is recovered and len(local_prompts) == len(recovered_prompts) == 1
    assert local_prompts[0].count('Mode relais local autonome') == 1
    assert 'Mode relais local autonome' not in recovered_prompts[0]


@pytest.mark.parametrize('kind,write', [('review',False), ('correction',True)])
def test_d66_chosen_low_coordinator_cannot_bypass_the_required_step_level(world, kind, write):
    from orchestrator import Control, Suspended
    from agents import WRITE
    low = Candidate('local-low', False, local=True, advanced=False)
    chain, run_id = world(low)
    chain.pool.set_enabled(low.id, True)
    chain.pool.set_coordinator(low.id)
    step = next(s for s in world.runs.steps(run_id) if s['kind'] == kind)
    with pytest.raises(Suspended) as stopped:
        chain._ask(run_id, step, 'Contrôle ou correction exigeant', world.root, Control(),
                   mode=WRITE if write else READ, level=ADVANCED)
    assert not chain.runs.calls(run_id)
    assert stopped.value.waiting and chain.pool.select(**stopped.value.waiting) is None


def test_d66_chosen_low_coordinator_does_not_hide_competent_reviewer(world):
    from orchestrator import Control
    low = Candidate('local-low', False, local=True, advanced=False)
    high = Candidate('local-high', False, local=True, advanced=True)
    chain, run_id = world(low, high)
    chain.pool.set_enabled(low.id, True)
    chain.pool.set_enabled(high.id, True)
    chain.pool.set_coordinator(low.id)
    step = next(s for s in world.runs.steps(run_id) if s['kind'] == 'review')
    chosen, _ = chain._ask(run_id, step, 'Contrôle indépendant', world.root, Control(),
                           mode=READ, level=ADVANCED, prefer=low.id)
    assert chosen is high and [c['agent'] for c in chain.runs.calls(run_id)] == [high.id]

def test_strict_selection_and_wait_timer_do_not_include_underlevel_coordinator(tmp_path):
    import time
    low = Candidate('local-low', False, local=True, advanced=False, ready=False)
    high = Candidate('local-high', False, local=True, advanced=True, ready=False)
    then = time.time() + 600
    low.state = AgentStatus('quota', 'low', reset_at=then, retry_at=then)
    high.state = AgentStatus('quota', 'high', reset_at=then + 60, retry_at=then + 60)
    p = pool(tmp_path, low, high, chosen=low.id)
    assert p.next_reset(level=ADVANCED, strict_level=True) == then + 60
    assert p.next_retry(level=ADVANCED, strict_level=True) == then + 60
    assert p.eligible(level=ADVANCED, strict_level=True) == [high]
    low.state = AgentStatus('ready', 'low')
    p.status(low.id, refresh=True)
    assert p.select(level=ADVANCED, strict_level=True) is None
    assert p.select_with_local_fallback(level=ADVANCED, write=True, strict_level=True) == (None, False)
    assert p.select(level=ADVANCED).agent is low   # explicit legacy coordinator preference still available


def test_review_resume_waits_for_a_competent_agent_even_if_low_coordinator_is_ready(world, monkeypatch):
    import time
    from test_reliability import service
    low = Candidate('local-low', False, local=True, advanced=False)
    high = Candidate('local-high', False, local=True, advanced=True, ready=False)
    now = time.time()
    high.state = AgentStatus('quota', 'high', reset_at=now + 600)
    chain, run_id = world(low, high)
    chain.pool.set_enabled(low.id, True)
    chain.pool.set_enabled(high.id, True)
    chain.pool.set_coordinator(low.id)
    chain.runs.update_run(run_id, state='suspended', auto_resume=True, resume_at=now - 1,
                          waiting={'level': ADVANCED, 'write': False, 'strict_level': True})
    desk = service(world, chain)
    desk._balaye = True
    monkeypatch.setattr(chain, 'settle', lambda *_: None)
    started = []
    monkeypatch.setattr(desk, 'start', lambda run, **_: started.append(run))
    assert desk.resume_due(now=now) == [] and started == []
    assert chain.runs.run(run_id)['resume_at'] == pytest.approx(now + 660)
    high.state = AgentStatus('ready', 'high')
    chain.pool.status(high.id, refresh=True)
    assert desk.resume_due(now=now + 1) == [run_id] and started == [run_id]
    assert not chain.runs.calls(run_id)


@pytest.mark.parametrize('level', [ECONOMY + 1, ADVANCED])
def test_explicit_low_coordinator_reports_its_actual_level(tmp_path, level):
    low = Candidate('local-low', False, local=True, advanced=False)
    p = pool(tmp_path, low, chosen=low.id)
    c = p.lead(level=level)
    assert c.agent is low and c.level == ECONOMY and 'niveau' in c.reason.lower()


def test_explicit_coordinator_reports_the_actual_current_model_not_its_best(tmp_path):
    from agents import Model
    class Family(Candidate):
        models = (Model('low', ECONOMY, '', '', '', ''), Model('high', ADVANCED, '', '', '', ''))
        model = 'low'
    low = Family('local-family', False, local=True, advanced=True)
    p = pool(tmp_path, low, chosen=low.id)
    c = p.lead(level=ADVANCED)
    assert c.agent.model == 'low' and c.level == ECONOMY
    low.model = 'unknown'
    c = p.lead(level=ADVANCED)
    assert c.level == ECONOMY and 'non établi' in c.reason


def test_planning_call_records_the_actual_level_of_the_explicit_coordinator(world):
    from orchestrator import Control
    low = Candidate('local-low', False, local=True, advanced=False)
    chain, run_id = world(low)
    chain.pool.set_enabled(low.id, True)
    chain.pool.set_coordinator(low.id)
    step = next(s for s in world.runs.steps(run_id) if s['kind'] == 'planning')
    selected, _ = chain._ask(run_id, step, 'Préparer un plan', world.root, Control(),
                              mode=READ, level=ADVANCED, coordinator=True)
    assert selected is low
    assert chain.runs.calls(run_id)[0]['level'] == ECONOMY
    assert next(s for s in chain.runs.steps(run_id) if s['id'] == step['id'])['level'] == ECONOMY


def _record_fake_writing(world, writer, sha, *, count=1, kind='development'):
    from orchestrator import Control
    from agents import WRITE
    chain, run_id = world(writer)
    chain.pool.set_enabled(writer.id, True)
    step = next(s for s in world.runs.steps(run_id) if s['kind'] == kind)
    for _ in range(count):
        chain._ask(run_id, step, 'Écriture simulée', world.root, Control(), mode=WRITE, level=ADVANCED)
    detail = {'files': ['calc.py'], 'commit': sha} if kind == 'development' else {'defauts': [{'apres': sha}]}
    chain.runs.update_step(step['id'], state='completed', detail=detail)
    chain.runs.update_run(run_id, head_sha=sha, review={'commit': sha, 'verdict': 'changes', 'issues': [], 'criteria': []})
    return chain, run_id, step


def test_d66_refutation_targets_the_accepted_call_of_the_right_mission(world):
    writer = Candidate('writer', False)
    first, a, _ = _record_fake_writing(world, writer, 'a' * 40)
    second, b, _ = _record_fake_writing(world, writer, 'b' * 40)
    first._blame(first.runs.run(a))
    assert [r['ok'] for r in second.pool._results()['writer:write']] == [False, True]
    # Reopen the result journal and repeat the same decision: it is idempotent.
    first.pool = AgentPool(first.pool.path, [writer])
    first._blame(first.runs.run(a))
    assert [r['ok'] for r in first.pool._results()['writer:write']] == [False, True]


def test_d66_refutation_never_targets_an_ambiguous_multiple_writer_call(world):
    writer = Candidate('writer', False)
    chain, run, _ = _record_fake_writing(world, writer, 'a' * 40, count=2)
    chain._blame(chain.runs.run(run))
    assert [r['ok'] for r in chain.pool._results()['writer:write']] == [True, True]


def test_d66_refutation_never_targets_a_step_proved_on_another_commit(world):
    writer = Candidate('writer', False)
    chain, run, _ = _record_fake_writing(world, writer, 'a' * 40)
    chain.runs.update_run(run, head_sha='b' * 40)
    chain._blame(chain.runs.run(run))
    assert [r['ok'] for r in chain.pool._results()['writer:write']] == [True]


def test_d66_refutation_of_unrecorded_legacy_attempt_does_not_change_later_work(world):
    writer = Candidate('writer', False)
    chain, run, _ = _record_fake_writing(world, writer, 'a' * 40)
    # The association could be absent after a migration or after a rolling history expired.
    chain.pool.forget()
    chain.pool.record(writer.key, write=True, duration_s=0.1)
    chain._blame(chain.runs.run(run))
    assert [r['ok'] for r in chain.pool._results()['writer:write']] == [True]


def test_d66_refutation_targets_only_the_latest_committed_correction_round(world):
    writer = Candidate('writer', False)
    first, a, step = _record_fake_writing(world, writer, 'a' * 40, count=2, kind='correction')
    first.runs.update_step(step['id'], detail={'defauts': [{'apres': 'x' * 40}, {'apres': 'a' * 40}]})
    second, b, _ = _record_fake_writing(world, writer, 'b' * 40)
    first._blame(first.runs.run(a))
    assert [r['ok'] for r in second.pool._results()['writer:write']] == [True, False, True]


def test_d66_recording_a_journal_attempt_twice_is_idempotent(tmp_path):
    writer = Candidate('writer', False)
    p = pool(tmp_path, writer)
    attempt = ('mission', 12, 34)
    p.record(writer.key, write=True, attempt=attempt, duration_s=1)
    p.record(writer.key, write=True, attempt=attempt, duration_s=1)
    assert p.observed(writer.id, True)[''][:2] == (1, 1)
    p.refute_call(writer.id, attempt, 'contrôle')
    p.refute_call(writer.id, attempt, 'contrôle')
    assert p.observed(writer.id, True)[''][:2] == (0, 1)


def test_d66_unknown_versions_do_not_qualify_a_known_version(tmp_path):
    from agents import Model, STANDARD
    class Family(Candidate):
        models = (Model('local', ECONOMY, '', '', '', ''),)
        model = 'local'
    a = Family('local-low', False, local=True, advanced=False)
    p = pool(tmp_path, a)
    for _ in range(9):
        p.record(a.key, write=False, duration_s=1)
    p.record(a.key, write=False, model='version-2', error=AgentError('invalid', 'mauvaise réponse'))
    assert p.observed(a.id, False)['local'][:2] == (0, 1)
    assert not p.proven(a, STANDARD)


def test_d66_version_unknown_observations_do_not_skew_known_model_timing(tmp_path):
    a = Candidate('local', False)
    p = pool(tmp_path, a)
    p.record(a.key, write=True, duration_s=1000)
    p.record(a.key, write=True, duration_s=8, model='version-2')
    p.record(a.key, write=True, duration_s=1000)
    assert p.observed(a.id, True)[''] == (1, 1, 8)


def test_d66_failure_streak_does_not_accuse_a_new_model_of_old_version_failures(tmp_path):
    a = Candidate('local', False)
    p = pool(tmp_path, a)
    failure = AgentError('invalid', 'mauvaise réponse')
    p.record(a.key, write=True, model='version-1', error=failure)
    p.record(a.key, write=True, model='version-1', error=failure)
    p.record(a.key, write=True, model='version-2', error=failure)
    assert p.failing(a.key, write=True) == 1
    # Another real refusal with no version reported remains operational evidence.
    p.record(a.key, write=True, error=failure)
    assert p.failing(a.key, write=True) == 2


def test_d66_legacy_unversioned_observations_are_not_silently_deleted(tmp_path):
    a = Candidate('local', False)
    p = pool(tmp_path, a)
    p.record(a.key, write=True, duration_s=6)
    p.record(a.key, write=True, duration_s=8)
    assert p.observed(a.id, True)[''] == (2, 2, 7)


@pytest.mark.parametrize('bad', [
    {'broken': [{'ok': True, 'at': 1}]},
    {'bad:write': None},
    {'bad:write': [None]},
    {'bad:write': [{'ok': 'true', 'at': 'fresh'}]},
    {'bad:write': [{'ok': True, 'at': 'yesterday'}]},
    {'bad:write': [{'ok': True, 'at': 10**30, 'duration_s': 1}]},
    {'bad:write': [{'ok': True, 'at': 'fresh', 'duration_s': 'fast'}]},
])
def test_bad_observation_series_cannot_crash_d66_or_hide_good_peer(tmp_path, bad):
    import time
    p = pool(tmp_path, Candidate('bad', False), Candidate('good', False))
    path = p.path.with_name('resultats-agents.json')
    for rows in bad.values():
        for row in rows or []:
            if isinstance(row, dict) and row.get('at') == 'fresh':
                row['at'] = time.time()
    good = [{'ok': True, 'at': time.time(), 'duration_s': 3, 'model': '', 'why': ''}]
    path.write_text(json.dumps({**bad, 'good:write': good}), encoding='utf-8')
    assert p.observed('good', True)[''] == (1, 1, 3)
    assert p.observed('bad', True) == {}
    assert p.select(write=True) is not None
    assert path.exists() and json.loads(path.read_text(encoding='utf-8')) == {**bad, 'good:write': good}


def test_d66_quarantines_nested_corruption_without_losing_other_observations(tmp_path):
    import time
    p = pool(tmp_path, Candidate('bad', False), Candidate('good', False))
    path = p.path.with_name('resultats-agents.json')
    good = [{'ok': True, 'at': time.time(), 'duration_s': 3, 'model': '', 'why': ''}]
    old = {'bad:write': [None], 'good:write': good}
    path.write_text(json.dumps(old), encoding='utf-8')
    p.record('bad', write=True, duration_s=6)
    assert p.observed('bad', True)[''] == (1, 1, 6)
    assert p.observed('good', True)[''] == (1, 1, 3)
    preserved = list(tmp_path.glob('resultats-agents.json.abime-*'))
    assert len(preserved) == 1 and json.loads(preserved[0].read_text(encoding='utf-8')) == old
    p.record('bad', write=True, duration_s=7)
    assert len(list(tmp_path.glob('resultats-agents.json.abime-*'))) == 1

def test_d66_duplicate_identity_in_damaged_journal_is_not_two_successes(tmp_path):
    import time
    p = pool(tmp_path, Candidate('bad', False), Candidate('good', False))
    path = p.path.with_name('resultats-agents.json')
    row = {'ok': True, 'at': time.time(), 'duration_s': 1, 'attempt': ['r', 1, 2]}
    path.write_text(json.dumps({'bad:write': [row, row], 'good:write': [{'ok': True, 'at': time.time(), 'duration_s': 3}]}),
                    encoding='utf-8')
    assert p.observed('bad', True) == {}
    assert p.observed('good', True)[''] == (1, 1, 3)


def test_d66_damaged_journal_backup_is_not_duplicated_when_saving_fails(tmp_path, monkeypatch):
    import agents
    p = pool(tmp_path, Candidate('bad', False))
    path = p.path.with_name('resultats-agents.json')
    old = b'{"bad:write":[null]}'
    path.write_bytes(old)
    original = agents.keep
    monkeypatch.setattr(agents, 'keep', lambda *_a, **_k: (_ for _ in ()).throw(OSError('locked')))
    p.record('bad', write=True, duration_s=1)
    p.record('bad', write=True, duration_s=1)
    assert path.read_bytes() == old
    backups = list(tmp_path.glob('resultats-agents.json.abime-*'))
    assert len(backups) == 1 and backups[0].read_bytes() == old
    monkeypatch.setattr(agents, 'keep', original)
    p.record('bad', write=True, duration_s=1)
    assert len(list(tmp_path.glob('resultats-agents.json.abime-*'))) == 1
    assert p.observed('bad', True)[''] == (1, 1, 1)



@pytest.mark.parametrize('installed,qualified,wanted', [
    (['qwen2.5-coder:7b'], ['qwen2.5-coder:7b'], None),
    (['qwen2.5-coder:7b', 'qwen3.5:9b'], ['qwen2.5-coder:7b'], None),
    (['qwen2.5-coder:7b', 'qwen3.5:9b'], ['qwen2.5-coder:7b', 'qwen3.5:9b'], 'qwen3.5:9b'),
])
def test_explicit_local_model_that_failed_is_excluded(tmp_path, monkeypatch, installed, qualified, wanted):
    from agents import OllamaAgent
    agent = OllamaAgent('qwen2.5-coder:7b')
    monkeypatch.setattr(agent, 'status', lambda: AgentStatus('ready', 'test'))
    # The test must not depend on models or qualified digests actually installed
    # on the Windows host. Distinguish no relay, unqualified relay, qualified relay.
    monkeypatch.setattr(agent, 'offers', lambda: installed)
    monkeypatch.setattr(agent, 'verified_bounded_writers',
                        lambda names: {n: 'verified' for n in names} if all(n in qualified for n in names) else {})
    p = pool(tmp_path, agent, chosen='ollama')
    assert p.select(level=STANDARD, write=True).agent is agent
    result = p.select(level=STANDARD, write=True, exclude=(agent.key,))
    if wanted is None:
        assert result is None
    else:
        assert result.agent.model == wanted and result.agent.key != agent.key
        assert result.level == STANDARD
        assert p.select(level=STANDARD, write=True, exclude=(agent.key, result.agent.key)) is None
    assert p.select(level=STANDARD, write=True, exclude=(agent.id,)) is None
    assert p.select(level=ADVANCED, write=True, strict_level=True, exclude=(agent.key,)) is None
