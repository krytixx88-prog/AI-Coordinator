"""rc16: the reference never describes as done what the project does not hold yet (D50)."""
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
