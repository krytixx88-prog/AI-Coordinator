"""Read-only first findings from the five inspection tools."""
from pathlib import Path
import subprocess
import threading

import pytest

from audit_plan import local_inspection
from test_gui_context_layout import gui


def git(root, *args):
    return subprocess.check_output(['git', '-C', str(root), *args], stderr=subprocess.STDOUT).decode().strip()


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, 'init')
    git(tmp_path, 'config', 'user.name', 'Fixture')
    git(tmp_path, 'config', 'user.email', 'fixture@example.invalid')
    files = {
        'README.md': ('# Reference\n[valid](src/good.py)\n[missing](docs/missing.md)\n'
                      '````md\n```\n[fenced](ignore.md)\n````\n'
                      '<!--\n[comment](comment.md)\n-->\n[external](https://example.invalid/path)\n'),
        'src/good.py': 'def good():\n    return 1\n',
        'src/copy.py': 'def good():\n    return 1\n',
        'src/bad.py': 'def broken(:\n',
        'src/bom.py': '\ufeffdef accepted():\n    pass\n',
        'tests/test_good.py': 'def test_good():\n    pass\n',
    }
    for name, body in files.items():
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding='utf-8')
    git(tmp_path, 'add', '.')
    git(tmp_path, 'commit', '-m', 'fixture')
    (tmp_path / 'src/good.py').write_text('def good():\n    return 2\n', encoding='utf-8')
    git(tmp_path, 'add', 'src/good.py')
    git(tmp_path, 'commit', '-m', 'change')
    (tmp_path / 'src/clone.py').write_text('def good():\n    return 1\n', encoding='utf-8')
    git(tmp_path, 'add', 'src/clone.py')
    git(tmp_path, 'commit', '-m', 'copy')
    return tmp_path


def body(result):
    return '\n'.join(f"{r['titre']}: {r['texte']}" for r in result['sections'])


def test_audit_and_optimization_are_distinct(repo):
    audit = local_inspection(repo, 'audit')
    opt = local_inspection(repo, 'optimiser')
    assert audit['revision'] == opt['revision'] == git(repo, 'rev-parse', 'HEAD')
    assert 'Périmètre repéré' in body(audit)
    assert 'Aucune mesure de tests enregistrée' in body(audit)
    assert '1 groupe(s)' in body(opt)
    assert 'src/copy.py' in opt['details']['Groupes d’identiques (même blob)']
    assert 'src/clone.py' in opt['details']['Groupes d’identiques (même blob)']
    assert 'aucun gain estimé' in body(opt)
    assert 'Volume logique suivi' not in body(audit)


def test_code_static_sample_finds_real_syntax_only_and_never_uses_worktree(repo):
    (repo / 'src/bad.py').write_text('def repaired(): pass\n', encoding='utf-8')
    before = git(repo, 'status', '--porcelain')
    result = local_inspection(repo, 'code')
    assert 'src/bad.py:1' in body(result)
    assert 'src/bom.py:1' not in body(result)
    assert 'src/clone.py' in result['details']['Implémentation modifiée']
    assert 'Aucun code exécuté' in body(result)
    assert git(repo, 'status', '--porcelain') == before


def test_document_relative_refs_only(repo):
    result = local_inspection(repo, 'documentation')
    assert '2 lien(s)' in body(result)
    assert '1 cible(s) absente(s)' in body(result)
    assert 'README.md:3 → docs/missing.md' in body(result)
    assert 'ignore.md' not in str(result) and 'comment.md' not in str(result)
    assert 'example.invalid' not in str(result)
    assert 'exactitude du contenu' in result['limite']


def test_depot_preserves_uncommitted_work_and_stash(repo):
    (repo / 'README.md').write_text('revision locale', encoding='utf-8')
    git(repo, 'stash', 'push', '-m', 'work')
    (repo / 'README.md').write_text('worktree voice', encoding='utf-8')
    git(repo, 'branch', 'included')
    before = git(repo, 'status', '--porcelain'), git(repo, 'stash', 'list'), git(repo, 'rev-parse', 'HEAD')
    result = local_inspection(repo, 'depot')
    assert '0 référence(s)' in body(result)
    assert '1 stash(es)' in body(result) and '1 entrée(s)' in body(result)
    assert 'Préserver les travaux' in body(result)
    assert 'aucun déplacement' in result['prochaine_action'].lower()
    assert before == (git(repo, 'status', '--porcelain'), git(repo, 'stash', 'list'), git(repo, 'rev-parse', 'HEAD'))


def test_scope_and_cancellation_are_fail_closed(repo):
    for root in (repo / 'src', repo / 'tests'):
        result = local_inspection(root, 'code')
        assert result['revision'] is None and 'Lecture non établie' in body(result)
    stop = threading.Event()
    stop.set()
    result = local_inspection(repo, 'audit', cancel=stop)
    assert result['revision'] is None and 'Lecture interrompue' in body(result)


