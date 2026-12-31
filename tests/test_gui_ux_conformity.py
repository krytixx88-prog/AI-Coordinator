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


def test_agents_policy_controls_do_not_overlap_at_reduced_width(app, request):
    """Test the actual space needed by Qt, not a Linux-specific 1050 px breakpoint.

    Segoe UI and the Windows style may require more space than the Linux
    fallback. In both layouts, all four widgets must fit in the viewport,
    retain their minimum readable widths, and never overlap. A generous
    width must still produce a single row, including with larger text.
    """
    from ai_coordinator_gui.views.agents_view import AgentsView

    measurements = []
    for large_text in (False, True):
        page = _styled(AgentsView(SimpleNamespace(coordination=None)))
        try:
            page.coordinator.addItem('Automatique : meilleur agent avancé disponible')
            if large_text:
                # A font stress case: the original unconditional 1050 px
                # assertion fails even in Linux with these wider label hints.
                for label in (page.coordinator_label, page.seuil_label):
                    label.setStyleSheet("font-size: 24px;")
            page.resize(700, 560)
            page.show()
            for _ in range(5):
                app.processEvents()

            widgets = (page.coordinator_label, page.coordinator, page.seuil_label, page.seuil)
            hints = [widget.minimumSizeHint().width() for widget in widgets]
            margins = page.layout().contentsMargins()
            # Independently calculate the space for the four widgets and
            # three actual grid gaps. 860 is the existing density floor.
            row_width = max(860, sum(hints) + margins.left() + margins.right()
                            + 3 * page.policy_grid.horizontalSpacing())

            def check(width, *, must_stack=False, must_share_row=False):
                # Qt may enforce the previous row's size hint on the first
                # shrink; give its layout request a chance to settle.
                for _ in range(3):
                    page.resize(width, 680)
                    for _ in range(5):
                        app.processEvents()
                rects = [widget.geometry() for widget in widgets]
                diagnostic = (f"large_text={large_text}, requested={width}, actual={page.width()}, "
                              f"hints={hints}, row_width={row_width}, "
                              f"rects={[rect.getRect() for rect in rects]}")
                measurements.append(diagnostic)
                # Independently require geometry and sufficient width; don't
                # only check the implementation's _policy_wide boolean.
                for widget, rect in zip(widgets, rects):
                    assert widget.isVisible(), diagnostic
                    assert page.rect().contains(rect), diagnostic
                    assert rect.width() >= widget.minimumSizeHint().width(), diagnostic
                for index, rect in enumerate(rects):
                    assert all(not rect.intersects(other) for other in rects[index + 1:]), diagnostic
                same_row = rects[1].top() <= rects[3].center().y() <= rects[1].bottom()
                enough = page.width() >= row_width
                assert same_row == enough, diagnostic
                if must_stack:
                    assert not same_row, diagnostic
                if must_share_row:
                    assert same_row, diagnostic
                for label, field in ((rects[0], rects[1]), (rects[2], rects[3])):
                    assert label.right() < field.left(), diagnostic
                    assert label.top() <= field.center().y() <= label.bottom(), diagnostic
                if same_row:
                    assert rects[1].right() < rects[2].left(), diagnostic
                else:
                    assert max(rects[0].bottom(), rects[1].bottom()) < min(rects[2].top(), rects[3].top()), diagnostic

            check(700, must_stack=True)
            check(1050)
            check(row_width + 120, must_share_row=True)
            check(700, must_stack=True)
        finally:
            page.close()
            page.deleteLater()
            app.processEvents()
    # Saved in the native Windows JUnit artifact, to make the actual
    # size hints, measured widths and rectangles inspectable on success.
    request.node.user_properties.append(("agents_layout_geometry", "\n".join(measurements)))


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
