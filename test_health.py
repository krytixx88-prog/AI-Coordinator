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
from health import ADVICE, CRITICAL, FINE, NONE, UNKNOWN, report, summary
from test_orchestrator import sh

NOISE = bytes(range(256)) * 40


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
    assert summary(found, root)[:2] == ('rien à signaler sur ce qui a été vérifié', 'ok')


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
    os.link(root / 'livrables/a.bin', root / 'livrables/b.bin')
    found = report(root)
    assert not found['doublons'] and found['gains']['à confirmer, usage inconnu'] == 0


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
    assert not found['doublons'] and row(found, 'Stockage')['etat'] == health.PARTIAL and 'incomplète' in summary(found)[0]


def test_time_or_stop_leaves_the_unknown_unknown(root):
    write(root, {'pkg/__pycache__/a.pyc': NOISE * 600})
    stop = threading.Event()
    stop.set()
    for found in (report(root, stop=stop), report(root, seconds=1e-6)):
        assert not found['complet'] and found['gains']['nettoyage sans risque'] is None and found['gains']['doublons locaux en plus'] is None
        assert {r['etat'] for r in found['constats'] if r['sujet'] != 'Git'} == {UNKNOWN}
        assert summary(found)[0] == 'analyse incomplète'


def test_a_git_command_that_hangs_does_not_take_the_time_of_the_others(root, monkeypatch):
    real, sleeper = subprocess.Popen, [sys.executable, '-c', 'import sys; sys.stdin.read(); import time; time.sleep(30)']
    monkeypatch.setattr(health, 'GIT_S', .5)
    monkeypatch.setattr(health.subprocess, 'Popen', lambda args, **k: real(sleeper if 'pack-objects' in args else args, **k))
    began = time.monotonic()
    found = report(root)
    assert time.monotonic() - began < 20 and found['dépôt']['regroupement'] is None and found['gains']['entretien Git'] is None
    assert row(found, 'Fichiers')['etat'] == FINE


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
    assert found['obsolètes'] == {'jamais nommés': ['seul.py'], 'nommés par leurs seuls tests': ['essaye.py']}
    assert row(found, 'Fichiers')['confiance'] == health.SUSPECTED and '(à confirmer)' in summary(found)[2][2][2]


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
    assert health.stale(found, root) and 'à actualiser' in summary(found, root)[0]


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
    assert [r['sujet'] for r in found['constats']] == ['Stockage', 'Documentation', 'Git']
