"""Agents IA et Outils : pages courtes, actions réelles, portées séparées, lisibles aux deux tailles de recette."""
import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
pytest.importorskip("PySide6")
from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QCheckBox, QLabel, QMessageBox, QPushButton

from ai_coordinator_gui.theme import build_stylesheet
from ai_coordinator_gui.views.agents_view import AgentsView, action_reelle, groupe
from ai_coordinator_gui.views.catalog_view import a_signaler, conseil, version_neuve
import test_gui_coordination as parcours

YES, NO = QMessageBox.StandardButton.Yes, QMessageBox.StandardButton.No
TAILLES = [(960, 640), (1240, 800)]
RUFF = "https://github.com/astral-sh/ruff"
BANDIT = "https://github.com/pycqa/bandit"


@pytest.fixture
def gui():
    case = parcours.CoordinationGuiTests()
    case.setUp()
    case.win.setStyleSheet(build_stylesheet())
    try:
        yield case
    finally:
        case.doCleanups()


def settle(gui, width, height):
    gui.win.resize(width, height)
    for _ in range(8):
        gui.app.processEvents()
    assert (gui.win.width(), gui.win.height()) == (width, height)


def capture(gui, name):
    directory = os.environ.get("AIC_CONTEXT_CAPTURES")
    if directory:
        Path(directory).mkdir(parents=True, exist_ok=True)
        assert gui.win.grab().save(str(Path(directory) / (name + ".png")))


def said(widget):
    return "\n".join(w.text() for kind in (QLabel, QPushButton, QCheckBox) for w in widget.findChildren(kind) if w.isVisible())


def entier(page):
    """Aucun texte coupé ni hors de la page."""
    for widget in (w for kind in (QLabel, QPushButton) for w in page.findChildren(kind) if w.isVisible()):
        left = widget.mapTo(page, QPoint()).x()
        assert left >= 0 and left + widget.width() <= page.width(), widget.text()
        if isinstance(widget, QLabel) and widget.wordWrap():
            assert widget.height() >= widget.heightForWidth(widget.width()), widget.text()


def agent(ident="claude", **changes):
    row = {"id": ident, "label": ident.capitalize(), "provider": "Fournisseur", "access": "Accès fictif", "note": "Limite utile.",
           "advanced": True, "enabled": True, "coordinator": False, "state": "ready", "detail": "Connecté.",
           "quota": "5 h : 20 % utilisé", "models": ["Modèle fictif"], "mode": "Abonnement existant", "facts": ["Fait fictif."],
           "action": None, "proof": "Jamais vérifié."}
    return row | changes


INSTALLER = {"kind": "installer", "text": "Installer", "command": "winget install X", "source": "https://x.invalid",
             "hint": "Ouvre l'installation officielle dans une fenêtre visible. Un compte gratuit suffit."}
VERIFIER = {"kind": "verifier", "text": "Vérifier", "command": "", "source": "", "hint": "Pose une question de quelques lignes."}
AGENTS = [agent(), agent("opencode", enabled=False, quota="Non communiqué", mode="Gratuit, quota renouvelable"),
          agent("codex", state="absent", detail="Codex introuvable.", quota="Inconnu", action=INSTALLER),
          agent("antigravity", state="quota", detail="Disponible le 03/01.", quota="semaine : 100 % utilisé")]


class Agents:
    """Service fictif : aucune IA, aucune connexion, aucun programme lancé."""

    def __init__(self, rows=AGENTS):
        self.rows, self.calls = rows, []
        self.pool = SimpleNamespace(settings=lambda: {"seuil": None}, set_enabled=lambda i, on: self.calls.append(("autoriser", i, on)),
                                    set_coordinator=lambda i: self.calls.append(("coordinateur", i)),
                                    forget=lambda: self.calls.append(("oublier",)))

    def agents(self, *, refresh=False):
        self.calls.append(("lecture", refresh))
        return self.rows

    def other_resources(self):
        from ai_coordinator_gui.services.coordination import CoordinationService
        return CoordinationService.other_resources(self)

    def verify_agent(self, ident):
        self.calls.append(("appel IA", ident))
        return {"text": "réponse juste"}

    def open_official(self, command):
        self.calls.append(("ouverture", command))


