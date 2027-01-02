"""Failures told apart, safe resume, evidence-based review and catalogue decisions."""
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime

import pytest

import orchestrator
import reflection
from agents import AgentError, AgentPool, AgentStatus, _failure
from ai_coordinator_gui.services.coordination import CoordinationService
from coordinator import Store
from reflection import reflect
from test_orchestrator import Scripted, TEST, bad, good, sh, step, verdict  # noqa: F401


@pytest.mark.parametrize('text, kind', [
    ('API Error: 529 overloaded, rate limited', 'transient'), ('fetch failed: ECONNRESET', 'transient'),
    ('request timed out', 'timeout'), ('ETIMEDOUT', 'timeout'),
    ('HTTP 504 Gateway Timeout', 'transient'),
    ('Unable to connect. Is the computer able to access the url?', 'transient'),      # OpenCode, network cut on 24/12
    ('You have hit your usage limit', 'quota'), ('429 Too Many Requests', 'quota'),
    ('Credit balance is too low', 'credits'), ('insufficient_quota: check your plan and billing', 'credits'),
    ('Please sign in with /login', 'auth'), ('model is not available', 'unavailable'),
    ('maximum output tokens exceeded', 'output_limit'), ("You've hit your session limit · resets 3am", 'quota'),
    ('OAuth token has expired', 'auth'), ('socket hang up', 'transient'), ('The model x does not exist', 'unavailable'),
    ('Selected model is at capacity. Please try a different model.', 'transient'), ('Something odd at line 1502', 'failed')])
def test_failures_are_told_apart(text, kind):
    assert _failure(text, 'x').kind == kind


def test_failure_classification_keeps_provider_retry_and_quota_reset():
    before = time.time()
    transient = _failure('{"error":"503 busy","retry_after":30}', 'x')
    quota = _failure('{"error":"usage limit","resetsAt":1798324766}', 'x')
    assert transient.kind == 'transient' and transient.retry_at == pytest.approx(before + 30, abs=1)
    assert quota.kind == 'quota' and quota.reset_at == 1798324766
    deadline = datetime.now(timezone.utc) + timedelta(seconds=30)
    header = _failure('HTTP 503 busy\nRetry-After: ' + format_datetime(deadline), 'x')
    assert header.kind == 'transient'
    assert header.retry_at == pytest.approx(deadline.timestamp(), abs=1)


def raising(*errors):
    left = list(errors)

    def build(cwd, prompt):
        if left:
            raise left.pop(0)
        good(cwd, prompt)
    return build


def test_transient_failure_fails_over_without_waiting_or_retrying_same_agent(world):
    import threading

    class WaitSpy:
        def __init__(self):
            self.event = threading.Event()
            self.waits = []

        def is_set(self):
            return self.event.is_set()

        def wait(self, timeout=None):
            self.waits.append(timeout)
            if timeout is not None and timeout >= 30:
                pytest.fail('transient failure waited for a provider backoff')
            return self.event.wait(timeout)

    control = orchestrator.Control()
    control.event = WaitSpy()
    outage = AgentError('transient', '503', retry_at=time.time() + 30)
    first = Scripted('a', build=raising(outage))
    second = Scripted('b', build=good)
    chain, run_id = world(first, second)
    assert chain.execute(run_id, control) == 'delivered'
    assert first.calls.count('write') == second.calls.count('write') == 1
    assert first.calls.count('plan') == 1
    assert not [delay for delay in control.event.waits if delay is not None and delay >= 30]


@pytest.mark.parametrize('kind', ['quota', 'output_limit', 'unavailable', 'auth', 'transient', 'timeout'])
def test_each_provider_failure_class_fails_over_without_losing_the_plan(world, kind):
    options = {'reset_at': time.time() + 1000} if kind == 'quota' else {}
    if kind == 'transient':
        options = {'retry_at': time.time() + 1000}
    error = AgentError(kind, 'synthetic provider failure', **options)

    def partial(cwd, prompt):
        (cwd / 'calc.py').write_text('partial failure output', encoding='utf-8')
        raise error

    first, second = Scripted('a', build=partial), Scripted('b', build=good)
    chain, run_id = world(first, second)
    assert chain.execute(run_id) == 'delivered'
    run = world.runs.run(run_id)
    assert first.calls.count('plan') == 1 and second.calls.count('plan') == 0
    assert first.calls.count('write') == second.calls.count('write') == 1
    assert 'a + b' in sh(world.root, 'show', run['branch'] + ':calc.py')
    assert run['spent_unknown'] == ''


def service(world, chain):
    result = CoordinationService(world.store, world.tmp / 'donnees', list(chain.pool.agents.values()))
    result.runs, result.pool, result.engine = world.runs, chain.pool, chain
    return result


def test_resume_waits_for_the_plan_and_never_spends(world):
    reset = time.time() + 1000
    dev = Scripted('dev', build=raising(AgentError('quota', 'épuisé', reset_at=reset)))
    chain, run_id = world(dev)
    assert chain.execute(run_id) == 'suspended'
    assert world.runs.run(run_id)['resume_at'] == pytest.approx(reset + orchestrator.RESUME_MARGIN_S)
    desk = service(world, chain)
    assert desk.resume_due(now=reset) == []  # too early
    from agents import AgentStatus
    dev.state = AgentStatus('unavailable', 'Crédits payants actifs')  # would cost money
    assert desk.resume_due(now=reset + 61) == []
    assert world.runs.run(run_id)['resume_at'] is None and dev.calls.count('write') == 1
    dev.state = AgentStatus('ready', 'ok')
    world.runs.update_run(run_id, resume_at=reset)
    assert desk.resume_due(now=reset + 61) == [run_id]
    desk._active[run_id][0].join(60)
    run = world.runs.run(run_id)
    assert run['state'] == 'delivered' and run['resumes'] == 1


@pytest.mark.parametrize('recovers', [True, False])
def test_timeout_without_a_replacement_gets_only_one_automatic_resume(world, recovers):
    dev = Scripted('dev', build=raising(AgentError('timeout', 'délai dépassé')))
    chain, run_id = world(dev)
    assert chain.execute(run_id) == 'suspended'
    retry_at = world.runs.run(run_id)['resume_at']
    assert retry_at == pytest.approx(time.time() + orchestrator.RESUME_MARGIN_S, abs=1)
    assert dev.calls.count('plan') == 1 and dev.calls.count('write') == 1

    dev.build = good if recovers else raising(AgentError('timeout', 'toujours indisponible'))
    chain.pool._cache.clear()
    desk = service(world, chain)
    assert desk.resume_due(now=retry_at + 1) == [run_id]
    desk._active[run_id][0].join(60)
    run = world.runs.run(run_id)
    assert run['state'] == ('delivered' if recovers else 'suspended') and run['resumes'] == 1
    assert dev.calls.count('plan') == 1 and dev.calls.count('write') == 2
    if not recovers:
        assert run['resume_at'] is None


def test_a_complete_mission_can_run_with_only_a_free_alternative(world):
    alternative = Scripted('opencode', build=good)
    alternative.subscription = False
    chain, run_id = world(alternative)
    chain.pool.set_enabled('opencode', True)
    assert all(agent.id not in ('claude', 'codex') for agent in chain.pool.agents.values())
    assert chain.execute(run_id) == 'delivered'
    run = world.runs.run(run_id)
    assert run['spent_unknown'] == ''
    assert 'a + b' in sh(world.root, 'show', run['branch'] + ':calc.py')
    assert alternative.calls.count('write') == 1


def test_a_limit_met_again_at_once_or_a_refusal_stops_the_automatic_resume(world):
    reset = time.time() + 1000
    chain, run_id = world(Scripted('dev', build=raising(AgentError('quota', 'x', reset_at=reset))))
    world.runs.update_run(run_id, resumed_at=time.time(), resumes=1)
    assert chain.execute(run_id) == 'suspended' and world.runs.run(run_id)['resume_at'] is None
    chain, run_id = world(Scripted('dev', build=raising(AgentError('quota', 'x', reset_at=reset))))
    service(world, chain).set_auto_resume(run_id, False)
    assert chain.execute(run_id) == 'suspended' and world.runs.run(run_id)['resume_at'] is None


