"""One bounded metadata-only repair for an ordinary, explicitly named current mission."""
import json
import pytest

from coordinator import Store
from framing import CHUNK_SCHEMA, analyze
from reflection import _AgentProvider
from ai_coordinator_gui.services.objectifs import suites
from test_framing_chain_scope import CURRENT, NEXT
from test_framing_chain_contract import IDEA

LOT = 'Corriger le calcul dans a.py pour appliquer le résultat attendu ; test_a.py doit réussir sans modification.'
REQUIREMENTS = ['Corriger a.py', 'Les tests existants réussissent', 'Garder test_a.py']


def _run(tmp_path, *, change=None, partial=False, invalid_reply=False):
    store = Store(tmp_path / 'c.db')
    pid = store.add_project('P', 'repo', 'developpement')
    seen = []

    class Local(_AgentProvider):
        subscription = False
        context_budget = {'max_input_chars': 2200}
        compact_rules = True
        def __init__(self):
            pass
        def can_fit_synthesis(self, rules, data, schema):
            return True
        def structured(self, rules, data, schema):
            request = json.loads(data)
            seen.append((request, schema))
            if 'chunk' in request:
                p = {f: [] for f in CHUNK_SCHEMA['required']}
                p.update(sources=list(request['sources']))
                return json.dumps(p)
            if 'scope' in request:
                answer = {key: {'kind': 'règle' if key == 'R3' else 'lot', 'remaining': ''}
                          for key in request['requirements']}
                if invalid_reply:
                    answer.pop(next(iter(answer)))
                return json.dumps({'coverage': answer})
            p = {f: [] for f in schema['required']}
            for field, values in request['extracted'].items():
                p[field] = values
            p.update(objective='Corriger a.py', acceptance=['a fonctionne', 'tests réussis'], lots=[LOT],
                     requirements=REQUIREMENTS, etapes=[], coverage=['1 | lot 1'] if partial else [])
            if change:
                change(p)
            return json.dumps(p)
    analyze(store, pid, IDEA, {'abc:README.md':'Projet fictif et protection.\n'*80}, [], Local(),
            snapshot={'revision':'abc','files':{'a.py':'x','b.py':'y','test_a.py':'z'},'absent':[]},
            method={'text':'','items':[]},compact_rules=True)
    return store.framings(pid)[0]['payload'], [c for c in seen if 'scope' in c[0]]


@pytest.mark.parametrize('partial', [False, True])
def test_named_current_repairs_missing_ids_without_reframing(tmp_path, partial):
    payload, repairs = _run(tmp_path, partial=partial)
    assert len(repairs) == 1
    request, schema = repairs[0]
    assert set(request['requirements']) == ({'R2','R3'} if partial else {'R1','R2','R3'})
    assert request['idea'] == CURRENT and request['original_goal_context'] == IDEA
    assert request['scope'] == 'a.py'
    assert payload['lots'] == [LOT] and payload['requirements'] == REQUIREMENTS
    assert payload['etapes'] == ['1 | standard | a.py | -']
    assert suites(payload) == [NEXT]


@pytest.mark.parametrize('change', [
    lambda p: p.update(etapes=['1 | standard | 1 | b.py | T1']),
    lambda p: p.update(etapes=['1 | complex | 1 | a.py | T1']),
    lambda p: p.update(questions=['Quel résultat ?']),
    lambda p: p.update(coverage=['1 | lot 1','1 | règle']),
    lambda p: p.update(lots=[LOT + ' Puis modifier b.py.']),
])
def test_no_repair_for_scope_or_decision_conflict(tmp_path, change):
    _, repairs = _run(tmp_path, change=change)
    assert not repairs


def test_repair_incomplete_reply_keeps_stop(tmp_path):
    payload, repairs = _run(tmp_path, invalid_reply=True)
    assert len(repairs) == 1
    assert not payload['lots'] and not suites(payload)


def test_complete_coverage_can_normalize_only_missing_metadata_without_extra_call(tmp_path):
    payload, repairs = _run(tmp_path, change=lambda p:p.update(coverage=['1 | lot 1','2 | lot 1','3 | règle']))
    assert not repairs
    assert payload['lots'] == [LOT] and payload['etapes'] == ['1 | standard | a.py | -']
    assert suites(payload) == [NEXT]

def test_immutable_filename_does_not_capture_a_suffix_named_as_the_actual_target():
    from framing import _immutable_named_files, _named_chain, _named_routine_target

    goal = (
        "Deux missions successives simples, une seule a cadrer maintenant. Mission 1 : corriger total dans stock.py, "
        "somme prix unitaire price fois qty, test_stock.py deja present et immuable. "
        "Mission suivante a annoncer : dans report.py, outstanding retourne le total des lignes non payees (paid=False) "
        "en reutilisant total corrige ; ajouter le test dans un nouveau test_report.py, test_stock.py toujours intact. "
        "Conserver les entrees, aucune modification hors de ces fichiers, aucun outil nouveau. IA gratuites uniquement."
    )
    contract = _named_chain(goal)
    assert _immutable_named_files(contract['current'] + ' ' + contract['next']) == {'test_stock.py'}
    snapshot = {'files': {'stock.py':'x','report.py':'y','test_stock.py':'z'}}
    assert _named_routine_target(contract, goal, snapshot, {}) == 'stock.py'
    assert _immutable_named_files('corriger stock.py, garder test_stock.py immuable') == {'test_stock.py'}
    quote = chr(96)
    assert _immutable_named_files('sans modifier ' + quote + 'test_stock.py' + quote) == {'test_stock.py'}
