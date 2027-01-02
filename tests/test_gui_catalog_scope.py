"""A3/A4 : isolation du projet affiché par Outils, et portée réelle du choix global."""
from __future__ import annotations

import threading
import time
from types import SimpleNamespace
from unittest.mock import patch

import pytest

pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication, QLabel, QMessageBox

from ai_coordinator_gui.views.catalog_view import CatalogView


def wait(app, condition, timeout=5):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        app.processEvents()
        if condition():
            return
        time.sleep(0.005)
    raise AssertionError("Le retour Qt attendu n'est pas arrivé.")


def tool(name, *, present=False, evaluation=None, status="candidat"):
    return {"nom": name, "url": f"https://example.invalid/{name}", "usage": f"usage {name}",
            "decision_utilisateur": status, "present": present, "pertinence": "pertinent",
            "analyse": f"analyse {name}", "veille": {}, "licence": None, "couts": None,
            "raison": None, "installable": ("pip", name), "change": [],
            "version_installee": None, "evaluation": evaluation}


class Service:
    def __init__(self):
        self.calls = []
        self.rows = {"A": [tool("outil-A")], "B": [tool("outil-B")]}
        self.block_read = None
        self.block_evaluation = None
        self.auto = False

    def catalogue(self):
        return SimpleNamespace(derniere_collecte=lambda: None, lister=lambda: [], decisions=lambda project, linked_only=False: [])

    def last_search(self, _project):
        return None

    def watched(self, _catalog):
        return {}

    def tool_choices(self, project, root):
        self.calls.append(("lecture", project, root))
        rows = [dict(t) for t in self.rows[project]]
        if self.block_read is not None:
            begun, release = self.block_read
            self.block_read = None
            begun.set()
            assert release.wait(5)
        return rows

    def a_essayer(self, rows):
        return next((t for t in rows if self.auto and t["present"]), None)

    def evaluate_tool(self, project, root, url):
        self.calls.append(("évaluation", project, root, url))
        if self.block_evaluation is not None:
            begun, release = self.block_evaluation
            self.block_evaluation = None
            begun.set()
            assert release.wait(5)
        for t in self.rows[project]:
            if t["url"] == url:
                t["evaluation"] = {"at": 1.0, "texte": f"évalué pour {project}", "criteres": {}}

    def install_tool(self, root, url, *, project_id=None):
        self.calls.append(("installation", root, url))
        return "9.0"

    def decide_tool(self, project, url, decision, words, root, *, global_scope=False):
        self.calls.append(("décision", project, root, url, decision, words))
        for rows in self.rows.values() if global_scope else [self.rows[project]]:
            for t in rows:
                if t["url"] == url:
                    t["decision_utilisateur"] = decision
                    t["portee_decision"] = "globale" if global_scope else "projet"
                    t["decision_globale" if global_scope else "decision_projet"] = decision

    def integration_request(self, tool):
        self.calls.append(("préparation", tool["url"]))
        return f"Intégration de {tool['nom']}"

    def watch_tools(self):
        self.calls.append(("veille publique",))
        return {"erreurs": []}

    def tool_there(self, root, url):
        project = root.split("-")[0]
        return any(t["url"] == url and t["present"] for t in self.rows[project])


@pytest.fixture
def catalog():
    app = QApplication.instance() or QApplication([])
    service = Service()
    vm = SimpleNamespace(coordination=service, active=SimpleNamespace(project_id="A", root_path="A-racine"))
    vm.get_active_project = lambda: vm.active
    vm.coordination_project_id = lambda project_id: project_id
    vm.list_projects = lambda: []
    page = CatalogView(vm)
    gates = []

    def switch(project, root=None):
        vm.active = SimpleNamespace(project_id=project, root_path=root or project + "-racine") if project else None
        page.refresh()     # chemin que MainWindow appelle aussi lorsque la page est cachée

    def block():
        pair = threading.Event(), threading.Event()
        gates.append(pair[1])
        return pair

    def settled():
        wait(app, lambda: not page._runner.busy() and bool(page._tools))
        if page._current() is None:
            page.ouvrir(page._tools[0]["url"])
        app.processEvents()

    try:
        page.show()
        page._presence.stop()     # tester les retours explicitement, pas une échéance murale
        settled()
        yield app, page, service, switch, block, settled
    finally:
        for release in gates:
            release.set()
        wait(app, lambda: not page._runner.busy())
        page.close()
        page.shutdown()
        page.deleteLater()
        app.processEvents()


def test_catalog_discards_late_read_after_a_b_a_even_when_hidden(catalog, monkeypatch):
    app, page, service, switch, block, settled = catalog
    assert page._current()["nom"] == "outil-A"
    seen = []
    real = page._montrer

    def observe(result):
        seen.extend(t["nom"] for t in result[0])
        real(result)

    monkeypatch.setattr(page, "_montrer", observe)
    service.rows["A"] = [tool("A-ancien")]
    begun, release = service.block_read = block()
    page.refresh()
    assert begun.wait(2)
    assert not page.buttons["evaluer"].isEnabled()
    # L'utilisateur quitte la page pendant le worker et change deux fois de projet.
    page.hide()
    switch("B")
    assert not page._tools and not page.cards
    switch("A")
    service.rows["A"] = [tool("A-actuel")]
    page.show()
    page._presence.stop()
    assert not page._tools and not page.cards
    release.set()
    settled()
    assert page._current()["nom"] == "A-actuel"
    assert seen == ["A-actuel"]


