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
        return response(sources=['spec@abc'], questions=['Which scope?'])
    key = analyze(store, p, 'Improve it', {'spec@abc':'Existing scope'}, ['tests'], provider)
    assert len(calls) == 1
    assert calls[0]['idea'] == 'Improve it'
    row = store.framings(p)[0]
    assert row['id'] == key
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
