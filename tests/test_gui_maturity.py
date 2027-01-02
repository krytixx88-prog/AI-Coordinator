"""Maturity is an app-owned, explicitly historical, local read only."""
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication, QLabel

import ai_coordinator_paths
from ai_coordinator_gui.views import settings_view
from ai_coordinator_gui.views.settings_view import SettingsView, read_maturity_summary
from test_gui_settings import gui


def document(root, text=None):
    target = root / "docs" / "VALIDATION_V1.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text if text is not None else
                      "# Matrice de conformité V1\n\n"
                      "## Lire d'abord : ce qui vaut aujourd'hui (2 janvier 2027)\n\n"
                      "Relevé historique.\n\n"
                      "| Sujet | Dernière preuve | Limite |\n|---|---|---|\n"
                      "| Suite native | `8214db5` : 3390 réussites | Pas autonomie |\n"
                      "| Qualification réelle | Non prouvé | 0 sur 2 |\n\n"
                      "## Une autre table\n| Sujet | Dernière preuve | Limite |\n|---|---|---|\n"
                      "| Faux | Réussite | Hors synthèse |\n\n", encoding="utf-8")
    return target


def test_resource_source_and_frozen_bundle_are_read_without_git(tmp_path, monkeypatch):
    source_dir = tmp_path / "source"; bundle_dir = tmp_path / "bundle"
    document(source_dir)
    document(bundle_dir)
    monkeypatch.setattr(ai_coordinator_paths, "ROOT", source_dir)
    monkeypatch.setattr(sys, "frozen", False, raising=False)
    date, rows = read_maturity_summary()
    assert date == "2 janvier 2027"
    assert rows == [("Suite native", "8214db5 : 3390 réussites", "Pas autonomie", 9),
                    ("Qualification réelle", "Non prouvé", "0 sur 2", 10)]
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(bundle_dir), raising=False)
    assert read_maturity_summary() == (date, rows)
    # No fallback to source or project if the bundled proof disappears.
    (bundle_dir / "docs" / "VALIDATION_V1.md").unlink()
    assert read_maturity_summary() is None


@pytest.mark.parametrize("change", [
    lambda text: text.replace("(2 janvier 2027)", ""),
    lambda text: text.replace("(2 janvier 2027)", "(31 février 2027)"),
    lambda text: text.replace("| Sujet | Dernière preuve | Limite |", "| Sujet | Résultat | Limite |", 1),
    lambda text: text.replace("| Qualification réelle | Non prouvé | 0 sur 2 |", "| Suite native | Autre | Autre |"),
    lambda text: text.replace("| Qualification réelle | Non prouvé | 0 sur 2 |", "| Qualification réelle | | 0 sur 2 |"),
    lambda text: text.replace("## Lire d'abord", "## Archive"),
])
def test_bad_proof_never_manufactures_a_row(tmp_path, monkeypatch, change):
    path = document(tmp_path)
    path.write_text(change(path.read_text(encoding="utf-8")), encoding="utf-8")
    monkeypatch.setattr(settings_view, "resource_root", lambda: tmp_path)
    assert read_maturity_summary() is None


def test_source_contract_is_bundled_existing_not_a_new_registry():
    spec = Path(ai_coordinator_paths.resource_root()) / "packaging" / "ai_coordinator.spec"
    assert '(str(racine / "docs" / "VALIDATION_V1.md"), "docs")' in spec.read_text(encoding="utf-8")


def test_actual_matrix_is_present_as_history_not_current():
    summary = read_maturity_summary()
    assert summary is not None
    stamp, rows = summary
    assert stamp == "2 janvier 2027"
    assert any("8214db5" in proof and "enceinte" in limit for _, proof, limit, _ in rows)
    assert any("Non prouvé" in proof for _, proof, _, _ in rows)


