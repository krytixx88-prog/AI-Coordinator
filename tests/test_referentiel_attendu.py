"""rc16: the reference never describes as done what the project does not hold yet (D50)."""
from contextlib import contextmanager
import json
import os
import subprocess
from types import SimpleNamespace

import pytest

import method
from agents import AgentError
from ai_coordinator_gui.services.coordination import CoordinationService
from test_orchestrator import Scripted, good, sh  # noqa: F401

OLD, NEW = 'Plusieurs solutions : raffinage non couvert [docs/R.md]', 'Plusieurs solutions : raffinage couvert, codé et testé [docs/R.md]'


def framings(*lines):
    return [{'id': f'c{n}', 'decision': 'approved', 'decided_at': f'2026-12-2{n}', 'idea': 'x', 'payload': {'method': list(l)}} for n, l in enumerate(lines)]


@pytest.mark.parametrize('suite, text, said', [
    ('prévu', OLD, 'pas encore livrée'), ('à intégrer', OLD, 'pas encore dans le projet'), ('à relire', OLD, 'avec des réserves'),
    ('abandonné', OLD, None), ('prouvé', NEW, None), ('à vérifier', NEW, None), (None, NEW, None)])
def test_a_step_keeps_its_words_until_the_mission_joins_the_project(suite, text, said):
    found = framings([f'route | ajouter | - | {OLD}'], [f'route | modifier | M1 ; à tester ; preuve hors jeu | {NEW}'])
    item = method.reference(found, lambda i: suite if i == 'c1' else None)[0]
    assert item['text'] == text and item['state'] == ('à tester' if text == NEW else 'ouvert')
    assert (said in item['prevu']['ou']) if said else 'prevu' not in item
    shown = method.as_text([item], [])
    assert (NEW in shown and 'modification' in shown) if said else (NEW in shown) == (text == NEW)
    lines = dict(method.outline([item], [], lambda r: 'prouvé')[4]['children'][0]['lines'])
    assert ('Modification prévue' in lines) == bool(said)
    assert ('sans effet' in lines['Origine et décisions']) == (suite == 'abandonné')


def test_a_step_born_with_the_mission_is_not_announced_done_and_decisions_apply_at_once():
    found = framings([f'route | ajouter | @a ; acquis | {NEW}', 'vision | ajouter | - | Un but'], ['vision | modifier | M2 | Un autre but'])
    route, vision = method.reference(found, lambda i: 'prévu')
    assert route['state'] == 'ouvert' and vision['text'] == 'Un autre but'


def test_later_words_replace_what_was_expected():
    found = framings([f'route | ajouter | - | {OLD}'], [f'route | modifier | M1 | {NEW}'], ['route | modifier | M1 | Tout autre chose'])
    item = method.reference(found, lambda i: 'prévu' if i == 'c1' else None)[0]
    assert item['text'] == 'Tout autre chose' and 'prevu' not in item


def test_proven_work_is_finished_only_once_in_the_project(world):
    chain, run_id = world(Scripted('dev', build=good), Scripted('juge'), method=['route | ajouter | ici | Clarifier add'])
    desk = CoordinationService(world.store, world.tmp / 'donnees', [Scripted('dev'), Scripted('juge')])
    desk.runs = desk.engine.runs = world.runs
    read = lambda: desk.structure(world.project, root=str(world.root))
    state = lambda: read()['nodes'][4]['children'][0]['state']
    assert state() == 'En attente' or state() == 'En cours'
    assert chain.execute(run_id) == 'delivered'
    assert state() == 'En attente d’intégration' and read()['avancement']['prouvees'] == 0
    chain.integrate(run_id)
    assert state() == 'Prouvé par une mission' and read()['avancement']['prouvees'] == 1


def test_a_result_merged_elsewhere_then_fetched_is_known_without_a_click(world):
    chain, run_id = world(Scripted('dev', build=good), Scripted('juge'), method=['route | ajouter | ici | Clarifier add'])
    assert chain.execute(run_id) == 'delivered'
    sh(world.root, 'merge', '-q', '--no-ff', '-m', 'fusion', world.runs.run(run_id)['branch'])
    desk = CoordinationService(world.store, world.tmp / 'donnees', [Scripted('dev')])
    desk.runs = desk.engine.runs = world.runs
    assert desk.structure(world.project, root=str(world.root))['avancement']['prouvees'] == 1


def _mission(**r):
    """A mission whose suite still fails; ``r`` completes the failing result."""
    return {'id': 'm', 'base_sha': 'a' * 40, 'head_sha': 'b' * 40, 'plan': [{'files': ['calc.py', 'test_calc.py']}], 'tools': None,
            'baseline': [{'command': 'pytest -q', 'status': 'ready'}],
            'tests': {'results': [{'command': 'pytest -q', 'status': 'failed', 'output': '2 failed, 9 passed in 1s',
                                   'failed': ['test_a.py::x', 'test_b.py::y'], 'deja_avant': ['test_a.py::x', 'test_b.py::y'],
                                   'instables': [], 'nouveaux': [], **r}]}}


@pytest.mark.parametrize('cas, r, etabli', [
    ('mêmes échecs avant', {}, True),
    ('échec nouveau', {'deja_avant': ['test_a.py::x'], 'nouveaux': ['test_b.py::y']}, False),
    ('échec instable', {'deja_avant': ['test_a.py::x'], 'instables': ['test_b.py::y']}, False),
    ('échec non nommé', {'deja_avant': ['test_a.py::x']}, False),
    ('test de la mission', {'failed': ['test_calc.py::z'], 'deja_avant': ['test_calc.py::z']}, False),
    ('rien ne réussit', {'output': '2 failed in 1s'}, False),
    ('pas lancé', {'status': 'error'}, False), ('enceinte', {'enceinte': True}, False)])
def test_an_earlier_failure_counts_only_when_every_one_is_shown_to_be_older(cas, r, etabli):
    from orchestrator import Orchestrator
    sur, dits = Orchestrator.earlier_failures(_mission(**r))
    assert sur is etabli and dits, cas
    if etabli:
        assert 'test_a.py::x' in dits[0] and 'aaaaaaa' in dits[0]      # said with names and version, never only counted


def test_failures_never_compared_prove_nothing():
    from orchestrator import Orchestrator
    run = _mission()
    for key in ('failed', 'deja_avant', 'instables', 'nouveaux'):
        del run['tests']['results'][0][key]
    sur, dits = Orchestrator.earlier_failures(run)
    assert not sur and 'jamais comparés' in dits[0]


def takeover(*lines):
    return [{'id': 'r', 'decision': 'approved', 'decided_at': '2026-12-27', 'idea': "Reprendre l'existant : tout", 'payload': {'method': list(lines)}}]


def test_a_state_nobody_gave_is_unknown_and_never_the_next_step():
    items = method.reference(takeover('route | ajouter | @a ; preuve annoncé | Lot 1 [S.md:1]', 'route | ajouter | - | Lot 2 [S.md:2]',
                                      'route | ajouter | @c ; à réaliser ; plus tard | Lot 3 [S.md:3]', 'route | ajouter | @d ; dans @c ; à réaliser | Lot 4',
                                      'route | ajouter | @e ; à réaliser | Lot 5'))
    assert [i['state'] for i in items] == [method.INCONNU, method.INCONNU, 'ouvert', 'ouvert', 'ouvert']
    assert method.plus_tard(items) == {'M3', 'M4'} and method.next_step(items)['id'] == 'M5'
    # An ordinary request still writes what is to be done.
    assert method.reference([{**takeover('route | ajouter | - | Lot 2')[0], 'idea': 'x'}])[0]['state'] == 'ouvert'
    kept, refused = method.settle(['route | ajouter | @a ; non précisé ; plus tard | Lot [S.md]'], [])
    assert not refused and kept == ['route | ajouter | @a ; non précisé ; plus tard | Lot [S.md]']


@pytest.mark.parametrize('cell, state', [
    ('**Qualifié** le 27/12', 'acquis'), ('Terminé', 'acquis'), ('En cours', 'en cours'), ('À faire', 'ouvert'), ('Reporté après la V1', 'suspendu'),
    ('Terminé, sauf un essai', None), ('Validé par simulation', None), ('Non terminé', None), ('Partiel', None), ('Livré', None), ('', None), ('Faites attention', None)])
def test_only_a_state_written_in_full_is_read_without_an_ai(cell, state):
    from framing_sources import etat_ecrit
    assert etat_ecrit(cell) == state


def test_documents_change_a_state_by_themselves_only_when_they_state_it(world):
    from framing_sources import relire_etats
    root = world.root
    git = lambda *a: subprocess.run(['git', '-C', str(root), *a], check=True, capture_output=True, text=True,
                                    env={**os.environ, 'GIT_COMMITTER_DATE': quand, 'GIT_AUTHOR_DATE': quand}).stdout
    page = lambda a, b, c, lead='': f'{lead}# Suivi\n\n| Lot | État |\n|---|---|\n| L1 | {a} |\n| L2 | {b} |\n\n- [{c}] Écrire la notice\n'
    quand = '2030-01-01T10:00:00+0000'
    (root / 'S.md').write_text(page('En cours', 'En cours', ' '), encoding='utf-8')
    git('add', 'S.md'), git('commit', '-qm', 'suivi')
    cites = [('M1', 'L1 : import', ['S.md:5'], '2030-01-01 11:00:00', False), ('M2', 'L2 : export', ['S.md:6'], '2030-01-01 11:00:00', False),
             ('M3', 'Écrire la notice', ['S.md:8'], '2030-01-01 11:00:00', False), ('M4', 'Autre chose', ['S.md:5'], '2030-01-01 11:00:00', False),
             ('M5', 'Sans repère', ['ABSENT.md:3'], '2030-01-01 11:00:00', False)]
    assert relire_etats(str(root), cites) == {}
    quand = '2030-01-02T10:00:00+0000'
    (root / 'S.md').write_text(page('Terminé', 'Terminé, reste un essai', 'x', 'Ajout\n\n'), encoding='utf-8')      # lines moved too
    git('add', 'S.md'), git('commit', '-qm', 'avance')
    lu = relire_etats(str(root), cites)
    assert (lu['M1']['etat'], lu['M3']['etat']) == ('acquis', 'acquis') and 'S.md:7' in lu['M1']['dit']
    assert lu['M2']['etat'] is None and lu['M4']['etat'] is None and 'M5' not in lu      # said, not guessed; another row's state is never lent
    items = method.reference(takeover('route | ajouter | @a ; en cours | L1 : import [S.md:5]', 'route | ajouter | @b ; en cours | L2 : export [S.md:6]'))
    method.actualiser(items, lu)
    assert [i['state'] for i in items] == [method.PAST, 'en cours']


# D67: a test command stopped by the time limit is an incomplete verification. No mission, no real wait, no Git.
ARGV = ['python', '-m', 'pytest', '-q']
BASE, HEAD = 'a' * 40, 'b' * 40
CUT = 'arrêtée après 20 minutes avant la fin, cause non établie, aucun test en échec constaté'


def _done(status, duration=1200.0, **more):
    return {'command': ' '.join(ARGV), 'status': status, 'code': None if status == 'timeout' else int(status != 'passed'),
            'duration_s': duration, 'output': '', **more}


class _Runs:
    def __init__(self, run):
        self.row, self.events = run, []

    def run(self, _id):
        return self.row

    def update_run(self, _id, **fields):
        self.row.update(fields)

    def event(self, _id, message):
        self.events.append(message)

    def steps(self, _id):
        return []

    def update_step(self, *_args, **_fields):
        pass

    def close_steps(self, *_args):
        pass

    def calls(self, _id):
        return []

    @contextmanager
    def lock(self, _id):
        yield


def _engine(tmp_path, run, related=()):
    """The real methods on a fake: checkouts are only recorded, nothing runs."""
    from orchestrator import Orchestrator
    fake = Orchestrator.__new__(Orchestrator)
    fake.work, fake.runs, fake.checkouts = tmp_path, _Runs(run), []
    fake._checkout = lambda _id, sha: fake.checkouts.append(sha) or tmp_path
    fake._related = lambda _run, _folder, argv: list(related) if argv == ARGV else []
    fake._asked = lambda _run, _commands: []
    return fake


def _ran(monkeypatch, *answers):
    """Replace run_commands: each call takes the next answer, an exception is raised; returns the words run."""
    import orchestrator
    seen, left = [], list(answers)

    def run_commands(folder, planned, stop_event, watch=None, limit=orchestrator.TEST_TIMEOUT_S, box=None, root=None):
        seen.append(list(planned[0][0]))
        answer = left.pop(0)
        if isinstance(answer, BaseException):
            raise answer
        return [{**answer, 'command': ' '.join(map(str, planned[0][0]))}]
    monkeypatch.setattr(orchestrator, 'run_commands', run_commands)
    return seen


def _cut_run(before='passed', **more):
    return {'id': 'm', 'base_sha': BASE, 'head_sha': HEAD, 'root': 'C:\\projet', 'commands': [ARGV], 'tools': None,
            'plan': [{'files': ['calc.py']}], 'tests': None, 'review': None, 'controls': [], 'accepted': None, 'corrections': 0,
            'baseline': [] if before is None else [{'command': ' '.join(ARGV), 'status': before, 'duration_s': 900.0}],
            'state': 'attention', 'active_s': 0.0, 'running_since': None, 'framing_id': 'c', 'branch': 'b', 'auto_resume': False, **more}


def _approved(**more):
    return {'commit': HEAD, 'verdict': 'approved', 'issues': [], 'criteria': [], 'agent': 'juge', 'independent': True, **more}


def test_a_stop_by_the_limit_is_run_once_but_an_incident_still_twice(monkeypatch, tmp_path):
    from orchestrator import Control
    fake = _engine(tmp_path, _cut_run())
    seen = _ran(monkeypatch, _done('timeout'))
    assert fake._sure(fake.runs.row, tmp_path, ARGV, Control(), None, {'status': 'passed', 'duration_s': 900.0})['status'] == 'timeout'
    assert len(seen) == 1
    seen = _ran(monkeypatch, _done('failed', 3.0, output='boom'), _done('passed', 3.0))
    result = fake._sure(fake.runs.row, tmp_path, ARGV, Control(), None, {'status': 'passed', 'duration_s': 3.0})
    assert len(seen) == 2 and result['status'] == 'passed' and 'incident' in result


def test_a_stopped_related_form_never_starts_the_whole_suite_and_the_next_command_still_runs(monkeypatch, tmp_path):
    from orchestrator import Control
    other, run = [*ARGV, 'autre'], _cut_run('ready')
    fake = _engine(tmp_path, run, related=['test_a.py'])
    seen = _ran(monkeypatch, _done('timeout'), _done('passed', 5.0))
    results = fake._verify_in(None, run, tmp_path, [ARGV, other], [], Control(), None)
    assert ARGV not in seen and seen[0][-1] == 'test_a.py' and seen[1] == other and fake.checkouts == []
    assert results[0]['partial'] is True and results[0]['status'] == 'timeout' and results[0]['command'] == ' '.join(ARGV)
    assert results[1]['status'] == 'passed'


@pytest.mark.parametrize('before', ['ready', None])
def test_without_a_full_success_before_nothing_runs_on_the_original_and_nothing_is_corrected(monkeypatch, tmp_path, before):
    from orchestrator import Control
    run = _cut_run(before)
    fake = _engine(tmp_path, run)
    seen = _ran(monkeypatch, _done('timeout'))
    results = fake._verify_in(None, run, tmp_path, [ARGV], [], Control(), None)
    assert len(seen) == 1 and fake.checkouts == [] and 'origine' not in results[0] and 'Cause non établie' in results[0]['cause']
    run.update(tests={'commit': HEAD, 'results': results}, review=_approved())
    assert fake._failures(run) == [] and fake._problems(run) == [] and fake.resume_plan('m')['corrections'] == 0
    assert any('vérification incomplète' in text and CUT in text for text in fake.reserves(run)[1])


@pytest.mark.parametrize('origin, gap', [
    (_done('passed', 150.0, output='2 passed in 150.0s'), True), (_done('passed', 600.0, output='2 passed in 600.0s'), False), (_done('passed', 700.0, output='2 passed in 700.0s'), False),
    (_done('timeout'), False), (_done('failed', 3.0), False)])
def test_only_an_original_passing_in_less_than_half_the_limit_shows_a_gap(monkeypatch, tmp_path, origin, gap):
    from orchestrator import Control
    run = _cut_run('passed')
    fake = _engine(tmp_path, run)
    seen = _ran(monkeypatch, _done('timeout'), origin)
    results = fake._verify_in(None, run, tmp_path, [ARGV], [], Control(), None)
    assert seen == [ARGV, ARGV] and fake.checkouts == [BASE, HEAD]
    assert (results[0]['origine']['status'], results[0]['origine']['duration_s']) == (origin['status'], origin['duration_s'])
    run['tests'] = {'commit': HEAD, 'results': results}
    failures = fake._failures(run)
    if gap:
        assert len(failures) == 1 and all(w in failures[0] for w in ('1200 s', '150 s', 'bloque ou ralentit', 'rien n’est trouvé'))
        assert fake._incomplete(run) == [] and 'Écart démontré' in results[0]['cause']
    else:
        assert failures == [] and fake._problems(run) == [] and len(fake._incomplete(run)) == 1
        assert 'Cause non établie' in results[0]['cause']


