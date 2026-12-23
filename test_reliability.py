"""Failures told apart, safe resume, evidence-based review and catalogue decisions."""
import sys
import time

import pytest

import orchestrator
import reflection
from agents import AgentError, AgentPool, _failure
from ai_coordinator_gui.services.coordination import CoordinationService
from catalogue import Catalogue
from coordinator import Store
from reflection import reflect
from test_orchestrator import Scripted, TEST, good, sh, step, verdict, world  # noqa: F401


@pytest.mark.parametrize('text, kind', [
    ('API Error: 529 overloaded, rate limited', 'transient'), ('fetch failed: ECONNRESET', 'transient'),
    ('You have hit your usage limit', 'quota'), ('429 Too Many Requests', 'quota'),
    ('Credit balance is too low', 'credits'), ('insufficient_quota: check your plan and billing', 'credits'),
    ('Please sign in with /login', 'auth'), ('Something odd at line 1502', 'failed')])
def test_failures_are_told_apart(text, kind):
    assert _failure(text, 'x').kind == kind


def raising(*errors):
    left = list(errors)

    def build(cwd, prompt):
        if left:
            raise left.pop(0)
        good(cwd, prompt)
    return build


def test_a_passing_outage_is_retried_then_bounded(world, monkeypatch):
    monkeypatch.setattr(orchestrator, 'TRANSIENT_DELAYS', (0.01, 0.01, 0.01))
    outage = lambda: AgentError('transient', '529')
    dev = Scripted('dev', build=raising(outage(), outage()))
    chain, run_id = world(dev, Scripted('relecteur'))
    assert chain.execute(run_id) == 'delivered' and dev.calls.count('write') == 3
    always = Scripted('dev', build=raising(*(outage() for _ in range(20))))
    chain, run_id = world(always)
    assert chain.execute(run_id) == 'suspended' and always.calls.count('write') == 4
    assert world.runs.run(run_id)['resume_at'] is None  # an outage is not a known date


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


def test_a_limit_met_again_at_once_or_a_refusal_stops_the_automatic_resume(world):
    reset = time.time() + 1000
    chain, run_id = world(Scripted('dev', build=raising(AgentError('quota', 'x', reset_at=reset))))
    world.runs.update_run(run_id, resumed_at=time.time(), resumes=1)
    assert chain.execute(run_id) == 'suspended' and world.runs.run(run_id)['resume_at'] is None
    chain, run_id = world(Scripted('dev', build=raising(AgentError('quota', 'x', reset_at=reset))))
    service(world, chain).set_auto_resume(run_id, False)
    assert chain.execute(run_id) == 'suspended' and world.runs.run(run_id)['resume_at'] is None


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
    chain, _ = world(Scripted('dev', build=build), Scripted('relecteur'))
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


def test_an_analysis_does_not_run_the_same_tests_twice(world, monkeypatch):
    calls = []
    real = orchestrator.run_commands
    monkeypatch.setattr(orchestrator, 'run_commands', lambda *a: (calls.append(1), real(*a))[1])
    chain, run_id = world(Scripted('dev', plan=[step(0, changes_files=False)], frame=lambda c, p: 'constat'))
    assert chain.execute(run_id) == 'delivered' and len(calls) == 1


def test_the_coordinator_weighs_the_catalogue_and_the_answer_is_enforced(world):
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


def test_reflection_survives_a_passing_outage(world, monkeypatch):
    monkeypatch.setattr(reflection, 'RETRY_DELAYS', (0.01, 0.01))
    tries = []

    def frame(cwd, prompt):
        tries.append(1)
        if len(tries) == 1:
            raise AgentError('transient', '503')
        return {f: [] for f in Store.FRAMING_FIELDS + ('proposal', 'critique', 'choices')} | {
            'objective': 'But', 'acceptance': ['ok'], 'lots': ['A']}
    reflect(world.store, world.project, world.root, 'x',
            AgentPool(world.tmp / 'agents.json', [Scripted('chef', frame=frame)]))
    assert len(tries) == 2
