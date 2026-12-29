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
    bad = ['Q3 | recommander | Oui | r', 'Q1 | lancer | rm -rf | r', 'Q1 | recommander | Autre | second conseil', 'texte',
           'Q1 | alternative | ' + 'x' * 41 + ' | r', 'Q1 | alternative | interface en jeu | doublon', 'Q1 | alternative | Sans | ']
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
