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
    assert store.recover_interrupted() == 1
    assert store.recover_interrupted() == 0
    assert store.missions(p)[0]['state'] == 'suspended'
    store.transition(m,'suspended','assigned')