@pytest.fixture
def agents(gui):
    service, page = Agents(), gui.win.agents_view
    page._vm = SimpleNamespace(coordination=service)
    gui.win.navigate_to("agents")
    page._timer.stop()
    gui.attendre(lambda: not page._runner.busy() and page._agents)
    return gui, page, service


def titres(page):
    return [l.text() for l in page.zone.widget().findChildren(QLabel) if l.property("role") == "sectionTitle"]


def test_agents_ranges_par_ce_qu_ils_peuvent_faire_maintenant(agents):
    _gui, page, _service = agents
    assert [groupe(a) for a in AGENTS] == ["utilisables", "autoriser", "configurer", "configurer"]
    assert titres(page) == ["Utilisables maintenant", "À autoriser", "À configurer ou en attente"]
    seen = said(page)
    assert "Tous les rôles" in seen and "Disponible" in seen
    for absent in ("Limite utile.", "Modèle fictif", "Fait fictif.", "Jamais vérifié.", "Oublier", "Diagnostic avancé"):
        assert absent not in seen + "\n", absent
    from ai_coordinator_gui.widgets.disclosure_row import DisclosureRow
    detail = next(r for r in page.zone.widget().findChildren(DisclosureRow) if r._title == "Détails")
    assert not detail.is_expanded()
    retained = "\n".join(label.text() for label in detail.findChildren(QLabel))
    assert "peut modifier les fichiers" in retained.lower() and "Limite utile." in retained
    assert "Modèle fictif" in retained and "Jamais vérifié." in retained


def test_agents_seule_une_action_reelle_a_un_bouton(agents):
    _gui, page, service = agents
    shown = [b for b in page.zone.widget().findChildren(QPushButton) if b.text() in ("Installer", "Se connecter", "Vérifier")]
    assert [b.accessibleName() for b in shown] == ["Installer : Codex"]
    assert action_reelle(agent(action=INSTALLER | {"command": ""})) is None
    with patch.object(QMessageBox, "question", return_value=NO) as question:
        shown[0].click()
    assert "Un compte gratuit suffit." in question.call_args.args[2]      # la condition précède l'accord
    assert "winget install X" in question.call_args.args[2] and "Aucun paiement" in question.call_args.args[2]
    assert not [c for c in service.calls if c[0] == "ouverture"]
    with patch.object(QMessageBox, "question", return_value=YES):
        shown[0].click()
    assert ("ouverture", "winget install X") in service.calls


def test_agents_decouverts_ne_sont_jamais_presentes_comme_raccordables(agents):
    import ressources
    gui, page, _service = agents
    from ai_coordinator_gui.widgets.disclosure_row import DisclosureRow
    rows = {r._title: r for r in page.zone.widget().findChildren(DisclosureRow)}
    study = next(r for name, r in rows.items() if name.startswith("À évaluer ("))
    assert not study.is_expanded() and not any("accord" in name for name in rows)
    study.toggle_btn.click()
    gui.app.processEvents()
    assert "ne sait pas encore les faire travailler" in said(study)
    names = {name for state in ("raccordable", "etude") for name, _, _ in ressources.autres()[state]}
    assert names <= set(rows)
    assert not [b for b in study.findChildren(QPushButton) if b.objectName() != "DisclosureHeader"]


def test_agents_actualiser_relit_sans_appel_et_verifier_demande_un_accord(gui):
    service = Agents([agent(action=VERIFIER)])
    page = gui.win.agents_view
    page._vm = SimpleNamespace(coordination=service)
    gui.win.navigate_to("agents")
    page._timer.stop()
    gui.attendre(lambda: not page._runner.busy() and page._agents)
    page.refresh_btn.click()
    gui.attendre(lambda: not page._runner.busy())
    assert ("lecture", True) in service.calls
    button = next(b for b in page.zone.widget().findChildren(QPushButton) if b.text() == "Vérifier")
    with patch.object(QMessageBox, "question", return_value=NO) as question:
        button.click()
    assert "quota" in question.call_args.args[2] and ("appel IA", "claude") not in service.calls
    with patch.object(QMessageBox, "question", return_value=YES):
        button.click()
    gui.attendre(lambda: ("appel IA", "claude") in service.calls and not page._runner.busy())