def test_an_announced_hour_that_was_wrong_is_waited_again_and_said_so(world, monkeypatch):
    """Seen with OpenCode on 24/12: back at the hour it gave, refused at once, with a new hour one hour later."""
    reset = time.time() + 3900
    dev = Scripted('dev', build=raising(AgentError('quota', 'x', reset_at=reset)))
    chain, run_id = world(dev)
    world.runs.update_run(run_id, resumed_at=time.time(), resumes=1)
    assert chain.execute(run_id) == 'suspended'
    said = ' '.join(e['message'] for e in world.runs.events(run_id))
    assert 'arrêtée' not in said and 'repartira seule' in said
    desk = service(world, chain)
    assert desk.resume_due() == []                       # the refusal is respected until its new hour
    dev.build = good
    chain.pool._cache.clear()                            # what the passing of that hour does
    assert desk.resume_due(time.time() + 4000) == [run_id]
    desk._active[run_id][0].join(60)
    assert world.runs.run(run_id)['state'] == 'delivered'


@pytest.mark.parametrize('announced, back, tries', [
    (lambda now: None, 5, 8),                # refused without an hour
    (lambda now: now - 60, 3, 8),            # an hour already past
    (lambda now: now + 3600, 5, 8),          # an hour wrong each time, one hour later
    ('ready', 5, 8),                         # said available by its own reading, refused when asked to work
    (lambda now: None, None, 9)])            # never back: neither a loop nor a silent wait
def test_what_a_provider_announces_wrongly_neither_loops_nor_gives_up(world, monkeypatch, announced, back, tries):
    real, ahead = time.time, [0.0]
    monkeypatch.setattr(time, 'time', lambda: real() + ahead[0])
    begun = time.time()

    def build(cwd, prompt):
        if back is None or time.time() - begun < back * 3600:
            raise AgentError('quota', 'limite', reset_at=None if announced == 'ready' else announced(time.time()))
        good(cwd, prompt)
    dev = Scripted('dev', build=build)
    chain, run_id = world(dev, commands=())
    desk = service(world, chain)
    chain.execute(run_id)
    while ahead[0] < 30 * 3600 and world.runs.run(run_id)['state'] != 'delivered':
        ahead[0] += 1200
        if announced == 'ready':
            assert chain.pool.status('dev', refresh=True).ready
        for one in desk.resume_due():
            desk._active[one][0].join(60)
    run = world.runs.run(run_id)
    assert dev.calls.count('write') <= tries and dev.calls.count('plan') == 1
    if back:
        assert run['state'] == 'delivered' and ahead[0] < (2 * back + 1) * 3600
        return
    assert run['state'] == 'suspended' and run['waiting'] is None and run['resume_at'] is None
    assert 'arrêtée' in ' '.join(e['message'] for e in world.runs.events(run_id))
    dev.build = good                         # the user asks again: the past resumes no longer count
    ahead[0] += 3600
    desk.start(run_id)
    desk._active[run_id][0].join(60)
    assert world.runs.run(run_id)['state'] == 'delivered' and world.runs.run(run_id)['resumes'] == 0


def test_the_reviewer_is_told_of_files_the_plan_did_not_foresee(world):
    seen = []

    def build(cwd, prompt):
        good(cwd, prompt)
        (cwd / 'surprise.py').write_text('x = 1\n', encoding='utf-8')
    reviewer = Scripted('relecteur')
    original = reviewer._run
    reviewer._run = lambda prompt, *a: (seen.append(prompt), original(prompt, *a))[1]
    chain, run_id = world(Scripted('dev', build=build), reviewer)
    assert chain.execute(run_id) == 'delivered'
    told = [p for p in seen if '"alertes"' in p]
    assert told and 'Fichier modifié sans avoir été prévu par le plan : surprise.py' in told[-1]
    assert 'prévu par le plan : calc.py' not in told[-1]


def test_a_long_mission_crosses_as_many_limits_as_it_needs(world, monkeypatch):
    real, ahead, done = time.time, [0.0], []
    monkeypatch.setattr(time, 'time', lambda: real() + ahead[0])
    begun = time.time()

    def build(cwd, prompt):
        due = begun + len(done) * 5 * 3600       # one lot for each five-hour window
        if time.time() < due:
            raise AgentError('quota', 'limite', reset_at=due)
        (cwd / f'l{len(done)}.txt').write_text('x', encoding='utf-8')
        done.append(1)
        good(cwd, prompt)
    dev = Scripted('dev', build=build, plan=[step(i, files=(f'l{i}.txt', 'calc.py')) for i in range(6)])
    chain, run_id = world(dev, lots=[f'Lot {i}' for i in range(6)], commands=())
    desk = service(world, chain)
    chain.execute(run_id)
    while ahead[0] < 40 * 3600 and world.runs.run(run_id)['state'] != 'delivered':
        ahead[0] += 1200
        for one in desk.resume_due():
            desk._active[one][0].join(60)
    assert world.runs.run(run_id)['state'] == 'delivered' and len(done) == 6 and dev.calls.count('plan') == 1


def test_an_unproven_defect_does_not_block_and_a_forgotten_criterion_is_said(world):
    def review(cwd):
        return {'verdict': 'changes', 'summary': 'Relu', 'criteria': [], 'issues': [
            {'severity': 'blocking', 'file': 'calc.py', 'description': 'douteux', 'evidence': ''},
            {'severity': 'blocking', 'file': 'absent.py', 'description': 'inventé', 'evidence': 'f()'}]}
    chain, run_id = world(Scripted('dev', build=good), Scripted('relecteur', review=review))
    assert chain.execute(run_id) == 'delivered'
    run = world.runs.run(run_id)
    assert run['corrections'] == 0 and {i['severity'] for i in run['review']['issues']} == {'minor'}
    assert run['review']['criteria'] == [{'criterion': 'add fonctionne', 'status': 'unverified',
                                          'evidence': 'Non examiné par le contrôle.'}]


def test_reviewer_is_told_that_a_test_disappeared(world):
    seen = []

    def build(cwd, prompt):
        good(cwd, prompt)
        (cwd / 'test_calc.py').write_text('from calc import add\ndef helper():\n    return add(1, 1)\n',
                                          encoding='utf-8')
    reviewer = Scripted('relecteur')
    original = reviewer._run
    reviewer._run = lambda prompt, *a: (seen.append(prompt), original(prompt, *a))[1]
    chain, run_id = world(Scripted('dev', build=build), reviewer, commands=())
    chain.execute(run_id)
    assert '1 test(s) de moins' in seen[0]


def test_catalogue_tools_really_run_and_refused_ones_are_corrected(world):
    writes = []

    def build(cwd, prompt):
        writes.append(prompt)
        good(cwd, prompt)
        (cwd / 'requirements.txt').write_text('leftpad==1\n' if len(writes) == 1 else 'autre==1\n',
                                              encoding='utf-8')
    # This case prepares its own framing below. Do not leave an unused queued
    # fixture mission in front of it now that creation enforces the project queue.
    chain, _ = world(Scripted('dev', build=build), Scripted('relecteur'), prepare=False)
    payload = {f: [] for f in Store.FRAMING_FIELDS} | {
        'objective': 'x', 'lots': ['A'], 'acceptance': ['add'], 'tools': ['Contrôle | utiliser | utile']}
    framing = world.store.add_framing(world.project, 'idée', payload)
    world.store.decide_framing(framing, 'approved', 'Moi', 'ok')
    run_id = chain.create(framing, world.root, [], {
        'checks': [{'name': 'Contrôle', 'argv': [sys.executable, '-c', 'print("lancé")']}],
        'choices': payload['tools'], 'forbidden': ['leftpad']})
    assert chain.execute(run_id) == 'delivered'
    run = world.runs.run(run_id)
    assert run['tests']['results'][0]['tool'] == 'Contrôle' and 'lancé' in run['tests']['results'][0]['output']
    assert run['corrections'] == 1 and 'leftpad' in writes[1]
    report = open(run['report'], encoding='utf-8').read()
    assert '## Outils du catalogue' in report and 'aucun test du projet' in report.lower()