def test_service_and_dialog_expose_local_results_without_agent(tmp_path, repo, monkeypatch):
    from PySide6.QtWidgets import QApplication, QLabel, QPushButton
    from ai_coordinator_gui.services.coordination import CoordinationService
    from ai_coordinator_gui.views.workspace_dialogs import InspectionDialog
    from ai_coordinator_gui.services.project_store import ProjectStore
    from PySide6.QtCore import QEventLoop, QTimer

    app = QApplication.instance() or QApplication([])
    service = CoordinationService(ProjectStore(tmp_path / 'profile' / 'projects.json'),
                                  tmp_path / 'profile', agents=[])
    monkeypatch.setattr(service.pool, 'select', lambda **kw: pytest.fail('Aucun appel agent au premier relevé'))
    kind, result = service.lancer_action_directe('local', str(repo), 'documentation')
    assert kind == 'outil' and 'lecture_locale' in result and 'constats' not in result
    dialog = InspectionDialog(service, 'local', str(repo), 'Fixture', 'documentation')
    deadline = QEventLoop()
    timer = QTimer()
    def finish():
        if not dialog._runner.busy():
            deadline.quit()
    timer.timeout.connect(finish)
    timer.start(10)
    QTimer.singleShot(8000, deadline.quit)
    deadline.exec()
    timer.stop()
    assert not dialog._runner.busy()
    dialog.show()
    app.processEvents()
    assert any('Prochaine action' == x.text() for x in dialog.findChildren(QLabel) if x.isVisible())
    toggle = next(x for x in dialog.findChildren(QPushButton) if x.text() == 'Afficher les références et détails')
    assert toggle.isVisible()
    assert not any('Révision Git' == x.text() for x in dialog.findChildren(QLabel) if x.isVisible())
    toggle.click()
    app.processEvents()
    assert any('Révision Git' == x.text() for x in dialog.findChildren(QLabel) if x.isVisible())
    dialog.reject()


@pytest.mark.parametrize('action', ['audit', 'code', 'optimiser', 'documentation', 'depot'])
def test_non_git_operation_is_neutral_without_inventory_or_agent(tmp_path, monkeypatch, action):
    from ai_coordinator_gui.services.coordination import CoordinationService
    from ai_coordinator_gui.services.project_store import ProjectStore
    folder = tmp_path / 'operation'
    folder.mkdir()
    original = b'personal fixture'
    (folder / 'personal.txt').write_bytes(original)
    service = CoordinationService(ProjectStore(tmp_path/'profile'/'projects.json'),
                                  tmp_path/'profile', agents=[])
    def unexpected(*args, **kw):
        pytest.fail('Aucune lecture de technologies, tests, agent ou diagnostic hors contrôle Git')
    monkeypatch.setattr(service, 'technologies', unexpected)
    monkeypatch.setattr(service, 'last_measure', unexpected)
    monkeypatch.setattr(service.pool, 'select', unexpected)
    # Even explicitly clicking or programmatically asking for IA cannot
    # create a stable source scope out of a non-Git operation.
    kind, result = service.lancer_action_directe('local', str(folder), action,
                                                 operation=True, analyse=True)
    local = result['lecture_locale']
    assert kind == 'outil' and local['revision'] is None
    assert 'Contrôle versionné non applicable' in body(local)
    assert 'ce n’est pas une anomalie' in body(local)
    assert 'Aucun diagnostic du PC effectué' in local['limite']
    assert 'Diagnostic PC' in local['prochaine_action'] and 'Nettoyage local' in local['prochaine_action']
    assert 'Aucun lancement automatique' in local['prochaine_action']
    assert 'analyse' not in result and not (folder / '.git').exists()
    assert (folder / 'personal.txt').read_bytes() == original
    assert list(folder.iterdir()) == [folder / 'personal.txt']


def test_non_git_artifact_does_not_infer_pc_operation(tmp_path):
    result = local_inspection(tmp_path, 'documentation')
    assert result['revision'] is None and 'Lecture non établie' in body(result)
    assert 'Diagnostic PC' not in result['prochaine_action']
    assert 'Aucun historique à créer' in result['prochaine_action']


def test_mainwindow_non_git_operation_shows_neutral_no_ia(gui):
    from unittest.mock import patch
    from PySide6.QtWidgets import QLabel
    from ai_coordinator_gui.views.workspace_dialogs import InspectionDialog
    from test_gui_quick_scope import _wait
    folder = gui.tmp / 'pc-operation'
    folder.mkdir()
    (folder/'personal.txt').write_text('fixture',encoding='utf8')
    record = gui.vm.add_project(name='PC fictif', root_path=str(folder), kind='operation')
    gui.win.refresh_all()
    gui.win._open_project(record.project_id)
    gui.attendre(lambda: not gui.win._read_runner.busy() and gui.win.dashboard_view._project_kind == 'operation')
    service=gui.vm.coordination
    observed=[]
    def modal(dialog):
        gui.addCleanup(dialog.deleteLater)
        dialog.show(); _wait(dialog,gui.app)
        text='\n'.join(x.text() for x in dialog.findChildren(QLabel) if x.isVisible())
        observed.append(text)
        assert dialog._operation
        assert 'Contrôle versionné non applicable' in text
        assert 'Aucun diagnostic du PC effectué' in text
        assert 'Nettoyage local' in text
        assert dialog.analyser.isHidden()
        dialog.reject()
    with patch.object(service.pool, 'select', side_effect=AssertionError('Agent inattendu')), \
            patch('pc_diagnostic.run_diagnostic', side_effect=AssertionError('Diagnostic inattendu')), \
            patch.object(InspectionDialog,'exec',new=modal):
        gui.win.dashboard_view.action_buttons['documentation'].click()
    assert len(observed)==1 and not gui.prompts and not service.runs.runs()
    assert not (folder/'.git').exists()