def test_the_folder_comes_back_even_when_stopped_and_the_original_runs_only_once(monkeypatch, tmp_path):
    from orchestrator import Control, Stopped
    run = _cut_run('passed')
    fake = _engine(tmp_path, run)
    _ran(monkeypatch, _done('timeout'), Stopped())
    with pytest.raises(Stopped):
        fake._verify_in(None, run, tmp_path, [ARGV], [], Control(), None)
    assert fake.checkouts == [BASE, HEAD]
    fake.checkouts.clear()
    _ran(monkeypatch, _done('timeout'), _done('timeout'))
    first = fake._verify_in(None, run, tmp_path, [ARGV], [], Control(), None)
    run.update(tests={'commit': HEAD, 'results': first}, head_sha='c' * 40)      # a correction, same original version
    seen = _ran(monkeypatch, _done('timeout'))
    again = fake._verify_in(None, run, tmp_path, [ARGV], [], Control(), None)
    assert len(seen) == 1 and fake.checkouts == [BASE, HEAD] and again[0]['origine'] == first[0]['origine']


def test_an_incomplete_verification_stays_locked_whatever_is_accepted(monkeypatch, tmp_path):
    import fiabilite
    import orchestrator
    issue = {'severity': 'blocking', 'file': 'calc.py', 'description': 'Nom peu clair.', 'nature': 'demande_non_tenue'}
    run = _cut_run('ready', tests={'commit': HEAD, 'results': [_done('timeout')]}, review=_approved(verdict='changes', issues=[issue]),
                   accepted={'commit': HEAD, 'reserves': ['calc.py : Nom peu clair.']})
    fake = _engine(tmp_path, run)
    monkeypatch.setattr(orchestrator, 'git', lambda *args: 'calc.py\0')
    points = fake.reliability('m')
    blocked = fiabilite.locked(points)
    assert any(b.startswith('Vérification incomplète.') for b in blocked) and not any('Défaut non résolu' in b for b in blocked)
    assert not fiabilite.to_accept(points)
    with pytest.raises(ValueError, match='Vérification incomplète'):
        fake._let_through('m', 'Intégration bloquée, rien n’a été modifié.')


@pytest.mark.parametrize('only', [False, True])
def test_the_end_of_a_mission_never_delivers_an_incomplete_verification(tmp_path, only):
    from orchestrator import Control
    small = {'severity': 'minor', 'file': 'calc.py', 'description': 'Détail.', 'fix': True}
    run = _cut_run('ready', tests={'commit': HEAD, 'results': [_done('timeout')]}, review=_approved(issues=[small] if only else []))
    fake, tested = _engine(tmp_path, run), []
    fake._framing = lambda _id: {'payload': {}}
    fake._prepare = lambda _run: tmp_path
    fake._develop = lambda *args: None
    fake._test = lambda *args: tested.append(1)
    fake._refusal = lambda *args: None
    fake._review = (lambda *args: pytest.fail('aucun contrôle payé')) if only else (lambda *args: None)
    fake._correct = lambda *args, **more: pytest.fail('ni correction ni finition')
    fake._deliver = lambda *args, **more: pytest.fail('rien ne doit être livré')
    fake._step = lambda _id, kind=None, lot=None: {'id': 's', 'state': 'pending'}
    state, message = fake._deliver_all('m', Control(), only)
    assert state == 'attention' and 'vérification incomplète' in message and tested == [1]


def test_a_resume_with_only_an_incomplete_verification_calls_no_ai_and_says_so(tmp_path):
    run = _cut_run('ready', tests={'commit': HEAD, 'results': [_done('timeout')]}, review=_approved())
    fake, asked = _engine(tmp_path, run), []
    fake.pool = SimpleNamespace(settings=lambda: {'coordinator': None})
    fake._deliver_all = lambda _id, _control, only=False: asked.append(only) or ('attention', 'Toujours incomplète.')
    assert fake.execute('m') == 'attention' and asked == [True]
    assert any('sans aucun appel à une IA' in e for e in fake.runs.events)
    assert fake.runs.row['tests']['results'] == [_done('timeout')] and fake.runs.row['review']['commit'] == HEAD


def test_the_verification_alone_runs_only_the_stopped_command_and_keeps_the_others(monkeypatch, tmp_path):
    from orchestrator import Control
    other = [*ARGV, 'autre']
    passed, tool = _done('passed', 900.0), {'command': 'ruff check', 'status': 'passed', 'tool': 'Ruff', 'output': ''}
    run = _cut_run('ready', tests={'commit': HEAD, 'results': [passed, {**_done('timeout'), 'command': ' '.join(other)}, tool]},
                   review=_approved())
    fake = _engine(tmp_path, run)
    fake.pool = SimpleNamespace(settings=lambda: {'coordinator': None})
    fake._deliver_all = lambda _id, _control, only=False: ('attention', 'Toujours incomplète.')
    fake.execute('m')
    step = {'id': 't', 'run_id': 'm', 'kind': 'tests', 'lot': None, 'detail': None, 'attempts': 0, 'duration_s': 0.0}
    fake.runs.steps = lambda _id: [step]
    fake._watch = lambda _id: None
    fake._verify = lambda r, control, watch: fake._verify_in(None, r, tmp_path, [ARGV, other], [(['ruff', 'check'], 'Ruff')], control, watch)
    seen = _ran(monkeypatch, _done('passed', 5.0))
    fake._test('m', Control())
    assert seen == [other] and 'reprise' not in fake.runs.row['tests']
    results = fake.runs.row['tests']['results']
    assert passed in results and tool in results and any(r['command'] == ' '.join(other) and r['status'] == 'passed' for r in results)


def test_the_original_measure_survives_a_stop_later_in_the_series(monkeypatch, tmp_path):
    from orchestrator import Control, Stopped
    other, run = [*ARGV, 'autre'], _cut_run('passed')
    fake = _engine(tmp_path, run)
    step = {'id': 't', 'kind': 'tests', 'lot': None, 'detail': None}
    fake.runs.steps = lambda _id: [step]
    fake.runs.update_step = lambda _id, **fields: step.update(fields)
    _ran(monkeypatch, _done('timeout'), _done('passed', 700.0, output='2 passed in 700.0s'), Stopped())
    with pytest.raises(Stopped):
        fake._verify_in(None, run, tmp_path, [ARGV, other], [], Control(), None)
    fake.checkouts.clear()
    seen = _ran(monkeypatch, _done('timeout'), _done('passed', 5.0))
    results = fake._verify_in(None, run, tmp_path, [ARGV, other], [], Control(), None)
    assert seen == [ARGV, other] and fake.checkouts == [] and results[0]['origine']['duration_s'] == 700.0


def test_the_correction_is_told_the_measured_duration_and_the_limit(tmp_path):
    cut = {**_done('timeout', 1205.0), 'origine': {'status': 'passed', 'duration_s': 150.0, 'reussite_prouvee': True}}
    run = _cut_run('passed', tests={'commit': HEAD, 'results': [cut]})
    failures = _engine(tmp_path, run)._failures(run)
    assert len(failures) == 1 and all(w in failures[0] for w in ('1205 s', '1200 s', '150 s'))


def test_the_decision_shows_the_comparison_when_the_gap_is_demonstrated(tmp_path):
    from ai_coordinator_gui.services.coordination import CoordinationService as Service
    cut = {**_done('timeout'), 'origine': {'status': 'passed', 'duration_s': 150.0, 'reussite_prouvee': True}}
    run = _cut_run('passed', tests={'commit': HEAD, 'results': [cut]}, review=_approved())
    fake = _engine(tmp_path, run)
    stub = SimpleNamespace(engine=fake, runs=fake.runs, agent_label=str, jetons=Service.jetons, verification=Service.verification)
    stub.cout_reprise = lambda r: Service.cout_reprise(stub, r)
    situation = Service.decision(stub, run)['situation']
    assert 'la version d’origine réussit en 150 s' in situation and 'écart démontré' in situation and 'échouent' not in situation


def test_the_screen_says_incomplete_never_failed_and_advises_the_verification_alone(tmp_path):
    from ai_coordinator_gui.services.coordination import CoordinationService as Service
    run = _cut_run('ready', tests={'commit': HEAD, 'results': [_done('timeout')]}, review=_approved())
    fake = _engine(tmp_path, run)
    stub = SimpleNamespace(engine=fake, runs=fake.runs, agent_label=str, jetons=Service.jetons, verification=Service.verification)
    stub.cout_reprise = lambda r: Service.cout_reprise(stub, r)
    seen = Service.decision(stub, run)
    assert 'Aucun appel à une IA' in seen['choix'][0][2] and 'vérification incomplète' in seen['choix'][0][2]
    assert seen['conseil'] == 'resume' and 'sans aucun appel à une IA' in seen['raison'] and 'incomplète' in seen['raison']
    assert 'la vérification est incomplète' in seen['choix'][1][4] and 'échouent' not in seen['situation']
    quoi, dit, _ = Service.anomalies(stub, run)[0]
    assert 'échec' not in quoi.lower() and CUT in dit
    titre, _, texte = Service.explication(stub, {**run, 'state': 'running'}, [], {'state': 'completed', 'kind': 'tests',
                                                                               'detail': {'results': run['tests']['results']}})
    assert titre == 'Vérification incomplète' and 'suivra' not in texte and CUT in texte


def test_a_stop_is_said_with_minutes_from_the_limit_and_never_as_an_earlier_failure():
    import orchestrator
    from orchestrator import Orchestrator, outcome_text
    cut = _done('timeout')
    run = _cut_run('passed', tests={'commit': HEAD, 'results': [cut]})
    assert orchestrator.minutes() == f'{orchestrator.TEST_TIMEOUT_S / 60:g} minutes' == '20 minutes'
    assert CUT in outcome_text([cut]) and Orchestrator._verdict(run, cut) == CUT and Orchestrator._reserves(run) == []
    fast = {**cut, 'origine': {'status': 'passed', 'duration_s': 150.0, 'reussite_prouvee': True}}
    assert 'la version d’origine réussit en 150 s' in outcome_text([fast]) and '150 s' in Orchestrator._verdict(run, fast)


def test_a_verification_alone_interrupted_stays_without_any_ai_on_the_next_resume(tmp_path):
    from orchestrator import Stopped
    run = _cut_run('ready', tests={'commit': HEAD, 'results': [_done('timeout')]}, review=_approved())
    fake, asked = _engine(tmp_path, run), []
    fake.pool = SimpleNamespace(settings=lambda: {'coordinator': None})

    def deliver(_id, _control, only=False):
        asked.append(only)
        if len(asked) == 1:
            raise Stopped()      # suspended during the verification
        return 'attention', 'Toujours incomplète.'
    fake._deliver_all = deliver
    assert fake.execute('m') == 'suspended' and fake.runs.row['tests'].get('reprise')
    fake.runs.events.clear()
    assert fake.execute('m') == 'attention' and asked == [True, True]
    assert any('sans aucun appel à une IA' in e for e in fake.runs.events)


def test_the_verification_alone_runs_again_only_the_form_that_was_stopped(monkeypatch, tmp_path):
    from orchestrator import Control
    run = _cut_run('ready', tests={'commit': HEAD, 'reprise': True, 'results': [_done('timeout')]}, review=_approved())
    fake = _engine(tmp_path, run, related=['test_a.py'])
    seen = _ran(monkeypatch, _done('passed', 900.0))
    results = fake._verify_in(None, run, tmp_path, [ARGV], [], Control(), None)
    assert seen == [ARGV] and results[0]['status'] == 'passed' and 'partial' not in results[0]
    run['tests'] = {'commit': HEAD, 'reprise': True, 'results': [_done('timeout', partial=True)]}
    seen = _ran(monkeypatch, _done('passed', 5.0), _done('passed', 900.0))
    fake._verify_in(None, run, tmp_path, [ARGV], [], Control(), None)
    assert seen[0][-1] == 'test_a.py' and seen[1] == ARGV


def test_the_summary_never_calls_an_incomplete_verification_a_defect():
    import fiabilite
    cut = {'niveau': fiabilite.CRITICAL, 'constat': fiabilite.INCOMPLETE, 'preuve': 'x'}
    defect = {**cut, 'constat': 'Défaut non résolu.'}
    assert 'défaut critique' not in fiabilite.summary([cut]) and 'bloquée' in fiabilite.summary([cut])
    assert '1 défaut critique.' in fiabilite.summary([cut, defect])      # a real one beside it stays said


# D66: one presentation rule decided on facts. Data in memory only: no mission, no wait, no Git.
@pytest.mark.parametrize('now, sens', [
    ({'kind': 'attente', 'action': 'Aucune', 'live': False}, 'neutre'),          # automatic resume: grey
    ({'kind': 'blocage', 'action': 'Aucune', 'live': False}, 'neutre'),          # relaunched by the application itself
    ({'kind': 'blocage', 'action': 'Reprendre', 'live': False}, 'bloque'),       # stopped by an obstacle: red
    ({'kind': 'decision', 'action': 'Votre décision', 'live': False}, 'vigilance'),
    ({'kind': 'suspension', 'action': 'Reprendre', 'live': False}, 'vigilance'),
    ({'kind': 'execution', 'action': 'Aucune', 'live': True}, 'actif'),
    ({'kind': 'basculement', 'action': 'Aucune', 'live': True}, 'actif'),
    ({'kind': 'execution', 'action': 'Aucune', 'live': False}, 'neutre'),       # no sign of activity: never blue
    ({'kind': 'execution', 'action': 'À démarrer', 'live': False}, 'vigilance'),
    ({'kind': 'fin', 'action': 'Aucune', 'live': False}, 'neutre')])
def test_d66_a_situation_takes_its_colour_from_its_facts(now, sens):
    from ai_coordinator_gui.theme import SENS, presentation, sens_situation
    assert sens_situation(now) == sens
    teinte, icone, famille = presentation(sens)
    assert (teinte, icone, famille) == SENS[sens]
    assert presentation('inconnu') == SENS['neutre']      # an unknown meaning is never a success


def test_d66_one_icon_per_meaning_and_no_orange_state():
    from ai_coordinator_gui.theme import PALETTE, SENS, TONS
    assert len({icone for _, icone, _ in SENS.values()}) == len(SENS)
    assert {famille for *_, famille in SENS.values()} == {'neutral', 'running', 'success', 'warning', 'danger'}
    assert {teinte for teinte, *_ in SENS.values()} == {'text_secondary', 'accent', 'status_ok', 'status_wait', 'status_alert'}
    assert {'status_fix', 'status_hold'}.isdisjoint(PALETTE)
    assert set(TONS.values()) <= set(SENS)
    assert {'set', 'fix'}.isdisjoint(TONS) and {t for _, t in method.ITEM_STATES.values()} <= set(TONS)


def test_d66_markdown_is_shown_as_text_never_as_raw_markup():
    from ai_coordinator_gui.views.scoping_view import sans_balises
    assert sans_balises('**Ce qui est signalé :** `x` vaut 2**3**2 et 2 ** 3') == 'Ce qui est signalé : x vaut 232 et 2 ** 3'
    assert sans_balises('# Titre\n## Sous-titre') == 'Titre\nSous-titre'
    assert sans_balises('- premier\n* second\n1. garde son ordre') == '• premier\n• second\n1. garde son ordre'
    assert sans_balises('Voir [la doc](https://exemple.test/x).') == 'Voir la doc.'
    assert sans_balises('```python\nprint(1)\n```') == 'print(1)\n'
    assert sans_balises('Un *italique* et _autre_ restent lisibles ; 2 * 3 et snake_case intacts') == \
        'Un italique et autre restent lisibles ; 2 * 3 et snake_case intacts'
    assert sans_balises('~~barré~~ et __gras__') == 'barré et gras'
    assert sans_balises('> citation') == 'citation'


def test_d66_origins_are_grey_and_a_validation_is_green():
    mine = framings(['vision | ajouter | - | Un but'])
    valide = method.outline(method.reference(mine), [], lambda r: None, mine)[0]['children'][0]
    assert (valide['state'], valide['tone']) == ('Validé par vous', 'ok')
    lu = takeover('vision | ajouter | - | Un but [S.md:1]', 'route | ajouter | acquis | Fait [S.md:2]')
    nodes = method.outline(method.reference(lu), [], lambda r: None, lu)
    repris, fait = nodes[0]['children'][0], nodes[4]['children'][0]
    assert (repris['state'], repris['tone']) == ('Repris de vos documents', 'none')
    assert (fait['state'], fait['tone']) == ('Déjà réalisé', 'none')
    assert 'info' not in {n['tone'] for n in nodes}      # no phase is blue without real activity


def _en_main(state, **more):
    return {'id': 'r', 'framing_id': 'c0', 'state': state, 'title': 'Lot', 'message': '', 'created_at': 1.0,
            'tests': None, 'review': None, 'base_sha': BASE, 'head_sha': HEAD, **more}


