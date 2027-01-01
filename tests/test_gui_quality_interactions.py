"""Page Vérifications : un historique de l'ancien moteur n'est jamais présenté en rouge."""
from types import SimpleNamespace as NS

import pytest
pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication, QLabel

from ai_coordinator_gui.theme import PALETTE, resolve_status_style
from ai_coordinator_gui.views.quality_view import QualityView


def test_old_failed_history_is_neutral_not_red():
    app = QApplication.instance() or QApplication([])
    page = QualityView(NS(coordination=None, coordination_project_id=lambda key: key,
                          read_report_detail=lambda path: {"status": "failed"}))
    project = NS(project_id="A", coordination_id="A", name="A", root_path="", git_branch="dev")
    snap = NS(project=project, validation=NS(branch="dev"), display_status="failed",
              suspended=False, cleanup_failed=False)
    rep = NS(filename="r.json", started_at="2026-01-01T00:00:00", finished_at=None, tested_commit="a" * 40,
             status="failed", duration_s=1.0, path="r.json")
    page.set_project_state(snap, (rep,))
    red = resolve_status_style("failed")[1]
    assert red not in page.status_badge._label.styleSheet()
    assert "Ancien moteur" in page.status_badge.text()
    assert red not in page.reports_table.cellWidget(0, 2)._label.styleSheet()
    assert page.reports_table.cellWidget(0, 2).text() == resolve_status_style("failed")[0]
    app.processEvents()
    assert PALETTE["status_alert"] not in page.summary_grid_container.styleSheet()
    assert all(PALETTE["status_alert"] not in w.styleSheet() for w in page.summary_grid_container.findChildren(QLabel)
               if w.text() == "failed")
    page.close()


from test_gui_quality_scope import desk, checks, snapshot

def test_save_error_survives_refresh_and_stays_with_project(desk, monkeypatch):
    app, page, stored, calls = desk
    stored['A'] = checks(None)
    stored['B'] = checks(None)
    page.set_project_state(snapshot('A'), ())
    page.show(); app.processEvents()
    def fail(*args):
        raise ValueError('Commande refusee')
    monkeypatch.setattr(page._vm.coordination, 'save_checks', fail)
    page.tests_save_btn.click()
    page._tick()
    assert any('Commande refusee' in label.text() for label in page.findChildren(QLabel))
    page.set_project_state(snapshot('B'), ())
    assert not any('Commande refusee' in label.text() for label in page.findChildren(QLabel))
    page.set_project_state(snapshot('A'), ())
    assert any('Commande refusee' in label.text() for label in page.findChildren(QLabel))
