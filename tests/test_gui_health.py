"""Rubrique « Santé du projet » : prête, non raccordée."""

from pathlib import Path

import pytest

pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication, QLabel, QPushButton

from health import report

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def row():
    from ai_coordinator_gui.widgets.health_row import HealthRow

    app = QApplication.instance() or QApplication([])
    widget = HealthRow()
    yield widget
    widget.deleteLater()
    app.processEvents()


def texts(widget):
    return [w.text() for w in widget.body_widget.findChildren(QLabel) if not w.isHidden()]


def test_la_rubrique_montre_le_rapport_et_renvoie_vers_l_existant(row, tmp_path):
    (tmp_path / "LISEZ.md").write_text("[a](absent.md)\n", encoding="utf-8")
    found, asked = report(tmp_path, deep=False), []
    assert not row.is_expanded() and row.meta_label.text() == "pas encore analysée"
    known = {"structure": {"empty": False, "incoherences": ({"detail": "« x.py » cité mais absent du dépôt"},), "changes": 0}, "suivi": True, "checks": {}}
    row.show_report(found, str(tmp_path), known)
    assert row.meta_label.text() == "2 points à entretenir, en partie non vérifiée" and "Documentation" in texts(row)
    assert any(t.startswith("Sans objet. Projet sans Git") for t in texts(row))
    row.action_requested.connect(asked.append)
    buttons = [b for b in row.body_widget.findChildren(QPushButton) if not b.isHidden()]
    assert sorted(b.text() for b in buttons) == ["Actualiser", "Voir la structure", "Vérifier la documentation"]
    next(b for b in buttons if b.text() == "Vérifier la documentation").click()
    assert asked == ["documentation"]


def test_une_analyse_en_cours_s_arrete_et_garde_le_rapport_precedent(row, tmp_path):
    asked = []
    row.analyse_requested.connect(lambda: asked.append("analyser"))
    row.stop_requested.connect(lambda: asked.append("arrêter"))
    row.go_btn.click()
    row.show_report(report(tmp_path, deep=False))
    before = texts(row)
    row.set_running(True)
    row.go_btn.click()
    assert asked == ["analyser", "arrêter"] and texts(row) == before and row.meta_label.text() == "analyse en cours…"
    row.set_running(False)
    assert row.meta_label.text() != "analyse en cours…"


def test_health_row_est_raccorde_dans_dashboard_view():
    from ai_coordinator_gui.views.dashboard_view import DashboardView
    from ai_coordinator_gui.widgets.health_row import HealthRow

    app = QApplication.instance() or QApplication([])
    dash = DashboardView()
    assert isinstance(dash.health_row, HealthRow)
    assert "health_row" in dash.ORDERS["calme"]
    called = []
    dash.cleanup_requested.connect(lambda: called.append("cleanup"))
    dash.health_row.action_requested.emit("nettoyage local")
    assert called == ["cleanup"]
    dash.deleteLater()
    app.processEvents()


def _dashboard_home(project_id, root):
    from types import SimpleNamespace
    project = SimpleNamespace(project_id=project_id, description='', root_path=str(root), location=str(root),
                              git_branch='')
    return SimpleNamespace(snapshot=SimpleNamespace(project=project, validation=SimpleNamespace(branch='')),
                           saved_intent_draft='', scoping_available=True, blockers=())


@pytest.fixture
def dashboard():
    from ai_coordinator_gui.views.dashboard_view import DashboardView
    app = QApplication.instance() or QApplication([])
    widget = DashboardView()
    yield widget
    widget.deleteLater()
    app.processEvents()


def test_health_report_and_action_context_follow_only_active_project(dashboard, tmp_path, monkeypatch):
    first, second = tmp_path / 'a', tmp_path / 'b'
    first.mkdir(); second.mkdir()
    (first / 'README.md').write_text('[a](absent.md)', encoding='utf-8')
    pending = []
    monkeypatch.setattr(dashboard._health_runner, 'start', lambda work, done, failed: pending.append((work, done, failed)) or True)
    dashboard.update_home(_dashboard_home('a', first))
    dashboard._run_health_analysis()
    _, done, _ = pending.pop()
    found = report(first, deep=False)
    done(found)
    assert dashboard.health_row._shown is not None
    assert dashboard._health_found is found

    dashboard.update_home(_dashboard_home('b', second))
    assert dashboard.health_row._shown is None
    assert dashboard._health_found is None
    assert dashboard.health_row.meta_label.text() == 'pas encore analysée'
    assert not dashboard._cursors['nettoyage']['direct_cleanup']
    assert all(not data['context'] for data in dashboard._cursors.values())


def test_health_worker_returns_never_change_a_new_project_or_reopened_project(dashboard, tmp_path, monkeypatch):
    first, second = tmp_path / 'a', tmp_path / 'b'
    first.mkdir(); second.mkdir()
    pending = []
    monkeypatch.setattr(dashboard._health_runner, 'start', lambda work, done, failed: pending.append((work, done, failed)) or True)
    dashboard.update_home(_dashboard_home('a', first))
    dashboard._run_health_analysis()
    _, done, failed = pending.pop()
    event = dashboard._health_stop
    dashboard.update_home(_dashboard_home('b', second))
    assert event.is_set()
    done(report(first, deep=False))
    failed('ancienne erreur')
    assert dashboard.health_row._shown is None
    assert dashboard.health_row.meta_label.text() == 'pas encore analysée'

    dashboard.update_home(_dashboard_home('a', first))
    done(report(first, deep=False))
    assert dashboard.health_row._shown is None  # A -> B -> A cannot resurrect the cancelled worker
    dashboard._run_health_analysis()
    _, done, _ = pending.pop()
    dashboard.update_home(_dashboard_home('a', second))  # correction du dossier, même ID
    done(report(first, deep=False))
    assert dashboard.health_row._shown is None


def test_stopped_or_stale_health_report_cannot_drive_project_actions(dashboard, tmp_path, monkeypatch):
    pending = []
    monkeypatch.setattr(dashboard._health_runner, 'start', lambda work, done, failed: pending.append((work, done, failed)) or True)
    dashboard.update_home(_dashboard_home('a', tmp_path))
    dashboard._run_health_analysis()
    _, done, _ = pending.pop()
    dashboard._stop_health_analysis()
    done(report(tmp_path, deep=False))
    assert dashboard.health_row._shown is None
    dashboard._run_health_analysis()
    _, done, _ = pending.pop()
    found = report(tmp_path, deep=False)
    done(found)
    assert dashboard.health_row._shown is not None
    (tmp_path / 'changed.md').write_text('nouveau', encoding='utf-8')
    dashboard._apply_cursors()
    assert 'périmée' in dashboard.health_row.meta_label.text()
    assert not dashboard._cursors['nettoyage']['direct_cleanup']
    assert not any('100 %' in c['detail'] for c in dashboard._cursors.values())