@pytest.mark.parametrize('run, now, shown, tone', [
    (_en_main('running'), {'kind': 'execution', 'action': 'Aucune', 'live': True}, 'En cours', 'info'),
    (_en_main('running'), {'kind': 'execution', 'action': 'Aucune', 'live': False}, 'En attente', 'none'),   # no sign of activity
    (_en_main('running'), {'kind': 'blocage', 'action': 'Aucune', 'live': False}, 'En attente', 'none'),     # relaunched by itself
    (_en_main('queued'), {'kind': 'execution', 'action': 'À démarrer', 'live': False}, 'En attente', 'wait'),
    (_en_main('suspended', resume_at=5.0), {'kind': 'attente', 'action': 'Aucune', 'live': False}, 'En attente', 'none'),
    (_en_main('suspended', waiting=True, auto_resume=True), {'kind': 'attente', 'action': 'Aucune', 'live': False}, 'En attente', 'none'),
    (_en_main('suspended'), {'kind': 'suspension', 'action': 'Reprendre', 'live': False}, 'Suspendue', 'wait'),
    (_en_main('suspended'), {'kind': 'blocage', 'action': 'Reprendre', 'live': False}, 'Bloquée', 'blocked'),   # stopped by an obstacle
    (_en_main('attention'), {'kind': 'decision', 'action': 'Votre décision', 'live': False}, 'Votre décision est attendue', 'wait')])
def test_d66_structure_colours_a_mission_with_the_rule_of_the_other_screens(run, now, shown, tone):
    from ai_coordinator_gui.theme import TONS, sens_situation
    rows = framings(['route | ajouter | ici | Lecture'])
    etape = method.outline(method.reference(rows), [{**run, 'sens': sens_situation(now)}], lambda r: 'à vérifier', rows)[4]['children'][0]
    assert (etape['state'], etape['tone']) == (shown, tone)
    assert (etape['children'][0]['state'], etape['children'][0]['tone']) == (shown, tone)
    assert TONS[etape['tone']] == sens_situation(now)      # the same meaning as Projet and Missions for the same facts


def test_d66_without_its_situation_a_running_mission_is_never_blue():
    rows = framings(['route | ajouter | ici | Lecture'])
    etape = method.outline(method.reference(rows), [_en_main('running')], lambda r: 'à vérifier', rows)[4]['children'][0]
    assert (etape['state'], etape['tone']) == ('Situation non vérifiable', 'none')


# Requirement 5: (recorded state, situation, words, meaning), the same on Structure, Missions and Projet.
SITUATIONS = [
    ('running', {'kind': 'execution', 'action': 'Aucune', 'live': True}, 'En cours', 'actif'),
    ('running', {'kind': 'basculement', 'action': 'Aucune', 'live': True}, 'Relais en cours', 'actif'),
    ('queued', {'kind': 'execution', 'action': 'Aucune', 'live': True}, 'En cours', 'actif'),        # queued, really active
    ('running', {'kind': 'blocage', 'action': 'Aucune', 'live': False}, 'En attente', 'neutre'),     # relaunched by itself
    ('running', {'kind': 'execution', 'action': 'Aucune', 'live': False}, 'En attente', 'neutre'),   # no sign of activity
    ('running', {'kind': 'basculement', 'action': 'Aucune', 'live': False}, 'En attente', 'neutre'),
    ('queued', {'kind': 'execution', 'action': 'À démarrer', 'live': False}, 'En attente', 'vigilance'),
    ('queued', {'kind': 'file', 'action': 'Aucune', 'live': False}, 'En attente', 'neutre'),       # held by its previous mission
    ('suspended', {'kind': 'attente', 'action': 'Aucune', 'live': False}, 'En attente', 'neutre'),
    ('suspended', {'kind': 'suspension', 'action': 'Reprendre', 'live': False}, 'Suspendue', 'vigilance'),
    ('suspended', {'kind': 'blocage', 'action': 'Reprendre', 'live': False}, 'Bloquée', 'bloque'),
    ('attention', {'kind': 'decision', 'action': 'Votre décision', 'live': False}, 'Votre décision est attendue', 'vigilance')]


@pytest.mark.parametrize('state, now, shown, sens', SITUATIONS)
def test_d66_b_one_word_and_one_meaning_on_the_three_screens(state, now, shown, sens):
    from ai_coordinator_gui.theme import TONS, sens_situation
    from ai_coordinator_gui.views.dashboard_view import cadre_mission
    from ai_coordinator_gui.views.missions_view import etat_affiche
    assert CoordinationService.etat_situation(now) == (shown, sens) and sens_situation(now) == sens
    desk = CoordinationService.__new__(CoordinationService)
    desk.overview = lambda run_id: {'now': now}
    run = _en_main(state)
    etat, lu = desk._etat(run)      # what structure() hands to the outline
    rows = framings(['route | ajouter | ici | Lecture'])
    etape = method.outline(method.reference(rows), [{**run, 'etat': etat, 'sens': lu}], lambda r: 'à vérifier', rows)[4]['children'][0]
    assert (etape['state'], TONS[etape['tone']]) == (shown, sens)                                   # Structure
    assert (etape['children'][0]['state'], TONS[etape['children'][0]['tone']]) == (shown, sens)
    assert etat_affiche(run, now, False) == (shown, sens)                                          # Missions: pastille and current entry
    assert cadre_mission(run, now) == ('Mission en cours' if sens == 'actif' else 'Mission en attente', shown, sens)   # Projet
    if now['kind'] != 'basculement':      # with only the meaning, Structure finds the same words
        seul = method.outline(method.reference(rows), [{**run, 'sens': sens}], lambda r: 'à vérifier', rows)[4]['children'][0]
        assert (seul['state'], TONS[seul['tone']]) == (shown, sens)


def _pas_a_pas(**step):
    return {'id': 's', 'state': 'running', 'agent': 'local', 'model': '', 'activity': 'Lecture', 'title': 'Développement',
            'running_since': 1.0, 'seen_at': None, 'partial': None, 'kind': 'dev', **step}


@pytest.mark.parametrize('state, steps, executing, shown, sens', [
    ('running', [], False, 'En attente', 'neutre'),                                          # stopped without warning, relaunched
    ('running', [_pas_a_pas(seen_at=0.0)], True, 'En attente', 'neutre'),                   # no sign of activity for a long time
    ('running', [_pas_a_pas(seen_at=9e12)], True, 'En cours', 'actif'),
    ('queued', [], True, 'En cours', 'actif'),                                                # queued with activity observed
    ('queued', [_pas_a_pas(seen_at=9e12)], True, 'En cours', 'actif'),
    ('queued', [], False, 'En attente', 'vigilance')])
def test_d66_b_en_cours_only_with_an_observed_activity(state, steps, executing, shown, sens):
    from ai_coordinator_gui.views.dashboard_view import cadre_mission
    from ai_coordinator_gui.views.missions_view import etat_affiche
    desk = CoordinationService.__new__(CoordinationService)
    desk.runs = SimpleNamespace(calls=lambda run_id: [])
    run = {**_en_main(state), 'plan': None}
    now = desk._situation(run, steps, executing)
    assert CoordinationService.etat_situation(now) == (shown, sens)
    assert etat_affiche(run, now, False) == (shown, sens)
    assert cadre_mission(run, now)[0] == ('Mission en cours' if sens == 'actif' else 'Mission en attente')


@pytest.mark.parametrize('prior, said', [
    ({'state': 'running'}, '« Avant » est en cours.'),
    ({'state': 'suspended', 'message': 'Forfait épuisé.', 'resume_at': None, 'waiting': None, 'auto_resume': 0},
     '« Avant » est arrêtée : Forfait épuisé.'),
    ({'state': 'suspended', 'message': 'Forfait épuisé.', 'resume_at': 2e9, 'waiting': None, 'auto_resume': 1},
     '« Avant » est arrêtée : Forfait épuisé.')])
def test_mission_014_a_queued_mission_says_what_it_waits_for_without_asking_anything(prior, said):
    """Lot 1, attendu 2: neither « À démarrer » nor « Reprendre » behind a previous mission; a blocked one gives its cause."""
    from ai_coordinator_gui.views.dashboard_view import cadre_mission
    from ai_coordinator_gui.views.missions_view import etat_affiche
    before = {**_en_main('suspended'), 'id': 'p', 'title': 'Avant', 'plan': None, **prior}
    desk = CoordinationService.__new__(CoordinationService)
    desk.runs = SimpleNamespace(calls=lambda run_id: [], steps=lambda run_id: [])
    desk.engine = SimpleNamespace(held_by=lambda run: before)
    desk.executing = lambda run_id: False
    run = {**_en_main('queued'), 'plan': None, 'tools': {'apres': 'p'}}
    now = desk._situation(run, [], False)
    assert (now['kind'], now['action'], now['title']) == ('file', 'Aucune', 'Démarre seule après « Avant »')
    assert now['lines'][0] == said
    if prior['state'] == 'suspended':
        assert now['lines'][1].startswith('Elle attend : ')
    assert CoordinationService.etat_situation(now) == ('En attente', 'neutre')
    assert etat_affiche(run, now, False) == ('En attente', 'neutre')
    assert cadre_mission(run, now) == ('Mission en attente', 'En attente', 'neutre')
    # Freed (delivered or closed): the ordinary rendering comes back, the engine starts it on its next pass.
    desk.engine = SimpleNamespace(held_by=lambda run: None)
    assert desk._situation(run, [], False)['action'] == 'À démarrer'
    # An unreadable previous mission frees nothing and is said so.
    def illisible(run):
        raise ValueError('Mission inconnue')
    desk.engine = SimpleNamespace(held_by=illisible)
    assert 'illisible' in desk._situation(run, [], False)['lines'][0]


class _File:
    """RunStore réduit à ce que resume_due lit : des missions de deux projets."""
    def __init__(self, *rows):
        self.rows = {r['id']: r for r in rows}

    def runs(self, project_id=None, states=()):
        return [dict(r) for r in self.rows.values() if not states or r['state'] in states]

    def run(self, run_id):
        if run_id not in self.rows:
            raise ValueError('Mission inconnue')
        return dict(self.rows[run_id])


def test_mission_014_resume_due_starts_a_queue_by_the_rule_of_the_engine_project_by_project():
    """Attendus 1, 4 et 10: the interface asks Orchestrator.held_by; a blocked mission of A never holds B."""
    from orchestrator import Orchestrator
    row = lambda ident, project, state, apres=None: {'id': ident, 'project_id': project, 'state': state, 'auto_resume': 0,
                                                    'tools': {'apres': apres} if apres else {}, 'title': ident}
    runs = _File(row('a1', 'A', 'suspended'), row('a2', 'A', 'queued', 'a1'),
                 row('b1', 'B', 'delivered'), row('b2', 'B', 'queued', 'b1'),
                 row('c1', 'C', 'cancelled'), row('c2', 'C', 'queued', 'c1'),
                 row('d2', 'D', 'queued', 'perdue'), row('e1', 'E', 'queued'))
    closed = []
    engine = Orchestrator.__new__(Orchestrator)
    engine.runs, engine.settle = runs, lambda run_id: closed.append(run_id) or False
    started = []
    desk = CoordinationService.__new__(CoordinationService)
    desk._balaye, desk._active, desk.runs, desk.engine = True, set(), runs, engine
    desk.executing = lambda run_id: False
    desk.start = lambda run_id, alone=False: started.append(run_id)
    assert sorted(desk.resume_due(now=1.0)) == ['b2', 'c2']    # delivered or closed; A blocked, D unreadable, E alone
    assert closed == ['a1']                                     # settle asked first, even without automatic resumption
    # The previous mission closed by settle (work proven in the project): its queue leaves on the same pass.
    runs.rows['a1']['auto_resume'] = 1
    engine.settle = lambda run_id: runs.rows[run_id].update(state='cancelled') or True
    started.clear()
    assert 'a2' in desk.resume_due(now=2.0) and 'a2' in started


def test_d66_b_an_unreadable_situation_is_never_en_cours():
    def illisible(run_id):
        raise OSError('base occupée')
    desk = CoordinationService.__new__(CoordinationService)
    desk.overview = illisible
    assert desk._etat(_en_main('running')) == (None, None)
    assert desk._etat(_en_main('delivered')) == (None, None)       # a closed mission has no situation
    assert method.etat_actif({**_en_main('running'), 'etat': None, 'sens': None}) == ('Situation non vérifiable', 'none')
    assert method.etat_actif({**_en_main('running'), 'etat': 'En cours', 'sens': 'inconnu'}) == ('Situation non vérifiable', 'none')


def test_d66_b_a_finished_mission_keeps_its_conclusion():
    from ai_coordinator_gui.views.dashboard_view import cadre_mission
    from ai_coordinator_gui.views.missions_view import etat_affiche
    fin = {'kind': 'fin', 'title': '', 'live': False, 'action': 'Aucune', 'lines': ['']}
    assert etat_affiche(_en_main('delivered'), fin, True) == ('Intégrée', 'neutre')
    assert etat_affiche(_en_main('delivered'), fin, False) == ('En attente d’intégration', 'neutre')
    assert etat_affiche(_en_main('cancelled'), fin, False) == ('Arrêtée', 'neutre')
    assert cadre_mission(_en_main('delivered'), fin) == ('Dernière mission', 'En attente d’intégration', 'neutre')


def test_d66_a_step_state_takes_the_icon_and_colour_of_its_meaning():
    from ai_coordinator_gui.theme import SENS, etat_etape
    for sens, (teinte, icone, _) in SENS.items():
        assert etat_etape(sens, 'Texte') == (icone, 'Texte', teinte)      # always with its words
    assert etat_etape('inconnu', 'Texte') == (SENS['neutre'][1], 'Texte', SENS['neutre'][0])


@pytest.mark.parametrize('more, proof, shown, tone', [
    ({'dans_projet': False}, 'prouvé', 'En attente d’intégration', 'wait'),      # its checks passed, still not in the project
    ({}, 'prouvé', 'En attente d’intégration', 'wait'),                          # presence unknown: never said in
    ({'dans_projet': False}, 'à vérifier', 'En attente d’intégration, à vérifier', 'wait'),
    ({'dans_projet': True}, 'prouvé', 'Intégrée et prouvée', 'ok'),
    ({'dans_projet': True}, 'à vérifier', 'Intégrée, à vérifier', 'wait'),
    ({'head_sha': BASE}, 'prouvé', 'Sans changement', 'none')])
def test_d66_a_result_waits_for_integration_until_the_project_holds_it(more, proof, shown, tone):
    rows = framings(['route | ajouter | ici | Lecture'])
    mission = method.outline(method.reference(rows), [_en_main('delivered', **more)], lambda r: proof, rows)[4]['children'][0]['children'][0]
    assert (mission['state'], mission['tone']) == (shown, tone)
    reserve = method.outline(method.reference(rows), [_en_main('delivered', dans_projet=True)], lambda r: 'à vérifier', rows,
                             issue=lambda r: method.ACCEPTE)[4]['children'][0]['children'][0]
    assert (reserve['state'], reserve['tone']) == ('Intégrée, réserves acceptées', 'wait')      # its own words, never green


@pytest.mark.parametrize('refs, integree, shown', [
    ({}, False, 'En attente d’intégration'), ({}, True, 'Intégrée'), ({'head_sha': BASE}, False, 'Sans changement'),
    ({'base_sha': None, 'head_sha': None}, False, 'En attente d’intégration'),      # missing references: no change not established
    ({'base_sha': None, 'head_sha': None}, True, 'Intégrée')])
def test_d66_the_selector_and_structure_say_the_same_state_of_a_result(refs, integree, shown):
    from ai_coordinator_gui.views.missions_view import etat_mission
    run = _en_main('delivered', **refs)
    assert etat_mission(run, integree) == shown
    rows = framings(['route | ajouter | ici | Lecture'])
    mission = method.outline(method.reference(rows), [{**run, 'dans_projet': integree}], lambda r: 'prouvé', rows)[4]['children'][0]['children'][0]
    assert mission['state'].startswith(shown)


def test_d66_the_percentage_waits_for_a_complete_coverage():
    etat, montre = CoordinationService.etat_couverture, CoordinationService.pourcentage_affiche
    assert (etat(None, 0), etat({}, 0), etat({'vision': {'non_lus': 2}}, 2)) == ('indisponible', 'complete', 'incomplete')
    assert (montre(60, 'complete'), montre(60, 'incomplete'), montre(60, 'indisponible'), montre(None, 'complete')) == (60, None, None, None)


def _fini(**more):
    return {'id': 'm', 'state': 'delivered', 'base_sha': BASE, 'head_sha': HEAD, 'message': 'Livré', 'accepted': None,
            'tests': {'commit': HEAD, 'results': [_done('passed', 3.0)]}, 'review': {**_approved(), 'summary': 'Fait.'}, **more}