def test_a_tool_runs_only_when_concerned_and_only_its_new_findings_block(world):
    """Old findings of a tool are not the mission's; one more is, and is corrected."""
    writes = []

    def build(cwd, prompt):
        writes.append(prompt)
        good(cwd, prompt)
        (cwd / 'extra.py').write_text('BAD = 1\n' if len(writes) == 1 else 'ok = 1\n', encoding='utf-8')
    # This case prepares its own framing below. Do not leave an unused queued
    # fixture mission in front of it now that creation enforces the project queue.
    chain, _ = world(Scripted('dev', build=build), Scripted('relecteur'), prepare=False)
    count = ('import pathlib, sys; n = 5 + sum("BAD" in p.read_text() for p in pathlib.Path(".").glob("*.py")); '
             'print(f"Found {n} errors."); sys.exit(1)')
    framing = world.store.add_framing(world.project, 'idée', {f: [] for f in Store.FRAMING_FIELDS} | {
        'objective': 'x', 'lots': ['A'], 'acceptance': ['add']})
    world.store.decide_framing(framing, 'approved', 'Moi', 'ok')
    run_id = chain.create(framing, world.root, [], {'choices': [], 'forbidden': [], 'checks': [
        {'name': 'Ruff', 'argv': [sys.executable, '-c', count], 'url': 'https://github.com/astral-sh/ruff', 'only': '.py'},
        {'name': 'Pour Go', 'argv': [sys.executable, '-c', 'raise SystemExit(1)'], 'only': '.go'}]})
    assert chain.execute(run_id) == 'delivered'
    run = world.runs.run(run_id)
    assert run['corrections'] == 1 and '1 point(s) de plus' in writes[1]
    assert [r['tool'] for r in run['tests']['results']] == ['Ruff']
    assert any('Pour Go non lancé' in e['message'] for e in world.runs.events(run_id))


def test_an_analysis_does_not_run_the_same_tests_twice(world, monkeypatch):
    calls = []
    real = orchestrator.run_commands
    monkeypatch.setattr(orchestrator, 'run_commands', lambda *a, **k: (calls.append(1), real(*a, **k))[1])
    chain, run_id = world(Scripted('dev', plan=[step(0, changes_files=False)], frame=lambda c, p: 'constat'))
    assert chain.execute(run_id) == 'delivered' and len(calls) == 1


def test_the_coordinator_reads_the_catalogue_and_the_answer_is_enforced(world):
    prompts = []

    def frame(cwd, prompt):
        prompts.append(prompt)
        return {f: [] for f in Store.FRAMING_FIELDS + ('proposal', 'critique', 'method', 'choices')} | {
            'objective': 'But', 'acceptance': ['ok'], 'lots': ['A'], 'tools': ['T1 | écarter | hors sujet']}
    desk = CoordinationService(world.store, world.tmp / 'donnees', [Scripted('chef', frame=frame)])
    desk.reflect(world.project, str(world.root), 'Contrôler le code : cherche les défauts')
    payload = world.store.framings(world.project)[-1]['payload']
    assert 'offered_tools' in prompts[0] and 'changements récents' in prompts[0]
    assert payload['tools'][0] == 'compileall | écarter | hors sujet'


def test_an_unreadable_catalogue_is_said_and_does_not_block(world):
    prompts = []

    def frame(cwd, prompt):
        prompts.append(prompt)
        return {f: [] for f in Store.FRAMING_FIELDS + ('proposal', 'critique', 'method', 'choices')} | {
            'objective': 'But', 'acceptance': ['ok'], 'lots': ['A']}
    broken = world.tmp / 'casse.db'
    broken.write_bytes(b'pas une base' * 200)
    desk = CoordinationService(world.store, world.tmp / 'donnees', [Scripted('chef', frame=frame)], broken)
    desk.reflect(world.project, str(world.root), 'Une demande')
    assert 'aucun outil' in prompts[0]


def test_reflection_fails_over_with_the_same_context_and_without_waiting(world):
    seen = []

    def failed(cwd, prompt):
        seen.append(('a', prompt))
        raise AgentError('transient', '503', retry_at=time.time() + 30)

    def frame(cwd, prompt):
        seen.append(('b', prompt))
        return {f: [] for f in Store.FRAMING_FIELDS + ('proposal', 'critique', 'choices')} | {
            'objective': 'But', 'acceptance': ['ok'], 'lots': ['A']}
    pool = AgentPool(world.tmp / 'agents.json', [
        Scripted('chef', frame=failed), Scripted('relève', frame=frame)])
    _, agent = reflect(world.store, world.project, world.root, 'x', pool)
    assert agent == 'relève' and [entry[0] for entry in seen] == ['a', 'b']
    assert '"idea": "x"' in seen[0][1] and seen[0][1] == seen[1][1]


def test_reflection_suspends_without_persisting_a_partial_draft(world):
    def exhausted(cwd, prompt):
        raise AgentError('quota', 'forfait épuisé', reset_at=time.time() + 600)

    agent = Scripted('seul', frame=exhausted)
    pool = AgentPool(world.tmp / 'agents.json', [agent])
    with pytest.raises(AgentError, match='Aucun autre agent compétent'):
        reflect(world.store, world.project, world.root, 'demande à conserver', pool)
    assert agent.calls == ['frame'] and world.store.framings(world.project) == []


def test_second_opinion_fails_over_only_to_another_competent_agent(world):
    author = Scripted('auteur')
    broken = Scripted('avis-indispo')
    broken._run = lambda *args: (_ for _ in ()).throw(AgentError('timeout', 'délai'))
    replacement = Scripted('avis')
    pool = AgentPool(world.tmp / 'agents.json', [author, broken, replacement])
    payload = {f: [] for f in Store.FRAMING_FIELDS}
    payload['objective'] = 'But'
    world.store.add_framing(world.project, 'demande', payload)
    framing = world.store.framings(world.project)[-1]
    agent, opinion = reflection.second_opinion(
        framing, world.root, pool, author='auteur')
    assert agent == 'avis' and opinion['verdict'] == 'reserve'
    assert broken.calls == [] and replacement.calls == ['opinion']


def test_second_opinion_does_not_downgrade_to_an_incompetent_agent(world):
    author, weak = Scripted('auteur'), Scripted('faible', advanced=False)
    pool = AgentPool(world.tmp / 'agents.json', [author, weak])
    payload = {f: [] for f in Store.FRAMING_FIELDS}
    payload['objective'] = 'But'
    world.store.add_framing(world.project, 'demande', payload)
    framing = world.store.framings(world.project)[-1]
    with pytest.raises(AgentError, match='Aucune autre IA autorisée'):
        reflection.second_opinion(framing, world.root, pool, author='auteur')
    assert weak.calls == []


@pytest.mark.parametrize('text, kind', [
    ('API response: 429 rate limit reached', 'quota'),
    ('Error: response status 429, usage limit reached', 'quota'),
    ('response body: credit balance is too low, limit', 'credits'),
    ('output token limit reached', 'output_limit'), ('response was truncated', 'output_limit')])
def test_a_refusal_quoting_a_response_is_not_an_output_limit(text, kind):
    assert _failure(text, 'x').kind == kind


def test_an_outage_of_the_only_agent_resumes_alone_a_few_times(world):
    outage = [AgentError('transient', '503') for _ in range(9)]
    dev = Scripted('dev', build=raising(*outage))
    chain, run_id = world(dev)
    desk, delays = service(world, chain), []
    assert chain.execute(run_id) == 'suspended'
    while world.runs.run(run_id)['resume_at']:
        due = world.runs.run(run_id)['resume_at']
        delays.append(round(due - time.time(), -1))
        assert desk.resume_due(now=due + 1) == [run_id]
        desk._active[run_id][0].join(60)
    assert delays == [60, 120, 240]  # bounded, then the user decides
    assert dev.calls.count('write') == 4 and dev.calls.count('plan') == 1


def test_framing_retries_once_when_nobody_can_take_over(world, monkeypatch):
    monkeypatch.setattr(reflection, 'OUTAGE_WAIT_S', 0.0)
    pool, tries = AgentPool(world.tmp / 'seul.json', [Scripted('a')]), []

    def work(agent):
        tries.append(agent.id)
        raise AgentError('transient', '503')

    with pytest.raises(AgentError):
        reflection._call(pool, pool.agents['a'], work, select=lambda excluded: pool.coordinator(exclude=excluded))
    assert tries == ['a', 'a']


