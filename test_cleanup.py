import os
from pathlib import Path

import pytest

import cleanup
from cleanup import CHECK, PROTECTED, REBUILD, Quarantine, scan
from test_orchestrator import sh

NO_REQUEST = lambda root: set()


@pytest.fixture
def root(tmp_path):
    root = tmp_path / 'projet'
    (root / 'pkg').mkdir(parents=True)
    sh(root, 'init', '-b', 'developpement')
    (root / 'pkg/a.py').write_text('x = 1\n', encoding='utf-8')
    (root / '.gitignore').write_text('__pycache__/\n.venv/\n.env\nsons/\n', encoding='utf-8')
    sh(root, 'add', '--', 'pkg/a.py', '.gitignore')
    sh(root, 'commit', '-m', 'base')
    for name, text in {'pkg/__pycache__/a.pyc': 'cache', '.venv/pyvenv.cfg': 'home', '.env': 'CLE=1',
                       'sons/unique.wav': 'données', 'notes.txt': 'à moi', 'outil/.git/HEAD': 'ref',
                       'nouveau.py': 'en cours'}.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding='utf-8')
    os.utime(root / 'notes.txt', (1_600_000_000, 1_600_000_000))
    return root


def by_name(items):
    return {i['name']: i for i in items}


def test_doubt_protects(root):
    items = by_name(scan(root, requests=NO_REQUEST))
    assert items['pkg/__pycache__']['category'] == REBUILD
    assert items['sons']['category'] == items['notes.txt']['category'] == CHECK
    assert all(items[n]['category'] == PROTECTED for n in ('.venv', '.env', 'outil', 'developpement', 'nouveau.py'))


def test_a_secret_protects_its_folder_but_not_everything_beside_it(root, tmp_path, monkeypatch):
    monkeypatch.setattr(cleanup, 'WORTHWHILE', 2)
    for name in ('map-1/a.bin', 'map-1/b.bin', 'acces/.env', 'moteur/pyvenv.cfg', 'jetons.pem'):
        path = root / 'sons' / name
        path.parent.mkdir(exist_ok=True)
        path.write_text('x', encoding='utf-8')
    items = by_name(scan(root, requests=NO_REQUEST))
    assert items['sons']['category'] == PROTECTED
    assert items['sons/map-1']['category'] == items['sons/unique.wav']['category'] == CHECK
    (root / 'sons/petit.txt').write_text('x', encoding='utf-8')
    items = by_name(scan(root, requests=NO_REQUEST))
    assert not {'sons/petit.txt', 'sons/acces', 'sons/moteur', 'sons/jetons.pem', '.venv/pyvenv.cfg'} & set(items)
    area = Quarantine(tmp_path / 'q')
    done, left = area.isolate(root, [items['sons/map-1'], {**items['sons/map-1'], 'name': 'sons/acces'},
                                     {**items['sons/map-1'], 'name': '.venv/pyvenv.cfg'}], requests=NO_REQUEST)
    assert len(done) == 1 and len(left) == 2 and (root / 'sons/acces/.env').exists()
    area.restore(done[0]['id'])
    assert (root / 'sons/map-1/b.bin').exists()


def test_quarantine_restores_identically_and_deletes_only_on_second_decision(root, tmp_path):
    area = Quarantine(tmp_path / 'q')
    items = by_name(scan(root, requests=NO_REQUEST))
    before = cleanup.measure(root / 'sons')
    done, left = area.isolate(root, [items['sons'], items['pkg/__pycache__']], requests=NO_REQUEST)
    assert len(done) == 2 and not left and not (root / 'sons').exists()
    area.restore(done[0]['id'])
    assert cleanup.measure(root / 'sons') == before
    assert (root / 'sons/unique.wav').read_text(encoding='utf-8') == 'données'
    held = area.held(root)
    assert [h['name'] for h in held] == ['pkg/__pycache__'] and Path(held[0]['stored']).exists()
    area.delete(held[0]['id'])
    assert not Path(held[0]['stored']).exists() and area.held() == []


