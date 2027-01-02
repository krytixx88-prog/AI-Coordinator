"""A named chunk must ask only for facts it can actually see."""
import hashlib
import json
import re
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest
from agents import Agent
from ai_provider import estimate_tokens
from framing import CHUNK_RULES, CHUNK_SCHEMA, analyze
from orchestrator import framed_plan, needed
from reflection import _AgentProvider


SHA = 'a' * 40
FILES = ('src/rapport.py', 'tests/test_rapport.py')
REFS = {SHA + ':' + name: 'def operation(): pass\n#' + c * 5000 for name, c in zip(FILES, 'xy')}
IDEA = 'Corriger src/rapport.py et tests/test_rapport.py : préserver le format, vérifier les petits montants et tester.'
LOT = 'Corriger le format des petits coûts positifs et préserver les autres affichages puis tester les cas demandés.'
OLD_EXPLICIT = ('\nFor each requested code/test source in this request, write an actual factual note '
                'with its exact S-id in the note, describing the relevant code or test. '
                'Never put an S-id alone or a list of ids in requirements or any factual note.')
OLD_CITATION = ('\nThe sources array must contain the exact keys of the sources object, '
                'not paths or source text. Cite at least one key for any notes; '
                'if nothing is relevant, leave all note arrays empty.')


def run_framing(monkeypatch, *, mode='correct', relay=False, memo=None, refs=REFS, named_refs=REFS):
    calls, payloads, scopes = [], [], []
    if memo is not None:
        import agents
        monkeypatch.setattr(agents, 'keep', lambda path, value: memo.__setitem__(str(path), value))
        monkeypatch.setattr(agents, 'load_kept', lambda path: memo.get(str(path), {}))
        original = hashlib.sha256
        def digest(data=b''):
            if data.startswith(b'["cadrage-lots-v'):
                scopes.append(json.loads(data))
            return original(data)
        monkeypatch.setattr(hashlib, 'sha256', digest)

    @contextmanager
    def transaction():
        yield SimpleNamespace(execute=lambda *a: SimpleNamespace(fetchone=lambda: {
            'name': 'P', 'repository': 'repo', 'branch': 'developpement'}))

    def add(project, idea, payload, **kw):
        payloads.append(payload)
        return 'synthetic-id'

    store = SimpleNamespace(path=Path('unused.db'), transaction=transaction, framings=lambda _: [], add_framing=add)
    local = Agent(); local.id = local.model = 'local'; local.local = True
    local.context_budget = lambda *_: {'max_input_chars': 6000}
    remote = Agent(); remote.id = remote.model = 'alternate'
    alternate = _AgentProvider(remote, Path('.'), None, gratuit='exigence', level=2)
    provider = _AgentProvider(local, Path('.'), None, gratuit='exigence', level=2,
                              explicit_sources=True, relay_factory=(lambda **_: alternate) if relay else None)

    def scripted(self, rules, data, schema):
        obj = json.loads(data)
        if 'chunk' in obj:
            keys = set(obj['sources'])
            expected = keys & {'S1', 'S2'}
            match = re.search(r'(?:Requested source ids|Required code/test IDs in this chunk): ([^.]+)\.', rules)
            requested = set(match.group(1).split(', ')) if match else set()
            allowed = set(schema['properties']['sources']['items']['enum'])
            permits_empty = 'if nothing is relevant, leave all note arrays empty' in rules
            calls.append({'agent': self.agent.id, 'chunk': obj['chunk'], 'required': expected,
                          'requested': requested, 'allowed': allowed, 'rules': rules, 'data': data,
                          'empty': permits_empty})
            assert allowed == keys
            answer = {k: [] for k in CHUNK_SCHEMA['required']}
            answer['sources'] = sorted(keys)
            coherent = requested == expected and (not expected or not permits_empty)
            if coherent and mode not in ('empty','wrong_id') and not (mode == 'partial' and 'S2' in expected and self.agent.id == 'local'):
                answer['assumptions'] = [f'{s}: code ou test visible dans le lot {obj["chunk"]}.' for s in sorted(expected)]
            if mode == 'wrong_id' and expected:
                answer['sources'] = ['S999']
                answer['assumptions'] = ['S999: preuve inventée.']
            return json.dumps(answer)
        calls.append({'agent': self.agent.id, 'chunk': None})
        known = obj.get('extracted', {})
        answer = {k: [] for k in schema['required']}
        answer.update(known)
        answer.update(objective='Corriger les montants du rapport', sources=list(obj.get('sources_index', obj.get('sources', {}))),
                      lots=[LOT], acceptance=['Petit montant positif préservé, zéro distinct.'],
                      etapes=['1 | simple | ' + ', '.join(FILES) + ' | -'])
        return json.dumps(answer)

    monkeypatch.setattr(_AgentProvider, 'structured', scripted)
    # No disk checkpoint for the ordinary in-memory case; the dedicated memo
    # test uses a valid ID and captures the real load/keep calls in memory.
    project = 'synthetic' if memo is not None else 'synthetic/readonly'
    analyze(store, project, IDEA, refs, [], provider, gratuit='exigence',
            snapshot={'revision': SHA, 'files': set(FILES), 'absent': []},
            require_complete_sources=True, named_source_refs=tuple(named_refs),
            on_rejected=lambda *_:None)
    assert len(payloads) == 1
    return payloads[0], calls, scopes


