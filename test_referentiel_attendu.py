"""rc16: the reference never describes as done what the project does not hold yet (D50)."""
import os
import subprocess

import pytest

import method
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