def test_takeover_is_reused_only_for_itself_and_other_requests_read_everything(world):
    from workspace import RESUME, request
    prompts = []

    def frame(cwd, prompt):
        prompts.append(prompt)
        fields = {f: [] for f in Store.FRAMING_FIELDS + Store.OPTIONAL_FRAMING_FIELDS}
        # A complete documentary takeover explicitly attributes each surveyed
        # row. An omitted R-id is intentionally not reusable (D65).
        releve = json.loads(prompt.split('--- DONNÉES ---\n')[1]).get('releve', '')
        lignes = [f'route | ajouter | {ident} | {texte}' for ident, texte in (
            l.split(' ', 1) for l in releve.splitlines() if l.startswith('R'))
            if not texte.startswith('#')]
        return fields | {'objective': 'x', 'acceptance': ['a'], 'method': lignes}

    (world.root / 'TASKS.md').write_text('# Suivi\n- chantier-temoin\n', encoding='utf-8')
    sh(world.root, 'add', '--', 'TASKS.md')
    sh(world.root, 'commit', '-m', 'suivi')
    desk = CoordinationService(world.store, world.tmp / 'donnees', [Scripted('chef', frame=frame)])
    project, root = world.store.add_project('Q', 'repo'), str(world.root)
    ordinary = desk.reflect(project, root, 'Corrige une faute')
    takeover = desk.reflect(project, root, request(RESUME))
    assert takeover != ordinary and len(prompts) == 2          # a request is never taken for a takeover
    assert desk.reflect(project, root, request(RESUME)) == takeover and len(prompts) == 2
    desk.reflect(project, root, 'Quels chantiers restent ?')
    data = [json.loads(p.split('--- DONNÉES ---\n')[1]) for p in prompts]
    assert all(any('chantier-temoin' in source['text'] for source in data[i]['sources'].values())
               for i in (0, 2))  # ordinary requests actually read the source
    assert 'chantier-temoin' in data[1]['releve']     # takeover reads it via the exact documentary survey
    assert desk.reflect(project, root, request(RESUME)) == takeover and len(prompts) == 3
    (world.root / 'NOTES.md').write_text('# Notes\n- nouveau-fait\n', encoding='utf-8')
    sh(world.root, 'add', '--', 'NOTES.md')
    sh(world.root, 'commit', '-m', 'notes')
    desk.reflect(project, root, request(RESUME))               # not approved: nothing known is left out
    assert 'nouveau-fait' in prompts[-1] and 'chantier-temoin' in prompts[-1]
    world.store.decide_framing(world.store.framings(project)[-1]['id'], 'approved', 'U', 'ok')
    (world.root / 'NOTES.md').write_text('# Notes\n- autre-fait\n', encoding='utf-8')
    sh(world.root, 'commit', '-am', 'notes')
    desk.reflect(project, root, request(RESUME))               # approved: only what changed is read again
    data = json.loads(prompts[-1].split('--- DONNÉES ---\n')[1])
    sources = '\n'.join(source['text'] for source in data['sources'].values())
    assert 'autre-fait' in sources and 'chantier-temoin' not in sources
    assert 'chantier-temoin [TASKS.md:2]' in data['project_method']  # existing decision stays available


def test_unchanged_takeover_with_omitted_survey_row_is_not_reused(world):
    from workspace import RESUME, request
    prompts = []

    def frame(cwd, prompt):
        prompts.append(prompt)
        fields = {f: [] for f in Store.FRAMING_FIELDS + Store.OPTIONAL_FRAMING_FIELDS}
        # A formally valid response deliberately fails to account for the R-id.
        return fields | {'objective': 'x', 'acceptance': ['a'], 'method': ['route | ajouter | - | Chantier A']}

    (world.root / 'TASKS.md').write_text('# Suivi\n- chantier-temoin\n', encoding='utf-8')
    sh(world.root, 'add', '--', 'TASKS.md')
    sh(world.root, 'commit', '-m', 'suivi')
    desk = CoordinationService(world.store, world.tmp / 'donnees', [Scripted('chef', frame=frame)])
    project, root = world.store.add_project('Q', 'repo'), str(world.root)
    first = desk.reflect(project, root, request(RESUME))
    assert desk.reprise_inchangee(project, root) is None
    second = desk.reflect(project, root, request(RESUME))
    assert first != second and len(prompts) == 2
    assert all('chantier-temoin' in json.loads(p.split('--- DONNÉES ---\n')[1])['releve']
               for p in prompts)


@pytest.mark.skipif(os.name != 'nt', reason='Les jonctions NTFS n’existent que sous Windows')
@pytest.mark.parametrize('interrupted', [True, False])
def test_a_junction_left_by_an_agent_never_reaches_files_outside_the_mission(world, interrupted):
    import _winapi
    outside = world.tmp / 'dehors'
    outside.mkdir()
    (outside / 'personnel.txt').write_text('CONTENU PERSONNEL', encoding='utf-8')
    prompts = []

    def linking(cwd, prompt):
        good(cwd, prompt)
        _winapi.CreateJunction(str(outside), str(cwd / 'lien'))
        if interrupted:
            raise AgentError('timeout', 'interrompu')

    def finishing(cwd, prompt):
        prompts.append(prompt)
        assert not os.path.lexists(cwd / 'lien')
        good(cwd, prompt)

    chain, run_id = world(Scripted('a', build=linking), Scripted('b', build=finishing))
    assert chain.execute(run_id) == 'delivered'
    assert (outside / 'personnel.txt').read_text(encoding='utf-8') == 'CONTENU PERSONNEL'
    assert prompts and 'CONTENU PERSONNEL' not in prompts[0]
    assert 'lien' not in sh(world.root, 'ls-tree', '-r', '--name-only', world.runs.run(run_id)['branch'])


@pytest.mark.skipif(os.name != 'nt', reason='Les jonctions NTFS n’existent que sous Windows')
def test_a_folder_replaced_by_a_junction_is_restored_without_writing_outside(world):
    import _winapi
    outside = world.tmp / 'dehors'
    outside.mkdir()
    (world.root / 'data').mkdir()
    (world.root / 'data' / 'a.txt').write_text('projet', encoding='utf-8')
    sh(world.root, 'add', '--', 'data')
    sh(world.root, 'commit', '-m', 'data')

    def swapping(cwd, prompt):
        (cwd / 'data' / 'a.txt').unlink()
        (cwd / 'data').rmdir()
        _winapi.CreateJunction(str(outside), str(cwd / 'data'))
        raise AgentError('timeout', 'interrompu')

    chain, run_id = world(Scripted('a', build=swapping), Scripted('b', build=good))
    assert chain.execute(run_id) == 'delivered'
    assert list(outside.iterdir()) == []
    assert sh(world.root, 'show', world.runs.run(run_id)['branch'] + ':data/a.txt').strip() == 'projet'