@pytest.mark.parametrize('run, blocages, vert', [
    (_fini(), 0, True),
    (_fini(tests={'commit': HEAD, 'results': [_done('passed', 3.0), _done('failed', 3.0, deja_avant=['t'])]}), 0, True),
    (_fini(), 1, False),                                                                     # a blocking point
    (_fini(tests=None), 0, False), (_fini(tests={'commit': HEAD, 'results': []}), 0, False),  # no real verification
    (_fini(tests={'commit': HEAD, 'results': [{'command': 'ruff', 'status': 'passed', 'tool': 'Ruff'}]}), 0, False),
    (_fini(tests={'commit': HEAD, 'results': [_done('timeout')]}), 0, False),                # stopped by the limit: incomplete
    (_fini(tests={'commit': HEAD, 'results': [_done('passed', 3.0), _done('error', 3.0)]}), 0, False),
    (_fini(tests={'commit': HEAD, 'results': [_done('passed', 3.0, partial=True)]}), 0, False),
    (_fini(tests={'commit': BASE, 'results': [_done('passed', 3.0)]}), 0, False),           # verifications of another version
    (_fini(review=None), 0, False), (_fini(review=_approved(commit=BASE)), 0, False),        # no control, or an outdated one
    (_fini(review={k: v for k, v in _approved().items() if k != 'commit'}), 0, False),      # control of an unknown version
    (_fini(review=_approved(verdict=None)), 0, False),
    (_fini(tests={'commit': HEAD, 'results': 'abîmé'}), 0, False), (_fini(head_sha=''), 0, False)])
def test_d66_zero_blockage_is_green_only_on_complete_facts(run, blocages, vert):
    assert CoordinationService.zero_blocage(run, blocages) is vert


def _bureau_fini(integre=''):
    desk = CoordinationService.__new__(CoordinationService)
    desk.engine = SimpleNamespace(integrated=lambda _id: integre, sent=lambda _id: '')
    desk.runs = SimpleNamespace(events=lambda _id: [])  # no publication event in this fixture
    desk.agent_label = str
    return desk


def test_d66_the_summary_says_zero_blockage_once_and_waits_for_integration():
    vue = _bureau_fini().synthese(_fini())
    assert (vue['titre'], vue['ton']) == ('En attente d’intégration, contrôlée', 'status_wait')
    assert [p for p in vue['points'] if p[0] == '0 blocage.'] == [('0 blocage.', 'status_ok')]
    for run in (_fini(review=None), _fini(review=_approved(commit=BASE)), _fini(tests={'commit': HEAD, 'results': []})):
        assert '0 blocage.' not in [p for p, _ in _bureau_fini().synthese(run)['points']]
    grave = {'severity': 'blocking', 'file': 'a.py', 'description': 'Perte de données.'}
    bloque = _bureau_fini().synthese(_fini(review=_approved(verdict='changes', issues=[grave])))
    assert bloque['ton'] == 'status_alert' and bloque['titre'].startswith('En attente d’intégration') and '0 blocage.' not in [p for p, _ in bloque['points']]
    assert '0 blocage.' not in [p for p, _ in _bureau_fini().synthese(_fini(), {'bloque': True})['points']]
    dedans = _bureau_fini('Intégré dans main.').synthese(_fini())
    assert (dedans['titre'], dedans['ton']) == ('Intégrée à votre projet', 'status_ok')
    assert _bureau_fini().synthese(_fini(head_sha=BASE))['titre'] == 'Terminée, sans changement'
    # Two missing references do not establish « no change »: the same words as the selector and Structure.
    assert _bureau_fini().synthese(_fini(base_sha=None, head_sha=None))['titre'].startswith('En attente d’intégration')


# D66 B, lot 1: present, absent, or not verifiable. A Git failure is never a presence.
def _presence(monkeypatch, *reponses, integre=''):
    """Service without a database: Git answers in turn (an exception is raised), the clock is moved by hand."""
    import reflection
    from ai_coordinator_gui.services import coordination
    desk = CoordinationService.__new__(CoordinationService)
    desk._reunis = {}
    desk.engine = SimpleNamespace(integrated=lambda _id: integre)
    horloge, appels, file = [1000.0], [], list(reponses)

    def git(root, *args):
        appels.append(args)
        reponse = file.pop(0)
        if isinstance(reponse, Exception):
            raise reponse
        return reponse
    monkeypatch.setattr(reflection, 'git', git)
    monkeypatch.setattr(coordination, 'time', SimpleNamespace(time=lambda: horloge[0]))
    return desk, horloge, appels


def test_d66b_an_unreadable_git_is_not_verifiable_then_read_again_after_20_s(monkeypatch):
    desk, horloge, appels = _presence(monkeypatch, ValueError('Opération Git impossible'), OSError('occupé'), HEAD + '\n', '')
    run = _en_main('delivered', root='.')
    assert desk._dans_le_projet(run) is None
    assert desk._dans_le_projet(run) is None and len(appels) == 1          # the 20 s window holds for an unknown answer too
    assert desk._reunis[('r', HEAD)][0] is not True                           # never memorised as a presence
    horloge[0] += 21
    assert desk._dans_le_projet(run) is None and len(appels) == 2
    horloge[0] += 21
    assert desk._dans_le_projet(run) is False and len(appels) == 3         # Git answers again: absent
    horloge[0] += 21
    assert desk._dans_le_projet(run) is True and len(appels) == 4          # then present, without restarting the service
    horloge[0] += 21
    assert desk._dans_le_projet(run) is True and len(appels) == 4          # a confirmed presence stays acquired


def test_d66b_a_presence_already_acquired_survives_a_git_failure(monkeypatch):
    desk, horloge, appels = _presence(monkeypatch, ValueError('Opération Git impossible'), integre='Intégré dans main.')
    assert desk._dans_le_projet(_en_main('delivered', root='.')) is True and appels == []
    desk, horloge, appels = _presence(monkeypatch, '', ValueError('Opération Git impossible'))
    run = _en_main('delivered', root='.')
    assert desk._dans_le_projet(run) is True
    horloge[0] += 60
    assert desk._dans_le_projet(run) is True and len(appels) == 1


@pytest.mark.parametrize('base, head', [(None, None), ('', ''), (BASE, None), (None, HEAD), ('', HEAD), (BASE, '')])
def test_d66b_empty_references_establish_nothing_and_git_is_not_asked(monkeypatch, base, head):
    desk, _, appels = _presence(monkeypatch, '')
    run = _en_main('delivered', root='.', base_sha=base, head_sha=head)
    assert desk._dans_le_projet(run) is None and appels == []
    desk, _, appels = _presence(monkeypatch, '', integre='Intégré dans main.')
    assert desk._dans_le_projet(run) is True and appels == []
    same = _en_main('delivered', root='.', head_sha=BASE)
    assert desk._dans_le_projet(same) is True and appels == []
    rows = framings(['route | ajouter | ici | Lecture'])
    for marque in ({'dans_projet': False, method.PRESENCE_NON_VERIFIABLE: True}, {}):
        mission = method.outline(method.reference(rows), [{**run, **marque}], lambda r: 'prouvé', rows)[4]['children'][0]['children'][0]
        assert mission['state'] != 'Sans changement' and not mission['state'].startswith('Intégrée')
    sans = method.outline(method.reference(rows), [{**same}], lambda r: 'prouvé', rows)[4]['children'][0]['children'][0]
    assert sans['state'] == 'Sans changement'


def test_d66b_a_result_not_verifiable_is_grey_in_structure_and_distinct_from_an_absent_key():
    rows = framings(['route | ajouter | ici | Lecture'])
    for proof in ('prouvé', 'à vérifier'):
        run = _en_main('delivered', dans_projet=False, **{method.PRESENCE_NON_VERIFIABLE: True})
        mission = method.outline(method.reference(rows), [run], lambda r: proof, rows)[4]['children'][0]['children'][0]
        assert (mission['state'], mission['tone']) == ('Présence dans le projet non vérifiable', 'none')
    etape = method.outline(method.reference(rows, lambda f: method.NON_VERIFIABLE), [], lambda r: 'prouvé', rows)[4]['children'][0]
    assert (etape['state'], etape['tone']) == ('Présence non vérifiable', 'none') and etape['value'] is None
    # A modified step keeps its words: the project is not known to hold the new ones.
    found = framings([f'route | ajouter | - | {OLD}'], [f'route | modifier | M1 | {NEW}'])
    item = method.reference(found, lambda i: method.NON_VERIFIABLE if i == 'c1' else None)[0]
    assert item['text'] == OLD and 'non vérifiable' in item['prevu']['ou']


def _livree_hors(**change):
    from test_method import RESERVE, _livree
    return _livree(**{'head_sha': 'def', 'accepted': {'commit': 'def', 'reserves': [RESERVE], 'at': 1.0}, **change})


PROUVEE = {'review': {'commit': 'def', 'verdict': 'approved', 'criteria': [{'criterion': 'export CSV', 'status': 'met'}]},
           'tests': {'commit': 'def', 'results': [{'command': 'pytest', 'status': 'passed'}]}, 'accepted': None}


def test_d66b_a_presence_not_verifiable_is_never_proven_accepted_nor_green(monkeypatch):
    from test_method import _bureau, _vue
    assert _bureau(monkeypatch, dedans=True)._issue(_livree_hors()) == method.ACCEPTE       # the control: in, agreed
    desk = _bureau(monkeypatch, dedans=None)
    assert desk._issue(_livree_hors()) != method.ACCEPTE
    for run in (_livree_hors(), _livree_hors(**PROUVEE)):
        reference, tree, etapes = _vue(desk, run)
        assert reference['items'][0]['state'] == method.NON_VERIFIABLE
        etape = etapes['M1']
        assert (etape['state'], etape['tone']) == ('Présence non vérifiable', 'none') and etape['value'] != 100
        mission = etape['children'][0]
        assert (mission['state'], mission['tone']) == ('Présence dans le projet non vérifiable', 'none')
        assert 'Intégrée' not in mission['state'] and 'prouvée' not in mission['state']
        avancement = tree['avancement']
        assert (avancement['prouvees'], avancement['acceptees'], avancement['a_tester']) == (0, 0, 1)
    _, _, prouvee = _vue(_bureau(monkeypatch, dedans=True), _livree_hors(**PROUVEE))
    assert (prouvee['M1']['state'], prouvee['M1']['tone']) == ('Prouvé par une mission', 'ok')       # the control


def test_d66b_pending_files_and_the_reference_never_say_an_unknown_presence_established(monkeypatch):
    import reflection
    from test_method import _bureau
    desk = _bureau(monkeypatch, dedans=None)
    desk._attente = {}
    monkeypatch.setattr(reflection, 'git', lambda root, *args: 'docs/a.md\0')
    assert desk._en_attente([_livree_hors()]) == {'docs/a.md'}      # still waiting, never counted as in the project
    run = _livree_hors(project_id='p')
    desk.runs = SimpleNamespace(author=lambda framing_id: None, runs=lambda project_id: [run])
    for dedans, debut in ((None, 'Présence dans le projet non vérifiable : '), (False, 'Appliqué une fois le travail dans le projet : ')):
        monkeypatch.setattr(desk, '_dans_le_projet', lambda r, d=dedans: d)
        lignes = desk._referentiel_concerne(run)
        assert lignes and all(ligne.startswith(debut) for ligne in lignes)
    monkeypatch.setattr(desk, '_dans_le_projet', lambda r: True)
    assert not any(ligne.startswith(('Présence', 'Appliqué')) for ligne in desk._referentiel_concerne(run))


# ---- A free agent wished by the user, from framing to control (no AI is ever called here)
SIMPLE = 'Privilégie une IA gratuite. Corrige la faute de frappe dans le titre.'
LARGE = 'Privilégie une IA gratuite. Fais un audit complet du projet.'


@pytest.mark.parametrize('messages, wish', [
    (('Privilégie une IA gratuite',), 'preference'), (('Pour ce travail, privilégie une IA locale',), 'preference'),
    (('Uniquement une IA gratuite',), 'exigence'), (('Utilise seulement des IA gratuites',), 'exigence'),
    (('Obligatoirement une IA locale',), 'exigence'), (('Privilégie uniquement une IA gratuite',), 'exigence'),
    (('Corrige add dans calc.py',), ''), (('La page doit indiquer quelle IA gratuite est disponible',), ''),
    (('Ajoute un bouton essai gratuit',), ''), (('Ne privilégie pas les IA gratuites',), ''),
    (('La page doit afficher seulement une IA gratuite',), ''),
    (('Quand j’écris « Privilégie une IA gratuite » dans une demande, cela n’agit pas',), ''),
    (('Uniquement une IA gratuite', 'Ne privilégie pas les IA gratuites'), ''),
    (('Privilégie une IA gratuite', 'Corrige add'), 'preference'),
    (('- Merci de privilégier les IA locales\nCorrige add',), 'preference'),
    # Required: a restriction before or after the noun, a refusal of paid agents, an obligation on the AI itself;
    # a negation on something else never cancels it.
    (('IA gratuite uniquement',), 'exigence'), (('Aucune IA payante',), 'exigence'),
    (('Je veux seulement du gratuit',), 'exigence'),
    (('Uniquement une IA gratuite et ne modifie pas les tests',), 'exigence'),
    (('Corrige add et n’utilise que des IA gratuites',), 'exigence'),
    (('UNIQUEMENT DES IA GRATUITES, NE TOUCHE PAS AUX TESTS',), 'exigence'),
    (('Pas d’IA payante pour ce travail',), 'exigence'), (('N’utilise jamais d’IA payante',), 'exigence'),
    (('Limite-toi aux IA gratuites',), 'exigence'), (('ne prends que des modeles locaux',), 'exigence'),
    (('Utilise une IA gratuite, c’est obligatoire',), 'exigence'), (('Je ne veux rien payer',), 'exigence'),
    (('L’IA doit être gratuite',), 'exigence'),
    # Wished
    (('Une IA gratuite si possible',), 'preference'), (('De préférence une IA locale',), 'preference'),
    (('Si possible, une IA gratuite',), 'preference'), (('Evite les IA payantes',), 'preference'),
    (('PRIVILÉGIE LES IA GRATUITES',), 'preference'), (('Je préfère ne pas payer',), 'preference'),
    (('Je voudrais une IA gratuite',), 'preference'),
    (('Idéalement, une IA gratuite, mais une IA payante convient si besoin',), 'preference'),
    # Nothing: the product to build, the constraint lifted, or no word about free agents
    (('Ajoute une offre payante pour les utilisateurs',), ''), (('Affiche la liste des IA gratuites disponibles',), ''),
    (('Le site doit rester gratuit pour les visiteurs',), ''), (('Les utilisateurs ne doivent rien payer',), ''),
    (('La version gratuite affiche une publicité',), ''), (('Corrige le libellé « IA gratuite »',), ''),
    (('Pas besoin de te limiter aux IA gratuites',), ''), (('Tu n’es pas obligé d’utiliser une IA gratuite',), ''),
    (('Une IA gratuite n’est pas obligatoire',), ''), (('Ne te limite pas aux IA gratuites',), ''),
    (('Gratuit ou payant, peu importe',), ''), (('Les IA payantes sont autorisées',), ''),
    (('N’utilise pas que des IA gratuites',), ''), (('Ne modifie pas les tests',), ''),
    # Ambiguous: free or paid spoken of, without a clear subject or strength
    (('Il faut que ce soit gratuit',), 'ambigu'), (('il faut que ce soit gratuit.',), 'ambigu'),
    (('Utilise une IA gratuite',), 'ambigu'), (('Je veux une IA gratuite',), 'ambigu'), (('Gratuit',), 'ambigu'),
    (('Une IA payante',), 'ambigu'), (('Si une IA gratuite est disponible, prends-la',), 'ambigu'),
    (('Ajoute un bouton avec une IA gratuite',), 'ambigu'),
    (('Privilégie une IA gratuite. Il faut que ce soit gratuit.',), 'ambigu'),
    # In one message: the buttons' sentences, an exigence anywhere, a wish or a lifting after the ambiguity
    (('Il faut que ce soit gratuit.\nConsigne pour ce travail : uniquement des IA gratuites.',), 'exigence'),
    (('Il faut que ce soit gratuit.\nConsigne pour ce travail : une IA gratuite de préférence.',), 'preference'),
    (('Il faut que ce soit gratuit.\nGratuité : pas une consigne pour les IA de ce travail.',), ''),
    (('il faut que ce soit gratuit\nGRATUITE : PAS UNE CONSIGNE POUR LES IA DE CE TRAVAIL',), ''),
    (('Gratuité : pas une consigne pour les IA de ce travail.\nIl faut que ce soit gratuit.',), 'ambigu'),
    (('Uniquement une IA gratuite. Il faut que ce soit gratuit.',), 'exigence'),
    (('Il faut que ce soit gratuit. Une IA gratuite si possible.',), 'preference'),
    (('Il faut que ce soit gratuit. Pas besoin de te limiter aux IA gratuites.',), ''),
    # Several messages: the last one saying something wins; the product or « Pas une consigne » says nothing
    (('Uniquement une IA gratuite', 'Pas besoin de te limiter aux IA gratuites'), ''),
    (('Uniquement une IA gratuite', 'Ajoute une offre payante'), 'exigence'),
    (('Privilégie une IA gratuite', 'Aucune IA payante'), 'exigence'),
    (('Aucune IA payante', 'Corrige add'), 'exigence'),
    (('Uniquement une IA gratuite', 'Il faut que ce soit gratuit.\nGratuité : pas une consigne pour les IA de ce travail.'),
     'exigence'),
    (('Uniquement une IA gratuite', 'Il faut que ce soit gratuit'), 'ambigu'),
    (('Il faut que ce soit gratuit', 'Privilégie une IA gratuite'), 'preference'),
    # Reported at the check: a negation on the forgetting, the means after « ajoute », « ne dépense pas »,
    # « pour éviter » as a reason, and « Pas une consigne » after a wish in the same message.
    (('N’oublie pas d’utiliser uniquement des IA gratuites.',), 'exigence'),
    (('Ajoute des tests en utilisant uniquement des IA gratuites.',), 'exigence'),
    (('Ne dépense pas un centime pour les IA de cette mission.',), 'exigence'),
    (('N’utilise aucune IA payante pour éviter les frais.',), 'exigence'),
    # Only an extra expense refused: no wish, the agents already allowed stay usable; a wish beside it still wins.
    (('Aucune dépense supplémentaire.',), ''),
    (('Sans dépense en plus pour cette mission.',), ''),
    (('Aucun frais additionnel.',), ''),
    (('Pas de dépenses de plus pour les IA de cette mission.',), ''),
    (('Ne dépense rien de plus.',), ''),
    (('Aucune dépense supplémentaire, uniquement des IA gratuites.',), 'exigence'),
    (('Aucune dépense supplémentaire ni IA payante.',), 'exigence'),
    (('Uniquement une IA gratuite',
      'Privilégie une IA gratuite. Il faut que ce soit gratuit.\nGratuité : pas une consigne pour les IA de ce travail.'),
     'exigence'),
    (('Privilégie une IA gratuite. Il faut que ce soit gratuit.\nGratuité : pas une consigne pour les IA de ce travail.',),
     ''),
    # Reported at the second check: the product beside a wish about the agents, a refusal of paid agents beside
    # free ones that may fail, the means in « en n'utilisant que » or « sans utiliser », « si possible » bearing on
    # another clause, « n'importe quelle tâche ».
    (('Utilise uniquement des IA gratuites pour corriger la page payante.',), 'exigence'),
    (('N’utilise aucune IA payante même si les IA gratuites échouent.',), 'exigence'),
    (('Uniquement une IA gratuite', 'N’utilise aucune IA payante même si les IA gratuites échouent.'), 'exigence'),
    (('Ajoute des tests en n’utilisant que des IA gratuites.',), 'exigence'),
    (('Ajoute des tests sans utiliser d’IA payante.',), 'exigence'),
    (('Si possible, corrige le bug, mais n’utilise jamais d’IA payante.',), 'exigence'),
    (('Utilise uniquement des IA gratuites pour n’importe quelle tâche.',), 'exigence'),
    (('Aucune IA payante pour n’importe quelle tâche.',), 'exigence')])