def test_named_chunk_prompt_and_enum_have_the_same_required_ids(monkeypatch):
    payload, calls, _ = run_framing(monkeypatch)
    chunks = [c for c in calls if c['chunk']]
    assert len(chunks) == 5
    assert sum(c['required'] != c['requested'] for c in chunks) == 0
    assert all(not c['empty'] for c in chunks if c['required'])
    assert payload['lots'] == [LOT] and not payload['missing_sources']
    assert set(payload['sources']) == set(REFS)
    plan = framed_plan(payload)
    assert len(plan) == 1 and needed(plan[0], tested=True) == 1 and tuple(plan[0]['files']) == FILES
    old = CHUNK_RULES + OLD_EXPLICIT + ' Requested source ids: S1, S2.' + OLD_CITATION
    for c in chunks:
        assert len(c['rules']) <= len(old)
        assert estimate_tokens(c['rules'] + c['data']) <= estimate_tokens(old + c['data'])


@pytest.mark.parametrize('mode', ['empty', 'wrong_id'])
def test_named_evidence_still_rejects_empty_notes_or_foreign_ids(monkeypatch, mode):
    payload, calls, _ = run_framing(monkeypatch, mode=mode)
    assert not payload['lots'] and payload['missing_sources']
    assert not any(c['chunk'] is None for c in calls)


def test_relay_uses_same_chunk_rule_and_keeps_good_chunks(monkeypatch):
    payload, calls, _ = run_framing(monkeypatch, mode='partial', relay=True)
    assert payload['lots'] == [LOT] and not payload['missing_sources']
    good = [c['chunk'] for c in calls if c['agent'] == 'local' and c['chunk'] and c['required'] == {'S1'}]
    retried = [c for c in calls if c['agent'] == 'alternate' and c['chunk']]
    assert good and retried and all(c['chunk'] not in good for c in retried)
    old = CHUNK_RULES + OLD_EXPLICIT + ' Requested source ids: S1, S2.' + '\nCite exactly the source keys and provide substantive notes.'
    for c in retried:
        assert c['required'] == c['requested'] and not c['empty']
        assert len(c['rules']) <= len(old)
        assert estimate_tokens(c['rules'] + c['data']) <= estimate_tokens(old + c['data'])
    assert all(f'S1: code ou test visible dans le lot {label}.' in payload['assumptions'] for label in good)


def test_non_named_chunk_may_return_no_evidence(monkeypatch):
    refs = {**REFS, 'inventory': 'info\n' + 'z' * 5000}
    payload, calls, _ = run_framing(monkeypatch, refs=refs)
    other = [c for c in calls if c['chunk'] and not c['required']]
    assert other and all(c['empty'] and not c['requested'] for c in other)
    assert not payload['missing_sources'] and payload['lots'] == [LOT]


def test_named_prompt_checkpoint_changes_version_and_reuses_only_current_valid_chunks(monkeypatch):
    memo = {}
    with monkeypatch.context() as first:
        payload, calls, scopes = run_framing(first, mode='partial', memo=memo)
    assert not payload['lots'] and payload['missing_sources'] and scopes
    current_scope = scopes[0]
    assert current_scope[0] != 'cadrage-lots-v1'
    assert len(memo) == 1
    file, checkpoint = next(iter(memo.items()))
    valid = [c['chunk'] for c in calls if c['chunk'] and c['required'] == {'S1'}]
    assert valid and checkpoint['chunks']
    # Same data/rules/budget, pre-fix version. Even if it contains structurally
    # valid notes, this old request fingerprint is not the corrected prompt.
    old_scope = list(current_scope); old_scope[0] = 'cadrage-lots-v1'
    old_hash = hashlib.sha256(json.dumps(old_scope, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    old_file = str(Path(file).with_name('cadrage-lots-' + old_hash + '.json'))
    legacy = {old_file: {**checkpoint, 'scope': old_hash}}
    with monkeypatch.context() as second:
        fresh, old_calls, _ = run_framing(second, memo=legacy)
    assert fresh['lots'] == [LOT] and all(any(c['chunk'] == label for c in old_calls) for label in valid)
    with monkeypatch.context() as third:
        resumed, new_calls, _ = run_framing(third, memo=memo)
    assert resumed['lots'] == [LOT] and not any(c['chunk'] in valid for c in new_calls)
