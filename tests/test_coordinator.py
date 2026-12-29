import sqlite3
import pytest
from coordinator import Store

def test_persistence(tmp_path):
    path = tmp_path / 'state.db'
    store = Store(path)
    project = store.add_project('Pilot','owner/repo')
    mission = store.add_mission(project,'Test')
    assert Store(path).missions(project) == [{'id':mission,'project_id':project,'title':'Test','state':'pending'}]

def test_unknown_project(tmp_path):
    store = Store(tmp_path / 'state.db')
    with pytest.raises(sqlite3.IntegrityError):
        store.add_mission('unknown','Test')

def test_isolation(tmp_path):
    store = Store(tmp_path / 'state.db')
    a = store.add_project('A','owner/a')
    b = store.add_project('B','owner/b')
    store.add_mission(a,'Test')
    assert store.missions(b) == []

def test_empty_title(tmp_path):
    store = Store(tmp_path / 'state.db')
    with pytest.raises(ValueError):
        store.add_mission('unknown',' ')

def test_transitions(tmp_path):
    store = Store(tmp_path / 'state.db')
    p = store.add_project('A','owner/a')
    m = store.add_mission(p,'Test')
    with pytest.raises(ValueError):
        store.transition(m,'pending','completed')
    store.transition(m,'pending','assigned')
    with pytest.raises(ValueError):
        store.transition(m,'pending','cancelled')
    store.transition(m,'assigned','running')
    assert store.missions(p)[0]['state'] == 'running'

def test_recovery(tmp_path):
    path = tmp_path / 'state.db'
    store = Store(path)
    p = store.add_project('A','owner/a')
    m = store.add_mission(p,'Test')
    store.transition(m,'pending','assigned')
    store = Store(path)
    assert store.recover_interrupted(workers_stopped=True) == 1
    assert store.recover_interrupted(workers_stopped=True) == 0
    assert store.missions(p)[0]['state'] == 'suspended'
    store.transition(m,'suspended','assigned')

def test_journal_and_recovery_guard(tmp_path):
    store = Store(tmp_path / 'state.db')
    p = store.add_project('A','owner/a')
    m = store.add_mission(p,'Test')
    store.transition(m,'pending','assigned')
    with pytest.raises(ValueError):
        store.recover_interrupted()
    with pytest.raises(ValueError):
        store.transition(m,'pending','cancelled')
    assert store.recover_interrupted(workers_stopped=True) == 1
    assert store.recover_interrupted(workers_stopped=True) == 0
    assert [(e['previous_state'], e['new_state'], e['reason']) for e in store.mission_events(m)] == [
        (None,'pending','created'), ('pending','assigned','transition'),
        ('assigned','suspended','interrupted')]

def test_legacy_migration(tmp_path):
    path = tmp_path / 'legacy.db'
    with sqlite3.connect(path) as db:
        db.execute('CREATE TABLE projects(id TEXT PRIMARY KEY, name TEXT NOT NULL, repository TEXT NOT NULL, branch TEXT NOT NULL)')
        db.execute("CREATE TABLE missions(id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id), title TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'pending')")
        db.execute("INSERT INTO projects VALUES('p','A','owner/a','developpement')")
        db.execute("INSERT INTO missions VALUES('m','p','Test','running')")
    store = Store(path)
    assert store.missions('p')[0]['state'] == 'running'
    assert Store(path).mission_events('m')[0]['reason'] == 'migration_baseline'
    assert len(store.mission_events('m')) == 1
    with sqlite3.connect(path) as db:
        assert db.execute('PRAGMA user_version').fetchone()[0] == 4

def test_future_schema_rejected(tmp_path):
    path = tmp_path / 'future.db'
    with sqlite3.connect(path) as db:
        db.execute('PRAGMA user_version=5')
    with pytest.raises(ValueError):
        Store(path)

def test_journal_failure_rolls_back(tmp_path):
    store = Store(tmp_path / 'state.db')
    p = store.add_project('A','owner/a')
    m = store.add_mission(p,'Test')
    with store.transaction() as db:
        db.execute("CREATE TRIGGER reject_event BEFORE INSERT ON mission_events BEGIN SELECT RAISE(ABORT,'test'); END")
    with pytest.raises(sqlite3.IntegrityError):
        store.transition(m,'pending','assigned')
    assert store.missions(p)[0]['state'] == 'pending'
    assert len(store.mission_events(m)) == 1

def framing_payload():
    payload = {field: [] for field in Store.FRAMING_FIELDS}
    payload['objective'] = 'Build a drone'
    payload['requirements'] = ['Preserve existing design']
    payload['missing_sources'] = ['Current game validation']
    return payload

def test_framing_persistence_and_isolation(tmp_path):
    path = tmp_path / 'state.db'
    store = Store(path)
    a = store.add_project('A','owner/a')
    b = store.add_project('B','owner/b')
    payload = framing_payload()
    key = store.add_framing(a, 'A drone companion', payload)
    reopened = Store(path)
    assert reopened.framings(a)[0]['id'] == key
    assert reopened.framings(a)[0]['payload'] == payload
    assert reopened.framings(b) == []
    assert reopened.missions(a) == []

def test_invalid_framing(tmp_path):
    store = Store(tmp_path / 'state.db')
    p = store.add_project('A','owner/a')
    payload = framing_payload()
    with pytest.raises(ValueError):
        store.add_framing(p, ' ', payload)
    with pytest.raises(ValueError):
        store.add_framing(p, 'Idea', {})
    payload['requirements'] = 'not a list'
    with pytest.raises(ValueError):
        store.add_framing(p, 'Idea', payload)
    assert store.framings(p) == []

