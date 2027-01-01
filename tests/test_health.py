import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

import health
from cleanup import measure
from health import ADVICE, CRITICAL, FINE, NONE, PARTIAL, STALE, UNKNOWN, report, summary
from test_orchestrator import sh

NOISE = bytes(range(256)) * 40
# Ce témoin représente une mesure connue et rattachée à une révision, pas une réussite sans identité.
KNOWN = {'structure': {'empty': False, 'incoherences': (), 'changes': 0}, 'suivi': True,
         'checks': {'commit': 'a' * 40, 'measure': {'commit': 'a' * 40, 'results': [
             {'command': 'pytest', 'status': 'passed', 'code': 0}]}, 'current': True}}


def write(root, files):
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_bytes(text if isinstance(text, bytes) else text.encode())


@pytest.fixture
def root(tmp_path):
    root = tmp_path / 'projet'
    write(root, {'app.py': 'import outil\n', 'outil.py': 'x = 1\n', 'README.md': '# Projet\nVoir [le plan](docs/plan.md#étape-1) et `app.py`.\n',
                 'docs/plan.md': '# Plan\n## Étape 1\n', '.gitignore': '__pycache__/\nbuild/\nlivrables/\n.env\n'})
    sh(root, 'init', '-b', 'main')
    sh(root, 'add', '--', 'app.py', 'outil.py', 'README.md', 'docs/plan.md', '.gitignore')
    sh(root, 'commit', '-m', 'base')
    return root


def row(found, subject):
    return next(r for r in found['constats'] if r['sujet'] == subject)


def test_a_sound_project_is_fine_and_nothing_is_written(root):
    before = measure(root)
    found = report(root)
    assert measure(root) == before      # Git's own files included
    assert found['complet'] and {r['sujet']: r['etat'] for r in found['constats']} == {
        'Stockage': FINE, 'Documentation': FINE, 'Fichiers': FINE, 'Git': FINE}
    json.dumps(found)
    assert summary(found, root, KNOWN)[:2] == ('conforme sur les contrôles effectués', 'ok')


def test_each_file_counts_once_and_deliverables_are_kept(root):
    write(root, {'docs/__pycache__/a.pyc': NOISE, 'docs/__pycache__/b.pyc': NOISE, 'build/x/Analysis-00.toc': 'x', 'build/x/gros.bin': NOISE * 600,
                 'livrables/outil-1.2.0.zip': NOISE * 10, 'livrables/essai.dat': NOISE * 20, 'livrables/copie.dat': NOISE * 20})
    write(root, {'README.md': '# Projet\nVersion livrée : 1.2.0.\n'})
    sh(root, 'commit', '-am', 'version')
    found = report(root)
    by, gains = {e['nom']: e for e in found['éléments']}, found['gains']
    assert by['build']['avis'] == by['docs/__pycache__']['avis'] == 'reproductible'
    assert by['livrables/outil-1.2.0.zip']['cité par'] == ['README.md'] and not by['livrables/essai.dat']['cité par']
    assert gains['nettoyage sans risque'] == sum(e['gain'] for e in by.values() if e['avis'] == 'reproductible')
    assert gains['doublons locaux en plus'] == 0        # identical copies are already in the elements above
    local = [v for k, v in gains.items() if k in ('nettoyage sans risque', 'à confirmer, usage inconnu', 'nommés dans les documents, à garder')]
    assert sum(local) <= found['total']['occupe']
    assert row(found, 'Stockage')['etat'] == ADVICE and row(found, 'Stockage')['action'] == 'nettoyage local'


def test_duplicates_need_the_same_content(root):
    write(root, {'a/un.txt': NOISE, 'b/deux.txt': NOISE, 'b/autre.txt': NOISE[:-1] + b'x', 'b/petit.txt': 'x', 'a/petit.txt': 'x'})
    sh(root, 'add', '--', 'a', 'b')
    sh(root, 'commit', '-m', 'copies')
    found = report(root)
    assert [g['noms'] for g in found['doublons']] == [['a/un.txt', 'b/deux.txt']] and found['doublons'][0]['suivis'] == 2
    assert found['gains']['doublons locaux en plus'] == 0      # tracked files are changed by a mission, never here
    assert 'a/un.txt = b/deux.txt' in row(found, 'Fichiers')['preuves']


