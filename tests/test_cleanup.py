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


@pytest.fixture
def operation_root(tmp_path, monkeypatch):
    if os.name != 'nt':
        pytest.skip('Quarantaine opérationnelle limitée à Windows')
    fake_home = tmp_path / 'profils' / 'fictif'
    fake_home.mkdir(parents=True)
    monkeypatch.setenv('USERPROFILE', str(fake_home))
    monkeypatch.setenv('HOME', str(fake_home))
    monkeypatch.setenv('APPDATA', str(fake_home / 'AppData' / 'Roaming'))
    monkeypatch.setenv('LOCALAPPDATA', str(fake_home / 'AppData' / 'Local'))
    root = tmp_path / 'operation'
    root.mkdir()
    return root


def _old_cache(root, name='module', *, recent=False):
    import py_compile
    import time
    source = root / (name + '.py')
    source.write_text('valeur = 123\n', encoding='utf-8')
    compiled = Path(py_compile.compile(str(source), doraise=True,
                                       invalidation_mode=py_compile.PycInvalidationMode.TIMESTAMP))
    if not recent:
        stamp = time.time() - (cleanup.RECENT_DAYS + 1) * 86400
        os.utime(compiled, (stamp, stamp))
    return source, compiled


def test_operation_non_git_reversible_real_cache_only(operation_root, tmp_path):
    import hashlib
    root = operation_root
    source, cache = _old_cache(root)
    _old_cache(root, 'recent', recent=True)
    absent, orphan = _old_cache(root, 'orphan')
    absent.unlink()
    other, forged = _old_cache(root, 'forged')
    payload = forged.read_bytes()
    stamp = forged.stat().st_mtime_ns
    forged.write_bytes(payload[:16] + b'x' * (len(payload) - 16))
    os.utime(forged, ns=(stamp, stamp))
    (root / 'photos.txt').write_text('unique', encoding='utf-8')
    (root / '__pycache__' / 'unique.tmp').write_text('unique', encoding='utf-8')
    digest = hashlib.sha256(cache.read_bytes()).hexdigest()
    with pytest.raises(ValueError, match='Git'):
        scan(root)
    _, chain = cleanup._operation_root(root)
    assert cleanup._local_candidate(root, chain, cache.relative_to(root).as_posix())['fingerprint'] == digest
    items = scan(root, operation=True, requests=lambda _: pytest.fail('Aucune requête Git'))
    assert [i['name'] for i in items] == [cache.relative_to(root).as_posix()]
    assert items[0]['fingerprint'] == digest
    area = Quarantine(tmp_path / 'q')
    with pytest.raises(ValueError, match='Accord'):
        area.isolate(root, items)
    assert cache.exists() and not area.held()
    done, left = area.isolate(root, items, operation=True)
    assert len(done) == 1 and not left and not cache.exists()
    stored = Path(done[0]['stored'])
    assert stored.is_relative_to(tmp_path / 'q') and hashlib.sha256(stored.read_bytes()).hexdigest() == digest
    assert source.exists() and orphan.exists() and forged.exists() and (root / 'photos.txt').exists()
    # Even converting the folder to Git never changes the irreversible-action policy of the record.
    sh(root, 'init', '-b', 'developpement')
    with pytest.raises(ValueError, match='Suppression définitive interdite'):
        area.delete(done[0]['id'])
    cache.write_bytes(b'ne pas ecraser')
    with pytest.raises(ValueError, match='déjà présent'):
        area.restore(done[0]['id'])
    assert cache.read_bytes() == b'ne pas ecraser' and stored.exists()
    cache.unlink()
    area.restore(done[0]['id'])
    assert hashlib.sha256(cache.read_bytes()).hexdigest() == digest and not area.held()


def test_operation_non_git_hardlink_reparse_and_changed_cache(operation_root, tmp_path):
    root = operation_root
    source, cache = _old_cache(root)
    original = scan(root, operation=True)
    assert len(original) == 1
    alias = tmp_path / 'alias.pyc'
    os.link(cache, alias)
    assert not scan(root, operation=True)
    area = Quarantine(tmp_path / 'q')
    done, left = area.isolate(root, original, operation=True)
    assert not done and left and cache.exists() and alias.exists()
    alias.unlink()
    source_alias = tmp_path / 'source.py'
    os.link(source, source_alias)
    assert not scan(root, operation=True)
    source_alias.unlink()
    # Same size and timestamp but different content is still refused.
    old = cache.read_bytes(); stamp = cache.stat().st_mtime_ns
    cache.write_bytes(old[:-1] + bytes([old[-1] ^ 1])); os.utime(cache, ns=(stamp, stamp))
    assert not scan(root, operation=True)
    done, left = area.isolate(root, original, operation=True)
    assert not done and left and cache.exists()
    import subprocess
    link = tmp_path / 'alias-reparse'
    result = subprocess.run(['cmd.exe', '/d', '/c', 'mklink', '/J', str(link), str(root)], capture_output=True)
    assert result.returncode == 0
    try:
        with pytest.raises(ValueError, match='non ordinaire|redirigé'):
            scan(link, operation=True)
    finally:
        link.rmdir()  # removes the junction itself; never recurse


