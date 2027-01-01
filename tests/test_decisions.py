import json

import pytest

import decisions
from coordinator import Store
from framing import analyze

LINES = ['Q1 | alternative | Conserver Windows | garde la phase telle quelle',
         'Q1 | recommander | Interface en jeu | décision du 22 décembre',
         'Q1 | expliquer | - | La phase 1 cite encore Windows.',
         '2 | recommander | En français | le projet est en français', 'Q2 | alternative | En anglais | textes à reprendre']


def payload(**more):
    return {f: [] for f in Store.FRAMING_FIELDS} | {
        'objective': 'x', 'acceptance': ['a'], 'lots': ['L'], 'questions': ['Quelle cible ?', 'Quelle langue ?'],
        'choices': LINES} | more


def test_choices_are_validated_data_tied_to_a_real_question():
    bad = ['Q3 | recommander | Oui | r', 'Q1 | lancer | rm -rf | r', 'texte',
           'Q1 | alternative | ' + 'x' * 41 + ' | r', 'Q1 | alternative | Sans | ']
    kept, refused = decisions.settle(LINES + bad, ['a', 'b'])
    assert len(kept) == 5 and refused == bad
    found = decisions.options(payload())
    assert found[1]['options'][0][1] == 'Interface en jeu' and 'Windows' in found[1]['explanation']
    assert decisions.options(payload(choices=LINES[:1]))[1]['options'] == []  # one button is not a choice
    assert decisions.options({'questions': ['V1 ?']}) == {1: {'options': [], 'explanation': ''}}


def test_nothing_is_implicit_and_an_alternative_needs_a_revision():
    p = payload()
    assert decisions.state(p, {}) == ([1, 2], False)
    assert decisions.state(p, {1: 'Interface en jeu', 2: 'inconnu'}) == ([2], False)
    assert decisions.state(p, {1: 'Interface en jeu', 2: 'En français'}) == ([], False)
    assert decisions.state(p, {1: 'Conserver Windows', 2: 'En français'}) == ([], True)


def test_the_store_refuses_open_or_revised_decisions(tmp_path):
    store = Store(tmp_path / 'c.db')
    project = store.add_project('P', 'r', 'b')
    key = store.add_framing(project, 'idée', payload())
    for answers in (None, {1: 'Interface en jeu'}, {1: 'Conserver Windows', 2: 'En français'}):
        with pytest.raises(ValueError):
            store.decide_framing(key, 'approved', 'moi', 'ok', answers)
    store.decide_framing(key, 'approved', 'moi', 'ok', {1: 'Interface en jeu', 2: 'En français'})
    assert 'Réponse : Interface en jeu.' in store.framings(project)[0]['reason']
    old = store.add_framing(project, 'V1', {k: v for k, v in payload(questions=[]).items() if k != 'choices'})
    store.decide_framing(old, 'approved', 'moi', 'ok')


@pytest.mark.parametrize('choices, kept', [(None, 0), ('x', 0), ([1, 'n’importe quoi'], 0), (LINES, 5)])
def test_malformed_choices_never_lose_the_framing_nor_cost_a_second_call(tmp_path, choices, kept):
    store, calls = Store(tmp_path / 'c.db'), []
    project = store.add_project('P', 'r', 'b')

    def provider(rules, data):
        calls.append(rules)
        answer = payload(questions=['Q1. Quelle cible ?', 'Quelle langue ?'], proposal=[], critique=[], choices=choices)
        if choices is None:
            del answer['choices']
        return json.dumps(answer)

    analyze(store, project, 'idée', {'a': 'b'}, [], provider, repair=True,
            snapshot={'revision': '0' * 40, 'files': set(), 'absent': []})
    saved = store.framings(project)[0]['payload']
    assert len(calls) == 1 and len(saved['choices']) == kept and saved['questions'][0] == 'Quelle cible ?'


def test_conflicting_recommendations_cannot_approve_a_draft_implicitly(tmp_path):
    p = payload(choices=LINES + ['Q1 | recommander | Autre cible | autre plan'])
    assert decisions.options(p)[1]['options'] == []
    assert decisions.options(p)[2]['options'][0][1] == 'En français'
    store = Store(tmp_path / 'c.db')
    project = store.add_project('P', 'r', 'b')
    key = store.add_framing(project, 'idée', p)
    with pytest.raises(ValueError):
        store.decide_framing(key, 'approved', 'moi', 'ok', {1: 'Interface en jeu', 2: 'En français'})


def test_same_button_with_conflicting_meaning_is_not_executable():
    p = payload(choices=LINES + ['Q1 | alternative | interface en jeu | conséquence contradictoire'])
    assert decisions.options(p)[1]['options'] == []
    assert decisions.state(p, {1: 'Interface en jeu', 2: 'En français'}) == ([1], False)
    assert 'Interface en jeu' not in decisions.as_text(p, {1: 'Interface en jeu', 2: 'En français'})


def test_conflicting_choices_are_removed_before_persisting_a_framing(tmp_path):
    store = Store(tmp_path / 'c.db')
    project = store.add_project('P', 'r', 'b')
    def provider(*_):
        return json.dumps(payload(proposal=[], critique=[],
            choices=LINES + ['Q1 | recommander | Autre cible | autre plan']))
    fid = analyze(store, project, 'idée', {'a': 'b'}, [], provider,
                  snapshot={'revision': '0' * 40, 'files': set(), 'absent': []})
    saved = next(r['payload'] for r in store.framings(project) if r['id'] == fid)
    assert decisions.options(saved)[1]['options'] == []
    assert decisions.options(saved)[2]['options'] and saved['questions'] == payload()['questions']
    assert any('Autre cible' in a for a in saved['assumptions'])


def test_duplicate_identical_recommendation_is_only_deduplicated():
    p = payload(choices=LINES + [LINES[1]])
    assert decisions.state(p, {1: 'Interface en jeu', 2: 'En français'}) == ([], False)


def test_no_recommendation_leaves_the_question_open_for_free_response():
    p = payload(choices=['Q1 | alternative | A | premier', 'Q1 | alternative | B | second',
                        *LINES[3:]])
    assert decisions.options(p)[1]['options'] == []
    assert decisions.state(p, {1: 'A', 2: 'En français'}) == ([1], False)