def test_two_names_of_one_content_free_nothing(root):
    write(root, {'livrables/a.bin': NOISE * 5})
    alone = report(root)
    os.link(root / 'livrables/a.bin', root / 'livrables/b.bin')
    both = report(root)
    # The disk holds it once, each name alone frees nothing, the two together free it once.
    assert both['total']['occupe'] == alone['total']['occupe'] and both['zones'][health.OTHER]['fichiers'] == 2
    assert not both['doublons'] and [e['gain'] for e in both['éléments'] if e['nom'].startswith('livrables/')] in ([0, 0], [])
    assert both['gains']['à confirmer, usage inconnu'] == alone['gains']['à confirmer, usage inconnu'] > 0
    (root / 'pkg').mkdir()
    os.link(root / 'livrables/a.bin', root / 'app.bin')
    sh(root, 'add', '--', 'app.bin')
    assert report(root)['gains']['à confirmer, usage inconnu'] == 0      # a third name keeps it


def test_secrets_are_never_opened(root, monkeypatch):
    write(root, {'.env': b'CLE=1\n' * 400, 'copie/.env.local': b'CLE=1\n' * 400})
    opened, real = [], open
    monkeypatch.setattr('builtins.open', lambda p, *a, **k: (opened.append(str(p)), real(p, *a, **k))[1])
    found = report(root)
    assert not [p for p in opened if '.env' in p] and found['limites']['fichiers sensibles non ouverts'] == 2
    assert not found['doublons'] and not [e for e in found['éléments'] if '.env' in e['nom'] and e['avis'] != 'protégé']


@pytest.mark.skipif(os.name != 'nt', reason='Windows')
def test_links_are_counted_not_followed(root, tmp_path):
    import _winapi

    write(tmp_path / 'ailleurs', {'enorme.bin': NOISE * 50})
    _winapi.CreateJunction(str(tmp_path / 'ailleurs'), str(root / 'lien'))
    found = report(root)
    assert found['limites']['liens non suivis'] == ['lien'] and found['total']['taille'] < 60_000
    assert not [f for f in found['gros fichiers'] if 'enorme' in f['name']]


@pytest.mark.skipif(os.name != 'nt', reason='Windows')
def test_a_locked_file_is_said_and_never_called_fine(root):
    import _winapi

    write(root, {'livrables/a.bin': NOISE, 'livrables/b.bin': NOISE})
    held = _winapi.CreateFile(str(root / 'livrables/a.bin'), 0x80000000, 0, 0, 3, 0, 0)
    try:
        found = report(root)
    finally:
        _winapi.CloseHandle(held)
    assert not found['complet'] and 'livrables/a.bin' in found['limites']['illisibles'][0]
    assert not found['doublons'] and row(found, 'Stockage')['etat'] == PARTIAL and 'non vérifiée' in summary(found, None, KNOWN)[0]


def test_time_or_stop_leaves_the_unknown_unknown(root):
    write(root, {'pkg/__pycache__/a.pyc': NOISE * 600})
    stop = threading.Event()
    stop.set()
    for found in (report(root, stop=stop), report(root, seconds=1e-6)):
        assert not found['complet'] and found['gains']['nettoyage sans risque'] is None and found['gains']['doublons locaux en plus'] is None
        assert {r['etat'] for r in found['constats']} == {UNKNOWN}
        assert summary(found, None, KNOWN)[:2] == ('en partie non vérifiée', 'info')


def test_a_git_command_that_hangs_does_not_take_the_time_of_the_others(root, monkeypatch):
    real, sleeper = subprocess.Popen, [sys.executable, '-c', 'import sys; sys.stdin.read(); import time; time.sleep(30)']
    monkeypatch.setattr(health, 'GIT_S', .5)
    monkeypatch.setattr(health.subprocess, 'Popen', lambda args, **k: real(sleeper if 'pack-objects' in args else args, **k))
    began = time.monotonic()
    found = report(root)
    assert time.monotonic() - began < 20 and found['dépôt']['regroupement'] is None and found['gains']['entretien Git'] is None
    assert row(found, 'Fichiers')['etat'] == FINE and row(found, 'Git')['etat'] == PARTIAL and any('trop long' in m for m in found['limites']['messages'])


def test_documents_prove_broken_links_and_only_suspect_the_rest(root):
    write(root, {'README.md': '# Projet\n[a](docs/absent.md) [b](docs/plan.md#rien) [c](docs/plan.md#étape-1) [d](https://x.fr/y) [e](../dehors.md)\n'
                              '```\n[f](docs/exemple.md)\n```\n`[g](docs/code.md)` puis `docs/parti.py` et `ailleurs/x.py`\n'})
    papers = report(root, deep=False)['documents']
    assert [(l, why) for _, l, why in papers['liens cassés']] == [('docs/absent.md', 'fichier absent'), ('docs/plan.md#rien', 'titre absent')]
    assert [l for _, l, _ in papers['à vérifier']] == ['../dehors.md', 'docs/parti.py']


