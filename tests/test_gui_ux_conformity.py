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
    """All four controls fit, adapting to real Qt font/style measurements.

    Windows #135 measured minima 286, 364, 299, 226 px: at 700 px
    the old two-row layout allocated only 349 px to the 364 px selector.
    Reproduce those constraints in the stress case on every platform.
    """
    from ai_coordinator_gui.views.agents_view import AgentsView

    measurements = []
    for stress in (False, True):
        page = _styled(AgentsView(SimpleNamespace(coordination=None)))
        try:
            page.coordinator.addItem('Automatique : meilleur agent avancé disponible')
            widgets = (page.coordinator_label, page.coordinator, page.seuil_label, page.seuil)
            if stress:
                # Match or exceed the native observed widths without changing
                # any app-wide style or relying on a particular installed font.
                for widget, minimum in zip(widgets, (286, 364, 299, 226)):
                    widget.setMinimumWidth(minimum)
                # QSS minimum width overrides QWidget.setMinimumWidth for comboboxes.
                page.coordinator.setStyleSheet("QComboBox { min-width: 308px; }")
            page.resize(700, 560)
            page.show()
            for _ in range(5):
                app.processEvents()

            hints = [max(widget.minimumWidth(), widget.minimumSizeHint().width()) for widget in widgets]
            margins = page.layout().contentsMargins()
            outer = margins.left() + margins.right() + 8
            gap = page.policy_grid.horizontalSpacing()
            row_width = max(860, sum(hints) + outer + 3 * gap)
            pair_width = max(hints[0], hints[2]) + max(hints[1], hints[3]) + outer + gap

            def check(width, required=None):
                # Qt can constrain the first shrink to the previous layout's
                # minimum. Let the responsive layout settle before measuring.
                for _ in range(3):
                    page.resize(width, 680)
                    for _ in range(5):
                        app.processEvents()
                rects = [widget.geometry() for widget in widgets]
                diagnostic = (f"stress={stress}, requested={width}, actual={page.width()}, "
                              f"hints={hints}, row_width={row_width}, pair_width={pair_width}, "
                              f"rects={[rect.getRect() for rect in rects]}")
                measurements.append(diagnostic)
                # Record measurements even if a later assertion fails.
                request.node.user_properties[:] = [
                    pair for pair in request.node.user_properties if pair[0] != "agents_layout_geometry"]
                request.node.user_properties.append(("agents_layout_geometry", "\n".join(measurements)))
                for widget, rect in zip(widgets, rects):
                    assert widget.isVisible(), diagnostic
                    assert page.rect().contains(rect), diagnostic
                    assert rect.width() >= max(widget.minimumWidth(), widget.minimumSizeHint().width()), diagnostic
                for index, rect in enumerate(rects):
                    assert all(not rect.intersects(other) for other in rects[index + 1:]), diagnostic
                mode = ("wide" if rects[1].top() <= rects[3].center().y() <= rects[1].bottom()
                        else "paired" if rects[0].top() <= rects[1].center().y() <= rects[0].bottom()
                        else "compact")
                expected = ("wide" if page.width() >= row_width else
                            "paired" if page.width() >= pair_width else "compact")
                assert mode == expected, diagnostic
                if required:
                    assert mode == required, diagnostic
                if mode == "compact":
                    # Full-width, each label directly above its own selector.
                    assert all(a.bottom() < b.top() for a, b in zip(rects, rects[1:])), diagnostic
                    assert all(r.left() == rects[0].left() for r in rects), diagnostic
                else:
                    for label, field in ((rects[0], rects[1]), (rects[2], rects[3])):
                        assert label.right() < field.left(), diagnostic
                        assert label.top() <= field.center().y() <= label.bottom(), diagnostic
                    if mode == "wide":
                        assert rects[1].right() < rects[2].left(), diagnostic
                    else:
                        assert max(rects[0].bottom(), rects[1].bottom()) < min(rects[2].top(), rects[3].top()), diagnostic

            check(700, required="compact" if stress else None)
            check(1050)
            check(pair_width + 40, required="paired")
            check(row_width + 120, required="wide")
            check(700, required="compact" if stress else None)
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
        assert {'Protection du PC', 'Sauvegarde et maintenance'}.issubset(labels)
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


def test_catalog_sheet_replaces_the_cards_and_keeps_its_blocks_apart_at_minimum_width(app):
    from test_gui_coordination import CoordinationGuiTests
    from PySide6.QtCore import QPoint
    case = CoordinationGuiTests()
    case.setUp()
    try:
        win = _styled(case.win)
        win.navigate_to("catalog")
        case.attendre(lambda: bool(win.catalog_view.cards))
        win.catalog_view.ouvrir(next(iter(win.catalog_view.cards)))
        win.resize(960, 640)
        for _ in range(10): app.processEvents()
        page = win.catalog_view
        assert page.liste.isHidden() and page.advice.text()
        shown = [page.advice, *(b for b in page.blocks.values() if not b.isHidden())]
        for above, below in zip(shown, shown[1:]):
            assert above.mapToGlobal(QPoint(0, above.height())).y() <= below.mapToGlobal(QPoint(0, 0)).y()
    finally:
        case.doCleanups()


def test_structure_has_no_teaching_frame_nor_health_indicator(app):
    from ai_coordinator_gui.views.structure_view import StructureView
    from ai_coordinator_gui.widgets.facts import AidePedagogique
    from ai_coordinator_gui.widgets.health_row import HealthRow, HealthTile
    page = _styled(StructureView())
    try:
        for kind in (AidePedagogique, HealthRow, HealthTile):
            assert page.findChild(kind) is None
    finally:
        page.deleteLater()
        app.processEvents()


def test_import_shows_back_only_after_the_choice_page(app):
    from test_gui_coordination import CoordinationGuiTests
    from ai_coordinator_gui.widgets.add_project import AddProjectDialog
    case = CoordinationGuiTests()
    case.setUp()
    try:
        direct = AddProjectDialog(case.vm, "importer", case.win)
        assert direct.back_btn.isHidden() and direct.analyse_btn.text() == "Analyser et ajouter"
        chosen = AddProjectDialog(case.vm, "", case.win)
        assert chosen.back_btn.isHidden()
        chosen.show_page("importer")
        assert not chosen.back_btn.isHidden()
        chosen.back_btn.click()
        assert chosen.back_btn.isHidden()
    finally:
        case.doCleanups()


@pytest.mark.parametrize("ton,review,attendu", [
    ("status_wait", {"verdict": "ok"}, "Prête à intégrer"),
    ("status_alert", {"verdict": "ok"}, "À corriger avant intégration"),
    ("status_wait", None, "En attente d’intégration")])
def test_delivery_is_ready_only_when_reviewed_and_not_blocking(ton, review, attendu):
    from ai_coordinator_gui.views.missions_view import RUN_STATES, livraison
    run = {"state": "delivered", "review": review}
    etat, titre = livraison(run, {"titre": RUN_STATES["delivered"] + ", contrôlée", "ton": ton})
    assert etat == attendu and titre == attendu + ", contrôlée"
    # Intégrée, ou autre état : la conclusion du service reste telle quelle.
    assert livraison(run, {"titre": "Intégrée", "ton": "status_ok"}) == ("", "")
    assert livraison(run | {"state": "running"}, None) == ("", "")
