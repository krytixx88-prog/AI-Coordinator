import sqlite3

import pytest

from local_history import EpisodeStore, skill_report


def skill_candidates(path):
    return skill_report(path)["candidats"]


def test_recurrences(tmp_path):
    path = tmp_path / 'mémoire #1.sqlite'
    store = EpisodeStore(path)
    assert skill_report(path) == dict(episodes=0, candidats=[])
    add = store.record_validated_fix
    first = add('a', 'secret', '', 'solution', 'model')
    add('a', 'secret', '', 'solution', 'model')
    add('b', 'autre', '', 'solution', 'model')
    assert skill_report(path) == dict(episodes=3, candidats=[])
    add('b', 'secret', '', 'solution', 'second')
    assert skill_candidates(path) == [
        dict(episode=first, fichiers=2, variantes=1, action='tester_en_isolation')]
    add('c', 'secret', '', 'alternative', 'model')
    assert skill_candidates(path) == [
        dict(episode=first, fichiers=3, variantes=2, action='comparer')]


@pytest.mark.parametrize('error,fix', [('x' * 501, 'a'), ('x', 'a' * 2001)])
def test_truncated(tmp_path, error, fix):
    path = tmp_path / 'episodes.sqlite'
    store = EpisodeStore(path)
    for name in ('a', 'b'):
        store.record_validated_fix(name, error, '', fix, 'm')
        store.record_validated_fix(name, 'vide', '', ' ', 'm')
    before = path.read_bytes()
    assert [r['action'] for r in skill_candidates(path)] == ['verifier_source']
    assert path.read_bytes() == before


def test_the_store_leaves_no_connection_to_the_garbage_collector(tmp_path):
    import gc
    path = tmp_path / 'episodes.sqlite'
    gc.disable()        # a collection at the wrong moment made test_truncated fail, only in one process
    try:
        store = EpisodeStore(path)
        store.record_validated_fix('a', 'erreur', '', 'solution', 'm')
        assert store.recall_similar_fixes('erreur')
        assert [p.name for p in tmp_path.iterdir()] == [path.name]      # closed: no « -wal » left open
    finally:
        gc.enable()


def test_missing(tmp_path):
    path = tmp_path / 'absent'
    with pytest.raises(sqlite3.OperationalError):
        skill_candidates(path)
    assert not path.exists()


def test_cli(tmp_path, monkeypatch, capsys):
    import json
    import sys
    import local_history

    monkeypatch.setattr(local_history, 'folder', lambda project: tmp_path)
    monkeypatch.setattr(sys, 'argv', ['diagnostic', str(tmp_path)])
    with pytest.raises(SystemExit) as exc:
        local_history._diagnostic()
    assert exc.value.code == 1
    path = tmp_path / 'episodes.sqlite'
    assert not path.exists()
    EpisodeStore(path)
    local_history._diagnostic()
    assert json.loads(capsys.readouterr().out) == dict(episodes=0, candidats=[])
    monkeypatch.setattr(local_history, 'folder', lambda project: tmp_path / 'bad')
    path = tmp_path / 'bad' / 'episodes.sqlite'
    path.parent.mkdir()
    path.write_bytes(b'broken')
    with pytest.raises(SystemExit) as exc:
        local_history._diagnostic()
    assert exc.value.code == 1


@pytest.mark.parametrize('operator', ['AND', 'NOT'])
def test_une_demande_libre_avec_operateur_fts_reste_une_recherche_litterale(tmp_path, operator):
    store = EpisodeStore(tmp_path / 'episodes.sqlite')
    store.record_validated_fix('calc.py', 'division', '', 'solution', 'model')
    assert store.recall_similar_fixes(f'corriger {operator} division')[0]['target_relpath'] == 'calc.py'


def test_le_rappel_accepte_les_termes_francais_accentues_et_les_mots_repetes(tmp_path):
    store = EpisodeStore(tmp_path / 'episodes.sqlite')
    store.record_validated_fix('auth.py', 's\u00e9curit\u00e9', '', 'solution', 'model')
    assert store.recall_similar_fixes('s\u00e9curit\u00e9')[0]['target_relpath'] == 'auth.py'
    assert store.recall_similar_fixes('corriger ' * 14 + 's\u00e9curit\u00e9')[0]['target_relpath'] == 'auth.py'