def test_requirements_are_read_once_then_only_what_changed_and_reach_the_missions(world):
    from workspace import RESUME, request
    lus, demandes = [], []

    def frame(cwd, prompt):
        if '"enonces"' in prompt:
            texte = json.loads(prompt.split('--- DONNÉES ---\n')[1])['enonces']
            lus.append(texte)
            ids = ', '.join(line.split()[0] for line in texte.splitlines() if not line.startswith('=='))
            # Do not invent a numeric reading label in the requirement itself:
            # D65 checks every figure against the source statements.
            return {'elements': [{'ref': '@x', 'phase': 'exigences', 'texte': 'Règles de la passerelle et du tapis', 'ids': ids}],
                    'rattachees': [], 'exclues': [], 'contradictions': []}
        demandes.append(prompt)
        fields = {f: [] for f in Store.FRAMING_FIELDS + Store.OPTIONAL_FRAMING_FIELDS}
        releve = json.loads(prompt.split('--- DONNÉES ---\n')[1]).get('releve', '')
        lignes = [f'route | ajouter | {ident} | {texte}' for ident, texte in (
            l.split(' ', 1) for l in releve.splitlines() if l.startswith('R'))
            if not texte.startswith('#')]
        return fields | {'objective': 'x', 'acceptance': ['a'], 'method': lignes}

    def ecrit(**fichiers):
        for nom, contenu in fichiers.items():
            (world.root / f'{nom}.md').write_text(contenu, encoding='utf-8')
            sh(world.root, 'add', '--', f'{nom}.md')
        sh(world.root, 'commit', '-m', 'docs')
    regles = '# Exigences\n\n- La passerelle reste sur 127.0.0.1.\n- Un tapis fait 42 m au plus.\n'
    ecrit(TASKS='# Suivi\n- chantier\n', EXIGENCES=regles)
    desk = CoordinationService(world.store, world.tmp / 'donnees', [Scripted('chef', frame=frame)])
    project, root = world.store.add_project('Q', 'repo'), str(world.root)
    premier = desk.reflect(project, root, request(RESUME))
    assert len(lus) == 1 and '127.0.0.1' in lus[0] and len(demandes) == 1 and 'Règles de la passerelle et du tapis' in demandes[0]
    assert desk.reflect(project, root, request(RESUME)) == premier and len(lus) == 1
    world.store.decide_framing(premier, 'approved', 'U', 'ok')
    items = desk.method(project)['items']
    assert desk._couverture(project, items, root, True)['exigences'] | {'a_lire': 0, 'raisons': 0} == {
        'total': 2, 'gardes': 2, 'exclus': 0, 'non_lus': 0, 'a_lire': 0, 'raisons': 0}
    desk.reflect(project, root, 'Pose un tapis de 50 m')
    assert 'Un tapis fait 42 m au plus. [EXIGENCES.md:4]' in json.loads(demandes[-1].split('--- DONNÉES ---\n')[1])['project_method']
    ecrit(EXIGENCES=regles.replace('42 m', '40 m'))
    avant = len(demandes)
    second = desk.reflect(project, root, request(RESUME))      # nothing new to follow: one short call, no takeover
    assert second != premier and len(lus) == 2 and len(demandes) == avant and '40 m' in lus[1] and '127.0.0.1' not in lus[1]
    world.store.decide_framing(second, 'approved', 'U', 'ok')
    desk.reflect(project, root, 'Pose un tapis de 50 m')
    donnees = json.loads(demandes[-1].split('--- DONNÉES ---\n')[1])['project_method']
    assert '- Un tapis fait 40 m au plus. [EXIGENCES.md:4]' in donnees
    # N89: the prior wording remains explicitly historical, never passed
    # as a current requirement or silently discarded without an approved withdrawal.
    old = [line for line in donnees.splitlines() if '42 m au plus' in line]
    assert old == ['  - Un tapis fait 42 m au plus. [EXIGENCES.md:4] (dernière lecture : texte non retrouvé dans la version courante, décision à vérifier)']


def test_what_one_mission_leaves_reaches_the_next_framing(world):
    prompts = []

    def frame(cwd, prompt):
        prompts.append(json.loads(prompt.split('--- DONNÉES ---\n')[1])['project_method'])
        fields = {f: [] for f in Store.FRAMING_FIELDS + Store.OPTIONAL_FRAMING_FIELDS}
        return fields | {'objective': 'x', 'acceptance': ['a'], 'lots': ['Export'], 'requirements': ['Exporter en CSV', 'Importer un CSV'],
                         'coverage': ['1 | lot 1', '2 | suite | Importer un CSV de 2 Mo au plus']}
    desk = CoordinationService(world.store, world.tmp / 'donnees', [Scripted('chef', frame=frame)])
    project, root = world.store.add_project('Q', 'repo'), str(world.root)
    premier = desk.reflect(project, root, 'Gère les CSV')
    world.store.decide_framing(premier, 'approved', 'U', 'ok')
    run = {'title': 'Export', 'state': 'delivered', 'review': {'verdict': 'approved', 'issues': [], 'criteria': [
        {'criterion': 'Accents conservés', 'status': 'unverified', 'evidence': ''}, {'criterion': 'b', 'status': 'met', 'evidence': ''}]}}
    assert desk._restes([run]) == ['Export : critère non confirmé : Accents conservés']
    desk.reflect(project, root, 'Continue')
    assert 'Importer un CSV de 2 Mo au plus' in prompts[1] and 'Importer un CSV' not in prompts[0]
    second = world.store.framings(project)[-1]['payload']
    assert not any('Reste à faire' in line for line in second['method'])       # already in the reference: not written twice


def test_repeated_findings_follow_what_was_left_open_and_change_nothing_else(world):  # noqa: F811 (fixture importée)
    desk = CoordinationService(world.store, world.tmp / 'donnees', [Scripted('chef')])
    project, root = world.store.add_project('Q', 'repo'), str(world.root)
    desk._restes = lambda runs, limit=6: ['Export : critère non confirmé : Accents conservés']
    sans = desk._method_for(project, root, 'Gère les CSV')
    assert CoordinationService.LECONS_TITRE not in sans['text']       # aucune mission terminée : aucun bloc
    actif = {'cle': 'test:t.py::a', 'etat': 'actif', 'texte': 'Le test t.py::a a échoué pendant une correction.',
             'provenance': ['aaaaaaaa', 'bbbbbbbb'], 'derniere_le': '2026-12-01'}
    lu = {'lecons': [actif, actif | {'cle': 'x', 'etat': 'ancien', 'texte': 'ANCIEN'},
                     actif | {'cle': 'y', 'etat': 'observation', 'texte': 'OBSERVATION'},
                     actif | {'cle': 'z', 'etat': 'retiré', 'texte': 'RETIRÉ'}], 'missions': 3, 'illisibles': 0, 'erreur': ''}
    desk.lecons = lambda project_id, runs=None: lu
    avec = desk._method_for(project, root, 'Gère les CSV')['text']
    ouvert = '\n[laissé ouvert par les missions précédentes]\nExport : critère non confirmé : Accents conservés'
    bloc = '\n' + CoordinationService.LECONS_TITRE + '\n- Le test t.py::a a échoué pendant une correction. Missions aaaaaaaa, bbbbbbbb, dernière le 2026-12-01.'
    assert ouvert in sans['text'] and avec == sans['text'].replace(ouvert, ouvert + bloc, 1)
    lu['erreur'] = 'Aucun constat répété n’est transmis : retraits illisibles.'
    dit = desk._method_for(project, root, 'Gère les CSV')
    assert dit['text'] == sans['text'] and lu['erreur'] in dit['notes']     # dit à l'utilisateur, rien de transmis


def test_a_mission_the_user_stopped_is_not_brought_back():
    run = lambda state: {'title': 'Ajouter la TVA', 'state': state, 'review': None}
    assert CoordinationService._restes([run('cancelled'), run('delivered')]) == []
    assert 'à reprendre' in CoordinationService._restes([run('suspended')])[0]


class Cut(BaseException):
    """The process disappears: nothing in the program may catch it."""


def leaves(text, error):
    def build(cwd, prompt):
        (cwd / 'calc.py').write_text(text, encoding='utf-8')
        raise error
    return build


