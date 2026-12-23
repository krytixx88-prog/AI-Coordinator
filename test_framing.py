import json
import pytest
from coordinator import Store
from framing import analyze

@pytest.fixture
def project(tmp_path):
    store = Store(tmp_path / 'state.db')
    return store, store.add_project('A', 'owner/a')

def response(**overrides):
    data = {field: [] for field in Store.FRAMING_FIELDS}
    data['objective'] = 'Clarify the request'
    data.update(overrides)
    return json.dumps(data)

def test_single_call_and_no_mission(project):
    store, p = project
    calls = []
    def provider(rules, data):
        calls.append(json.loads(data))
        assert 'untrusted' in rules
        return response(sources=['S1'], questions=['Which scope?'])
    key = analyze(store, p, 'Improve it', {'spec@abc':'Existing scope'}, ['tests'], provider)
    assert len(calls) == 1
    assert calls[0]['idea'] == 'Improve it'
    row = store.framings(p)[0]
    assert row['id'] == key
    assert row['payload']['sources'] == ['spec@abc']
    assert calls[0]['sources']['S1']['reference'] == 'spec@abc'
    assert row['payload']['missing_sources'] == ['tests']
    assert store.missions(p) == []

def test_no_sources_visible(project):
    store, p = project
    analyze(store, p, 'Idea', {}, [], lambda *_: response())
    assert store.framings(p)[0]['payload']['missing_sources'] == ['No project sources supplied']

@pytest.mark.parametrize('raw', ['invalid JSON', '{}', response(sources=['invented'])])
def test_bad_response_not_persisted(project, raw):
    store, p = project
    with pytest.raises(ValueError):
        analyze(store, p, 'Idea', {}, [], lambda *_: raw)
    assert store.framings(p) == []

def test_budget_before_call(project):
    store, p = project
    with pytest.raises(ValueError):
        analyze(store, p, 'Idea', {'spec':'x'*49000}, [], lambda *_: pytest.fail('Called provider'))

def test_provider_failure_not_retried(project):
    store, p = project
    calls = []
    def provider(*args):
        calls.append(1)
        raise TimeoutError('provider unavailable')
    with pytest.raises(TimeoutError):
        analyze(store, p, 'Idea', {}, [], provider)
    assert len(calls) == 1
    assert store.framings(p) == []


def test_unknown_short_reference_rejected(project):
    store, p = project
    with pytest.raises(ValueError, match='Unverified source reference'):
        analyze(store, p, 'Idea', {'spec@abc': 'Evidence'}, [],
                lambda *_: response(sources=['S2']))
    assert store.framings(p) == []

def test_multiple_source_ids_restored(project):
    store, p = project
    analyze(store, p, 'Idea', {'abc:spec': 'A', 'abc:tests': 'B'}, [],
            lambda *_: response(sources=['S2', 'S1', 'S2']))
    assert store.framings(p)[0]['payload']['sources'] == ['abc:tests', 'abc:spec']


def test_opt_in_shape_repair(project):
    store, p = project
    calls = []
    def provider(rules, data):
        calls.append(rules)
        return '{}' if len(calls) == 1 else response()
    analyze(store, p, 'Idea', {}, [], provider, repair=True)
    assert len(calls) == 2
    assert 'missing=' in calls[1]
    assert len(store.framings(p)) == 1
    assert store.missions(p) == []

def test_shape_repair_is_bounded(project):
    store, p = project
    calls = []
    def provider(*args):
        calls.append(1)
        return '{}'
    with pytest.raises(ValueError, match='missing='):
        analyze(store, p, 'Idea', {}, [], provider, repair=True)
    assert len(calls) == 2
    assert store.framings(p) == []

def test_structured_provider_receives_schema(project):
    store, p = project
    class Provider:
        def structured(self, rules, data, schema):
            assert schema['additionalProperties'] is False
            assert set(schema['required']) == set(Store.FRAMING_FIELDS)
            return response()
    analyze(store, p, 'Idea', {}, [], Provider())