def test_agents_autoriser_passe_par_le_reglage_existant(agents):
    gui, page, service = agents
    box = next(b for b in page.zone.widget().findChildren(QCheckBox) if b.accessibleName() == "Autoriser Opencode")
    box.click()
    gui.attendre(lambda: not page._runner.busy())
    assert ("autoriser", "opencode", True) in service.calls


@pytest.mark.parametrize("width,height", TAILLES)
def test_agents_lisible_aux_deux_tailles(agents, width, height):
    gui, page, _service = agents
    settle(gui, width, height)
    capture(gui, f"agents-{width}x{height}")
    entier(page)
    assert page.zone.widget().width() <= page.zone.viewport().width()
    bar = page.zone.verticalScrollBar()
    bar.setValue(bar.maximum())
    gui.app.processEvents()
    capture(gui, f"agents-bas-{width}x{height}")


@pytest.fixture
def outils(gui):
    """Vrai service, profil temporaire : aucun essai automatique, aucun réseau."""
    page, service = gui.win.catalog_view, gui.vm.coordination
    service.catalogue().importer_documentes()
    with patch.object(service, "a_essayer", return_value=None), patch("veille.ClientGitHub.requete", side_effect=AssertionError("réseau")):
        gui.win.navigate_to("catalog")
        page._presence.stop()
        libre(gui)
        yield gui, page, service


def libre(gui):
    page = gui.win.catalog_view
    gui.attendre(lambda: not page._runner.busy() and bool(page._tools))
    gui.app.processEvents()


def test_outils_cartes_filtres_et_aucun_etat_de_routine(outils):
    _gui, page, _service = outils
    assert page.filters["ici"].isChecked() and page.fiche.isHidden()
    ici = [t for t in page._tools if t["url"] in page.cards]
    assert ici and all(t["pertinence"] != "non nécessaire" for t in ici)
    seen = said(page.liste)
    for absent in ("Présent", "Disponible", "Non installé", "Déjà exploités"):
        assert absent not in seen, absent
    assert not page.cards["https://docs.python.org/3/library/compileall.html"].need.text()      # prêt : rien à faire
    assert "À installer" in page.cards[RUFF].need.text()
    page.filters["tous"].click()
    assert len(page.cards) == len(page._tools)
    page.categories.setCurrentIndex(page.categories.findText("Contrôle du code"))
    page._ranger()
    assert {RUFF, BANDIT} <= set(page.cards) and len(page.cards) < len(page._tools)


def test_outils_fiche_separe_autorisation_installation_et_integration(outils):
    _gui, page, _service = outils
    page.cards[RUFF].click()
    assert page.liste.isHidden() and page.name.text().startswith("Ruff")
    assert {"Pour ce projet", "Compatibilité", "Coût", "Licence", "Projets concernés", "Dernière veille", "Source"} <= set(page.faits)
    homes = {name: page.buttons[name].parentWidget() for name in ("valide", "installer", "evaluer", "integrer")}
    assert len(set(homes.values())) == 4
    assert "L'installer ne l'autorise pas" in page.states["installation"].text()
    page.back_btn.click()
    assert page.fiche.isHidden() and page._current() is None and page.cards[RUFF].isVisible()


