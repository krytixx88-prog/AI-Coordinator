"""Recette des liens Projet/Structure : actions au bon endroit, sans IA ni mission."""
import pytest
pytest.importorskip("PySide6")
from PySide6.QtWidgets import QLabel, QPushButton
from ai_coordinator_gui.widgets.action_card import ActionCard
from test_gui_context_layout import gui


def _reference(gui):
    from workspace import RESUME, request
    service, project = gui.vm.coordination, gui.vm.get_active_project()
    payload = {field: [] for field in service.store.FRAMING_FIELDS}
    payload.update(objective="Recette navigation", acceptance=["Ouvrir l'étape exacte"], method=[
        "vision | ajouter | - | But",
        "route | ajouter | @parent | Chantier",
        "route | ajouter | @first ; dans @parent ; à réaliser | Action prioritaire",
        "route | ajouter | @other ; dans @parent ; à tester | Autre chantier"])
    framing = service.store.add_framing(gui.vm.coordination_project_id(project.project_id), request(RESUME), payload)
    service.store.decide_framing(framing, "approved", "Moi", "ok")
    gui.win._update_workspace()
    gui.win.navigate_to("structure")
    return gui.win.structure_view


def test_voir_le_chantier_selectionne_le_cible_depuis_projet(gui):
    v = _reference(gui)
    expected = v._next_id
    assert expected, [(v._node(i)["id"], v._node(i)["label"], v._node(i)["state"],v._node(i).get("pilotage")) for i in v._items()]
    autre = next(item for item in v._items() if v._node(item)["id"] != expected and v._node(item)["label"] in ("Action prioritaire", "Autre chantier"))
    v.work_filter.setCurrentIndex(v.work_filter.findData("all"))
    v.tree.setCurrentItem(autre)
    assert v._node(v.tree.currentItem())["id"] != expected
    gui.win.navigate_to("dashboard")
    button = gui.win.dashboard_view.next_btn
    assert button.text() == "Voir le chantier"
    button.click()
    assert gui.win._page == "structure"
    assert v._node(v.tree.currentItem())["id"] == expected
    assert not v.tree.currentItem().isHidden()
    assert gui.prompts == [] and gui.vm.coordination.runs.runs() == []


def test_verifier_les_acquis_revient_au_chantier_structure(gui):
    v = _reference(gui)
    cible = next(item for item in v._items() if v._node(item)["label"] == "Autre chantier")
    v.work_filter.setCurrentIndex(v.work_filter.findData("all"))
    v.tree.setCurrentItem(cible)
    btn = next(b for b in v.detail.widget().findChildren(ActionCard) if b.title.text() == "Vérifier les acquis")
    ident = gui.vm.active_project_id
    cible_id = v._node(cible)["id"]
    btn.click()
    assert gui.win._page == "quality"
    assert "Autre chantier" in gui.win.quality_view.contexte_etape.text()
    assert gui.win.sidebar._buttons["structure"].isChecked()
    assert gui.win.back_btn.text().strip().startswith("Structure")
    gui.win.back_btn.click()
    assert gui.win._page == "structure" and gui.vm.active_project_id == ident
    assert v._node(v.tree.currentItem())["id"] == cible_id
    assert gui.prompts == [] and gui.vm.coordination.runs.runs() == []


def test_projet_termine_garde_les_ecarts_sans_proposer_de_consolidation(gui):
    gui.win.navigate_to("structure")
    v = gui.win.structure_view
    project = gui.vm.get_active_project()
    data = gui.vm.coordination.structure(project.coordination_id, root=project.root_path)
    data.update(empty=False, waiting=False, incoherences=[
        {"type":"source_absente", "titre":"Preuve", "detail":"Fichier manquant."},
        {"type":"source_en_attente", "titre":"Livraison", "detail":"À examiner."}])
    def show():
        v.update_structure(gui.vm.get_active_project(), data)
        v.proof_details.set_expanded(True)
        v.ecarts.set_expanded(True)
        gui.app.processEvents()
    def visible_buttons():
        return [b for b in v.ecarts.body_widget.findChildren(QPushButton) if b.isVisible()]
    show()
    assert any("consolidation" in b.text() for b in visible_buttons())
    gui.vm.transition_lifecycle(project.project_id, "completed", "Livré avec réserve")
    show()
    assert "Fichier manquant." in " ".join(l.text() for l in v.ecarts.body_widget.findChildren(QLabel) if l.isVisible())
    assert any("Examiner les livraisons" in b.text() for b in visible_buttons())
    assert not any("consolidation" in b.text() for b in visible_buttons())
    gui.vm.transition_lifecycle(project.project_id, "active", "Évolution")
    show()
    assert any("consolidation" in b.text() for b in visible_buttons())
    assert gui.prompts == [] and gui.vm.coordination.runs.runs() == []
