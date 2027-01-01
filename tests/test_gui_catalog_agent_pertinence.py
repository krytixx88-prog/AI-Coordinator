"""Recette des effets visibles et du consentement explicite des deux pages."""
from types import SimpleNamespace
from unittest.mock import patch

import pytest
pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication, QCheckBox, QMessageBox, QPushButton

from ai_coordinator_gui.views.agents_view import AgentsView
from test_gui_catalog_scope import catalog, wait
from test_gui_ressources import Agents, VERIFIER, agent

YES = QMessageBox.StandardButton.Yes


def test_outils_recherche_confirmee_ne_traverse_pas_un_changement_de_projet(catalog, monkeypatch):
    app, page, service, switch, _, settled = catalog
    service.tool_searches = lambda root: {"qualite": "topic:" + root}
    def search(project, root):
        service.calls.append(("recherche", project, root))
        return {"candidats": [], "erreurs": []}
    service.search_tools = search
    page.back_btn.click()
    def modal(*args):
        assert "A-racine" in args[2]
        switch("B")
        settled()
        return YES
    monkeypatch.setattr(QMessageBox, "question", modal)
    page.search_btn.click()
    settled()
    assert not [call for call in service.calls if call[0] == "recherche"]
    assert page._current()["nom"] == "outil-B"
    assert set(t["nom"] for t in page._tools) == {"outil-B"}
    # Une confirmation stable reste utile et passe exactement une fois.
    page.back_btn.click()
    monkeypatch.setattr(QMessageBox, "question", lambda *args: YES)
    page.search_btn.click()
    settled()
    assert [call for call in service.calls if call[0] == "recherche"] == [("recherche", "B", "B-racine")]


@pytest.fixture
def page_agents():
    app = QApplication.instance() or QApplication([])
    service = Agents([agent(action=VERIFIER), agent("opencode", enabled=False)])
    settings = {"enabled": {"claude": True, "opencode": False}, "coordinator": None, "seuil": None}
    service.pool.settings = lambda: {**settings, "enabled": dict(settings["enabled"])}
    def enable(ident, enabled):
        service.calls.append(("autoriser", ident, enabled))
        settings["enabled"][ident] = enabled
        if not enabled and settings["coordinator"] == ident:
            settings["coordinator"] = None
    def coordinator(ident):
        service.calls.append(("coordinateur", ident))
        if ident is not None:
            settings["enabled"][ident] = True  # comportement reel du service, ne pas l'appeler implicitement
        settings["coordinator"] = ident
    service.pool.set_enabled = enable
    service.pool.set_coordinator = coordinator
    def read(*, refresh=False):
        service.calls.append(("lecture", refresh))
        return [r | {"enabled": settings["enabled"][r["id"]], "coordinator": settings["coordinator"] == r["id"]} for r in service.rows]
    service.agents = read
    page = AgentsView(SimpleNamespace(coordination=service))
    try:
        page.show()
        page._timer.stop()
        wait(app, lambda: not page._runner.busy() and bool(page._agents))
        yield app, page, service, settings
    finally:
        wait(app, lambda: not page._runner.busy())
        page.close()
        page.shutdown()
        page.deleteLater()
        app.processEvents()


def test_agents_coordinateur_ne_doit_pas_autoriser_implicite(page_agents):
    app, page, service, settings = page_agents
    assert page.coordinator.findData("opencode") == -1
    box = next(b for b in page.zone.widget().findChildren(QCheckBox) if b.accessibleName() == "Autoriser Opencode")
    box.click()
    wait(app, lambda: not page._runner.busy())
    rank = page.coordinator.findData("opencode")
    assert rank >= 0 and settings["enabled"]["opencode"]
    page.coordinator.setCurrentIndex(rank)
    page.coordinator.activated.emit(rank)
    wait(app, lambda: not page._runner.busy())
    assert settings["coordinator"] == "opencode"
    assert service.calls.count(("coordinateur", "opencode")) == 1
    # Un autre reglage peut avoir retire l'accord depuis la lecture de la liste.
    settings["enabled"]["opencode"] = False
    settings["coordinator"] = None
    page.coordinator.setCurrentIndex(rank)
    page.coordinator.activated.emit(rank)
    wait(app, lambda: not page._runner.busy())
    assert not settings["enabled"]["opencode"]
    assert service.calls.count(("coordinateur", "opencode")) == 1
    assert page.coordinator.findData("opencode") == -1


def test_agents_resultat_verification_reste_visible_apres_actualisation(page_agents):
    app, page, service, _ = page_agents
    button = next(b for b in page.zone.widget().findChildren(QPushButton) if b.text() == "V\u00e9rifier")
    with patch.object(QMessageBox, "question", return_value=YES):
        button.click()
    wait(app, lambda: ("appel IA", "claude") in service.calls and not page._runner.busy())
    assert "Claude" in page.message.text() and "r\u00e9ponse juste" in page.message.text()
    page.refresh_btn.click()
    wait(app, lambda: not page._runner.busy())
    assert "r\u00e9ponse juste" in page.message.text()
    assert service.calls.count(("appel IA", "claude")) == 1