def test_changed_protected_or_tracked_elements_are_left_alone(root, tmp_path):
    area, items = Quarantine(tmp_path / 'q'), by_name(scan(root, requests=NO_REQUEST))
    (root / 'notes.txt').write_text('modifié ensuite', encoding='utf-8')
    forged = {**items['notes.txt'], 'name': 'pkg/a.py'}
    outside = {**items['notes.txt'], 'name': '../ailleurs'}
    done, left = area.isolate(root, [items['notes.txt'], items['.venv'], forged, outside], requests=NO_REQUEST)
    assert not done and len(left) == 4
    assert (root / 'notes.txt').exists() and (root / '.venv').exists() and (root / 'pkg/a.py').exists()


def test_restore_never_replaces_a_new_element(root, tmp_path):
    area, items = Quarantine(tmp_path / 'q'), by_name(scan(root, requests=NO_REQUEST))
    done, _ = area.isolate(root, [items['notes.txt']], requests=NO_REQUEST)
    (root / 'notes.txt').write_text('nouveau', encoding='utf-8')
    with pytest.raises(ValueError):
        area.restore(done[0]['id'])
    assert (root / 'notes.txt').read_text(encoding='utf-8') == 'nouveau' and len(area.held()) == 1


def test_branches_need_proof_and_come_back(root, tmp_path):
    sh(root, 'branch', 'finie')
    sh(root, 'switch', '-c', 'ouverte')
    sh(root, 'commit', '--allow-empty', '-m', 'travail')
    sh(root, 'switch', 'developpement')
    items = by_name(scan(root, requests=NO_REQUEST))
    assert items['finie']['category'] == REBUILD and 'ouverte' not in items
    assert by_name(scan(root, requests=lambda r: None))['finie']['category'] == PROTECTED
    assert by_name(scan(root, requests=lambda r: {'finie'}))['finie']['category'] == PROTECTED
    area, sha = Quarantine(tmp_path / 'q'), sh(root, 'rev-parse', 'finie')
    done, left = area.isolate(root, [items['finie']], requests=NO_REQUEST)
    assert not left and 'finie' not in sh(root, 'branch')
    area.restore(done[0]['id'])
    assert sh(root, 'rev-parse', 'finie') == sha
    assert not sh(root, 'for-each-ref', cleanup.SAVED_REFS)


@pytest.mark.skipif(os.name != 'nt', reason='Windows')
def test_an_element_in_use_stays_in_place(root, tmp_path):
    area, items = Quarantine(tmp_path / 'q'), by_name(scan(root, requests=NO_REQUEST))
    with open(root / 'sons/unique.wav', encoding='utf-8'):
        done, left = area.isolate(root, [items['sons']], requests=NO_REQUEST)
    assert not done and 'programme' in left[0][1] and (root / 'sons/unique.wav').exists() and not area.held()


def test_quarantine_never_claims_more_than_it_did(root, tmp_path, monkeypatch):
    sh(root, 'branch', 'finie')
    area, items = Quarantine(tmp_path / 'q'), by_name(scan(root, requests=NO_REQUEST))
    done, _ = area.isolate(root, [items['sons']], requests=NO_REQUEST)
    # A deletion stopped halfway is not a deletion, and what remains is not a restoration.
    with monkeypatch.context() as patch:
        def halfway(path):
            (Path(path) / 'sons/unique.wav').unlink()
            raise PermissionError('ouvert')
        patch.setattr(cleanup, 'remove_tree', halfway)
        with pytest.raises(ValueError, match='incomplète'):
            area.delete(done[0]['id'])
    with pytest.raises(ValueError, match='incomplet'):
        area.restore(done[0]['id'])
    assert not (root / 'sons').exists() and len(area.held(root)) == 1
    area.delete(done[0]['id'])
    assert area.held() == []
    # A branch Git refuses to move stays where it is, with nothing left in quarantine.
    real = cleanup.git

    def refuse(where, *args):
        if args[:3] == ('update-ref', '-d', 'refs/heads/finie'):
            raise ValueError('verrouillée')
        return real(where, *args)
    monkeypatch.setattr(cleanup, 'git', refuse)
    done, left = area.isolate(root, [items['finie']], requests=NO_REQUEST)
    assert not done and left and area.held() == [] and not sh(root, 'for-each-ref', cleanup.SAVED_REFS)
    assert 'finie' in sh(root, 'branch')