def test_a_file_nobody_names_is_a_suspicion(root):
    write(root, {'seul.py': 'y = 2\n', 'essaye.py': 'z = 3\n', 'test_essaye.py': 'import essaye\n', 'lance.py': "if __name__ == '__main__':\n    pass\n"})
    sh(root, 'add', '--', 'seul.py', 'essaye.py', 'test_essaye.py', 'lance.py')
    sh(root, 'commit', '-m', 'fichiers')
    found = report(root)
    assert found['obsolètes'] == {'jamais nommés': ['seul.py'], 'nommés par leurs seuls tests': ['essaye.py'], 'non jugés': 0}
    assert row(found, 'Fichiers')['confiance'] == health.SUSPECTED and '(à confirmer)' in next(text for name, _, text in summary(found)[2] if name == 'Fichiers')


def test_a_project_without_git_is_not_blamed(tmp_path):
    root = tmp_path / 'atelier'
    write(root, {'Plan.SLDPRT': NOISE, 'Suivi.xlsm': NOISE * 2, 'outils/__pycache__/a.pyc': NOISE * 600})
    found = report(root)
    assert row(found, 'Git')['etat'] == row(found, 'Documentation')['etat'] == NONE
    assert found['dépôt'] is None and [e['nom'] for e in found['éléments']] == ['outils/__pycache__']
    assert found['zones'][health.TRACKED]['fichiers'] == 2 and summary(found)[1] == 'manque'


def test_git_faults(root):
    write(root, {'.env': 'CLE=1\n', '.env.example': 'CLE=\n'})
    sh(root, 'add', '-f', '--', '.env', '.env.example')
    sh(root, 'commit', '-m', 'secret')
    care = row(report(root, deep=False), 'Git')
    assert care['etat'] == ADVICE and care['preuves'] == ['.env : nom de fichier secret, suivi par Git']
    sh(root, 'switch', '-c', 'autre')
    (root / 'app.py').write_text('a\n', encoding='utf-8')
    sh(root, 'commit', '-am', 'a')
    sh(root, 'switch', 'main')
    (root / 'app.py').write_text('b\n', encoding='utf-8')
    sh(root, 'commit', '-am', 'b')
    subprocess.run(['git', '-C', str(root), 'merge', 'autre'], capture_output=True)
    assert row(report(root, deep=False), 'Git')['etat'] == CRITICAL


def test_a_damaged_history_is_critical(root):
    blob = sh(root, 'rev-parse', 'HEAD:docs')
    path = root / '.git/objects' / blob[:2] / blob[2:]
    path.chmod(0o666)
    path.unlink()
    assert row(report(root), 'Git')['etat'] == CRITICAL


def test_the_gain_of_repacking_is_the_real_one(root, tmp_path):
    for i in range(25):
        (root / 'app.py').write_text('import outil\n' + '\n'.join(f'ligne {n} {i}' for n in range(400)), encoding='utf-8')
        sh(root, 'commit', '-am', f'v{i}')
    told, before = report(root)['dépôt']['regroupement'], report(root, deep=False)['zones'][health.GIT]['occupe']
    copy = tmp_path / 'copie'
    shutil.copytree(root, copy)
    sh(copy, 'gc', '--no-prune', '-q')
    real = before - report(copy, deep=False)['zones'][health.GIT]['occupe']
    assert told["gain"] > 30_000 and abs(real - told['gain']) < max(.15 * real, 40_000)
    assert len(list((root / '.git/objects').glob("??/*"))) > 50       # the project itself was not repacked


def test_compression_is_measured_not_assumed(root):
    write(root, {'livrables/bruit.dat': os.urandom(6_000_000), 'livrables/texte.dat': b'une ligne de journal\n' * 300_000})
    found = report(root)
    left = {e['nom']: e['reste après compression'] for e in found['éléments'] if 'reste après compression' in e}
    assert left['livrables/bruit.dat'] == 1.0 and left['livrables/texte.dat'] < .1
    assert 5_000_000 < found['gains']['compression sur ce disque'] <= 6_300_000


