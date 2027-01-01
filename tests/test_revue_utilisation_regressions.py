"""Contre-exemples observés pendant la vraie revue utilisateur du 1/01."""
from types import SimpleNamespace
from unittest.mock import patch

import pytest

pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtGui import QFont, QFontDatabase
from pathlib import Path
import os

from ai_coordinator_gui.theme import build_stylesheet
from ai_coordinator_gui.models import ProjectRecord, ProjectLiveSnapshot, ConfigValidationResult


@pytest.fixture
def app():
    app = QApplication.instance() or QApplication([])
    root = os.environ.get("SystemRoot")
    if root and (Path(root) / "Fonts" / "segoeui.ttf").is_file():
        QFontDatabase.addApplicationFont(str(Path(root) / "Fonts" / "segoeui.ttf"))
        app.setFont(QFont("Segoe UI", 10))
    return app


def test_mission_progress_and_detail_share_scope_for_skipped_step():
    from ai_coordinator_gui.views.missions_view import scope_text, count_text
    steps = [{"state": state} for state in ("completed", "completed", "completed", "completed",
                                          "skipped", "pending", "pending", "pending")]
    scope = scope_text({"steps": steps, "progress_scope": "étapes terminées sur prévues"})
    assert scope == count_text(steps)
    assert "5 sur 8" in scope and "1 non nécessaire" in scope


def test_projects_toolbar_no_overlap_small_window(app):
    from ai_coordinator_gui.views.projects_view import ProjectsView
    parent = QWidget()
    page = ProjectsView(SimpleNamespace())
    page.setParent(parent)
    page.setStyleSheet(build_stylesheet())
    record = ProjectRecord(project_id="p", name="FICSIT - copie", kind="software")
    page.set_snapshots((ProjectLiveSnapshot(record, ConfigValidationResult(False, "")),))
    try:
        for width in (1016, 736, 700):
            parent.resize(width,560)
            page.setGeometry(0,0,width,560)
            parent.show();page.show()
            for _ in range(10):
                app.processEvents()
            names = ("open_btn", "lifecycle_btn", "edit_btn", "remove_btn", "filter", "inspect_btn")
            rects = [getattr(page, x).geometry() for x in names]
            assert all(not a.intersects(b) for i,a in enumerate(rects) for b in rects[i+1:]), width
    finally:
        parent.close(); parent.deleteLater(); app.processEvents()


def test_no_agent_detected_explains_empty_list(app):
    from ai_coordinator_gui.views.agents_view import AgentsView
    service = SimpleNamespace(pool=SimpleNamespace(settings=lambda: {"seuil": None}), other_resources=lambda: {})
    page = AgentsView(SimpleNamespace(coordination=service))
    try:
        page._afficher([])
        assert "aucune ia" in page.message.text().lower()
        assert not page.coordinator.isEnabled()
    finally:
        page.deleteLater(); app.processEvents()


def test_import_detected_tests_are_not_claimed_executed():
    from ai_coordinator_gui.widgets.add_project import synthesis
    found = SimpleNamespace(tags=["tests"], git_branch="developpement", git_commit="a"*40,
                            description="Calcul", root_path="fictif", source_count=2, warnings=[])
    with patch("workspace.traces", return_value={}), patch("orchestrator.detect_commands", return_value=[["python","-m","pytest"]]):
        summary = dict(synthesis(found))["État"]
    assert "pytest" in summary and "non exécutés" in summary and "lancés avec" not in summary


def test_reprise_prompt_is_read_only_without_invented_priority():
    from workspace import request, RESUME
    text = request(RESUME)
    assert text.startswith("Reprendre l'existant :")
    assert "Ne modifie aucun fichier" in text and "aucune mission" in text
    assert "inconnu" in text and "contradictoire" in text


def test_operation_empty_missions_suggests_tools(app):
    from ai_coordinator_gui.views.missions_view import MissionsView
    project = ProjectRecord(project_id="op", name="Opération", kind="operation")
    view = MissionsView(SimpleNamespace(coordination=None, get_active_project=lambda:project))
    try:
        view.recharger()
        assert "outils" in view.empty.text().lower()
    finally:
        view.deleteLater();app.processEvents()
