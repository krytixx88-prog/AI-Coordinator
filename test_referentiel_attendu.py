"""rc16: the reference never describes as done what the project does not hold yet (D50)."""
from contextlib import contextmanager
import os
import subprocess
from types import SimpleNamespace

import pytest

import method
from agents import AgentError
from ai_coordinator_gui.services.coordination import CoordinationService
from test_orchestrator import Scripted, good, sh, world  # noqa: F401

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
    assert state() == 'Livré, à intégrer' and read()['avancement']['prouvees'] == 0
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
    (_done('passed', 150.0), True), (_done('passed', 600.0), False), (_done('passed', 700.0), False),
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
    _ran(monkeypatch, _done('timeout'), _done('passed', 700.0), Stopped())
    with pytest.raises(Stopped):
        fake._verify_in(None, run, tmp_path, [ARGV, other], [], Control(), None)
    fake.checkouts.clear()
    seen = _ran(monkeypatch, _done('timeout'), _done('passed', 5.0))
    results = fake._verify_in(None, run, tmp_path, [ARGV, other], [], Control(), None)
    assert seen == [ARGV, other] and fake.checkouts == [] and results[0]['origine']['duration_s'] == 700.0


def test_the_correction_is_told_the_measured_duration_and_the_limit(tmp_path):
    cut = {**_done('timeout', 1205.0), 'origine': {'status': 'passed', 'duration_s': 150.0}}
    run = _cut_run('passed', tests={'commit': HEAD, 'results': [cut]})
    failures = _engine(tmp_path, run)._failures(run)
    assert len(failures) == 1 and all(w in failures[0] for w in ('1205 s', '1200 s', '150 s'))


def test_the_decision_shows_the_comparison_when_the_gap_is_demonstrated(tmp_path):
    from ai_coordinator_gui.services.coordination import CoordinationService as Service
    cut = {**_done('timeout'), 'origine': {'status': 'passed', 'duration_s': 150.0}}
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
    fast = {**cut, 'origine': {'status': 'passed', 'duration_s': 150.0}}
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
    from agents import ADVANCED, AgentPool
    from coordinator import Store
    from orchestrator import Orchestrator
    from test_orchestrator import TEST
    payload = {f: [] for f in Store.FRAMING_FIELDS}
    payload.update(objective='Uniquement une IA gratuite', requirements=['Uniquement une IA gratuite'],
                   acceptance=['ok'], lots=['Lot A'])
    first = world.store.add_framing(world.project, 'Corrige add.', payload)
    assert reflection.voeu_cadrage(world.store, world.project, 'Corrige add.') == ('', ADVANCED)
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
    assert 'au-dessus d’« Envoyer »' in said and said.endswith('Aucune IA n’a été appelée.')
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