def test_catalog_keeps_evaluation_on_its_origin_and_never_acts_on_stale_rows(catalog):
    app, page, service, switch, block, settled = catalog
    begun, release = service.block_evaluation = block()
    emitted = []
    page.request_prepared.connect(emitted.append)
    page.buttons["evaluer"].click()
    assert begun.wait(2)
    switch("B")
    assert not page._tools and not page.cards
    assert not page.advice.text() and not page.faits and page.fiche.isHidden()
    assert all(not b.isEnabled() for b in page.buttons.values())
    # Même des appels directs ne doivent pas passer à l'action sur une ancienne ligne.
    page._evaluer()
    page._installer()
    page._decide("valide")
    page._integrer()
    page._essayer_seul()
    page._veille()
    assert [c for c in service.calls if c[0] != "lecture"] == [
        ("évaluation", "A", "A-racine", "https://example.invalid/outil-A")]
    assert not emitted
    release.set()
    settled()
    assert page._current()["nom"] == "outil-B"
    assert "outil-A" not in page.texte_fiche()
    assert service.rows["A"][0]["evaluation"]["texte"] == "évalué pour A"
    assert service.rows["B"][0]["evaluation"] is None
    page.buttons["evaluer"].click()
    settled()
    assert service.rows["B"][0]["evaluation"]["texte"] == "évalué pour B"
    page.buttons["integrer"].click()
    assert emitted == ["Intégration de outil-B"]


def test_catalog_auto_and_presence_poll_are_scoped_to_rendered_project_and_directory(catalog):
    app, page, service, switch, block, settled = catalog
    # Même identifiant de projet, dossier remplacé : l'ancien rendu/temporisateur est périmé.
    # A (id) est encore choisi mais une nouvelle lecture doit précéder tout nouvel essai.
    service.rows["A"] = [tool("nouvelle-version", present=True)]
    original = getattr(page, "_generation", None)
    switch("A", "A-nouveau-dossier")
    settled()
    assert page._current()["nom"] == "nouvelle-version"
    service.auto = True
    if original is not None:
        page._essayer_seul(original)
        assert not any(c[0] == "évaluation" for c in service.calls)
    page._essayer_seul()
    settled()
    assert ("évaluation", "A", "A-nouveau-dossier", "https://example.invalid/nouvelle-version") in service.calls
    switch(None)
    assert not page._tools and not page.cards and not page.faits
    calls = len(service.calls)
    page._guetter()
    page._essayer_seul()
    assert len(service.calls) == calls


def test_catalog_installation_consent_is_cancelled_if_scope_changes_during_dialog(catalog):
    _app, page, service, switch, _block, settled = catalog
    with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No) as dialog:
        page.buttons["installer"].click()
        assert "ne l'autorise pas" in dialog.call_args.args[2]
    assert not any(c[0] == "installation" for c in service.calls)

    def yes_after_change(*_args):
        switch("B")
        settled()
        return QMessageBox.StandardButton.Yes

    with patch.object(QMessageBox, "question", side_effect=yes_after_change):
        page.buttons["installer"].click()
    settled()
    assert page._current()["nom"] == "outil-B"
    assert not any(c[0] in ("installation", "évaluation", "décision") for c in service.calls)
    with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
        page.buttons["installer"].click()
    settled()
    assert ("installation", "B-racine", "https://example.invalid/outil-B") in service.calls
    assert ("évaluation", "B", "B-racine", "https://example.invalid/outil-B") in service.calls
    assert service.rows["B"][0]["decision_utilisateur"] == "candidat"


def test_catalog_visible_global_choice_does_not_change_permissions_implicitly(catalog):
    _app, page, service, switch, _block, settled = catalog
    service.rows["B"] = [tool("outil-A")]
    said = "\n".join(label.text() for label in page.findChildren(QLabel))
    assert "ce projet par défaut" in said
    assert "Choix global (tous les projets)" in page.global_state.text()
    assert "pour ce projet" in page.buttons["valide"].text()
    assert "pour ce projet" in page.buttons["rejete"].text()
    # Un changement de projet et une veille représentée n'accordent aucun droit.
    switch("B")
    settled()
    page._veille()
    settled()
    assert service.rows["A"][0]["decision_utilisateur"] == service.rows["B"][0]["decision_utilisateur"] == "candidat"
    assert not any(c[0] == "décision" for c in service.calls)
    page.comment.setText("un choix explicite")
    page.buttons["valide"].click()
    settled()
    assert service.calls.count(("décision", "B", "B-racine", "https://example.invalid/outil-A", "valide", "un choix explicite")) == 1
    assert service.rows["A"][0]["decision_utilisateur"] == "candidat"
    assert service.rows["B"][0]["decision_utilisateur"] == "valide"
    page.global_choices.set_expanded(True)
    with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No):
        page.global_buttons["valide"].click()
    assert service.rows["A"][0]["decision_utilisateur"] == "candidat"
    with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
        page.global_buttons["valide"].click()
        settled()
    assert service.rows["A"][0]["decision_utilisateur"] == "valide"
    assert not any(c[0] in ("installation", "préparation") for c in service.calls)


