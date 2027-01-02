"""Recette des outils directs : aucun programme PC, IA, r\u00e9seau ni nettoyage r\u00e9el."""
import time
from unittest.mock import patch

import pytest
pytest.importorskip("PySide6")
from PySide6.QtCore import QTimer, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox
from ai_coordinator_gui.views.workspace_dialogs import CleanupDialog, InspectionDialog, PCDiagnosticDialog
from cleanup import REBUILD
from test_gui_context_layout import gui


def _wait(dialog, app):
    until = time.monotonic() + 10
    while dialog._runner.busy():
        app.processEvents()
        assert time.monotonic() < until
        time.sleep(.01)
    app.processEvents()


def _press_enter():
    box = QApplication.activeModalWidget()
    assert isinstance(box, QMessageBox)
    QTest.keyClick(box, Qt.Key.Key_Return)


def _item(name):
    return dict(name=name, kind="fichier", size=7, mtime=0, use="Reproductible", risk="Faible", category=REBUILD)


@pytest.fixture
def cleanup(gui):
    """Tous les gestes de quarantaine sont simul\u00e9s sur un profil temporaire."""
    service = gui.vm.coordination
    with patch.object(service, "scan_local", return_value=[_item("cache-A"), _item("cache-B")]), \
            patch("cleanup.Quarantine.held", return_value=[
                dict(id="cache-1", name="cache-A", kind="fichier", size=7, at=time.time()),
                dict(id="cache-2", name="cache-B", kind="fichier", size=7, at=time.time())]), \
            patch("cleanup.Quarantine.isolate", return_value=([], [])) as isolate, \
            patch("cleanup.Quarantine.delete", return_value=None) as delete:
        dialog = CleanupDialog(service, str(gui.root))
        try:
            dialog.show()
            _wait(dialog, gui.app)
            yield dialog, isolate, delete
        finally:
            _wait(dialog, gui.app)
            dialog.reject(); dialog.deleteLater(); gui.app.processEvents()


def test_quarantaine_entree_ne_vaut_pas_accord(gui, cleanup):
    dialog, isolate, _ = cleanup
    dialog.found.topLevelItem(0).setCheckState(0, Qt.CheckState.Checked)
    assert dialog.isolate_btn.isEnabled() and dialog._chosen()
    QTimer.singleShot(100, _press_enter)
    dialog.isolate_btn.click()
    _wait(dialog, gui.app)
    isolate.assert_not_called()


def test_quarantaine_refuse_selection_changee(gui, cleanup):
    dialog, isolate, _ = cleanup
    a, b = dialog.found.topLevelItem(0), dialog.found.topLevelItem(1)
    a.setCheckState(0, Qt.CheckState.Checked)
    assert dialog.isolate_btn.isEnabled() and dialog._chosen()
    def changer(*_):
        a.setCheckState(0, Qt.CheckState.Unchecked)
        b.setCheckState(0, Qt.CheckState.Checked)
        return QMessageBox.StandardButton.Yes
    with patch.object(QMessageBox, "question", side_effect=changer) as question:
        dialog.isolate_btn.click()
        _wait(dialog, gui.app)
    question.assert_called_once()
    isolate.assert_not_called()


def test_suppression_refuse_selection_changee(gui, cleanup):
    dialog, _, delete = cleanup
    dialog.held.setCurrentItem(dialog.held.topLevelItem(0))
    assert dialog.delete_btn.isEnabled()
    def autre(*_):
        dialog.held.setCurrentItem(dialog.held.topLevelItem(1))
        return QMessageBox.StandardButton.Yes
    with patch.object(QMessageBox, "warning", side_effect=autre):
        dialog.delete_btn.click()
        _wait(dialog, gui.app)
    delete.assert_not_called()


def test_analyse_directe_refuse_projet_change_depuis_ouverture(gui):
    service = gui.vm.coordination
    old = gui.vm.get_active_project()
    cid = gui.vm.coordination_project_id(old.project_id)
    other = gui.tmp / "autre-projet"; other.mkdir()
    (other / "README.md").write_text("# Autre", encoding="utf8")
    calls = []
    def work(project, root, action, **kwargs):
        calls.append((project, root, action, kwargs["analyse"]))
        return "outil", {"faits": {"faits mesur\u00e9s : test": "Fait local"}, "limite":"Lecture seule"}
    def modal(dialog):
        gui.addCleanup(dialog.deleteLater)
        _wait(dialog, gui.app)
        assert "IA" in dialog.analyser.text()
        gui.vm.add_project(name="Autre", root_path=str(other))
        dialog.analyser.click()
        _wait(dialog, gui.app)
        assert "projet a chang" in dialog.status.text()
    with patch.object(service, "lancer_action_directe", side_effect=work), patch.object(InspectionDialog, "exec", new=modal):
        gui.win.dashboard_view.action_buttons["code"].click()
    assert calls == [(cid, str(gui.root), "code", False)]
    assert not gui.prompts and not service.runs.runs()


