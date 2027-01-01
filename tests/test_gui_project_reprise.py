"""Le choix d'examiner un écart ne lance rien ; les livraisons et corrections restent distinctes."""
import pytest
pytest.importorskip("PySide6")
from PySide6.QtWidgets import QPushButton, QLabel
from test_gui_context_layout import gui, settle


def structure_with_gaps(gui, gaps):
    gui.win.navigate_to("structure")
    v = gui.win.structure_view
    project = gui.vm.get_active_project()
    data = gui.vm.coordination.structure(project.coordination_id, root=project.root_path)
    data.update(empty=False, waiting=False, incoherences=gaps)
    v.update_structure(project, data)
    settle(gui, 960, 640)
    v.action_requested.disconnect()
    v.navigate_requested.disconnect()
    return v


def test_voir_ecarts_ne_lance_aucune_demande_et_garde_les_faits(gui):
    v = structure_with_gaps(gui, [
        {"type": "source_absente", "titre": "Documentation", "detail": "Un fichier manque."},
        {"type": "source_en_attente", "titre": "Livraison", "detail": "En attente d’intégration."},
    ])
    actions, pages = [], []
    v.action_requested.connect(lambda *a: actions.append(a))
    v.navigate_requested.connect(pages.append)
    assert v.notice_btn.text() == "Voir les écarts"
    v.notice_btn.click()
    gui.app.processEvents()
    assert actions == [] and v.proof_details.is_expanded() and v.ecarts.is_expanded()
    said = "\n".join(w.text() for w in v.ecarts.findChildren(QLabel))
    assert "Un fichier manque." in said and "En attente d’intégration." in said
    buttons = {w.text(): w for w in v.ecarts.findChildren(QPushButton)}
    buttons["Examiner les livraisons dans Missions"].click()
    assert pages == ["missions"] and actions == []
    buttons["Préparer une consolidation des écarts affichés"].click()
    assert len(actions) == 1 and actions[0][0] == "consolider"
    assert "Un fichier manque." in actions[0][1] and "En attente d’intégration." not in actions[0][1]


def test_une_livraison_en_attente_ne_devient_pas_une_nouvelle_correction(gui):
    v = structure_with_gaps(gui, [{"type": "source_en_attente", "titre": "Livraison", "detail": "Déjà produite."}])
    v.notice_btn.click()
    buttons = {w.text(): w for w in v.ecarts.findChildren(QPushButton)}
    assert "Examiner les livraisons dans Missions" in buttons
    assert "Préparer une consolidation des écarts affichés" not in buttons


def test_projet_affiche_la_revision_reelle_et_la_derniere_version_testee(gui):
    project = gui.vm.get_active_project()
    service = gui.vm.coordination
    view = gui.win.dashboard_view
    gui.win.navigate_to("dashboard")
    data = service.workspace(project.coordination_id, project.root_path)
    view.update_workspace(data)
    commit = gui.sh(gui.root, "rev-parse", "HEAD").strip()
    facts = {name: value for name, state, value in view.base_row.facts}
    assert facts["Version actuelle"] == commit[:12]
    assert "Dernière version testée ici" in facts