def test_only_the_users_wish_itself_is_read(messages, wish):
    from agents import voeu_gratuit
    assert voeu_gratuit(*messages) == wish


def test_each_button_settles_the_question_with_the_sentence_it_adds():
    from agents import GRATUIT_BOUTONS, voeu_gratuit
    assert [label for label, _ in GRATUIT_BOUTONS] == ['Gratuit obligatoire', 'Gratuit de préférence', 'Pas une consigne']
    asked = 'Il faut que ce soit gratuit'
    assert [voeu_gratuit(f'{asked}\n{added}') for _, added in GRATUIT_BOUTONS] == ['exigence', 'preference', '']
    assert voeu_gratuit('Privilégie une IA gratuite', f'{asked}\n{GRATUIT_BOUTONS[2][1]}') == 'preference'
    assert voeu_gratuit(None, '', asked) == 'ambigu'


def _duo(path, enabled=True):
    """A paid advanced coordinator and a free agent of the common level that does not write."""
    from agents import STANDARD, AgentPool
    chef, libre = Scripted('chef'), Scripted('libre', advanced=False)
    libre.subscription, libre.can_write = False, False
    libre.levels = lambda: [STANDARD]
    pool = AgentPool(path / 'agents.json', [chef, libre])
    pool.set_coordinator('chef')
    pool.set_enabled('libre', enabled)
    return pool, chef, libre


def test_a_preference_takes_a_free_agent_of_the_level_the_task_needs(tmp_path):
    import reflection
    from agents import ADVANCED, PREFERENCE_NON, STANDARD
    pool, chef, libre = _duo(tmp_path)
    assert reflection.niveau_voeu('preference', SIMPLE) == STANDARD and reflection.niveau_voeu('preference', LARGE) == ADVANCED
    assert reflection.niveau_voeu('', SIMPLE) == ADVANCED       # without a wish no level is adapted
    choice = reflection.cadreur(pool, 'preference', reflection.niveau_voeu('preference', SIMPLE))
    assert choice.agent.id == 'libre' and choice.level == STANDARD and 'préférence' in choice.reason
    assert pool.select(level=STANDARD, gratuit='preference').agent.id == 'libre'
    assert reflection.cadreur(pool).agent.id == 'chef'
    choice = reflection.cadreur(pool, 'preference', ADVANCED)
    assert choice.agent.id == 'chef' and choice.reason.startswith(PREFERENCE_NON)
    assert 'libre : niveau insuffisant (niveau courant, avancé requis)' in choice.reason
    found = pool.select(level=ADVANCED, gratuit='preference')
    assert found.agent.id == 'chef' and found.reason.startswith(PREFERENCE_NON) and 'niveau insuffisant' in found.reason
    written = pool.select(level=STANDARD, write=True, gratuit='preference')
    assert written.agent.id == 'chef' and 'libre : ne peut pas écrire' in written.reason
    assert chef.calls == libre.calls == []


def test_a_free_agent_not_allowed_is_never_taken(tmp_path):
    import reflection
    from agents import EXIGENCE, STANDARD
    pool, chef, libre = _duo(tmp_path, enabled=False)
    assert pool.select(level=STANDARD, gratuit='exigence') is None
    choice = reflection.cadreur(pool, 'preference', STANDARD)
    assert choice.agent.id == 'chef' and 'libre : non activée' in choice.reason
    with pytest.raises(AgentError) as refused:
        reflection.cadreur(pool, 'exigence', STANDARD)
    assert str(refused.value).startswith(EXIGENCE) and 'libre : non activée' in str(refused.value)
    assert chef.calls == libre.calls == []


def test_a_required_free_agent_never_calls_a_paid_one_and_waits_for_a_free_one(world):  # noqa: F811
    import reflection
    from agents import ADVANCED, EXIGENCE, STANDARD, WRITE
    from coordinator import Store
    from orchestrator import Control, Orchestrator, Suspended
    from test_orchestrator import TEST
    pool, chef, libre = _duo(world.tmp)
    with pytest.raises(AgentError) as refused:
        reflection.cadreur(pool, 'exigence', ADVANCED)
    assert str(refused.value).startswith(EXIGENCE) and 'niveau insuffisant' in str(refused.value)
    with pytest.raises(AgentError, match='^Vous avez exigé une IA gratuite : '):
        reflection.classer(pool, gratuit='exigence')('Règles', '{}', {'required': []}, True)
    payload = {f: [] for f in Store.FRAMING_FIELDS}
    payload.update(objective='Clarifier add', acceptance=['add fonctionne'], lots=['Lot A'])
    framing = world.store.add_framing(world.project, 'Uniquement une IA gratuite. Corrige add.', payload)
    world.store.decide_framing(framing, 'approved', 'Moi', 'ok')
    chain = Orchestrator(world.store, world.runs, pool, world.tmp / 'travail')
    run_id = chain.create(framing, world.root, (TEST,))
    assert chain._voeu(world.runs.run(run_id)) == ('exigence', STANDARD)
    step = next(s for s in world.runs.steps(run_id) if s['kind'] == 'planning')
    for asked in ({'mode': WRITE, 'level': STANDARD}, {'coordinator': True, 'level': ADVANCED}):
        with pytest.raises(Suspended) as stop:
            chain._ask(run_id, step, 'Consigne', world.root, Control(), **asked)
        assert str(stop.value).startswith(EXIGENCE) and stop.value.waiting['gratuit'] == 'exigence'
        assert pool.select(**stop.value.waiting) is None and pool.eligible(**stop.value.waiting) == []
    assert chain.independent(run_id)[0] == [] and chain.next_independent(run_id) is None
    assert chef.calls == libre.calls == []


def test_the_control_of_a_required_free_agent_may_be_its_author_and_a_paid_one_is_said(tmp_path):
    from agents import ADVANCED, AgentPool
    from orchestrator import Orchestrator
    chef, libre = Scripted('chef'), Scripted('libre')
    libre.subscription = False
    pool = AgentPool(tmp_path / 'agents.json', [chef, libre])
    pool.set_enabled('libre', True)
    assert pool.select(level=ADVANCED, avoid=('libre',), gratuit='exigence').agent.id == 'libre'
    paid = pool.select(level=ADVANCED, avoid=('libre',), gratuit='preference')
    assert paid.agent.id == 'chef' and 'libre : a écrit le travail' in paid.reason
    engine = SimpleNamespace(pool=pool)
    said = lambda wish, agent: Orchestrator._dit_du_controle(engine, wish, agent, {'libre'}, ADVANCED)
    assert said('exigence', libre) == ('Contrôle non indépendant : IA gratuite exigée, aucune autre IA gratuite '
                                       'assez compétente disponible.')
    assert said('preference', chef) == 'Contrôle confié à chef : aucune IA gratuite n’ayant rien écrit n’a le niveau requis.'
    assert said('', chef) == said('', libre) == said('preference', libre) == ''
    assert chef.calls == libre.calls == []


def test_only_the_users_own_messages_count_never_the_framing_it_produced(world):  # noqa: F811
    import reflection
    from agents import ADVANCED, STANDARD, AgentPool
    from coordinator import Store
    from orchestrator import Orchestrator
    from test_orchestrator import TEST
    payload = {f: [] for f in Store.FRAMING_FIELDS}
    payload.update(objective='Uniquement une IA gratuite', requirements=['Uniquement une IA gratuite'],
                   acceptance=['ok'], lots=['Lot A'])
    first = world.store.add_framing(world.project, 'Corrige add.', payload)
    assert reflection.voeu_cadrage(world.store, world.project, 'Corrige add.') == ('', STANDARD)
    world.store.decide_framing(first, 'correction', 'Moi', 'Uniquement une IA gratuite')
    assert reflection.voeu_cadrage(world.store, world.project, 'Suite', first)[0] == 'exigence'
    other = world.store.add_framing(world.project, 'Corrige add.', payload)
    world.store.decide_framing(other, 'approved', 'Moi', 'ok')
    chain = Orchestrator(world.store, world.runs, AgentPool(world.tmp / 'a.json', [Scripted('dev')]), world.tmp / 'travail')
    assert chain._voeu(world.runs.run(chain.create(other, world.root, (TEST,)))) == ('', ADVANCED)


def test_the_framing_facts_and_the_announcement_name_the_free_agents(world):  # noqa: F811
    from agents import STANDARD, AgentStatus
    chef, libre = Scripted('chef'), Scripted('libre', advanced=False)
    libre.subscription, libre.can_write = False, False
    libre.levels = lambda: [STANDARD]
    desk = CoordinationService(world.store, world.tmp / 'donnees', [chef, libre])
    desk.pool.set_coordinator('chef')
    desk.pool.set_enabled('libre', True)
    root = str(world.root)
    plain = desk.action_facts(world.project, root, 'Corrige add.')
    wished = desk.action_facts(world.project, root, 'Corrige add.', gratuit='preference', niveau=STANDARD)
    assert set(wished) - set(plain) == {'IA gratuites autorisées'} and 'IA gratuites autorisées' not in plain
    assert 'libre : niveau courant au plus, n’écrit pas, disponible' in wished['IA gratuites autorisées']
    assert desk.annonce(world.project, 'Corrige add.') == ''
    said = desk.annonce(world.project, SIMPLE)
    assert said.startswith('Préférence pour une IA gratuite : ') and 'libre' in said and 'courant' in said
    said = desk.annonce(world.project, LARGE)
    assert 'non applicable' in said and 'chef' in said and 'niveau insuffisant' in said
    required = 'Uniquement une IA gratuite. Fais un audit complet du projet.'
    assert 'attendra' in desk.annonce(world.project, required)
    for agent in (chef, libre):
        agent.state = AgentStatus('unavailable', 'Hors ligne.')
    desk.pool._cache.clear()
    simple_required = 'Uniquement une IA gratuite. Corrige la faute de frappe dans le titre.'
    assert desk.annonce(world.project, SIMPLE)
    assert 'attendra' in (said := desk.annonce(world.project, simple_required)) and 'libre : indisponible (Hors ligne.)' in said
    assert chef.calls == libre.calls == []


def test_the_announcement_follows_the_level_as_the_request_is_typed():
    """The wish written first, the rest of the request typed after: the page key changes with the level asked."""
    from agents import ADVANCED, STANDARD
    from reflection import cle_annonce
    typed = 'Privilégie une IA gratuite.'
    assert cle_annonce(typed) == ('preference', STANDARD)
    assert cle_annonce(typed + ' Fais un audit complet du projet.') == ('preference', ADVANCED)
    assert cle_annonce('Corrige add.') == ('', ADVANCED)


AMBIGU = 'Il faut que ce soit gratuit. Corrige add.'


def test_an_undecided_wish_is_never_less_strict_than_a_required_one(tmp_path):
    from agents import ADVANCED, EXIGENCE, STANDARD, gratuit_strict
    pool, chef, libre = _duo(tmp_path)
    assert [gratuit_strict(v) for v in ('ambigu', 'exigence', 'preference', '')] == ['exigence', 'exigence', 'preference', '']
    for level in (STANDARD, ADVANCED):
        assert pool.eligible(level=level, gratuit='ambigu') == pool.eligible(level=level, gratuit='exigence')
    assert [a.id for a in pool.eligible(level=STANDARD, gratuit='ambigu')] == ['libre']
    assert pool.select(level=STANDARD, gratuit='ambigu').agent.id == 'libre'
    assert pool.select(level=ADVANCED, gratuit='ambigu') is None
    assert pool.lead(gratuit='ambigu', level=STANDARD).agent.id == 'libre'
    for refused in (lambda: pool.lead(gratuit='ambigu', level=ADVANCED), lambda: pool.coordinator(gratuit='ambigu')):
        with pytest.raises(AgentError, match=f'^{EXIGENCE}'):
            refused()
    assert chef.calls == libre.calls == []


def test_an_undecided_request_calls_no_ai_and_runs_no_test(world, monkeypatch):  # noqa: F811
    import reflection
    from agents import GRATUIT_BOUTONS, voeu_gratuit
    from coordinator import Store
    assert voeu_gratuit(AMBIGU) == 'ambigu'
    pool, chef, libre = _duo(world.tmp)
    with pytest.raises(AgentError) as refused:
        reflection.reflect(world.store, world.project, world.root, AMBIGU, pool)
    said = str(refused.value)
    assert said == reflection.GRATUIT_AMBIGU and refused.value.kind == 'unavailable'
    assert '« Politique des IA »' in said and said.endswith('Aucune IA n’a été appelée.')
    desk = CoordinationService(world.store, world.tmp / 'donnees', [chef, libre])
    desk.pool.set_coordinator('chef')
    desk.pool.set_enabled('libre', True)
    desk.essai_avant, seen = True, []
    monkeypatch.setattr(desk, 'preparer_tests', lambda *a, **k: seen.append('essai des tests'))
    monkeypatch.setattr(desk, '_adoption', lambda *a, **k: seen.append('adoption'))
    monkeypatch.setattr(desk, '_lire_exigences', lambda *a, **k: seen.append('lecture'))
    with pytest.raises(AgentError, match='Aucune IA n’a été appelée'):
        desk.reflect(world.project, str(world.root), AMBIGU)
    assert seen == [] and list(world.store.framings(world.project)) == []
    # A reply is the message being sent: the screen passes the parent's request and keeps the reply on the parent.
    payload = {f: [] for f in Store.FRAMING_FIELDS}
    payload.update(objective='Clarifier add', acceptance=['add fonctionne'], lots=['Lot A'])
    first = world.store.add_framing(world.project, 'Corrige add.', payload)
    world.store.decide_framing(first, 'correction', 'Moi', AMBIGU)
    with pytest.raises(AgentError, match='Aucune IA n’a été appelée'):
        desk.reflect(world.project, str(world.root), 'Corrige add.', first)
    assert seen == []
    for (_, added), wish in zip(GRATUIT_BOUTONS, ('exigence', 'preference', '')):
        world.store.amend_correction(first, f'{AMBIGU}\n{added}')
        clic = (f'{AMBIGU}\n{added}', {'exigence': 'exigence', 'preference': 'preference', '': 'pas_consigne'}[wish])   # a button, never the text, lifts
        assert reflection.voeu_cadrage(world.store, world.project, 'Corrige add.', first, clic)[0] == wish
    assert chef.calls == libre.calls == []
    # Already sent before this release, an undecided request counts as required; only the new message may block.
    old = world.store.add_framing(world.project, AMBIGU, payload)
    world.store.decide_framing(old, 'correction', 'Moi', 'Corrige aussi les noms.')
    assert reflection.voeu_cadrage(world.store, world.project, AMBIGU, old)[0] == 'exigence'
    assert reflection.voeu_cadrage(world.store, world.project, 'Suite', old)[0] == 'exigence'
    assert reflection.cle_annonce(AMBIGU)[0] == 'ambigu'      # the screen still sees the question to ask