def test_catalog_main_window_switch_invalidates_hidden_read_immediately():
    """Passer par les vraies entrées de navigation, sans attendre la relecture du dashboard."""
    from test_gui_coordination import CoordinationGuiTests

    case = CoordinationGuiTests()
    case.setUp()
    released = threading.Event()
    entered = threading.Event()
    try:
        page, service = case.win.catalog_view, case.vm.coordination
        first = case.vm.active_project_id
        other = case.tmp / "second"
        other.mkdir()
        second = case.vm.add_project(name="Second projet", root_path=str(other)).project_id
        case.win._open_project(first)
        first_root = str(case.root)
        results = []

        def read(_pid, root):
            if root == first_root and not entered.is_set():
                entered.set()
                assert released.wait(5)
                results.append("retour-A")
                return [tool("A-obsolète")]
            return [tool("A-actuel" if root == first_root else "B-actuel")]

        with patch.object(case.win, "_montrer_puis_relire"), patch.object(service, "tool_choices", side_effect=read), \
                patch.object(service, "a_essayer", return_value=None):
            case.win.navigate_to("catalog")
            assert entered.wait(2)
            # Ces deux points d'entrée changent le projet même si la page Outils est cachée.
            case.win.navigate_to("dashboard")
            case.win._open_project(second)
            case.win._open_quality_for_project(first)
            case.win.navigate_to("catalog")
            released.set()
            case.attendre(lambda: not page._runner.busy() and page._tools)
            assert results == ["retour-A"]
            assert [t["nom"] for t in page._tools] == ["A-actuel"]
            assert not case.prompts
    finally:
        released.set()
        case.doCleanups()


def test_catalog_late_read_cannot_start_automatic_trial_on_another_project(catalog):
    app, page, service, switch, block, _settled = catalog
    service.rows["A"] = [tool("A-essai", present=True)]
    entered, release = service.block_read = block()
    page.refresh()
    assert entered.wait(2)
    switch("B")
    service.auto = True
    release.set()
    wait(app, lambda: not page._runner.busy() and [t["nom"] for t in page._tools] == ["outil-B"])
    app.processEvents()
    assert not any(c[0] == "évaluation" for c in service.calls), service.calls


def test_catalog_global_action_labels_remain_accessible_at_reduced_width(catalog):
    app, page, service, _switch, _block, settled = catalog
    from PySide6.QtCore import QPoint
    from ai_coordinator_gui.theme import build_stylesheet
    page.setStyleSheet(build_stylesheet())
    service.rows["A"][0]["evaluation"] = {"at": 1.0, "texte": "évalué", "criteres": {}}
    page.resize(700, 640)
    page.refresh()
    settled()
    # Tous les boutons contextuellement disponibles peuvent être atteints ; les
    # libellés de portée globale n'allongent pas une rangée au-delà du contenu.
    chosen = [b for b in page.buttons.values() if b.isVisible()]
    assert len(chosen) == 5
    for b in chosen:
        parent = b.parentWidget()
        assert parent.rect().contains(b.geometry()), (parent.rect(), b.text(), b.geometry())
        assert b.width() >= b.minimumSizeHint().width()
        x = b.mapTo(page, QPoint(0, 0)).x()
        assert 0 <= x and x + b.width() <= page.width(), (b.text(), x, b.width(), page.width())
    for i, b in enumerate(chosen):
        assert all(b.parentWidget() is not other.parentWidget() or not b.geometry().intersects(other.geometry()) for other in chosen[i+1:])


def test_catalog_preview_shows_actions_without_automatic_evaluation():
    app = QApplication.instance() or QApplication([])
    service = Service()
    service.auto = True
    service.rows["A"] = [tool("outil-A", present=True)]
    vm = SimpleNamespace(coordination=service, active=SimpleNamespace(project_id="A", root_path="A-racine"))
    vm.get_active_project = lambda: vm.active
    vm.coordination_project_id = lambda project_id: project_id
    vm.list_projects = lambda: []
    page = CatalogView(vm, preview=True)
    try:
        page.show()
        page._presence.stop()
        wait(app, lambda: not page._runner.busy() and bool(page._tools))
        page._essayer_seul(page._generation)
        app.processEvents()
        assert 'Aperçu' in page.intro.text() and 'carte' in page.intro.text()
        assert not any(c[0] == 'évaluation' for c in service.calls)
        page.ouvrir(page._tools[0]['url'])
        assert page._current()['nom'] == 'outil-A'
    finally:
        page.close()
        page.shutdown()
        page.deleteLater()
        app.processEvents()
