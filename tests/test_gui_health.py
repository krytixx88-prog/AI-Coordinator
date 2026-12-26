"""Rubrique « Santé du projet » : prête, non raccordée."""

import subprocess
import sys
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
    row.show_report(found, str(tmp_path))
    assert row.meta_label.text() == "1 point à entretenir" and "Documentation" in texts(row)
    assert any(t.startswith("Sans objet. Projet sans Git") for t in texts(row))
    row.action_requested.connect(asked.append)
    buttons = [b for b in row.body_widget.findChildren(QPushButton) if not b.isHidden()]
    assert sorted(b.text() for b in buttons) == ["Actualiser", "Vérifier la documentation"]
    next(b for b in buttons if b.text() != "Actualiser").click()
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


def test_rien_n_est_raccorde_avant_la_qualification():
    code = "import sys; import ai_coordinator_gui.main_window; print([m for m in sys.modules if m == 'health' or m.endswith('health_row')])"
    done = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True,
                          env={**__import__("os").environ, "PYTHONPATH": f"{ROOT};{ROOT / 'src'};{ROOT / 'executor/src'}"})
    assert done.stdout.strip() == "[]", done.stderr