def test_a_mission_goes_from_a_to_b_to_c_through_a_closed_application_without_losing_anything(world):
    """A runs out of quota, the application disappears under B, C finishes; then a new request starts."""
    seen, whole = [], 'def add(a, b):\n' + '    # piste de A\n' * 2000 + '    return FIN_DE_A\n'

    def last(cwd, prompt):
        left = cwd / orchestrator.LEFT_FILE
        seen.append((prompt, left.read_text(encoding='utf-8') if left.is_file() else '', (cwd / 'calc.py').read_text()))
        good(cwd, prompt)
    a, b, c = (Scripted('a', build=leaves(whole, AgentError('quota', 'Forfait de A épuisé', reset_at=time.time() + 9999))),
               Scripted('b', build=leaves('def add(a, b):\n    return PISTE_DE_B\n', Cut())), Scripted('c', build=last))
    chain, run_id = world(a, b, c, requirements=['Garder la signature de add'])
    with pytest.raises(Cut):
        chain.execute(run_id)
    assert world.runs.recover() == [run_id]                     # reopened: nothing is running, nothing is lost
    b.state = AgentStatus('unavailable', 'parti')
    chain.pool._cache.clear()
    assert chain.execute(run_id) == 'delivered'
    prompt, kept, folder = seen[0]
    for word in ('Garder la signature de add', 'Clarifier add', 'Forfait de A épuisé', 'PISTE_DE_B', 'piste de A', 'Interrompu sans compte rendu'):
        assert word in prompt, word
    assert 'FIN_DE_A' in kept and 'PISTE_DE_B' in kept and 'piste' not in folder      # whole, beside a clean folder
    assert len(prompt) < 40000 and len(whole) > orchestrator.MAX_PARTIAL_CHARS       # bounded, though the work is longer
    run = world.runs.run(run_id)
    assert sh(world.root, 'diff', '--name-only', run['base_sha'], run['head_sha']) == 'calc.py'       # the lead is never committed
    assert a.calls.count('plan') + b.calls.count('plan') + c.calls.count('plan') == 1 and c.calls.count('write') == 1
    said = [e['message'] for e in world.runs.events(run_id) if e['message'].startswith('Relais de')]
    assert said[0].startswith('Relais de a à b') and any(' à c' in m for m in said)
    chain.integrate(run_id)
    chain.integrate(run_id)                                     # asked twice, done once
    assert sum(e['message'].startswith('Intégré dans') for e in world.runs.events(run_id)) == 1
    c.build = lambda cwd, prompt: (cwd / 'calc.py').write_text('def add(a, b):\n    return a + b  # suite\n', encoding='utf-8') and None
    again, other = world(a, b, c)
    assert again.execute(other) == 'delivered'


@pytest.mark.parametrize('lost', [False, True])
def test_a_step_finished_beside_another_survives_a_cut_before_they_are_joined(world, lost):
    written = []

    def build(cwd, prompt):
        lot = 0 if '"etape": {"lot": 0' in prompt else 1
        written.append(lot)
        (cwd / f'{"xy"[lot]}.py').write_text(f'N = {lot}\n', encoding='utf-8')
    dev = Scripted('dev', build=build, plan=[step(0, ['x.py']), step(1, ['y.py'])])
    chain, run_id = world(dev, Scripted('relecteur'), lots=('A', 'B'))
    real = chain._git

    def cut(where, *args, **more):
        if args[0] == 'merge':
            raise Cut
        return real(where, *args, **more)
    chain._git = cut
    with pytest.raises(Cut):
        chain.execute(run_id)
    chain._git = real
    assert [s['state'] for s in world.runs.steps(run_id) if s['lot'] is not None] == ['completed', 'completed']
    if lost:      # an incoherent record: the work it names does not exist
        first = next(s for s in world.runs.steps(run_id) if s['lot'] == 0)
        world.runs.update_step(first['id'], detail=first['detail'] | {'commit': 'f' * 40})
    world.runs.recover()
    assert chain.execute(run_id) == 'delivered'
    branch = world.runs.run(run_id)['branch']
    assert sh(world.root, 'show', branch + ':x.py') == 'N = 0' and sh(world.root, 'show', branch + ':y.py') == 'N = 1'
    assert sorted(written) == ([0, 0, 1] if lost else [0, 1])       # only what is really lost is done again


def test_an_action_cut_before_its_record_is_checked_not_repeated(world):
    from test_orchestrator import remote
    bare, _ = remote(world)
    chain, run_id = world(Scripted('dev', build=good), Scripted('relecteur'))
    chain.execute(run_id)
    record, branch = world.runs.event, world.runs.run(run_id)['branch']

    def vanish(*_):
        raise Cut
    for action, word in ((chain.publish, 'Envoyé sur'), (chain.integrate, 'Intégré dans')):
        world.runs.event = vanish
        with pytest.raises(Cut):
            action(run_id)
        world.runs.event = record
        done = sh(bare, 'rev-parse', branch), sh(world.root, 'rev-parse', 'HEAD')
        action(run_id)
        assert done == (sh(bare, 'rev-parse', branch), sh(world.root, 'rev-parse', 'HEAD'))
        assert sum(e['message'].startswith(word) for e in world.runs.events(run_id)) == 1


@pytest.mark.parametrize('damage', ['', 'altered', 'missing'])
def test_what_could_not_be_handed_over_is_said_to_the_next_agent_and_to_the_user(world, damage):
    """Windows line endings arrive intact; a binary or protected file, or a damaged record, is never taken for transmitted."""
    seen, ending = [], 'ligne\r\n' * 9000 + 'FIN_DE_A\r\n'

    def first(cwd, prompt):
        (cwd / '.gitattributes').write_text('* -text\n', encoding='utf-8')      # a project keeping its line endings as they are
        (cwd / 'notes.txt').write_bytes(ending.encode())
        (cwd / 'logo.png').write_bytes(b'\x89PNG\x00\x01' * 50)
        (cwd / '.env').write_text('CLE=secret-de-test', encoding='utf-8')
        raise AgentError('quota', 'épuisé', reset_at=time.time() + 9999)

    def second(cwd, prompt):
        left = cwd / orchestrator.LEFT_FILE
        seen.append((prompt, left.read_bytes() if left.is_file() else b''))
        good(cwd, prompt)
    chain, run_id = world(Scripted('a', build=first), Scripted('b', build=second))
    keep = chain._leave

    def leave(*args):
        left = keep(*args)
        for path in chain._dir(run_id).glob('reprise-*.diff'):
            path.unlink() if damage == 'missing' else path.write_bytes(path.read_bytes()[:-20]) if damage else None
        return left
    chain._leave = leave
    assert chain.execute(run_id) == 'delivered'
    prompt, whole = seen[0]
    assert 'logo.png, fichier binaire' in prompt and '.env, fichier protégé' in prompt and 'secret-de-test' not in prompt + whole.decode()
    relay = next(e['message'] for e in world.runs.events(run_id) if e['message'].startswith('Relais de'))
    assert 'Non transmis : ' in relay and 'logo.png' in relay
    if damage:
        assert ('modifié depuis' if damage == 'altered' else 'introuvable') in prompt and b'FIN_DE_A' not in whole
    else:
        assert b'+ligne\r\n+ligne\r\n' in whole and b'+FIN_DE_A\r\n' in whole


def test_a_started_work_that_cannot_be_read_is_said(world):
    def first(cwd, prompt):
        (cwd / 'calc.py').write_text('PISTE', encoding='utf-8')
        raise AgentError('quota', 'épuisé', reset_at=time.time() + 9999)
    chain, run_id = world(Scripted('a', build=first), Scripted('b', build=good))
    real = chain._git
    chain._git = lambda where, *args, **more: real(where, *args, **more) if args[:2] != ('diff', '--cached') else (_ for _ in ()).throw(RuntimeError('x'))
    assert chain.execute(run_id) == 'delivered'
    assert any('travail commencé illisible' in e['message'] for e in world.runs.events(run_id) if e['message'].startswith('Relais de'))


@pytest.mark.parametrize('cut', ['clone', 'checkout'])
def test_a_private_copy_cut_while_it_was_made_is_made_again(world, cut):
    """A closure during the copy left a folder that looked ready: every later resume failed the same way."""
    dev = Scripted('dev', build=good)
    chain, run_id = world(dev, Scripted('relecteur'))
    repo = chain._repo(run_id)
    repo.parent.mkdir(parents=True)
    if cut == 'clone':       # killed while the objects were arriving
        sh(world.root, 'init', '-q', str(repo))
        (repo / '.git' / 'HEAD.lock').write_text('')
    else:                    # killed before the mission's own branch existed
        sh(world.root, 'clone', '-q', '--no-checkout', str(world.root), str(repo))
    assert chain.execute(run_id) == 'delivered'
    assert 'a + b' in sh(world.root, 'show', world.runs.run(run_id)['branch'] + ':calc.py')


def test_what_a_cut_left_behind_is_removed_at_the_next_start_and_nothing_else(world, monkeypatch):
    chain, run_id = world(Scripted('dev', build=good), Scripted('relecteur'))
    assert chain.execute(run_id) == 'delivered'
    monkeypatch.setattr(orchestrator.tempfile, 'gettempdir', lambda: str(world.tmp / 'temp'))
    old, waiting = time.time() - 3 * 86400, chain.work / 'autre'
    folders = {n: world.tmp / 'temp' / n for n in ('aic-lecture-vieux', 'aic-appel-vieux', 'aic-lecture-recent', 'dossier-inconnu')}
    folders |= {'livree': chain.work / run_id[:8], 'mesure': chain.work / 'mesure-1', 'attente': waiting}
    for folder in folders.values():
        folder.mkdir(parents=True)
        (folder / 'x.txt').write_text('x')
    for name in ('aic-lecture-vieux', 'aic-appel-vieux', 'dossier-inconnu', 'mesure', 'attente'):
        os.utime(folders[name], (old, old))
    chain.sweep()
    assert {n for n, f in folders.items() if f.exists()} == {'aic-lecture-recent', 'dossier-inconnu', 'attente'}