def test_quarantaine_refuse_projet_change_pendant_consentement(gui):
    service = gui.vm.coordination
    other = gui.tmp / "autre-projet"; other.mkdir()
    def changer(*_):
        gui.vm.add_project(name="Autre", root_path=str(other))
        return QMessageBox.StandardButton.Yes
    def modal(dialog):
        gui.addCleanup(dialog.deleteLater)
        _wait(dialog, gui.app)
        dialog.found.topLevelItem(0).setCheckState(0, Qt.CheckState.Checked)
        assert dialog.isolate_btn.isEnabled() and dialog._chosen()
        with patch.object(QMessageBox, "question", side_effect=changer) as question:
            dialog.isolate_btn.click()
            _wait(dialog, gui.app)
        question.assert_called_once()
    with patch.object(service, "scan_local", return_value=[_item("cache-A")]), \
            patch("cleanup.Quarantine.held", return_value=[]), \
            patch("cleanup.Quarantine.isolate", return_value=([], [])) as isolate, \
            patch.object(CleanupDialog, "exec", new=modal):
        gui.win.dashboard_view.action_buttons["nettoyage"].click()
    isolate.assert_not_called()
    assert not gui.prompts and not service.runs.runs()


@pytest.fixture
def pc_dialog(gui, tmp_path):
    import pc_diagnostic as pc
    from test_pc_diagnostic import report
    old = pc.read_report(report(tmp_path / "rapport", partial=True))
    with patch.object(pc, "latest", return_value=old), \
            patch.object(pc, "qualified_package", return_value=("fixture", {})), \
            patch.object(pc, "run_diagnostic", return_value=old) as launch:
        dialog = PCDiagnosticDialog("p", "PC test")
        try:
            dialog.show(); _wait(dialog, gui.app)
            dialog._folder = tmp_path / "qualifie-a"
            yield dialog, launch, tmp_path
        finally:
            _wait(dialog, gui.app); dialog.reject(); dialog.deleteLater(); gui.app.processEvents()


def test_diagnostic_pc_entree_ne_vaut_pas_accord(gui, pc_dialog):
    dialog, launch, _ = pc_dialog
    QTimer.singleShot(100, _press_enter)
    dialog.run_btn.click()
    _wait(dialog, gui.app)
    launch.assert_not_called()
    assert "Dernier rapport" in dialog.status.text()


def test_diagnostic_pc_ne_lance_pas_un_autre_dossier_apres_accord(gui, pc_dialog):
    dialog, launch, tmp_path = pc_dialog
    def changer(*_):
        dialog._folder = tmp_path / "qualifie-b"
        return QMessageBox.StandardButton.Yes
    with patch.object(QMessageBox, "question", side_effect=changer):
        dialog.run_btn.click()
        _wait(dialog, gui.app)
    launch.assert_not_called()
    assert dialog._report is not None


def test_diagnostic_operation_refuse_projet_change_pendant_consentement(gui, tmp_path):
    import pc_diagnostic as pc
    from test_pc_diagnostic import report
    service = gui.vm.coordination
    folder = gui.tmp / "operation-PC"; folder.mkdir()
    second = gui.tmp / "autre-projet"; second.mkdir()
    operation = gui.vm.add_project(name="Diagnostic", root_path=str(folder), kind="operation")
    gui.win._open_project(operation.project_id)
    old = pc.read_report(report(tmp_path / "rapport", partial=True))
    def changer(*_):
        gui.vm.add_project(name="Autre", root_path=str(second))
        return QMessageBox.StandardButton.Yes
    def modal(dialog):
        gui.addCleanup(dialog.deleteLater)
        _wait(dialog, gui.app)
        assert dialog._scope == pc.project_scope(operation.project_id, operation.root_path)
        dialog._folder = tmp_path / "qualifie-a"
        with patch.object(QMessageBox, "question", side_effect=changer) as question:
            dialog.run_btn.click()
            _wait(dialog, gui.app)
        question.assert_called_once()
        assert dialog._report is not None and "projet a chang" in dialog.status.text()
    with patch.object(pc, "latest", return_value=old), \
            patch.object(pc, "qualified_package", return_value=("fixture", {})), \
            patch.object(pc, "run_diagnostic", return_value=old) as launch, \
            patch.object(PCDiagnosticDialog, "exec", new=modal):
        gui.win.dashboard_view.pc_summary_link.click()
    launch.assert_not_called()
    assert service.runs.runs() == [] and gui.prompts == []