def test_a_report_grows_old(root):
    found = report(root, deep=False)
    assert not health.stale(found, root) and 'jours' in health.stale(found, root, found['le'] + 9 * 86400)
    write(root, {'nouveau.py': 'x\n'})
    assert health.stale(found, root)
    note, tone, rows = summary(found, root, KNOWN)
    assert note.startswith('périmée') and tone == 'manque'
    assert all(text.startswith('Périmé. État relevé : ') for name, _, text in rows if name in ('Documentation', 'Git'))


def test_a_project_starts_no_program_when_examined(root, tmp_path):
    trace = tmp_path / 'lance'
    sh(root, 'config', 'core.fsmonitor', f'"{sys.executable}" -c "open(r\'{trace}\',\'w\')"')
    assert report(root)['constats'] and not trace.exists()


def test_the_report_is_never_written_in_the_project(root):
    with pytest.raises(SystemExit):
        health.main([str(root), '--json', str(root / 'rapport.json')])
    assert not (root / 'rapport.json').exists()


def test_a_large_unknown_part_is_never_called_fine(root):
    write(root, {'livrables/a.wav': NOISE * 6000, 'livrables/b.wav': NOISE * 6000})
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(health, 'WORTHWHILE', 1_000_000)
        found = report(root)
    storage = row(found, 'Stockage')
    size = len(NOISE) * 6000
    assert found['gains']['dont copies vérifiées'] == pytest.approx(size, rel=.01) and 'copies identiques' in storage['texte']
    assert any('livrables/a.wav = livrables/b.wav' in p for p in storage['preuves'])
    assert storage['etat'] == (ADVICE if 2 * size >= 100_000_000 else FINE)


def test_the_quick_look_opens_only_documents(root, monkeypatch):
    opened = []
    real = Path.read_text
    monkeypatch.setattr(Path, 'read_text', lambda p, *a, **k: (opened.append(p.name), real(p, *a, **k))[1])
    found = report(root, deep=False)
    assert sorted(opened) == ['README.md', 'plan.md'] and found['gains']['doublons locaux en plus'] is None
    assert {r['sujet']: r['etat'] for r in found['constats']} == {'Stockage': PARTIAL, 'Documentation': FINE, 'Fichiers': UNKNOWN, 'Git': PARTIAL}
    assert not found['complet'] and summary(found, root, KNOWN)[:2] == ('en partie non vérifiée', 'info')


def test_a_stop_is_obeyed_inside_a_very_large_file(tmp_path):
    for name in 'ab':
        with open(tmp_path / name, 'wb') as f:
            if os.name == 'nt':
                # Same file length and real reads. Python's truncate writes every zero, even in a sparse file:
                # Windows then examines three fresh GB when the file is opened (3.2 s), which no reader can cut short.
                import ctypes
                import msvcrt
                handle = ctypes.c_void_p(msvcrt.get_osfhandle(f.fileno()))
                returned = ctypes.c_ulong()
                ctypes.WinDLL('kernel32').DeviceIoControl(
                    handle, 0x900C4, None, 0, None, 0, ctypes.byref(returned), None)  # FSCTL_SET_SPARSE
            f.seek(3_000_000_000 - 1)
            f.write(b'\0')
        assert (tmp_path / name).stat().st_size == 3_000_000_000
    files = [{'name': n, 'size': 3_000_000_000, 'taken': 0, 'links': 1, 'id': None, 'mtime': 0, 'area': health.OTHER} for n in 'ab']
    stop, asked, note = threading.Event(), [], {'limites': [], 'illisibles': [], 'secrets': 0, 'octets lus': 0}
    threading.Timer(.3, lambda: (asked.append(time.monotonic()), stop.set())).start()
    assert health.twins(tmp_path, files, health.Budget(60, stop), note) == [] and note['limites']
    assert time.monotonic() - asked[0] < 1


def test_a_stop_does_not_wait_for_the_cleanup_reading(root, monkeypatch):
    stop, asked = threading.Event(), []
    monkeypatch.setattr(health, 'scan', lambda *a, **k: (asked.append(time.monotonic()), stop.set(), time.sleep(4)))
    found = report(root, stop=stop)
    # From the stop itself: Git, started before it, takes seconds on a busy PC and is another matter.
    assert time.monotonic() - asked[0] < 1 and row(found, 'Stockage')['etat'] == UNKNOWN


