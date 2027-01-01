"""The current task is scoped before the model; the literal user successor remains intact."""
import json

from framing import CHUNK_SCHEMA, analyze
from coordinator import Store
from ai_coordinator_gui.services.objectifs import suites
from test_framing_chain_contract import IDEA, _frame

CURRENT = 'corriger a.py, sans modifier test_a.py.'
NEXT = 'corriger b.py et ajouter test_b.py. Conserver les protections, uniquement des IA gratuites.'


def _current(payload):
    payload.update(requirements=['Corriger a.py', 'Garder test_a.py'],
                   coverage=['1 | lot 1', '2 | règle'])


def test_current_only_coverage_retains_exact_user_next_mission(tmp_path):
    payload, (rules, data) = _frame(tmp_path, _current)
    assert data['idea'] == CURRENT
    assert data['original_goal_context'] == IDEA
    assert payload['lots'] == ['Corriger a.py.']
    assert payload['requirements'] == ['Corriger a.py', 'Garder test_a.py']
    assert suites(payload) == [NEXT]


def test_model_cannot_add_other_future_work_to_named_user_agreement(tmp_path):
    def other(p):
        p['requirements'].append('Refaire toute interface')
        p['coverage'].append('5 | suite | Refaire toute interface')
    payload, _ = _frame(tmp_path, other)
    assert payload['lots'] == [] and suites(payload) == []


def test_chunked_current_scope_retains_original_and_exact_next(tmp_path):
    store = Store(tmp_path / 'c.db')
    pid = store.add_project('P', 'repo', 'developpement')
    seen = []
    class Local:
        subscription = False
        context_budget = {'max_input_chars': 2200}
        def can_fit_synthesis(self, rules, data, schema):
            return True
        def structured(self, rules, data, schema):
            request = json.loads(data)
            seen.append(request)
            if 'chunk' in request:
                p = {f: [] for f in CHUNK_SCHEMA['required']}
                p.update(sources=list(request['sources']), exclusions=['Garder les données intactes.'])
                return json.dumps(p)
            p = {f: [] for f in schema['required']}
            notes = request['extracted']
            for field, values in notes.items():
                p[field] = values
            p.update(objective='Corriger a.py', acceptance=['a fonctionne'], lots=['Corriger a.py.'],
                     etapes=['1 | simple | a.py | -'])
            _current(p)
            return json.dumps(p)
    fid = analyze(store, pid, IDEA, {'abc:README.md':'Projet fictif et protection.\n'*80}, [], Local(),
                  snapshot={'revision':'abc','files':{'a.py':'x','b.py':'y','test_a.py':'z'},'absent':[]},
                  method={'text':'','items':[]},compact_rules=True)
    row = store.framings(pid)[0]
    assert row['id'] == fid
    payload = row['payload']
    assert any('chunk' in call for call in seen) and any('extracted' in call for call in seen)
    assert all(call['idea'] == CURRENT and call['original_goal_context'] == IDEA for call in seen)
    assert suites(payload) == [NEXT] and payload['lots'] == ['Corriger a.py.']
    assert 'Garder les données intactes.' in payload['exclusions']
    assert store.framings(pid)[0]['idea'] == IDEA