def test_operation_root_replacement_git_markers_and_sensitive_scope(operation_root, tmp_path):
    root = operation_root
    source, cache = _old_cache(root)
    original = scan(root, operation=True)
    assert len(original) == 1
    previous = tmp_path / 'previous';root.rename(previous);root.mkdir();_old_cache(root)
    area = Quarantine(tmp_path / 'q')
    done, left = area.isolate(root, original, operation=True)
    assert not done and left
    assert (previous / '__pycache__' / cache.name).exists() and (root / '__pycache__' / cache.name).exists()
    sh(root, 'init', '-b', 'developpement')
    with pytest.raises(ValueError, match='commit'):
        scan(root, operation=True)
    # A bad .git file in an ancestor also blocks, never a fallback to non-Git.
    parent = tmp_path / 'damaged'; parent.mkdir(); (parent / '.git').write_text('invalid', encoding='utf8')
    child = parent / 'operation'; child.mkdir();_old_cache(child)
    with pytest.raises(ValueError, match='Git'):
        scan(child, operation=True)
    secure = Path.home() / 'AppData' / 'cache'; secure.mkdir(parents=True);_old_cache(secure)
    for unsafe in (Path.home(), Path.home().parent, Path(root.anchor), secure):
        with pytest.raises(ValueError):
            scan(unsafe, operation=True)


def test_operation_git_projects_keep_original_protections(root):
    expected = scan(root, requests=NO_REQUEST)
    actual = scan(root, requests=NO_REQUEST, operation=True)
    assert actual == expected and not any(i.get('mode') == cleanup.LOCAL_CACHE for i in actual)
    nested = root / 'pkg'
    nested_items = scan(nested, requests=NO_REQUEST, operation=True)
    assert not any(i.get('mode') == cleanup.LOCAL_CACHE for i in nested_items)



def test_operation_non_git_inventory_bounds_and_restore_parent_identity(operation_root, tmp_path, monkeypatch):
    root = operation_root
    source, cache = _old_cache(root)
    child = root / 'not_scanned'; child.mkdir();_old_cache(child)
    items = scan(root, operation=True)
    assert [i['name'] for i in items] == [cache.relative_to(root).as_posix()]
    with monkeypatch.context() as limit:
        limit.setattr(cleanup, 'LOCAL_LIMIT', 0)
        assert not scan(root, operation=True)
    with monkeypatch.context() as limit:
        limit.setattr(cleanup, 'LOCAL_MAX_BYTES', 16)
        assert not scan(root, operation=True)
    with monkeypatch.context() as limit:
        limit.setattr(cleanup, 'LOCAL_TOTAL_BYTES', 16)
        assert not scan(root, operation=True)
    with pytest.raises(ValueError, match='hors du dossier'):
        Quarantine(root / 'zone-privee').isolate(root, items, operation=True)
    area = Quarantine(tmp_path / 'q')
    done, left = area.isolate(root, items, operation=True)
    assert len(done) == 1 and not left
    stored = Path(done[0]['stored'])
    previous = root / 'cache-ancien'; cache.parent.rename(previous); cache.parent.mkdir()
    with pytest.raises(ValueError, match='Dossier modifié'):
        area.restore(done[0]['id'])
    assert stored.exists() and not cache.exists()
    cache.parent.rmdir();previous.rename(cache.parent)
    area.restore(done[0]['id'])
    assert cache.exists() and not area.held()



def test_operation_non_git_tampered_registry_after_restore_retains_proof(operation_root, tmp_path, monkeypatch):
    root = operation_root
    source, cache = _old_cache(root)
    before = cache.read_bytes()
    area = Quarantine(tmp_path / 'q')
    done, left = area.isolate(root, scan(root, operation=True), operation=True)
    assert len(done) == 1 and not left
    record = done[0]
    path = area._records() / (record['id'] + '.json')
    real_rename = os.rename
    changed = '{"fixture":"registre changé après déplacement"}'
    def move_then_change(source, target):
        real_rename(source, target)
        path.write_text(changed, encoding='utf-8')
    monkeypatch.setattr(cleanup.os, 'rename', move_then_change)
    with pytest.raises(ValueError, match='preuve conservée'):
        area.restore(record['id'])
    assert cache.read_bytes() == before and path.read_text(encoding='utf-8') == changed
    assert Path(record['stored']).parent.exists()
    # Invalid IDs do not even read the registry; no path outside its scope can be selected.
    monkeypatch.setattr(area, 'held', lambda *_: pytest.fail('registre ne doit pas être lu'))
    with pytest.raises(ValueError, match='Identifiant'):
        area.restore('../ailleurs')


def test_operation_refuses_hidden_profile_folder(operation_root):
    hidden = Path.home() / '.config' / 'raison'; hidden.mkdir(parents=True)
    _old_cache(hidden)
    with pytest.raises(ValueError, match='caché'):
        scan(hidden, operation=True)