@pytest.mark.parametrize('slow', ['fsck', 'status', 'ls-files'])
def test_a_slow_git_is_never_called_damaged(root, monkeypatch, slow):
    real = subprocess.Popen
    monkeypatch.setattr(health, 'GIT_S', 3)
    monkeypatch.setattr(health.subprocess, 'Popen', lambda args, **k: real([sys.executable, '-c', 'import time; time.sleep(30)'] if slow in args else args, **k))
    states = {r['sujet']: r['etat'] for r in report(root)['constats']}
    assert states['Git'] == (UNKNOWN if slow == 'status' else PARTIAL)
    if slow == 'ls-files':      # what is tracked is unknown: nothing may be said about unused or cleanable files
        assert states['Stockage'] == states['Fichiers'] == UNKNOWN


def test_a_change_deep_in_the_folders_is_seen_without_watching(root):
    write(root, {'livrables/a/b/c.txt': 'x', 'docs/__pycache__/m.pyc': 'x'})
    found = report(root)
    whole = lambda: health.stale(found, root, whole=True)
    subprocess.run(['git', '-C', str(root), 'status'], capture_output=True)       # rewrites Git's index, changes nothing
    write(root, {'docs/__pycache__/n.pyc': 'x', '.pytest_cache/v': 'x'})
    assert not whole()
    for change in (lambda: write(root, {'livrables/a/b/d.txt': 'y'}), lambda: write(root, {'docs/plan.md': '# Autre\n'})):
        change()
        assert whole() == 'des fichiers ont changé depuis'
        found = report(root, deep=False)
        assert not whole()
    (root / 'livrables/a/b/d.txt').unlink()
    assert whole()
    stop = threading.Event()
    stop.set()
    assert health.stale(found, root, whole=True, stop=stop) == 'changements impossibles à vérifier'


def test_an_unread_document_is_not_fine(root):
    (root / 'docs/plan.md').write_text('x' * (health.TEXT_FILE + 1), encoding='utf-8')
    papers = row(report(root, deep=False), 'Documentation')
    assert papers['etat'] == PARTIAL and papers['non vérifié'] == ['1 document non lu']


