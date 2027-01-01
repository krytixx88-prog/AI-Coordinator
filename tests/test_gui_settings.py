"""Paramètres : vrais réglages du logiciel seul, deux rubriques, lisible aux tailles usuelles et réduites."""
import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
pytest.importorskip("PySide6")
from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QLabel, QMessageBox, QPushButton, QScrollArea

from ai_coordinator_gui.theme import build_stylesheet
from ai_coordinator_gui.views.settings_view import SettingsView
import test_gui_coordination as parcours

RUBRIQUES = ["Protection du PC", "Sauvegarde et maintenance"]


@pytest.fixture
def gui():
    case = parcours.CoordinationGuiTests()
    case.setUp()
    case.win.setStyleSheet(build_stylesheet())
    try:
        yield case
    finally:
        case.doCleanups()


@pytest.fixture
def page(gui):
    gui.win.navigate_to("settings")
    return gui.win.settings_view


def settle(gui, width, height):
    gui.win.resize(width, height)
    for _ in range(8):
        gui.app.processEvents()
    assert (gui.win.width(), gui.win.height()) == (width, height)


def capture(gui, name):
    directory = os.environ.get("AIC_CONTEXT_CAPTURES")
    if directory:
        Path(directory).mkdir(parents=True, exist_ok=True)
        assert gui.win.grab().save(str(Path(directory) / (name + ".png")))


def visible_text(page):
    return "\n".join(w.text() for kind in (QLabel, QPushButton) for w in page.findChildren(kind) if w.isVisible())


def test_deux_rubriques_dans_l_ordre(page):
    found = [l.text() for l in page.findChildren(QLabel) if l.property("role") == "sectionTitle"]
    assert found == RUBRIQUES


def test_aucune_gestion_ni_detail_du_projet_actif(gui, page):
    for row in (page.enclosure, page.data_folder, page.diagnostic):
        row.set_expanded(True)
    gui.app.processEvents()
    said = visible_text(page)
    commit = gui.sh(gui.root, "rev-parse", "HEAD").strip()
    for absent in ("Gérer les projets", "projet actif", "Branche", commit[:12], str(gui.root)):
        assert absent not in said, absent
    with patch.object(gui.vm.coordination, "technical_facts") as read:
        gui.win.refresh_all()
        gui.win.navigate_to("dashboard")
        gui.win.navigate_to("settings")
    read.assert_not_called()


def test_les_tests_automatiques_ne_sont_pas_un_reglage_et_restent_accessibles_depuis_projet(gui, page):
    said = visible_text(page)
    for absent in ("Automatisation", "Vérifications", "Quoi", "Quand", "Effet"):
        assert absent not in said, absent
    gui.win.navigate_to("dashboard")
    gui.win.dashboard_view.quality_btn.click()
    assert gui.win._page == "quality"


def test_les_explications_longues_restent_a_la_demande(gui, page):
    assert not page.backup.is_expanded() and "dernière copie valide" not in visible_text(page)
    page.backup.toggle_btn.click()
    gui.app.processEvents()
    assert "dernière copie valide" in visible_text(page)


def test_dossier_et_rapports_replies_en_maintenance_sans_rien_modifier(gui, page):
    folder = gui.vm.coordination.data_dir
    assert not page.data_folder.is_expanded() and not page.diagnostic.is_expanded()
    assert not page.data_path.isVisible()
    opened = "ai_coordinator_gui.views.settings_view.QDesktopServices.openUrl"
    page.data_folder.toggle_btn.click()
    assert page.data_path.isVisible() and page.data_path.text() == str(folder)
    before = sorted(p.name for p in folder.iterdir())
    with patch(opened) as url:
        page.data_btn.click()
    assert Path(url.call_args.args[0].toLocalFile()) == folder
    assert sorted(p.name for p in folder.iterdir()) == before
    page.diagnostic.toggle_btn.click()
    with patch(opened) as url:
        page.reports_btn.click()
    assert Path(url.call_args.args[0].toLocalFile()) == folder / "telemetrie" / "rapports"


def test_mxc_montre_toute_la_notice_et_ne_s_active_pas_sans_oui(tmp_path, gui):
    asked = []
    state = {"chosen": False, "running": False, "problem": "", "notice": "CONDITIONS COMPLÈTES"}
    service = SimpleNamespace(data_dir=tmp_path, enclosure_choice=lambda: state, choose_enclosure=asked.append)
    page = SettingsView(SimpleNamespace(coordination=service))
    try:
        yes, no = QMessageBox.StandardButton.Yes, QMessageBox.StandardButton.No
        for answer, expected in ((no, []), (yes, [True])):
            with patch.object(QMessageBox, "question", return_value=answer) as question:
                page.enclosure_btn.click()
            assert "CONDITIONS COMPLÈTES" in question.call_args.args[2] and question.call_args.args[4] == no
            assert asked == expected
    finally:
        page.deleteLater()


def test_l_experience_s_efface_seulement_en_maintenance_et_sur_un_oui(gui):
    yes, no = QMessageBox.StandardButton.Yes, QMessageBox.StandardButton.No
    pool = gui.vm.coordination.pool
    pool.record("chef", write=False, duration_s=1.0)
    page = gui.win.settings_view
    gui.win.navigate_to("settings")
    assert not page.experience.is_expanded() and not page.forget_btn.isVisible()
    page.experience.toggle_btn.click()
    with patch.object(QMessageBox, "question", return_value=no) as question:
        page.forget_btn.click()
    assert "ne peut pas être annulé" in question.call_args.args[2] and question.call_args.args[4] == no
    assert pool.observed("chef")
    projects = [p.project_id for p in gui.vm.list_projects()]
    with patch.object(QMessageBox, "question", return_value=yes):
        page.forget_btn.click()
    assert not pool.observed("chef") and [p.project_id for p in gui.vm.list_projects()] == projects


@pytest.mark.parametrize("width,height", [(960, 640), (1240, 800), (1920, 1040)])
def test_textes_entiers_aux_tailles_usuelles_et_reduite(gui, page, width, height):
    area = page.findChild(QScrollArea)
    for opened in (False, True):
        for row in (page.enclosure, page.backup, page.data_folder, page.diagnostic, page.experience):
            row.set_expanded(opened)
        settle(gui, width, height)
        area.verticalScrollBar().setValue(0)
        capture(gui, f"parametres-{'deplie' if opened else 'replie'}-{width}x{height}")
        assert area.widget().width() <= area.viewport().width()
        for widget in (w for kind in (QLabel, QPushButton) for w in page.findChildren(kind) if w.isVisible()):
            left = widget.mapTo(page, QPoint()).x()
            assert left >= 0 and left + widget.width() <= page.width(), widget.text()
            if isinstance(widget, QPushButton):
                assert widget.width() >= widget.sizeHint().width(), widget.text()
            elif widget.wordWrap():
                assert widget.height() >= widget.heightForWidth(widget.width()), widget.text()
        if opened:
            bar = area.verticalScrollBar()
            bar.setValue(bar.maximum())
            gui.app.processEvents()
            capture(gui, f"parametres-deplie-bas-{width}x{height}")
            bottom = page.diagnostic.mapTo(area.viewport(), page.diagnostic.rect().bottomLeft()).y()
            assert bottom <= area.viewport().height()


def test_sans_service_la_page_reste_utilisable(gui):
    page = SettingsView(SimpleNamespace(coordination=None))
    try:
        page.show()
        gui.app.processEvents()
        assert "AI Coordinator" in visible_text(page) and not hasattr(page, "enclosure")
    finally:
        page.close()
        page.deleteLater()