def test_a_delivered_report_is_read_in_the_project_not_in_a_copy_being_removed(world):
    chain, run_id = world(Scripted('dev', build=good), Scripted('relecteur'))
    assert chain.execute(run_id) == 'delivered'
    known = chain.reliability(run_id)
    (chain._repo(run_id) / '.git').mkdir(parents=True)     # a large copy goes away in seconds: half of it is still there
    assert known == chain.reliability(run_id) and not orchestrator.fiabilite.critical(known)


def test_a_mission_stopped_for_good_keeps_its_work_not_the_copy_its_tests_used(world):
    chain, run_id = world(Scripted('dev', build=good), Scripted('relecteur'))
    home = chain.work / run_id[:8]
    for name in ('depot', 'verification', 'enceinte-1'):
        (home / name).mkdir(parents=True)
        (home / name / 'x.txt').write_text('x')
    with world.runs.lock(run_id):
        chain.sweep()
        assert (home / 'enceinte-1').is_dir()    # its tests are running
    chain.sweep()                                # cut during its tests: their copy goes, the rest is needed to go on
    assert (home / 'verification').is_dir() and not (home / 'enceinte-1').exists()
    chain.cancel(run_id)
    chain.sweep()
    assert (home / 'depot/x.txt').is_file() and not (home / 'verification').exists()


def test_a_call_of_an_agent_leaves_a_name_the_sweep_knows():
    import re
    from pathlib import Path
    here = Path(__file__).resolve().parents[1]
    for name in ('src/coordinator/agents.py', 'src/coordinator/reflection.py', 'src/coordinator/orchestrator.py', 'src/ai_coordinator_gui/services/coordination.py'):
        for made in re.findall(r'(?:TemporaryDirectory|mkdtemp)\((.*)', (here / name).read_text(encoding='utf-8')):
            assert re.match(r"""prefix=['"]aic-(?:appel|lecture|codex)-""", made), (name, made)


@pytest.mark.parametrize('command, files, twice', [
    (['-q'], 12, True), (['-q'], 5, False), (['-q', 'test_calc.py'], 12, False),
    (['-q', '--deselect', 'test_autre1.py::test_rien'], 12, True)], ids=['suite', 'petite', 'fichiers nommés', 'exclusion'])
def test_related_tests_come_first_only_when_they_can_save_time(world, monkeypatch, command, files, twice):
    for n in range(files):
        (world.root / f'test_autre{n}.py').write_text('def test_rien():\n    pass\n')
    (world.root / 'test_calc.py').write_text('import calc\n\n\ndef test_add():\n    assert calc.add(2, 3) == 5\n')
    sh(world.root, 'add', '--', 'test_calc.py', *(f'test_autre{n}.py' for n in range(files)))
    sh(world.root, 'commit', '-qm', 'tests')
    seen, real = [], orchestrator.run_commands
    monkeypatch.setattr(orchestrator, 'run_commands', lambda folder, planned, *a, **k: seen.extend(p[0] for p in planned) or real(folder, planned, *a, **k))
    chain, run_id = world(Scripted('dev', build=good), Scripted('relecteur'), commands=[[sys.executable, '-m', 'pytest', *command]])
    assert chain.execute(run_id) == 'delivered'
    ran = [argv for argv in seen if '--collect-only' not in argv]
    assert len(ran) == (2 if twice else 1) and ran[-1][3:] == command


def test_a_full_disk_loses_nothing_and_is_said_plainly(world, monkeypatch):
    dev = Scripted('dev', build=good)
    chain, run_id = world(dev, Scripted('relecteur'))
    real = chain._git

    def full(where, *args, **more):
        if args[0] == 'commit':
            raise RuntimeError('git commit : error: file write error: No space left on device')
        return real(where, *args, **more)
    monkeypatch.setattr(chain, '_git', full)
    assert chain.execute(run_id) == 'suspended'
    message = world.runs.run(run_id)['message']
    assert 'disque est plein' in message and 'RuntimeError' not in message
    monkeypatch.setattr(chain, '_git', real)
    assert chain.execute(run_id) == 'delivered'


def test_a_mission_file_that_cannot_be_written_never_leaves_a_false_state(world, monkeypatch):
    import sqlite3
    dev = Scripted('dev', build=good)
    chain, run_id = world(dev, Scripted('relecteur'))
    real, count = world.runs.update_step, []

    def full(*args, **more):
        count.append(1)
        if len(count) > 6:
            raise sqlite3.OperationalError('database or disk is full')
        return real(*args, **more)
    monkeypatch.setattr(world.runs, 'update_step', full)
    try:
        assert chain.execute(run_id) == 'suspended'
    except sqlite3.Error:
        pass
    monkeypatch.setattr(world.runs, 'update_step', real)
    world.runs.recover()
    assert world.runs.run(run_id)['state'] == 'suspended' and chain.execute(run_id) == 'delivered'


def test_git_busy_in_the_project_is_not_taken_for_a_changed_project(world):
    chain, run_id = world(Scripted('dev', build=good), Scripted('relecteur'))
    chain.execute(run_id)
    lock = world.root / '.git' / 'index.lock'
    lock.write_text('')
    with pytest.raises(ValueError, match='Git') as said:
        chain.integrate(run_id)
    assert 'a changé depuis la mission' not in str(said.value)
    lock.unlink()
    chain.integrate(run_id)
    assert world.runs.run(run_id)['head_sha'] == sh(world.root, 'rev-parse', 'HEAD')


def _files(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob('*') if p.is_file() and '.git' not in p.parts}


@pytest.fixture(params=['git', 'sans git'])
def delivered(request, world, tmp_path, monkeypatch):
    """A delivered result that changes, deletes and adds files, ready to join a project with or without Git."""
    import local_history
    (world.root / 'zz.py').write_text('z = 1\n', encoding='utf-8')
    (world.root / 'zy.py').write_text('y = 1\n', encoding='utf-8')
    sh(world.root, 'add', '--', 'zz.py', 'zy.py')
    sh(world.root, 'commit', '-m', 'deux fichiers')
    if request.param == 'sans git':
        monkeypatch.setattr(local_history, 'HOME', tmp_path / 'h')
        (world.root / '.git').rename(tmp_path / 'ancien')
        local_history.enable(world.root)
        local_history.record(world.root)

    def build(cwd, prompt):
        good(cwd, prompt)
        (cwd / 'zz.py').write_text('z = 2\n', encoding='utf-8')
        (cwd / 'zy.py').unlink()
        (cwd / 'neuf').mkdir()
        (cwd / 'neuf' / 'aa.py').write_text('n = 1\n', encoding='utf-8')
    chain, run_id = world(Scripted('dev', build=build), Scripted('relecteur'))
    assert chain.execute(run_id) == 'delivered'
    return chain, run_id, world.root


@pytest.mark.skipif(os.name != 'nt', reason='Windows alone refuses to replace an open file')
@pytest.mark.parametrize('name', ['zz.py', 'zy.py'])
def test_a_project_file_open_elsewhere_never_leaves_half_a_result(delivered, name):
    """Git had already written the other files, and the message said that nothing had changed."""
    chain, run_id, root = delivered
    before = _files(root)
    with open(root / name, 'rb'), pytest.raises(ValueError, match='ouvert dans un autre logiciel') as said:
        chain.integrate(run_id)
    assert name in str(said.value) and _files(root) == before and not (root / 'neuf').exists()
    assert not chain.integrated(run_id)
    chain.integrate(run_id)
    after = _files(root)
    assert after['zz.py'].split() == b'z = 2'.split() and 'zy.py' not in after and 'neuf/aa.py' in after