def test_framing_unknown_project(tmp_path):
    store = Store(tmp_path / 'state.db')
    with pytest.raises(sqlite3.IntegrityError):
        store.add_framing('unknown', 'Idea', framing_payload())

def test_v1_to_v2_preserves_journal(tmp_path):
    path = tmp_path / 'state.db'
    store = Store(path)
    p = store.add_project('A','owner/a')
    m = store.add_mission(p,'Test')
    with store.transaction() as db:
        db.execute('DROP TABLE framing_revisions')
        db.execute('DROP TABLE framing_missions')
        db.execute('DROP TABLE framing_decisions')
        db.execute('DROP TABLE framings')
        db.execute('PRAGMA user_version=1')
    migrated = Store(path)
    assert migrated.missions(p)[0]['id'] == m
    assert len(migrated.mission_events(m)) == 1
    assert migrated.framings(p) == []

def test_approved_framing_creates_pending_once(tmp_path):
    store = Store(tmp_path / 'state.db')
    p = store.add_project('A','owner/a')
    payload = framing_payload()
    payload.update(missing_sources=[], acceptance=['Tests pass'], lots=['First','Second'])
    key = store.add_framing(p,'Idea',payload)
    with pytest.raises(ValueError):
        store.create_framing_missions(key)
    store.decide_framing(key,'approved','user','Reviewed')
    assert store.missions(p) == []
    ids = store.create_framing_missions(key)
    assert store.create_framing_missions(key) == ids
    assert [m['state'] for m in store.missions(p)] == ['pending','pending']
    assert [m['title'] for m in store.missions(p)] == ['First','Second']
    with pytest.raises(ValueError):
        store.decide_framing(key,'rejected','user','Changed')

def test_unresolved_framing_cannot_be_approved(tmp_path):
    store = Store(tmp_path / 'state.db')
    p = store.add_project('A','owner/a')
    key = store.add_framing(p,'Idea',framing_payload())
    with pytest.raises(ValueError):
        store.decide_framing(key,'approved','user','Reviewed')
    store.decide_framing(key,'correction','user','Missing evidence')
    with pytest.raises(ValueError):
        store.create_framing_missions(key)
    assert store.missions(p) == []

def test_v2_to_v3_preserves_drafts(tmp_path):
    path = tmp_path / 'state.db'
    store = Store(path)
    p = store.add_project('A','owner/a')
    key = store.add_framing(p,'Idea',framing_payload())
    with store.transaction() as db:
        db.execute('DROP TABLE framing_revisions')
        db.execute('DROP TABLE framing_missions')
        db.execute('DROP TABLE framing_decisions')
        db.execute('PRAGMA user_version=2')
    reopened = Store(path)
    assert reopened.framings(p)[0]['id'] == key
    with pytest.raises(ValueError):
        reopened.create_framing_missions(key)


def test_revision_history_and_missions(tmp_path):
    path = tmp_path / 'state.db'
    store = Store(path)
    p = store.add_project('A','owner/a')
    old = store.add_framing(p,'Idea',framing_payload())
    store.decide_framing(old,'correction','user','Missing evidence')
    payload = framing_payload()
    payload.update(missing_sources=[], acceptance=['Tests pass'], lots=['Verify design'])
    new = store.add_framing(p,'Idea',payload,parent_id=old)
    with pytest.raises(ValueError):
        store.add_framing(p,'Idea',payload,parent_id=old)
    with pytest.raises(ValueError):
        store.create_framing_missions(old)
    store.decide_framing(new,'approved','user','Reviewed')
    rows = Store(path).framings(p)
    assert rows[0]['decision'] == 'correction'
    assert rows[0]['reason'] == 'Missing evidence'
    assert rows[1]['parent_id'] == old
    assert rows[1]['decision'] == 'approved'
    assert len(store.create_framing_missions(new)) == 1

def test_revision_requires_same_project_and_correction(tmp_path):
    store = Store(tmp_path / 'state.db')
    a = store.add_project('A','owner/a')
    b = store.add_project('B','owner/b')
    old = store.add_framing(a,'Idea',framing_payload())
    with pytest.raises(ValueError):
        store.add_framing(a,'Idea',framing_payload(),parent_id=old)
    store.decide_framing(old,'correction','user','Review')
    with pytest.raises(ValueError):
        store.add_framing(b,'Idea',framing_payload(),parent_id=old)
    assert store.framings(b) == []

def test_v3_to_v4_preserves_decision(tmp_path):
    path = tmp_path / 'state.db'
    store = Store(path)
    p = store.add_project('A','owner/a')
    old = store.add_framing(p,'Idea',framing_payload())
    store.decide_framing(old,'correction','user','Review')
    with store.transaction() as db:
        db.execute('DROP TABLE framing_revisions')
        db.execute('PRAGMA user_version=3')
    reopened = Store(path)
    assert reopened.framings(p)[0]['decision'] == 'correction'
    reopened.add_framing(p,'Idea',framing_payload(),parent_id=old)


def test_approved_empty_lots_never_create_missions(tmp_path):
    path = tmp_path / 'state.db'
    store = Store(path)
    p = store.add_project('A', 'owner/a')
    payload = framing_payload()
    payload.update(missing_sources=[], acceptance=['Existing behavior verified'], lots=[])
    key = store.add_framing(p, 'Already satisfied', payload)
    with pytest.raises(ValueError):
        store.create_framing_missions(key)
    store.decide_framing(key, 'approved', 'user', 'No work needed')
    assert store.create_framing_missions(key) == []
    reopened = Store(path)
    assert reopened.create_framing_missions(key) == []
    assert reopened.missions(p) == []