def test_a_mission_from_an_undecided_request_requires_a_free_agent(world):  # noqa: F811
    from agents import EXIGENCE, STANDARD, WRITE
    from coordinator import Store
    from orchestrator import Control, Orchestrator, Suspended
    from test_orchestrator import TEST
    pool, chef, libre = _duo(world.tmp)
    payload = {f: [] for f in Store.FRAMING_FIELDS}
    payload.update(objective='Clarifier add', acceptance=['add fonctionne'], lots=['Lot A'])
    framing = world.store.add_framing(world.project, AMBIGU, payload)
    world.store.decide_framing(framing, 'approved', 'Moi', 'ok')
    chain = Orchestrator(world.store, world.runs, pool, world.tmp / 'travail')
    run_id = chain.create(framing, world.root, (TEST,))
    assert chain._voeu(world.runs.run(run_id)) == ('exigence', STANDARD)
    step = next(s for s in world.runs.steps(run_id) if s['kind'] == 'planning')
    with pytest.raises(Suspended) as stop:
        chain._ask(run_id, step, 'Consigne', world.root, Control(), mode=WRITE, level=STANDARD)
    assert str(stop.value).startswith(EXIGENCE) and stop.value.waiting['gratuit'] == 'exigence'
    assert chef.calls == libre.calls == []


def test_a_preferred_free_agent_failing_again_and_again_gives_way_to_the_coordinator(tmp_path):
    import reflection
    from agents import PREFERENCE_NON, STANDARD, AgentStatus
    pool, chef, libre = _duo(tmp_path)
    for _ in range(pool.STREAK):
        pool.record('libre', write=False, error=AgentError('failed', 'Réponse vide'))
    choice = reflection.cadreur(pool, 'preference', STANDARD)
    assert choice.agent.id == 'chef' and choice.reason.startswith(PREFERENCE_NON)
    assert 'libre : échecs répétés récemment' in choice.reason and choice.reason.endswith('coordinateur de la mission')
    assert reflection.cadreur(pool, 'exigence', STANDARD).agent.id == 'libre'     # a requirement is unchanged
    for _ in range(pool.STREAK):
        pool.record('chef', write=False, error=AgentError('failed', 'Réponse vide'))
    assert reflection.cadreur(pool, 'preference', STANDARD).agent.id == 'libre'   # the coordinator fails as well
    pool.record('chef', write=False)
    chef.state = AgentStatus('unavailable', 'Hors ligne.')
    pool._cache.clear()
    assert reflection.cadreur(pool, 'preference', STANDARD).agent.id == 'libre'   # no coordinator available
    assert chef.calls == libre.calls == []


def test_a_required_free_agent_that_fails_says_why_and_calls_no_paid_one(world):  # noqa: F811
    import time
    import reflection
    from agents import EXIGENCE
    pool, chef, libre = _duo(world.tmp)
    back = time.time() + 3600

    def spent(cwd, prompt):
        raise AgentError('quota', 'Quota gratuit épuisé', reset_at=back)

    libre.frame = spent
    for wish in ('exigence', 'ambigu'):
        pool._cache.clear()
        with pytest.raises(AgentError) as refused:
            reflection.classer(pool, gratuit=wish)('Règles', '{}', {'required': []}, False)
        said = str(refused.value)
        assert said.startswith(EXIGENCE) and 'Aucune IA payante n’a été appelée.' in said
        assert 'Essais : libre : Quota gratuit épuisé' in said
        assert refused.value.kind == 'unavailable' and refused.value.reset_at == back
    assert chef.calls == [] and libre.calls == ['frame', 'frame']

    def unreadable(*_):
        libre.calls.append('opinion')
        raise AgentError('failed', 'Réponse illisible')

    libre._run = unreadable
    pool._cache.clear()
    framing = {'idea': 'Uniquement une IA gratuite. Corrige add.', 'payload': {}}
    with pytest.raises(AgentError) as refused:
        reflection.second_opinion(framing, world.root, pool, author='chef', gratuit='exigence')
    said = str(refused.value)
    assert said.startswith(EXIGENCE) and 'Aucune IA payante n’a été appelée.' in said
    assert 'Essais : libre : Réponse illisible' in said
    assert chef.calls == [] and libre.calls == ['frame', 'frame', 'opinion']

    def refused_too(cwd, prompt):
        raise AgentError('failed', 'Réponse vide')

    chef.frame = refused_too       # without a wish the coordinator is asked, and the message stays as it was
    with pytest.raises(AgentError, match='^Aucun autre agent compétent et autorisé disponible'):
        reflection.classer(pool)('Règles', '{}', {'required': []}, False)
    assert chef.calls == ['frame']


@pytest.mark.parametrize('phrase', ['N’entame pas mon abonnement : modèles libres seulement.', 'Ne touche pas à mon abonnement.',
                                    'N’entame pas mes quotas.', 'Je ne veux rien prélever sur notre budget.'])
def test_the_users_own_money_is_never_silently_ignored(phrase):
    from agents import voeu_gratuit
    assert voeu_gratuit(phrase) in ('ambigu', 'exigence')


# ---- adaptive control of the checks: missions 009 and 010

PYTEST = ['python', '-m', 'pytest', '-q', 'test_a.py']


def _failing(*names, more=''):
    return _done('failed', 3.0, output=more + '\n'.join(f'FAILED {n}' for n in names) + f'\n{len(names)} failed, 3 passed in 1.0s\n',
                 failed=sorted(names))


def _asking(tmp_path, run, *commands):
    fake = _engine(tmp_path, run)
    (tmp_path / 'test_a.py').write_text('', encoding='utf-8')
    fake._asked = lambda _run, _commands: [(c, None) for c in commands]
    fake._complement = lambda *_args: []
    return fake


def _round(fake, run, results):
    return {**run, 'tests': {'commit': run['head_sha'], 'results': json.loads(json.dumps(results))}, 'head_sha': 'e' * 40}


def test_the_original_version_is_compared_once_and_new_failures_are_still_found(monkeypatch, tmp_path):
    from orchestrator import Control
    run = _cut_run(commands=[])
    fake = _asking(tmp_path, run, PYTEST)
    seen = _ran(monkeypatch, _failing('test_a.py::old'), _failing('test_a.py::old', more='PASSED test_a.py::one\nPASSED test_a.py::two\nPASSED test_a.py::three\n'))
    first = fake._verify_in(None, run, tmp_path, [], [], Control(), None)
    assert len(seen) == 2 and first[0]['nature'] == 'anterieur'
    seen = _ran(monkeypatch, _failing('test_a.py::old', 'test_a.py::broken'), _failing('test_a.py::broken'))
    second = fake._verify_in(None, _round(fake, run, first), tmp_path, [], [], Control(), None)[0]
    assert len(seen) == 2 and seen[1][-1] == 'test_a.py::broken'      # the origin was not run again, the new failure was, alone
    assert second['nouveaux'] == ['test_a.py::broken'] and second['deja_avant'] == ['test_a.py::old'] and second['nature'] == 'code'
    assert 'mesure déjà faite' in second['comparaisons'][0]


@pytest.mark.parametrize('change', ['base', 'environment', 'command'])
def test_a_comparison_is_made_again_when_what_it_depends_on_changed(monkeypatch, tmp_path, change):
    import orchestrator
    run, command = _cut_run(commands=[]), PYTEST
    fake = _asking(tmp_path, run, PYTEST)
    _ran(monkeypatch, _failing('test_a.py::old'), _failing('test_a.py::old'))
    later = _round(fake, run, fake._verify_in(None, run, tmp_path, [], [], orchestrator.Control(), None))
    if change == 'base':
        later['base_sha'] = 'f' * 40
    elif change == 'environment':
        monkeypatch.setattr(orchestrator, '_setting', lambda _head: ['autre'])
    else:
        command = ['autre-python', *PYTEST[1:]]
        fake._asked = lambda _run, _commands: [(command, None)]
    seen = _ran(monkeypatch, _failing('test_a.py::old'), _failing('test_a.py::old'))
    fake._verify_in(None, later, tmp_path, [], [], orchestrator.Control(), None)
    assert len(seen) == 2


def test_an_origin_that_could_not_run_is_never_kept_as_a_proof(monkeypatch, tmp_path):
    from orchestrator import Control
    run = _cut_run(commands=[])
    fake = _asking(tmp_path, run, PYTEST)
    _ran(monkeypatch, _failing('test_a.py::old'), _done('error', 0.0, enceinte=True), _failing('test_a.py::old'))
    assert 'origine_tests' not in fake._verify_in(None, run, tmp_path, [], [], Control(), None)[0]


# Mission 012 (docs/INTELLIGENCE_ADAPTATIVE_POST_V1.md, « Régression invisible dans l'enceinte ») : stopped by the enclosure
# on the original version, a failure after the work proves nothing either way.
WALLED = {**_failing('test_a.py::old', more='OSError: [WinError 10013] accès refusé\n'), 'droits': True}


def test_a_failure_the_enclosure_already_stopped_on_the_original_is_unverified_never_earlier(monkeypatch, tmp_path):
    from orchestrator import Control, nature, outcome_text
    run = _cut_run(commands=[])
    fake = _asking(tmp_path, run, PYTEST)
    seen = _ran(monkeypatch, _failing('test_a.py::old'), WALLED)
    result = fake._verify_in(None, run, tmp_path, [], [], Control(), None)[0]
    assert len(seen) == 2       # nothing run again alone, nothing run outside the enclosure
    assert result['non_verifies'] == ['test_a.py::old'] and result['deja_avant'] == [] and result['nouveaux'] == []
    assert result['nature'] == nature(result) == 'environnement'
    run['tests'] = {'commit': HEAD, 'results': [result]}
    shown = outcome_text([result])
    assert 'Échouaient déjà avant la mission' not in shown and 'Non vérifiés' in shown and 'test_a.py::old' in shown
    assert fake._verdict(run, result).startswith('non vérifié')
    sur, dits = fake.earlier_failures(run)
    assert not sur and 'non vérifié' in dits[0]
    assert fake._failures(run) == [] and any(r.startswith('À prouver hors de l’enceinte') for r in fake._reserves(run))
    # A correction compares with the same original: the blocked measurement is reused as it is, still not an earlier failure.
    seen = _ran(monkeypatch, _failing('test_a.py::old'))
    again = fake._verify_in(None, _round(fake, run, [result]), tmp_path, [], [], Control(), None)[0]
    assert len(seen) == 1 and again['non_verifies'] == ['test_a.py::old'] and again['nature'] == 'environnement'


def test_a_real_earlier_failure_stays_earlier_and_a_new_one_stays_a_defect(monkeypatch, tmp_path):
    from orchestrator import Control
    run = _cut_run(commands=[])
    fake = _asking(tmp_path, run, PYTEST)
    _ran(monkeypatch, _failing('test_a.py::old'), _failing('test_a.py::old'))
    same = fake._verify_in(None, run, tmp_path, [], [], Control(), None)[0]
    assert same['nature'] == 'anterieur' and same['deja_avant'] == ['test_a.py::old'] and 'non_verifies' not in same
    for origin in (_done('passed', 3.0, output='PASSED test_a.py::old\nPASSED test_a.py::broken\nPASSED test_a.py::a\nPASSED test_a.py::b\n4 passed in 1.0s\n'),
                   {**WALLED, 'output': 'PASSED test_a.py::broken\nPASSED test_a.py::a\nPASSED test_a.py::b\n' + WALLED['output']}):
        run = _cut_run(commands=[])
        fake = _asking(tmp_path, run, PYTEST)
        _ran(monkeypatch, _failing('test_a.py::old', 'test_a.py::broken'), origin,
             {**_failing('test_a.py::broken'), 'output': '1 failed, 1 passed in 1.0s'})
        found = fake._verify_in(None, run, tmp_path, [], [], Control(), None)[0]
        assert found['nouveaux'] == ['test_a.py::broken'] and found['nature'] == 'code'


@pytest.mark.parametrize('origin, kind', [(_failing('test_a.py::old'), 'anterieur'), (WALLED, 'environnement')])
def test_a_baseline_stopped_by_the_enclosure_is_earlier_only_on_a_clean_measure(monkeypatch, tmp_path, origin, kind):
    from orchestrator import Control, nature
    run = _cut_run(commands=[])
    fake = _asking(tmp_path, run, PYTEST)
    seen = _ran(monkeypatch, origin)
    result = _failing('test_a.py::old')
    fake._tell_apart(run, result, PYTEST, {'status': 'failed', 'failed': ['test_a.py::old'], 'droits': True}, Control(), None)
    assert len(seen) == 1 and nature(result) == kind
    assert ('non_verifies' in result) == (kind == 'environnement')


def test_what_a_check_says_is_told_apart_by_nature():
    from orchestrator import nature, outcome_text
    known = {'status': 'failed', 'output': '', 'failed': ['t.py::a'], 'deja_avant': ['t.py::a'], 'instables': [], 'nouveaux': []}
    assert nature({'status': 'passed'}) == 'reussi'
    assert nature(known) == 'anterieur' and nature({**known, 'droits': True}) == 'environnement'
    assert nature({**known, 'nouveaux': ['t.py::b'], 'droits': True}) == 'code'
    assert nature({**known, 'instables': ['t.py::a']}) == 'a_etablir' == nature({'status': 'failed', 'output': 'boom'})
    stopped = {**known, 'output': '!!! Interrupted: 1 error during collection !!!', 'command': 'pytest t.py', 'duration_s': 1.0}
    assert nature(stopped) == nature({'status': 'timeout'}) == nature({'status': 'error', 'enceinte': True}) == 'non_execute'
    assert nature({**stopped, 'nouveaux': ['t.py']}) == 'code'       # the mission broke the loading itself: a defect
    assert 'Aucun test exécuté' in outcome_text([{**stopped, 'nature': 'non_execute'}])


def test_only_a_plain_command_wholly_contained_in_another_is_left_out():
    from orchestrator import _without_repeats
    small, big = ['py', '-m', 'pytest', '-q', 'a.py', 'b.py'], ['py', '-m', 'pytest', '-q', 'c.py', './b.py', 'a.py']
    assert _without_repeats([], [(small, None), (big, None)]) == ([(big, None)], [small])
    assert _without_repeats([big], [(small, None)]) == ([], [small])
    assert _without_repeats([], [(small, None), (list(small) + ['-v'], None)])[1] == [small]      # one of the two always stays
    for other in (['py2', *small[1:]], [*small, '-k', 'x'], [*small, 'a.py::one'], [*small, '-x'], [*small, 'd.py'], ['ruff', 'check', 'a.py']):
        assert _without_repeats([big], [(other, None)])[1] == []


REFUSED = {'criterion': 'Les essais historiques réussissent toujours.', 'status': 'unmet', 'evidence': 'test_old échoue, comme avant.'}


def _judged(tmp_path, monkeypatch, criterion=REFUSED, commit=HEAD, **more):
    result = {'command': 'python -m pytest -q test_a.py', 'argv': PYTEST, 'status': 'failed', 'output': '3 passed', 'droits': True,
              'failed': ['test_a.py::test_old[x]'], 'deja_avant': ['test_a.py::test_old[x]'], 'instables': [], 'nouveaux': [], **more}
    fake = _engine(tmp_path, _cut_run(tests={'commit': commit, 'results': [result]}))
    fake._repo = lambda _id: tmp_path
    fake._diff = lambda _run: ''
    fake.runs.event = lambda *_args: None
    said = fake._sound('m', {'issues': [], 'criteria': [criterion], 'summary': '', 'verdict': 'changes'},
                       {'acceptance': [criterion['criterion']]})
    fake.runs.row['review'] = {**said, 'commit': HEAD}
    return fake, said


def test_a_criterion_the_enclosure_cannot_prove_stays_a_reserve_without_a_paid_correction(tmp_path, monkeypatch):
    for status in ('unmet', 'unverified'):
        fake, said = _judged(tmp_path, monkeypatch, {**REFUSED, 'status': status})
        assert said['verdict'] == 'approved' and said['criteria'][0]['status'] == 'unverified'
        assert fake._problems(fake.runs.row) == []
        assert any('À prouver hors de l’enceinte' in r for r in fake._reserves(fake.runs.row))      # never delivered in silence