def test_outils_refus_et_autorisation_gardent_portee_et_precedence(outils):
    gui, page, service = outils
    first = gui.vm.active_project_id
    other = gui.tmp / "second"
    other.mkdir()
    (other / "b.py").write_text("x = 1\n", encoding="utf-8")
    second = gui.vm.add_project(name="Second", root_path=str(other)).project_id

    def aller(project):
        gui.win._open_project(project, stay=True)
        gui.win.navigate_to("catalog")
        page._presence.stop()
        libre(gui)
        page.ouvrir(RUFF)
        return page._current()

    def decider(name, *, partout=False):
        (page.global_buttons if partout else page.buttons)[name].click()
        libre(gui)

    assert aller(first)["decision_utilisateur"] == "candidat"
    decider("valide")
    assert "Autorisé pour ce projet" in page.states["autorisation"].text() and "(autorisé)" in page.faits["Projets concernés"]
    assert not page._current()["present"]                                        # autoriser n'installe rien
    assert aller(second)["decision_utilisateur"] == "candidat"                   # l'autre projet ne change pas
    decider("rejete")
    assert "Refusé pour ce projet" in page.states["autorisation"].text()
    assert page.buttons["installer"].isHidden() and page.buttons["evaluer"].isHidden()
    page.back_btn.click()
    page.filters["refuses"].click()
    assert RUFF in page.cards
    assert aller(first)["decision_utilisateur"] == "valide"
    with patch.object(QMessageBox, "question", return_value=NO) as question:
        decider("rejete", partout=True)
    assert "même ceux qui l'avaient autorisé" in question.call_args.args[2] and page._current()["decision_utilisateur"] == "valide"
    with patch.object(QMessageBox, "question", return_value=YES):
        decider("rejete", partout=True)
    assert page._current()["decision_utilisateur"] == "rejete" and "l'emporte" in page.states["autorisation"].text()
    assert page.buttons["valide"].isHidden()
    with patch.object(QMessageBox, "question", return_value=YES):
        decider("candidat", partout=True)
    assert page._current()["decision_utilisateur"] == "valide"                   # le choix local explicite revient
    assert aller(second)["decision_utilisateur"] == "rejete"
    assert service.runs.runs() == [] and gui.prompts == []


def test_outils_ne_promet_pas_l_usage_d_un_outil_que_le_moteur_ne_lance_pas(outils):
    _gui, page, _service = outils
    semgrep = next(t for t in page._tools if t["nom"] == "Semgrep")
    page.ouvrir(semgrep["url"])
    assert "ne sait pas encore le lancer" in page.states["autorisation"].text()
    assert "ne sait pas encore le lancer" in conseil(semgrep | {"decision_utilisateur": "valide", "evaluation": {"at": 1}})
    page.ouvrir(RUFF)
    assert "le lance seul" in page.states["autorisation"].text()


def test_outils_un_etat_n_apparait_que_s_il_appelle_un_geste(outils):
    _gui, page, _service = outils
    ruff = next(t for t in page._tools if t["url"] == RUFF) | {"pertinence": "pertinent"}
    ici = {"present": True, "version_installee": "0.14.1", "decision_utilisateur": "valide"}
    assert a_signaler(ruff | ici) == ("", "")
    assert a_signaler(ruff | ici | {"decision_utilisateur": "candidat"})[0].startswith("À autoriser")
    assert a_signaler(ruff | ici | {"present": False})[0] == "Autorisé, mais pas installé"
    assert "à revoir" in a_signaler(ruff | {"decision_utilisateur": "rejete", "change": ["licence : MIT → X"]})[0]
    assert version_neuve(ruff | ici | {"veille": {"version_observee": "0.15.0"}}) == "0.15.0"
    assert version_neuve(ruff | ici | {"veille": {"version_observee": "0.9.9"}}) == ""
    assert version_neuve(ruff | ici | {"veille": {"version_observee": "nightly"}}) == ""


@pytest.mark.parametrize("width,height", TAILLES)
def test_outils_lisible_aux_deux_tailles(outils, width, height):
    gui, page, _service = outils
    settle(gui, width, height)
    capture(gui, f"outils-{width}x{height}")
    entier(page)
    page.ouvrir(RUFF)
    settle(gui, width, height)
    capture(gui, f"outils-fiche-{width}x{height}")
    entier(page)
    bar = page._page.verticalScrollBar()
    bar.setValue(bar.maximum())
    gui.app.processEvents()
    capture(gui, f"outils-fiche-bas-{width}x{height}")