def test_settings_maturity_collapsed_project_independent_and_regresses(gui, tmp_path, monkeypatch):
    path = document(tmp_path)
    monkeypatch.setattr(settings_view, "resource_root", lambda: tmp_path)
    win = gui.win
    win.navigate_to("settings")
    page = win.settings_view
    assert not page.maturity.is_expanded()
    assert "non établie" in page.maturity.meta_label.text()
    assert not page.maturity.body_widget.isVisible()
    # Read only when the user opens, not when selecting projects. Neither the
    # service's technical project facts nor the agent selector is required.
    with patch.object(gui.vm.coordination, "technical_facts", side_effect=AssertionError("project read")), \
            patch.object(gui.vm.coordination.pool, "select", side_effect=AssertionError("IA")):
        page.maturity.toggle_btn.click()
        gui.app.processEvents()
        def shown():
            return [l.text() for l in page.maturity.body_widget.findChildren(QLabel) if l.isVisible()]
        initial = shown()
        assert any("Maturité actuelle non établie" in t for t in initial)
        assert any("8214db5" in t for t in initial)
        assert any("Révision du code exécuté non attestée" in t for t in initial)
        assert sum("État actuel : non établi" in t for t in initial) == 2
        assert all(t.index("Limite :") < t.index("Relevé :") for t in initial if "Relevé :" in t)
        page.update_home(object())                # this is called for every selected project
        assert initial == shown()
        path.unlink()
        page.maturity.toggle_btn.click()
        page.maturity.toggle_btn.click()
        gui.app.processEvents()
        after=shown()
        assert not any("8214db5" in t for t in after)
        assert any("indisponible ou illisible" in t for t in after)
        assert not gui.prompts


def test_settings_maturity_is_independent_of_coordination_service(qapp=None):
    # The fixture available in the rest of the GUI suite supplies the app;
    # creation here must also work in isolation.
    from types import SimpleNamespace
    app = QApplication.instance() or QApplication([])
    page = SettingsView(SimpleNamespace(coordination=None))
    page.show()
    page.maturity.toggle_btn.click()
    app.processEvents()
    assert page.maturity.is_expanded()
    assert not hasattr(page, "enclosure")
    page.close(); page.deleteLater()

def test_maturity_real_project_switch_and_narrow_render(gui):
    import os
    from PySide6.QtGui import QFont, QFontDatabase, QFontInfo
    from PySide6.QtWidgets import QScrollArea
    proofs = os.environ.get("AIC_MATURITY_CAPTURE")
    if proofs and os.name == "nt":
        for face in ("segoeui.ttf","segoeuib.ttf","segoeuii.ttf"):
            n=QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"])/"Fonts"/face))
            assert n>=0 and "Segoe UI" in QFontDatabase.applicationFontFamilies(n)
        gui.app.setFont(QFont("Segoe UI",10))
        assert QFontInfo(gui.app.font()).family()=="Segoe UI"
    win=gui.win
    win.navigate_to("settings")
    page=win.settings_view
    page.maturity.toggle_btn.click()
    gui.app.processEvents()
    def shown():
        return [l.text() for l in page.maturity.body_widget.findChildren(QLabel) if l.isVisible()]
    before=shown()
    assert any("Maturité actuelle non établie" in t for t in before)
    prior=gui.vm.active_project_id
    folder=gui.tmp/"autre-projet"
    folder.mkdir()
    second=gui.vm.add_project(name="Autre projet",root_path=str(folder))
    assert second.project_id != prior
    win._open_project(second.project_id)
    gui.attendre(lambda: not win._read_runner.busy())
    win.navigate_to("settings")
    gui.app.processEvents()
    assert gui.vm.active_project_id==second.project_id and before==shown()
    assert not gui.prompts
    area=page.findChild(QScrollArea)
    for width,height in ((960,640),(1240,800)):
        win.resize(width,height)
        gui.app.processEvents()
        area.ensureWidgetVisible(page.maturity.toggle_btn, 0, 0)
        gui.app.processEvents()
        assert area.widget().width()<=area.viewport().width()
        for child in page.maturity.body_widget.findChildren(QLabel):
            if child.isVisible() and child.wordWrap():
                assert child.height()>=child.heightForWidth(child.width()),child.text()
        if proofs:
            path=Path(proofs)
            path.mkdir(parents=True,exist_ok=True)
            assert win.grab().save(str(path/f"maturite-{width}x{height}.png"))