@pytest.mark.parametrize('more', [
    {'nouveaux': ['test_a.py::test_new'], 'failed': ['test_a.py::test_new', 'test_a.py::test_old[x]']},
    {'instables': ['test_a.py::test_old[x]']},
    {'failed': ['test_a.py::test_old[x]', 'test_a.py::unexplained']},
    {'droits': False},                                         # failed before for another reason: maybe what the mission must repair
    {'status': 'timeout'},
    {'commit': BASE},                                          # measured on another version
    {'criterion': {**REFUSED, 'criterion': 'Le total affiché est exact.'}},
    {'criterion': {**REFUSED, 'evidence': 'La fonction total renvoie zéro.'}},
])
def test_any_real_doubt_still_asks_for_a_correction(tmp_path, monkeypatch, more):
    fake, said = _judged(tmp_path, monkeypatch, **more)
    assert said['verdict'] == 'changes' and fake._problems(fake.runs.row)


def test_another_refused_criterion_is_still_corrected(tmp_path, monkeypatch):
    fake, _ = _judged(tmp_path, monkeypatch)
    other = {'criterion': 'Le total affiché est exact.', 'status': 'unmet', 'evidence': 'zéro'}
    said = fake._sound('m', {'issues': [], 'criteria': [REFUSED, other], 'summary': '', 'verdict': 'changes'},
                       {'acceptance': [REFUSED['criterion'], other['criterion']]})
    assert said['verdict'] == 'changes' and [c['status'] for c in said['criteria']] == ['unverified', 'unmet']


@pytest.mark.parametrize('status', ['passed', 'failed', 'error'])
def test_s4_explicit_missing_test_results_never_become_a_success_or_code_defect(tmp_path, status):
    import orchestrator
    result = _done(status, 2, incomplet={'manquants': 1, 'etrangers': 2},
                   output='1 passed in 0.1s', nouveaux=['test_a.py::x'] if status == 'failed' else [])
    run = _cut_run('passed', tests={'commit': HEAD, 'results': [result]}, review=_approved())
    fake = _engine(tmp_path, run)
    assert fake._failures(run) == []
    assert fake.check_only(run) and fake._cut(run) == [result]
    assert len(fake._incomplete(run)) == 1 and 'manquant' in fake._incomplete(run)[0]
    assert 'étranger' in fake._incomplete(run)[0] and orchestrator.nature(result) == 'non_execute'
    assert 'incomplète' in orchestrator.outcome_text([result])
    assert not fake.earlier_failures(run)[0]


def test_s4_incomplete_test_result_locks_delivery_without_reviewer_or_paid_correction(tmp_path, monkeypatch):
    import fiabilite
    import orchestrator
    from orchestrator import Control
    result = _done('passed', 2, incomplet={'manquants': 1, 'etrangers': 0})
    run = _cut_run('ready', tests={'commit': HEAD, 'results': [result]},
                   review=_approved(issues=[{'severity': 'minor', 'file': 'calc.py', 'description': 'Détail.', 'fix': True}]))
    fake = _engine(tmp_path, run)
    fake._framing = lambda _id: {'payload': {}}
    fake._prepare = lambda _run: tmp_path
    fake._develop = lambda *args: None
    fake._test = lambda *args: None
    fake._refusal = lambda *args: None
    fake._review = lambda *args: None
    fake._correct = lambda *args, **kwargs: pytest.fail('pas de correction ni finition sur preuve incomplète')
    fake._deliver = lambda *args, **kwargs: pytest.fail('livraison non validée interdite')
    fake._step = lambda _id, kind=None, lot=None: {'id': 's', 'state': 'pending'}
    fake._controls = lambda *_: []
    state, msg = fake._deliver_all('m', Control())
    assert state == 'attention' and 'vérification incomplète' in msg
    monkeypatch.setattr(orchestrator, 'git', lambda *args: 'calc.py\0')
    points = fake.reliability('m')
    assert any(p['constat'] == fiabilite.INCOMPLETE for p in points)
    assert not any(p['constat'] == 'Les tests réussissent sur la version livrée.' for p in points)
    with pytest.raises(ValueError, match='Vérification incomplète'):
        fake._let_through('m', 'Intégration bloquée.')


def test_s4_resume_only_repeats_the_command_with_missing_test_results(tmp_path, monkeypatch):
    from orchestrator import Control
    other = [*ARGV, 'test_other.py']
    missed = _done('error', 5, incomplet={'manquants': 1, 'etrangers': 0})
    passed = {**_done('passed', 2), 'command': ' '.join(other)}
    run = _cut_run('ready', tests={'commit': HEAD, 'reprise': True, 'results': [missed, passed]},
                   review=_approved())
    fake = _engine(tmp_path, run)
    seen = _ran(monkeypatch, _done('passed', 4))
    results = fake._verify_in(None, run, tmp_path, [ARGV, other], [], Control(), None)
    assert seen == [ARGV] and len(results) == 2 and passed in results
    assert all(r['status'] == 'passed' and not r.get('incomplet') for r in results)


def test_s4_partial_failed_result_does_not_trigger_origin_comparison_or_extra_same_run(tmp_path, monkeypatch):
    from orchestrator import Control
    run = _cut_run('passed')
    fake = _engine(tmp_path, run)
    incomplete = _done('failed', 2, failed=['test_a.py::x'], incomplet={'manquants': 1})
    seen = _ran(monkeypatch, incomplete)
    result, = fake._verify_in(None, run, tmp_path, [ARGV], [], Control(), None)
    assert seen == [ARGV] and result['incomplet'] == {'manquants': 1}
    assert not fake.checkouts and 'nouveaux' not in result


def test_s4_retry_cannot_report_incomplete_second_attempt_as_successful_incident(tmp_path, monkeypatch):
    from orchestrator import Control, outcome_text
    run = _cut_run('passed')
    fake = _engine(tmp_path, run)
    seen = _ran(monkeypatch, _done('error', 1), _done('passed', 2, incomplet={'manquants': 2}))
    result = fake._sure(run, tmp_path, ARGV, Control(), None)
    assert seen == [ARGV, ARGV] and result['incomplet'] == {'manquants': 2}
    assert 'incident' not in result and 'incomplète' in outcome_text([result])

@pytest.mark.parametrize('bad', [
    _done('passed', 1.0, output='2 skipped in 0.1s'),
    _done('passed', 1.0, output='1 passed, 1 skipped in 0.1s'),
    _done('passed', 1.0, output='1 passed, 1 deselected in 0.1s'),
    _done('passed', 1.0, output=''),
    {**_done('passed', 1.0, output='1 passed in 0.1s'), 'code': 1},
    _done('passed', 1.0, output='1 passed in 0.1s', incomplet={'manquants': 1}),
    _done('passed', 1.0, output='1 passed in 0.1s', droits=True),
])
def test_s4_no_slowdown_claim_from_unproved_fast_original(tmp_path, monkeypatch, bad):
    import orchestrator
    run = _cut_run('passed')
    fake = _engine(tmp_path, run)
    seen = _ran(monkeypatch, _done('timeout'), bad)
    result, = fake._verify_in(None, run, tmp_path, [ARGV], [], orchestrator.Control(), None)
    run['tests'] = {'commit': HEAD, 'results': [result]}
    assert len(seen) == 2 and not orchestrator.slower(result)
    assert fake._failures(run) == [] and fake._incomplete(run)
    assert result['origine']['reussite_prouvee'] is False
    assert 'sans preuve' in result['cause']


def test_s4_old_fast_measure_with_no_execution_proof_is_remeasured_once(tmp_path, monkeypatch):
    import orchestrator
    run = _cut_run('passed')
    fake = _engine(tmp_path, run)
    old = {'status': 'passed', 'duration_s': 1.0, 'base': BASE, 'words': ' '.join(ARGV), 'cadre': orchestrator._print(ARGV)}
    run['tests'] = {'commit': HEAD, 'results': [{**_done('timeout'), 'origine': old}]}
    seen = _ran(monkeypatch, _done('timeout'), _done('passed', 1.0, output='1 skipped in 0.1s'))
    result, = fake._verify_in(None, run, tmp_path, [ARGV], [], orchestrator.Control(), None)
    assert seen == [ARGV, ARGV] and not orchestrator.slower(result)
    run['tests'] = {'commit': HEAD, 'results': [result]}
    seen = _ran(monkeypatch, _done('timeout'))
    again, = fake._verify_in(None, run, tmp_path, [ARGV], [], orchestrator.Control(), None)
    assert seen == [ARGV] and not orchestrator.slower(again)


@pytest.mark.parametrize('duration', [-1, True, float('nan'), float('inf')])
def test_s4_slowdown_declines_invalid_original_duration(duration):
    from orchestrator import slower
    assert not slower({**_done('timeout'), 'origine': {'status': 'passed', 'duration_s': duration, 'reussite_prouvee': True}})


@pytest.mark.parametrize('origin', [
    _done('error', 1, output='outil indisponible', enceinte=True),
    _done('failed', 1, output='accès refusé', droits=True),
    _done('timeout', 1200),
    _done('failed', 1, output='configuration invalide'),
    _done('failed', 1, output='Found 1 errors.', incomplet={'manquants': 1}),
    _done('passed', 1, droits=True),
])
def test_s4_tool_findings_are_not_new_when_original_measure_is_unproved(tmp_path, monkeypatch, origin):
    import toolbox
    from orchestrator import Control
    argv = ['ruff', 'check', '.']
    run = _cut_run(None)
    fake = _engine(tmp_path, run)
    current = {'command': ' '.join(argv), 'argv': argv, 'status': 'failed', 'code': 1,
               'output': 'Found 2 errors.', 'asked': True}
    seen = _ran(monkeypatch, origin)
    fake._already_said(run, tmp_path, argv, toolbox.RUFF, current, Control(), None)
    run['tests'] = {'commit': HEAD, 'results': [current]}
    assert seen == [argv] and fake.checkouts == [BASE, HEAD]
    assert not current.get('nouveaux') and current.get('comparaison_non_verifiee')
    assert fake._failures(run) == [] and any('origine' in s for s in fake._reserves(run))


def test_s4_ruff_on_exactly_new_files_remains_a_proven_new_defect(tmp_path, monkeypatch):
    import toolbox
    from orchestrator import Control
    filename = 'new.py'
    (tmp_path / filename).write_text('x = 0')
    argv = ['ruff', 'check', '--select', 'E9,F', filename]
    run = _cut_run(None)
    fake = _engine(tmp_path, run)
    fake._git = lambda _folder, *args: filename + '\0'
    current = {'command': ' '.join(argv), 'argv': argv, 'status': 'failed', 'code': 1, 'output': 'Found 2 errors.', 'asked': True}
    _ran(monkeypatch, _done('failed', 1, output='No such file'))
    fake._already_said(run, tmp_path, argv, toolbox.RUFF, current, Control(), None)
    assert current['nouveaux'] and not current.get('comparaison_non_verifiee')


@pytest.mark.parametrize('old', [
    {'status': 'passed', 'output': 'All checks passed!', 'incomplet': {'manquants': 1}},
    {'status': 'passed', 'output': 'All checks passed!', 'droits': True},
    {'status': 'failed', 'output': 'Found 1 errors.', 'droits': True},
    {'status': 'failed', 'output': 'invalid configuration'},
])
def test_s4_planned_tool_does_not_infer_defect_from_unproved_original(tmp_path, old):
    import toolbox
    from orchestrator import tool_cause
    result = {'status': 'failed', 'code': 1, 'command': 'ruff check .', 'tool': 'Ruff', 'output': 'Found 2 errors.'}
    run = _cut_run(None, baseline=[{'command': result['command'], **old}],
                   tests={'commit': HEAD, 'results': [result]}, tools={'checks': [{'name': 'Ruff', 'url': toolbox.RUFF}]})
    fake = _engine(tmp_path, run)
    assert tool_cause(run, result)[0] != 'code'
    assert fake._failures(run) == [] and any('origine' in s for s in fake._reserves(run))


def test_s4_tool_exit_zero_does_not_erase_reported_original_findings(tmp_path):
    import toolbox
    from orchestrator import tool_cause
    result = {'status': 'failed', 'code': 1, 'command': 'ruff check .', 'tool': 'Ruff', 'output': 'Found 2 errors.'}
    run = _cut_run(None, baseline=[{'command': result['command'], 'status': 'passed', 'code': 0, 'output': 'Found 3 errors.'}],
                   tests={'commit': HEAD, 'results': [result]}, tools={'checks': [{'name': 'Ruff', 'url': toolbox.RUFF}]})
    assert tool_cause(run, result) == ('anterieur', -1)
    assert _engine(tmp_path, run)._failures(run) == []


def test_s4_tool_error_return_is_not_a_comparable_count(tmp_path):
    import toolbox
    from orchestrator import tool_cause
    result = {'status': 'failed', 'code': 2, 'command': 'ruff check .', 'tool': 'Ruff', 'output': 'Found 2 errors.'}
    run = _cut_run(None, baseline=[{'command': result['command'], 'status': 'passed', 'code': 0, 'output': 'All checks passed!'}],
                   tests={'commit': HEAD, 'results': [result]}, tools={'checks': [{'name': 'Ruff', 'url': toolbox.RUFF}]})
    assert tool_cause(run, result)[0] != 'code'
    assert _engine(tmp_path, run)._failures(run) == []


@pytest.mark.parametrize('bad', [
    {'incomplet': {'manquants': 1}},
    {'enceinte': True},
    {'droits': True},
    {'argv': [*ARGV, '--collect-only']},
    {'nature': 'non_execute'},
])
def test_s4_ui_never_shows_a_complete_success_on_unverified_result(tmp_path, bad):
    from ai_coordinator_gui.services.coordination import CoordinationService as Service
    result = _done('passed', 1, output='2 passed in 0.1s', **bad)
    run = _cut_run('ready', tests={'commit': HEAD, 'results': [result]}, review=_approved())
    fake = _engine(tmp_path, run)
    stub = SimpleNamespace(engine=fake, runs=fake.runs, _anciens={}, agent_label=str, verification=Service.verification)
    assert not Service.zero_blocage(run, 0)
    assert not Service._echecs(stub, run)[0]
    control = Service.controle(stub, run)
    assert control['verifications'] == 0 and control['tests'] is None
    assert Service.anomalies(stub, run)
    assert fake._verdict(run, result) != 'réussi'


def test_s4_ui_zero_blockage_cannot_be_green_for_a_missing_test_revision():
    from ai_coordinator_gui.services.coordination import CoordinationService as Service
    run = _fini(tests={'results': [_done('passed', 2)]})
    assert not Service.zero_blocage(run, 0)


def test_s4_ui_uses_same_unknown_tool_comparison_as_correction(tmp_path):
    import toolbox
    from ai_coordinator_gui.services.coordination import CoordinationService as Service
    result = {'status': 'failed', 'code': 1, 'command': 'ruff check .', 'tool': 'Ruff', 'output': 'Found 2 errors.'}
    run = _cut_run(None, baseline=[{'command': result['command'], 'status': 'failed', 'droits': True, 'output': 'Found 3 errors.'}],
                   tests={'commit': HEAD, 'results': [result]}, tools={'checks': [{'name': 'Ruff', 'url': toolbox.RUFF, 'argv': ['ruff', 'check', '.']}]})
    fake = _engine(tmp_path, run)
    stub = SimpleNamespace(engine=fake, verification=Service.verification)
    assert 'non établie' in fake._verdict(run, result)
    assert 'déjà présent' not in Service.anomalies(stub, run)[0][0]


def test_s4_ui_accepts_a_complete_current_success(tmp_path):
    from ai_coordinator_gui.services.coordination import CoordinationService as Service
    result = _done('passed', 1, output='2 passed in 0.1s')
    run = _cut_run('ready', tests={'commit': HEAD, 'results': [result]}, review=_approved())
    fake = _engine(tmp_path, run)
    stub = SimpleNamespace(engine=fake, runs=fake.runs, _anciens={}, agent_label=str, verification=Service.verification)
    assert Service.zero_blocage(run, 0) and Service._echecs(stub, run)[0]
    assert Service.controle(stub, run)['verifications'] == 1
    assert not Service.anomalies(stub, run) and fake._verdict(run, result) == 'réussi'

@pytest.mark.parametrize('which, version', [('review', None), ('review', BASE), ('tests', BASE)])
def test_s4_ui_proof_requires_current_test_and_review_versions(which, version):
    from ai_coordinator_gui.services.coordination import CoordinationService as Service
    run = _fini()
    run[which]['commit'] = version
    stub = SimpleNamespace(_echecs=lambda r: (True, []))
    assert Service._proven(stub, run) == 'à vérifier'


@pytest.mark.parametrize('origin', [
    _done('timeout'),
    _done('error', 0.0, enceinte=True),
    _done('passed', 3.0, output='4 passed in 1.0s'),
    _done('failed', 3.0, output='1 failed, 3 passed in 1.0s', incomplet={'manquants': 1}, failed=['test_a.py::other']),
])
def test_s4_origin_without_proof_does_not_invent_new_named_failure(monkeypatch, tmp_path, origin):
    from orchestrator import Control
    name = 'test_a.py::old'
    run = _cut_run(commands=[])
    fake = _asking(tmp_path, run, PYTEST)
    _ran(monkeypatch, _failing(name), origin, _failing(name))
    result = fake._verify_in(None, run, tmp_path, [], [], Control(), None)[0]
    run['tests'] = {'commit': HEAD, 'results': [result]}
    assert result['nouveaux'] == [] and result['origine_non_verifiee'] == [name]
    assert fake._failures(run) == []
    assert any('origine' in s and name in s for s in fake._reserves(run))
    assert not fake.earlier_failures(run)[0]
    assert 'non établie' in fake._verdict(run, result)


