"""Recette Parametres/Gestion : effets intelligibles et confirmations explicites."""
from types import SimpleNamespace
from unittest.mock import patch
import pytest
pytest.importorskip("PySide6")
from PySide6.QtCore import QTimer, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox
from ai_coordinator_gui.views.settings_view import SettingsView
from test_gui_context_layout import gui


def test_une_selection_effacee_ne_permet_pas_de_modifier_un_projet(gui):
    win, project = gui.win, gui.vm.get_active_project()
    win.navigate_to("projects")
    view = win.projects_view
    assert view._selected_snapshot().project.project_id == project.project_id
    assert view.open_btn.isEnabled() and view.remove_btn.isEnabled()
    view.table.clearSelection()
    gui.app.processEvents()
    assert not view.table.selectionModel().selectedRows()
    assert view._selected_snapshot() is None
    assert not view.open_btn.isEnabled() and not view.remove_btn.isEnabled()
    assert not view.lifecycle_btn.isVisible() and not view.edit_btn.isVisible()
    view.table.selectRow(0)
    assert view._selected_snapshot().project.project_id == project.project_id
    assert view.open_btn.isEnabled()
    assert gui.vm.active_project_id == project.project_id


def test_archive_exige_un_oui_explicite_pas_entree(gui):
    win, project = gui.win, gui.vm.get_active_project()
    gui.vm.transition_lifecycle(project.project_id, "completed", "Livraison declaree")
    win.refresh_all()
    win.navigate_to("projects")
    view = win.projects_view
    assert view._selected_snapshot().project.lifecycle_state == "completed"
    def enter():
        box = QApplication.activeModalWidget()
        assert isinstance(box, QMessageBox)
        QTest.keyClick(box, Qt.Key.Key_Return)
    QTimer.singleShot(100, enter)
    view.lifecycle_btn.click()
    assert gui.vm.get_active_project() is not None
    assert gui.vm.get_active_project().project_id == project.project_id
    assert gui.vm.get_active_project().lifecycle_state == "completed"
    with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
        view.lifecycle_btn.click()
    assert gui.vm.list_projects()[0].archived
    assert gui.vm.get_active_project() is None
    assert gui.root.joinpath("calc.py").is_file()


def test_mxc_choisi_mais_indisponible_ne_promet_pas_activation(gui, tmp_path):
    choices = []
    state = {"chosen": True, "running": False, "problem": "Moteur indisponible", "notice": "Notice test"}
    service = SimpleNamespace(data_dir=tmp_path, enclosure_choice=lambda: state, choose_enclosure=choices.append)
    page = SettingsView(SimpleNamespace(coordination=service))
    try:
        page.show()
        page.enclosure.set_expanded(True)
        assert "Moteur indisponible" in page.enclosure_state.text()
        assert "sera activ\u00e9e" not in page.enclosure_state.text()
        assert "activation \u00e0 la r\u00e9ouverture" not in page.enclosure.meta_label.text()
        assert page.enclosure_btn.isEnabled()  # l'accord deja enregistre reste annulable
        assert choices == []
    finally:
        page.close()
        page.deleteLater()
