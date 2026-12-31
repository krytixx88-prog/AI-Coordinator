"""Conformité QF9/R5 : actions lisibles, aide et état de protection sans modifier les règles métier."""
from types import SimpleNamespace
import pytest
pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication, QLabel


@pytest.fixture
def app():
    # Ne pas repolir toutes les fenêtres créées par les autres tests Qt.
    # Le thème est appliqué uniquement à la vue examinée, comme un parent stylé.
    return QApplication.instance() or QApplication([])


def _styled(widget):
    from ai_coordinator_gui.theme import build_stylesheet
    widget.setStyleSheet(build_stylesheet())
    return widget


def test_pedagogical_help_can_be_folded_and_remembers_choice(app):
    from ai_coordinator_gui.widgets.facts import aide_pedagogique
    state = {}
    help_box = aide_pedagogique('Fonction', 'Une explication lisible.', memoire=state)
    try:
        assert help_box.is_expanded()
        help_box.toggle_btn.click()
        assert not help_box.is_expanded() and help_box.body.isHidden()
        again = aide_pedagogique('Fonction', 'Une nouvelle explication.', memoire=state)
        try:
            assert not again.is_expanded()
            again.toggle_btn.click()
            assert again.is_expanded()
        finally:
            again.deleteLater()
    finally:
        help_box.deleteLater()
        app.processEvents()


def test_agents_policy_controls_do_not_overlap_at_reduced_width(app):
    from ai_coordinator_gui.views.agents_view import AgentsView
    page = _styled(AgentsView(SimpleNamespace(coordination=None)))
    try:
        page.coordinator.addItem('Automatique : meilleur agent avancé disponible')
        page.resize(700, 560)
        page.show()
        for _ in range(5): app.processEvents()
        assert page.coordinator.geometry().bottom() < page.seuil.geometry().top()
        assert page.coordinator.geometry().right() <= page.rect().right()
        assert page.seuil.geometry().right() <= page.rect().right()
        page.resize(1050, 680)
        for _ in range(5): app.processEvents()
        assert abs(page.coordinator.geometry().center().y() - page.seuil.geometry().center().y()) <= 1
        assert page.coordinator.geometry().right() < page.seuil.geometry().left()
    finally:
        page.close()
        page.deleteLater()
        app.processEvents()


def test_settings_groups_functions_and_exposes_effective_mxc_state(app, tmp_path):
    from ai_coordinator_gui.views.settings_view import SettingsView
    current = {'chosen': True, 'running': False, 'problem': ''}
    vm = SimpleNamespace(coordination=SimpleNamespace(data_dir=tmp_path, enclosure_choice=lambda: current))
    page = _styled(SettingsView(vm))
    try:
        labels = {l.text() for l in page.findChildren(QLabel)}
        assert {'Gestion', 'Sécurité et automatisation', 'Maintenance avancée'}.issubset(labels)
        assert not page.enclosure.is_expanded()
        assert 'Désactivée' in page.enclosure.meta_label.text()
        assert 'activation' in page.enclosure.meta_label.text().lower()
        assert 'réouverture' in page.enclosure.meta_label.text().lower()
        current['running'] = True
        page._enceinte()
        assert page.enclosure.meta_label.text() == 'Activée'
        current['problem'] = 'moteur absent'
        current['chosen'] = current['running'] = False
        page._enceinte()
        assert 'moteur absent' in page.enclosure.meta_label.text()
        assert not page.enclosure_btn.isEnabled()
    finally:
        page.deleteLater()
        app.processEvents()


def test_catalog_keeps_table_and_advice_separate_at_minimum_width(app):
    from test_gui_coordination import CoordinationGuiTests
    from PySide6.QtCore import QPoint
    case = CoordinationGuiTests()
    case.setUp()
    try:
        win = _styled(case.win)
        win.navigate_to("catalog")
        case.attendre(lambda: bool(win.catalog_view.advice.text()))
        win.resize(960, 640)
        for _ in range(10): app.processEvents()
        page = win.catalog_view
        tree_bottom = page.tree.mapToGlobal(QPoint(0, page.tree.height())).y()
        advice_top = page.advice.mapToGlobal(QPoint(0, 0)).y()
        assert tree_bottom <= advice_top
    finally:
        case.doCleanups()


def test_structure_help_uses_correct_french_and_is_repliable(app):
    from ai_coordinator_gui.views.structure_view import StructureView
    from ai_coordinator_gui.widgets.facts import AidePedagogique
    page = _styled(StructureView())
    try:
        help_box = page.findChild(AidePedagogique)
        assert help_box is not None
        assert 'déclaré' in help_box.body.text() and 'prouvé' in help_box.body.text()
        assert '?' not in help_box.body.text()
        help_box.toggle_btn.click()
        assert not help_box.is_expanded()
    finally:
        page.deleteLater()
        app.processEvents()