def test_a_join_cut_halfway_puts_the_project_back(delivered, monkeypatch):
    """Full disk, or a file opened at the very moment Git writes: what was written is taken back."""
    import local_history
    chain, run_id, root = delivered
    before, real = _files(root), local_history.bring

    def cut(place, branch, join):
        def half():
            (root / 'zz.py').write_text('z =', encoding='utf-8')
            (root / 'zy.py').unlink()
            (root / 'neuf').mkdir()
            (root / 'neuf' / 'aa.py').write_text('n', encoding='utf-8')
            raise ValueError('Historique local impossible : No space left on device')
        return real(place, branch, half)
    monkeypatch.setattr('orchestrator.bring', lambda place, branch, join: cut(place, branch, join))
    monkeypatch.setattr(local_history, 'bring', cut)
    with pytest.raises(ValueError):
        chain.integrate(run_id)
    assert _files(root) == before and not (root / 'neuf').exists() and not chain.integrated(run_id)
    monkeypatch.setattr('orchestrator.bring', real)
    monkeypatch.setattr(local_history, 'bring', real)
    chain.integrate(run_id)
    assert (root / 'neuf' / 'aa.py').exists()


def test_what_a_correction_had_to_repair_is_kept_and_summed_up_without_any_text(world):
    """The second review replaces the first one: without this, nobody knows any more what was wrong."""
    import json
    import sqlite3
    import telemetrie
    answers = iter([bad, good])
    chain, run_id = world(Scripted('dev', build=lambda cwd, prompt: next(answers)(cwd, prompt)), Scripted('relecteur'))
    assert chain.execute(run_id) == 'delivered'
    step = next(s for s in chain.runs.steps(run_id) if s['kind'] == 'correction')
    kept = step['detail']['defauts']
    assert [d['correction'] for d in kept] == [1] and any('échoue' in c for c in kept[0]['constats'])
    with sqlite3.connect(world.tmp / 'runs.db') as source, sqlite3.connect(world.tmp / 'missions.db') as copy:
        source.backup(copy)
    source.close(), copy.close()
    summary = telemetrie.experience(world.tmp)
    assert summary['corrections'] == {'missions': 1, 'corrigees': 1, 'eprouvees': 1, 'causes': {'tests': 1}}
    written = [r for r in summary['travaux'] if r['type'] == 'development']
    assert written[0]['appels'] == 1 and written[0]['aboutis'] == 1 and not written[0]['concluant']
    text = json.dumps(summary, ensure_ascii=False)
    assert 'calc.py' not in text and chain.runs.run(run_id)['title'] not in text


def test_one_unusable_answer_of_the_only_agent_is_asked_again_once_never_more(world):
    """An unexpected error of the program was retried alone once; a spoilt answer stopped the mission for the user."""
    def spoilt(times):
        agent, real, left = Scripted('seule', build=good), None, [times]
        real = agent._run

        def run(prompt, cwd, mode, schema, timeout, cancel):
            if mode == 'write' and left[0]:
                left[0] -= 1
                agent.calls.append('gâché')
                raise AgentError('invalid', 'Réponse illisible')
            return real(prompt, cwd, mode, schema, timeout, cancel)
        agent._run = run
        return agent
    agent = spoilt(1)
    chain, run_id = world(agent, commands=())
    desk = service(world, chain)
    assert chain.execute(run_id) == 'suspended'
    assert desk.resume_due(time.time() + 120) == [run_id]
    desk._active[run_id][0].join(60)
    assert chain.runs.run(run_id)['state'] == 'delivered' and agent.calls == ['plan', 'gâché', 'write', 'review']
    agent = spoilt(9)
    chain, run_id = world(agent, commands=())
    desk = service(world, chain)
    chain.execute(run_id)
    for minute in range(1, 2000, 10):
        if desk.resume_due(time.time() + 60 * minute):
            desk._active[run_id][0].join(60)
    assert agent.calls.count('gâché') == 2 and chain.runs.run(run_id)['state'] == 'suspended'


def test_a_background_failure_never_keeps_a_planned_control_from_starting(world):
    """All the work of each minute was one piece: a report that could not be written stopped the planned control too."""
    chain, run_id = world(Scripted('dev', build=good), commands=())
    assert chain.execute(run_id) == 'delivered'
    chain.pool.agents['autre'] = Scripted('autre')
    desk = service(world, chain)
    desk.plan_control(run_id, time.time() - 1)
    desk.watch_due = lambda: (_ for _ in ()).throw(OSError('disque'))       # neither the weekly watch nor the reports work
    (world.tmp / 'donnees' / 'missions.db').write_text('abîmée', encoding='utf-8')
    resumed, control, problems = desk.each_minute()
    assert (resumed, control.run_id) == ([], run_id) and len(problems) == 2
    desk.resume_due = lambda: (_ for _ in ()).throw(RuntimeError('mission illisible'))
    assert desk.each_minute()[:2] == ([], control)


@pytest.mark.parametrize('fails, expected, calls', [
    ('n == 1 and work', 'delivered', 1),         # an incident after the work: the same command then passes
    ('n == 1 and not work', 'delivered', 1),     # the same incident before the work: nothing to ask the user
    ('work', 'attention', 3)])   # a real defect stays one: asked to be corrected, never hidden
def test_a_command_that_fails_once_then_passes_is_an_incident_not_a_defect(world, fails, expected, calls):
    """Outside pytest no test is named: one failure cost a correction and a second control."""
    (world.root / 'verifie.py').write_text(
        'import sys\nfrom pathlib import Path\nc, work = Path("passages"), Path("note.txt").exists()\n'
        'n = int(c.read_text()) + 1 if c.exists() else 1\nc.write_text(str(n))\n'
        f'sys.exit("connexion perdue" if {fails} else 0)\n', encoding='utf-8')
    sh(world.root, 'add', '--', 'verifie.py')
    sh(world.root, 'commit', '-m', 'verifie')
    lines = iter('abcdefgh')

    def build(cwd, prompt):
        good(cwd, prompt)
        (cwd / 'note.txt').write_text(next(lines), encoding='utf-8')
    dev = Scripted('dev', build=build)
    other = Scripted('relecteur', build=build)
    chain, run_id = world(dev, other, commands=([sys.executable, 'verifie.py'],))
    assert chain.execute(run_id) == expected and (dev.calls + other.calls).count('write') == calls
    said = ' '.join(e['message'] for e in world.runs.events(run_id))
    assert ('a échoué puis réussi sans changement' in said) == (expected == 'delivered')


def test_a_long_list_of_failures_is_read_whole(tmp_path):
    """Cut, it can no longer be compared with the version before the mission: a needless correction would be paid for."""
    import sys
    import threading

    names = [f'test_{"a_name_as_long_as_real_ones_" * 3}{n}' for n in range(230)]
    (tmp_path / 'test_many.py').write_text('\n'.join(f'def {name}():\n    assert 0' for name in names), encoding='utf-8')
    result = orchestrator.run_commands(tmp_path, [([sys.executable, '-m', 'pytest', '-q', '--tb=no', '-p', 'no:cacheprovider'], None)],
                                       threading.Event())[0]
    assert result['status'] == 'failed' and len(result['output']) <= 12000      # what is kept stays short
    assert result['failed'] == sorted(f'test_many.py::{name}' for name in names)

@pytest.mark.parametrize('auto', [True, False])
def test_recovered_active_run_restarts_once_without_premature_advanced_gate(world, auto):
    from run_store import RECOVERED_CLOSED_MESSAGE
    chain, run_id=world(Scripted('dev',advanced=False,build=good))
    world.runs.update_run(run_id,state='running',auto_resume=int(auto),resumes=0,
                          resume_at=None,waiting=None)
    assert world.runs.recover()==[run_id]
    assert world.runs.run(run_id)['message']==RECOVERED_CLOSED_MESSAGE
    desk=service(world,chain)
    desk._balaye=True
    desk.engine.settle=lambda _: False
    started=[]
    desk.start=lambda rid,alone=False:started.append((rid,alone))
    assert desk.resume_due()==([run_id] if auto else [])
    assert started==([(run_id,True)] if auto else [])
    # Even if the worker has not yet changed state, another timer pass
    # cannot launch it twice.
    assert desk.resume_due()==[]
    assert len(started)==int(auto)