def test_structure_and_quality_come_from_the_application(tmp_path, root):
    """The real service gives what is shown; nothing is measured again here."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
    from ai_coordinator_gui.services.coordination import CoordinationService

    from coordinator import Store
    (tmp_path / 'donnees').mkdir()
    store = Store(tmp_path / 'donnees/coordinator.db')
    service, found = CoordinationService(store, tmp_path / 'donnees'), report(root)
    project = store.add_project("P", str(root))
    known = lambda: {'structure': service.workspace(project, str(root))['structure'], 'checks': service.checks(project, str(root)), 'suivi': False}
    states = {r['sujet']: r['etat'] for r in health.carried(known(), found)}
    assert states == {'Structure': UNKNOWN, 'Qualité': UNKNOWN}
    commit = service.version(str(root))[0]
    service.save_checks(project, 'pytest')
    for status, version, state in (('passed', commit, FINE), ('failed', commit, CRITICAL), ('passed', '0' * 40, STALE)):
        service._save('mesures.json', project, {'commit': version, 'root': service._measurement_root(str(root)), 'at': 0, 'results': [{'command': 'pytest', 'argv': ['pytest'], 'status': status, 'duration_s': 1, 'output': ''}]})
        assert {r['sujet']: r['etat'] for r in health.carried(known(), found)}['Qualité'] == state
    tree = {'empty': False, 'incoherences': ({'detail': '« docs/parti.py » cité mais absent du dépôt'},), 'changes': 2}
    found['documents']['à vérifier'] = [('README.md', 'docs/parti.py', 'fichier cité, absent du projet')]
    gaps = health.carried({'structure': tree}, found)[0]
    assert gaps['etat'] == ADVICE and 'dont 1 aussi dans Documentation' in gaps['texte'] and '2 documents changés' in gaps['texte']
    assert health.carried({'structure': {**tree, 'incoherences': ()}, 'suivi': True}, found)[0]['etat'] == STALE
    assert health.carried({'structure': {**tree, 'incoherences': (), 'changes': 0}}, found)[0]['etat'] == PARTIAL


def test_an_ordinary_word_does_not_name_a_folder(root):
    write(root, {'livrables/kotlin/a.dat': NOISE, 'livrables/kotlin/b.dat': NOISE[1:], 'livrables/autre.dat': NOISE[2:]})
    (root / 'docs/plan.md').write_text('Écrit en kotlin.\n', encoding='utf-8')
    cited = lambda: next(e['cité par'] for e in report(root)['éléments'] if e['nom'] == 'livrables/kotlin')
    assert cited() == []
    (root / 'docs/plan.md').write_text('Voir `livrables\\\\kotlin`.\n', encoding='utf-8')
    assert cited() == ['docs/plan.md']


def test_a_language_used_by_symbols_is_not_suspected(root):
    write(root, {'app/Panier.kt': 'class Liste\n', 'app/Main.kt': 'val a = Liste()\n'})
    sh(root, 'add', '--', 'app')
    found = report(root)
    assert found['obsolètes']['jamais nommés'] == [] and found['obsolètes']['non jugés'] == 2
    assert row(found, 'Fichiers')['etat'] == PARTIAL and '2 fichiers dont le langage' in row(found, 'Fichiers')['texte']


def test_project_cursors_never_infer_code_or_tests_from_roadmap_completion():
    from health import project_cursors
    tree = {'empty': False, 'total': 3, 'couverture': 'indisponible', 'waiting': False,
            'avancement': {'total': 3, 'verifiees': 3, 'sections_non_citees': 0}}
    result = project_cursors(tree=tree)
    assert result['documentation']['state'] != 'ok'
    assert result['code']['state'] != 'ok'
    assert result['tests']['state'] != 'ok'
    assert all('100 %' not in row['detail'] for row in result.values())
    covered = project_cursors(tree=tree | {'couverture': 'complete'})
    assert covered['documentation']['state'] == 'ok'
    assert 'couverture' in covered['documentation']['detail'].lower()
    assert covered['code']['state'] != 'ok' and covered['tests']['state'] != 'ok'


def test_project_cursors_preserve_limits_of_partial_and_current_reports():
    from health import FINE, PARTIAL, PROVEN, project_cursors
    found = {'constats': [{'sujet': 'Stockage', 'etat': PARTIAL, 'texte': 'Éléments non lus'},
                         {'sujet': 'Documentation', 'etat': FINE, 'texte': 'Aucun lien cassé', 'confiance': PROVEN},
                         {'sujet': 'Qualité', 'etat': FINE, 'texte': 'Tests réussis', 'confiance': PROVEN}]}
    result = project_cursors(found=found)
    assert result['nettoyage']['state'] != 'ok'
    assert result['code']['state'] != 'ok'
    assert result['documentation']['state'] == 'ok'
    assert 'lien' in result['documentation']['detail'].lower()
    assert result['tests']['state'] == 'ok'
    assert all('100 %' not in row['detail'] for row in result.values())
    tree = {'empty': False, 'total': 3, 'couverture': 'incomplete', 'avancement': {'total': 3}, 'a_classer': 2}
    assert project_cursors(found=found, tree=tree)['documentation']['state'] != 'ok'


def test_measured_check_summary_distinguishes_proof_incomplete_and_previous_version():
    from health import check_finding, FINE, CRITICAL, PARTIAL, STALE, UNKNOWN, project_cursors
    same = {'commit': 'a' * 40, 'current': True}
    result = {'command': 'pytest -q', 'status': 'passed', 'code': 0}
    assert check_finding({})['etat'] == UNKNOWN
    assert check_finding({'current': True, 'measure': {'results': [result]}})['etat'] == STALE
    assert check_finding(same | {'measure': {'commit': 'a' * 40, 'results': []}})['etat'] == PARTIAL
    good = check_finding(same | {'measure': {'commit': 'a' * 40, 'results': [result]}})
    assert good['etat'] == FINE and '1/1' in good['texte'] and 'aaaaaaaaaaaa' in good['texte']
    for contrary in (result | {'code': 1}, result | {'incomplet': {'manquants': 1}},
                     result | {'command': 'pytest --collect-only'}, result | {'status': 'timeout'}):
        row = check_finding(same | {'measure': {'commit': 'a' * 40, 'results': [contrary]}})
        assert row['etat'] == PARTIAL
        assert 'non établi' in row['texte']
    failed = check_finding(same | {'measure': {'commit': 'a' * 40, 'results': [result | {'status': 'failed', 'code': 1}]}})
    assert failed['etat'] == CRITICAL
    old = check_finding(same | {'measure': {'commit': 'b' * 40, 'results': [result]}})
    assert old['etat'] == STALE
    cursors = project_cursors(base={'qualite': good})
    assert cursors['tests']['state'] == 'ok' and cursors['code']['state'] != 'ok'
    assert project_cursors(base={'qualite': old})['tests']['state'] != 'ok'
