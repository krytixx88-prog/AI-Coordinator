"""Explicitly labelled successive missions; only synthetic sources and a scripted read."""
import json

import pytest

from coordinator import Store
from framing import analyze
from ai_coordinator_gui.services.objectifs import suites

IDEA = ("Deux missions successives. Cadrer une seule maintenant. "
        "Mission 1 : corriger a.py, sans modifier test_a.py. "
        "Mission suivante a annoncer : corriger b.py et ajouter test_b.py. "
        "Conserver les protections, uniquement des IA gratuites.")


def _frame(tmp_path, change=None, idea=IDEA):
    store = Store(tmp_path / 'c.db')
    pid = store.add_project('P', 'repo', 'developpement')
    seen = []
    def provider(rules, data):
        seen.append((rules, json.loads(data)))
        payload = {f: [] for f in set(Store.FRAMING_FIELDS) | {
            'proposal', 'critique', 'choices', 'coverage', 'etapes', 'method'}}
        payload.update(objective='Corriger a.py', acceptance=['a fonctionne'], sources=['S1'],
                       lots=['Corriger a.py.'], etapes=['1 | simple | a.py | -'],
                       requirements=['Corriger a.py', 'Corriger b.py', 'Ajouter test_b.py', 'Garder test_a.py'],
                       coverage=['1 | lot 1', '2 | suite | Corriger b.py',
                                 '3 | suite | Ajouter test_b.py', '4 | règle'])
        if change:
            change(payload)
        return json.dumps(payload)
    provider.subscription = False
    analyze(store, pid, idea, {'abc:README.md': 'Projet fictif'}, [], provider,
            snapshot={'revision':'abc', 'files':{'a.py':'x','b.py':'y','test_a.py':'z'}, 'absent':[]},
            method={'text':'','items':[]}, compact_rules=True)
    return store.framings(pid)[0]['payload'], seen[0]


def test_labelled_boundaries_transmitted_without_paraphrasing(tmp_path):
    payload, (rules, data) = _frame(tmp_path)
    assert data['idea'] == 'corriger a.py, sans modifier test_a.py.'
    assert data['original_goal_context'] == IDEA
    assert data['mission_boundaries'] == {
        'current': 'corriger a.py, sans modifier test_a.py.',
        'next': 'corriger b.py et ajouter test_b.py. Conserver les protections, uniquement des IA gratuites.'}
    assert 'mission_boundaries' in rules
    assert payload['lots'] == ['Corriger a.py.']


def test_one_named_future_mission_keeps_both_remaining_requirements(tmp_path):
    payload, _ = _frame(tmp_path)
    later = suites(payload)
    assert len(later) == 1
    assert 'corriger b.py' in later[0] and 'ajouter test_b.py' in later[0]
    assert 'Conserver les protections' in later[0]


@pytest.mark.parametrize('bad', [
    lambda p: p.update(etapes=['1 | simple | a.py,b.py | -']),
    lambda p: p.update(coverage=['1 | lot 1','2 | suite | Corriger b.py','3 | règle','4 | règle']),
    lambda p: p.update(etapes=[]),
    lambda p: p.update(etapes=['1 | simple | a.py,test_a.py | -']),
])
def test_named_boundary_incomplete_or_crossed_does_not_launch(tmp_path, bad):
    payload, _ = _frame(tmp_path, bad)
    assert payload['lots'] == [] and payload['etapes'] == []
    assert any('séparation des missions suivantes' in n for n in payload['assumptions'])


def test_ordinary_multilot_not_grouped_by_named_mission_rule(tmp_path):
    payload, (_, data) = _frame(tmp_path, idea='Corriger les fonctions et leurs tests.')
    assert 'mission_boundaries' not in data
    assert len(suites(payload)) == 2


def test_unrequested_route_does_not_become_a_third_mission(tmp_path):
    payload, _ = _frame(tmp_path, lambda p:p.update(method=['route | ajouter | - | Refaire toute interface']))
    later = suites(payload)
    assert len(later) == 1 and 'Refaire toute interface' not in later[0]
    assert any('Refaire toute interface' in p for p in payload['proposal'])
def test_literal_files_ignore_urls_and_preserve_multi_dot_names():
    from framing import _chain_files
    assert _chain_files('src/config.test.js et test_a.py. Voir https://example.com/doc.') == {
        'src/config.test.js', 'test_a.py'}