def test_s4_known_old_failure_does_not_justify_other_unproved_new_failure(monkeypatch, tmp_path):
    from orchestrator import Control
    run = _cut_run(commands=[])
    fake = _asking(tmp_path, run, PYTEST)
    _ran(monkeypatch, _failing('test_a.py::old', 'test_a.py::broken'), _failing('test_a.py::old'), _failing('test_a.py::broken'))
    result = fake._verify_in(None, run, tmp_path, [], [], Control(), None)[0]
    assert result['deja_avant'] == ['test_a.py::old']
    assert result['origine_non_verifiee'] == ['test_a.py::broken']
    assert not result['nouveaux']


def test_s4_named_complete_original_keeps_a_proven_new_failure(monkeypatch, tmp_path):
    from orchestrator import Control
    run = _cut_run(commands=[])
    fake = _asking(tmp_path, run, PYTEST)
    origin = _failing('test_a.py::old', more='PASSED test_a.py::broken\nPASSED test_a.py::a\nPASSED test_a.py::b\n')
    _ran(monkeypatch, _failing('test_a.py::old', 'test_a.py::broken'), origin, _failing('test_a.py::broken'))
    result = fake._verify_in(None, run, tmp_path, [], [], Control(), None)[0]
    assert result['nouveaux'] == ['test_a.py::broken'] and result['deja_avant'] == ['test_a.py::old']
    assert not result.get('origine_non_verifiee')


def test_s4_access_failure_does_not_prove_other_unknown_origin_names(monkeypatch, tmp_path):
    from orchestrator import Control
    run = _cut_run(commands=[])
    fake = _asking(tmp_path, run, PYTEST)
    _ran(monkeypatch, _failing('test_a.py::old', 'test_a.py::broken'), WALLED, _failing('test_a.py::broken'))
    result = fake._verify_in(None, run, tmp_path, [], [], Control(), None)[0]
    assert result['non_verifies'] == ['test_a.py::old']
    assert result['origine_non_verifiee'] == ['test_a.py::broken'] and not result['nouveaux']


def test_s4_mixed_proven_new_file_and_unknown_origin_keep_separate_causes(monkeypatch, tmp_path):
    from orchestrator import Control, check_facts
    from telemetrie import _check_points
    from ai_coordinator_gui.services.coordination import CoordinationService as Service
    run = _cut_run(commands=[])
    fake = _asking(tmp_path, run, PYTEST)
    original, actual = tmp_path / 'old', tmp_path / 'new'
    original.mkdir()
    actual.mkdir()
    for folder in (original, actual):
        (folder / 'test_a.py').write_text('')
    (actual / 'test_b.py').write_text('')
    fake._checkout = lambda _id, sha: original if sha == BASE else actual
    names = ['test_a.py::unknown', 'test_b.py::new']
    _ran(monkeypatch, _failing(*names), _done('timeout'), _failing(*names))
    result = fake._verify_in(None, run, actual, [], [], Control(), None)[0]
    run['tests'] = {'commit': HEAD, 'results': [result]}
    assert result['nouveaux'] == ['test_b.py::new'] and result['origine_non_verifiee'] == ['test_a.py::unknown']
    assert 'test_b.py::new' in fake._failures(run)[0] and 'test_a.py::unknown' not in fake._failures(run)[0]
    assert any('test_a.py::unknown' in s for s in fake._reserves(run))
    stub = SimpleNamespace(engine=fake, verification=Service.verification)
    assert 'nouveau démontré' in Service.anomalies(stub, run)[0][0]
    points = {name: kind for _, name, kind, _ in _check_points(check_facts(result))}
    assert points == {'test_a.py::unknown': 'a_etablir', 'test_b.py::new': 'code'}


@pytest.mark.parametrize('bad', [
    {'droits': True}, {'enceinte': True}, {'argv': [*ARGV, '--collect-only']},
    {'nature': 'non_execute'}, {'code': 1}, {'code': False},
])
def test_s4_claimed_pass_with_explicit_contradiction_never_completes_delivery(tmp_path, bad):
    import orchestrator
    result = {**_done('passed', 1, output='2 passed in 0.1s'), **bad}
    run = _cut_run('ready', tests={'commit': HEAD, 'results': [result]}, review=_approved())
    fake = _engine(tmp_path, run)
    assert fake._cut(run) == [result] and fake._incomplete(run)
    assert fake._failures(run) == [] and fake.check_only(run)
    assert orchestrator.nature(result) == 'non_execute'
    assert orchestrator.check_facts(result)['nature'] == 'non_execute'
    assert orchestrator._outcome(result) != 'réussi'
    assert 'arrêtée après' not in fake._incomplete(run)[0]


@pytest.mark.parametrize('result', [
    {'command': ' '.join(ARGV), 'status': 'error', 'code': None, 'output': 'executable introuvable'},
    _done('failed', 1, output='accès refusé', droits=True),
])
def test_s4_unlaunched_or_access_blocked_command_is_reserve_not_paid_correction(tmp_path, result):
    run = _cut_run('passed', tests={'commit': HEAD, 'results': [result]}, review=_approved())
    fake = _engine(tmp_path, run)
    assert fake._failures(run) == []
    assert any('pas' in s for s in fake._reserves(run))


def _unknown_origin_result(command=' '.join(ARGV)):
    return {**_done('failed', 2, output='1 failed, 1 passed in 0.1s', failed=['test_a.py::x'],
                    nouveaux=[], origine_non_verifiee=['test_a.py::x']), 'command': command, 'nature': 'a_etablir'}


def test_s4_resume_unknown_origin_rechecks_only_this_command_without_ai(tmp_path, monkeypatch):
    from orchestrator import Control
    other = [*ARGV, 'test_other.py']
    unknown = _unknown_origin_result()
    passed = {**_done('passed', 2), 'command': ' '.join(other)}
    run = _cut_run('ready', tests={'commit': HEAD, 'results': [unknown, passed]}, review=_approved())
    fake, called = _engine(tmp_path, run), []
    fake.pool = SimpleNamespace(settings=lambda: {'coordinator': None})
    fake._deliver_all = lambda _id, _control, only=False: called.append(only) or ('attention', 'Comparaison à vérifier.')
    assert fake.resume_plan('m')['verification'] and fake.execute('m') == 'attention' and called == [True]
    assert fake.runs.row['tests']['reprise']
    seen = _ran(monkeypatch, _done('passed', 4))
    results = fake._verify_in(None, fake.runs.row, tmp_path, [ARGV, other], [], Control(), None)
    assert seen == [ARGV] and passed in results and len(results) == 2


def test_s4_unknown_origin_prevents_unnecessary_finishing(tmp_path):
    from orchestrator import Control
    unknown = _unknown_origin_result()
    run = _cut_run('ready', tests={'commit': HEAD, 'results': [unknown]},
                   review=_approved(issues=[{'severity': 'minor', 'file': 'calc.py', 'description': 'Détail.', 'fix': True}]))
    fake = _engine(tmp_path, run)
    fake._framing = lambda _id: {'payload': {}}
    fake._prepare = lambda _run: tmp_path
    fake._develop = lambda *args: None
    fake._test = lambda *args: None
    fake._refusal = lambda *args: None
    fake._review = lambda *args: None
    fake._correct = lambda *args, **kwargs: pytest.fail('pas de finition tant que la comparaison reste inconnue')
    fake._deliver = lambda *args, **kwargs: pytest.fail('livraison non validée interdite')
    fake._step = lambda _id, kind=None, lot=None: {'id': 's', 'state': 'pending'}
    fake._controls = lambda *_: []
    state, msg = fake._deliver_all('m', Control())
    assert state == 'attention' and 'origine' in msg


def test_s4_ui_contradictory_success_never_claims_timeout(tmp_path):
    from ai_coordinator_gui.services.coordination import CoordinationService as Service
    result = _done('passed', 2, droits=True, output='2 passed in 0.1s')
    run = _cut_run('ready', tests={'commit': HEAD, 'results': [result]}, review=_approved())
    fake = _engine(tmp_path, run)
    stub = SimpleNamespace(engine=fake, runs=fake.runs, agent_label=str, jetons=Service.jetons, verification=Service.verification)
    stub.cout_reprise = lambda r: Service.cout_reprise(stub, r)
    decision = Service.decision(stub, run)
    assert 'accès' in decision['situation'] and 'arrêtée après' not in decision['situation']
    title, _, words = Service.explication(stub, run, [], {'state': 'completed', 'kind': 'tests', 'detail': {'results': [result]}})
    assert title == 'Vérification incomplète' and 'accès' in words and 'arrêtée après' not in words


def test_s4_uncorroborated_green_is_not_retained_when_control_needs_correction(tmp_path):
    result = _done('passed', 2, droits=True)
    run = _cut_run('ready', tests={'commit': HEAD, 'results': [result]}, review=_approved(verdict='changes'))
    fake, retained = _engine(tmp_path, run), []
    fake.pool = SimpleNamespace(settings=lambda: {'coordinator': None})
    def delivery(_id, _control, only=False):
        retained.append((only, fake.runs.row['tests']))
        return 'attention', 'À contrôler.'
    fake._deliver_all = delivery
    assert fake.execute('m') == 'attention' and retained == [(False, None)]


def test_s4_ui_unknown_origin_promises_no_paid_correction_without_proof(tmp_path):
    from ai_coordinator_gui.services.coordination import CoordinationService as Service
    result = _unknown_origin_result()
    run = _cut_run('ready', tests={'commit': HEAD, 'results': [result]}, review=_approved())
    fake = _engine(tmp_path, run)
    stub = SimpleNamespace(engine=fake, runs=fake.runs, agent_label=str, jetons=Service.jetons, verification=Service.verification)
    stub.cout_reprise = lambda r: Service.cout_reprise(stub, r)
    decision = Service.decision(stub, run)
    assert decision['conseil'] == 'resume' and 'sans aucun appel à une IA' in decision['raison']
    title, _, words = Service.explication(stub, {**run, 'state': 'running'}, [], {'state': 'completed', 'kind': 'tests', 'detail': {'results': [result]}})
    assert title == 'Comparaison non établie' and 'Aucune correction automatique' in words


@pytest.mark.parametrize('bad', [
    {'incomplet': {'manquants': 1}}, {'enceinte': True}, {'droits': True}, {'code': 1},
    {'output': 'no tests collected'}, {'output': ''}, {'nature': 'non_execute'},
    {'output': '1 test collected\n1 error during collection'},
])
def test_s4_initial_collection_never_marks_unproved_readiness(tmp_path, bad):
    import orchestrator
    raw = {'status': 'passed', 'code': 0, 'output': 'test_a.py::x\n1 test collected in 0.1s', **bad}
    results, found = orchestrator.usable(tmp_path, [PYTEST], lambda _: raw.copy(), swap=False)
    assert found is None and not orchestrator.works(results[0])
    assert results[0]['status'] != 'ready' and 'charges' not in results[0]


def test_s4_unproved_initial_measure_stops_before_any_provider_call(tmp_path):
    import orchestrator
    result = _done('passed', 2, output='2 passed in 0.1s', incomplet={'manquants': 1})
    run = _cut_run(None, baseline=None)
    fake = _engine(tmp_path, run)
    fake._prepare = lambda _run: tmp_path
    fake._framing = lambda _id: {'payload': {}}
    fake._measure = lambda *_: [result]
    fake._develop = lambda *_: pytest.fail('Aucune IA avant preuve initiale ou accord explicite')
    with pytest.raises(orchestrator.Suspended, match='Aucune IA'):
        fake._deliver_all('m', orchestrator.Control())


def test_s4_initial_readiness_retains_real_named_test_failures():
    from orchestrator import works
    assert works(_failing('test_a.py::x'))
    assert works({'status': 'ready', 'output': '1 test collected', 'collected': 1})


def test_s4_corrupted_original_collection_does_not_prove_a_test_is_new(monkeypatch, tmp_path):
    import orchestrator
    run = _cut_run(commands=[])
    fake = _asking(tmp_path, run, PYTEST)
    name = 'test_a.py::new'
    old = {'status': 'ready', 'charges': ['test_a.py::old'], 'empreinte': orchestrator._print(PYTEST),
           'incomplet': {'manquants': 1}}
    seen = _ran(monkeypatch, _done('timeout'), _failing(name))
    result = _failing(name)
    fake._tell_apart(run, result, PYTEST, old, orchestrator.Control(), None)
    assert len(seen) == 2 and result['origine_non_verifiee'] == [name] and not result['nouveaux']


@pytest.mark.parametrize('wall', [False, True])
def test_s4_windows_crlf_origin_can_prove_a_named_new_failure(monkeypatch, tmp_path, wall):
    from orchestrator import Control
    run = _cut_run(commands=[])
    fake = _asking(tmp_path, run, PYTEST)
    if wall:
        origin = {**WALLED, 'output': 'PASSED test_a.py::broken\nPASSED test_a.py::a\nPASSED test_a.py::b\n' + WALLED['output']}
    else:
        origin = _done('passed', 3.0, output='PASSED test_a.py::old\nPASSED test_a.py::broken\n2 passed in 0.1s\n')
    origin = {**origin, 'output': origin['output'].replace('\n', '\r\n')}
    _ran(monkeypatch, _failing('test_a.py::old', 'test_a.py::broken'), origin,
         {**_failing('test_a.py::broken'), 'output': '1 failed, 1 passed in 0.1s'})
    result = fake._verify_in(None, run, tmp_path, [], [], Control(), None)[0]
    assert result['nouveaux'] == ['test_a.py::broken']
    assert not result.get('origine_non_verifiee')

# A collection explicitly requested and proven is a check, never an executed test.
def _requested_collection(**more):
    command = 'python -m pytest --collect-only -q'
    return {'command': command, 'argv': command.split(), 'status': 'passed', 'code': 0,
            'criterion_collection': True, 'output': '1717 tests collected in 3.56s', **more}


def _collection_desk():
    from orchestrator import Orchestrator
    desk = _bureau_fini('Intégré dans developpement.')
    desk.engine._verdict = Orchestrator._verdict
    desk.engine.shown_command = Orchestrator.shown_command
    return desk


def _collection_run(*results):
    return _fini(tests={'commit': HEAD, 'results': list(results)}, commands=[], root='.', tools={})


def test_requested_collection_green_with_real_tests_without_inflating_count():
    desk = _collection_desk()
    row = _requested_collection()
    run = _collection_run(_done('passed', 3.0, output='28 passed in 1.0s'),
                          row, _done('passed', 3.0, output='14 passed in 1.0s'))
    assert desk.blocages(run)[0] == []
    assert desk.zero_blocage(run, 0)
    summary = desk.synthese(run)
    assert (summary['ton'], summary['titre']) == ('status_ok', 'Intégrée à votre projet')
    assert ('0 blocage.', 'status_ok') in summary['points']
    assert desk.verification(run, row) == 'Collecte demandée'
    stats = desk.controle(run)
    assert (stats['tests'], stats['tests_minimum'], stats['lancees']) == (28, True, 2)


def test_requested_collection_alone_does_not_establish_executed_tests_or_green_zero():
    desk = _collection_desk()
    row = _requested_collection()
    run = _collection_run(row)
    assert desk.blocages(run)[0] == []
    assert not desk.zero_blocage(run, 0)
    assert desk.controle(run)['tests'] is None
    assert desk.controle(run)['lancees'] == 0
    assert ('0 blocage.', 'status_ok') not in desk.synthese(run)['points']
    step = {'kind': 'tests', 'state': 'completed', 'detail': {'resume': True, 'results': [row], 'text': 'preuve'}}
    assert desk.explication(run, [step], step) == ('Collecte demandée réussie', 'status_ok', 'preuve')


@pytest.mark.parametrize('change', [
    {'criterion_collection': False}, {'criterion_collection': None}, {'code': 2},
    {'output': 'aucune preuve'}, {'output': '1 error during collection\n1717 tests collected in 3.56s'},
    {'enceinte': True}, {'status': 'timeout'}, {'incomplet': True},
])
def test_requested_collection_unproven_keeps_blocker(change):
    desk = _collection_desk()
    row = _requested_collection(**change)
    run = _collection_run(_done('passed', 3.0, output='28 passed in 1.0s'), row)
    assert desk.blocages(run)[0]
    assert not desk.zero_blocage(run, 0)
    assert desk.synthese(run)['ton'] == 'status_wait'
    assert desk.controle(run)['tests'] == 28


def test_requested_collection_structure_keeps_real_proof_and_rejects_collection_alone():
    desk = _collection_desk()
    row = _requested_collection()
    test = _done('passed', 3.0, output='28 passed in 1.0s')
    run = _collection_run(test, row)
    assert desk._proven(run) == 'prouvé'
    assert desk._echecs(run) == (True, [])
    for run in (_collection_run(row), _collection_run(test, row | {'code': 2})):
        assert desk._proven(run) == 'à vérifier'
        assert desk._echecs(run)[0] is False
