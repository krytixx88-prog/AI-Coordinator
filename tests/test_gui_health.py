"""Rubrique « Santé du projet » : prête, non raccordée."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication, QLabel, QPushButton

from health import report
from ai_coordinator_paths import pythonpath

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
