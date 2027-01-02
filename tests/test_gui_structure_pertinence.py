"""Recette Windows/Qt de Structure : filtres, contexte et feuille de route."""
from unittest.mock import patch

import pytest
pytest.importorskip("PySide6")
from PySide6.QtWidgets import QInputDialog, QMessageBox, QPushButton
from ai_coordinator_gui.widgets.action_card import ActionCard
from test_gui_context_layout import gui, capture, settle
from test_gui_navigation_pertinence import _reference


def test_filtre_vide_ne_presente_pas_actions_hors_filtre(gui):
    v = _reference(gui)
    v.work_filter.setCurrentIndex(v.work_filter.findData("all"))
    target = next(i for i in v._items() if v._node(i)["label"] == "Autre chantier")
    v.tree.setCurrentItem(target)
    assert v.detail.widget().findChildren(ActionCard)
    v.work_filter.setCurrentIndex(v.work_filter.findData("blocked"))
    gui.app.processEvents()
    assert all(i.isHidden() for i in v._items())
    assert v.tree.currentItem() is None
    assert not v.detail.widget().findChildren(ActionCard)
    assert not any(b.text().startswith("Ajouter une id") for b in v.detail.widget().findChildren(QPushButton))


def test_idee_contextuelle_ne_change_pas_de_projet_pendant_la_saisie(gui):
    v = _reference(gui)
    v.work_filter.setCurrentIndex(v.work_filter.findData("all"))
    target = next(i for i in v._items() if v._node(i)["label"] == "Autre chantier")
    v.tree.setCurrentItem(target)
    old_project = gui.vm.get_active_project()
    other = gui.tmp / "autre_projet"
    other.mkdir()
    (other / "README.md").write_text("# Autre projet", encoding="utf8")
    second = gui.vm.add_project(name="Autre projet", root_path=str(other))
    data = gui.vm.coordination.workspace(second.coordination_id, second.root_path)["structure"]
    # La boîte modale peut traiter des événements pendant que l'utilisateur écrit.
    v.update_structure(old_project, gui.vm.coordination.workspace(old_project.coordination_id, old_project.root_path)["structure"])
    v.work_filter.setCurrentIndex(v.work_filter.findData("all"))
    target = next(i for i in v._items() if v._node(i)["label"] == "Autre chantier")
    v.tree.setCurrentItem(target)
    button = next(b for b in v.detail.widget().findChildren(QPushButton) if b.text() == "Ajouter une id\u00e9e ici")
    emitted = []
    v.action_requested.connect(lambda *args: emitted.append(args))
    def change(*args):
        v.update_structure(second, data)
        return "Une id\u00e9e pour le premier projet", True
    old_text = []
    def alert(box):
        old_text.append((box.text(), box.detailedText()))
    with patch.object(QInputDialog, "getMultiLineText", side_effect=change), \
            patch.object(QMessageBox, "exec", new=alert):
        button.click()
    assert len(old_text) == 1 and "Aucune id" in old_text[0][0] and "premier projet" in old_text[0][1]
    assert emitted == []
    assert gui.prompts == [] and gui.vm.coordination.runs.runs() == []


@pytest.mark.parametrize("width,height", [(960,640),(1240,800)])
def test_feuille_de_route_complete_visible_avec_mission_approuvee(gui,width,height):
    # Offscreen on Windows may expose no system fonts. Load the existing native
    # Segoe faces for this render only; nothing is installed or changed in Windows.
    from pathlib import Path
    import os
    from PySide6.QtGui import QFontDatabase
    if os.environ.get("AIC_CONTEXT_CAPTURES") and os.name == "nt" and "Segoe UI" not in QFontDatabase.families():
        for face in ("segoeui.ttf", "segoeuib.ttf", "seguisb.ttf"):
            path = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / face
            if path.is_file():
                QFontDatabase.addApplicationFont(str(path))
        from ai_coordinator_gui.theme import build_stylesheet
        gui.win.setStyleSheet(build_stylesheet())
    (gui.root / "ROADMAP.md").write_text("## Prochaines \u00e9tapes\n" + "\n".join(f"{i}. Axe G{i} : chantier {i}" for i in range(1,6)),encoding="utf8")
    gui.sh(gui.root,"add","--","ROADMAP.md")
    gui.sh(gui.root,"commit","-m","roadmap")
    v = _reference(gui)
    service, project = gui.vm.coordination, gui.vm.get_active_project()
    data = service.workspace(project.coordination_id,project.root_path)["structure"]
    # Une nouvelle vue simule une réouverture avec les mêmes registres.
    from ai_coordinator_gui.views.structure_view import StructureView
    fresh = StructureView()
    try:
        fresh.update_structure(project,data)
        fresh.resize(width-204,height)
        fresh.show()
        for _ in range(4): gui.app.processEvents()
        docs = next(item for item in fresh._items() if fresh._node(item)["id"] == "route:documents")
        assert not docs.isHidden() and docs.isExpanded()
        assert [fresh._node(docs.child(i))["label"] for i in range(docs.childCount())] == [f"Axe G{i} : chantier {i}" for i in range(1,6)]
        assert all(not docs.child(i).isHidden() for i in range(docs.childCount()))
        assert "5 rep\u00e8res documentaires" in docs.toolTip(0)
        assert "v\u00e9rifi\u00e9e" not in docs.toolTip(0)
        assert data["avancement"]["total"] == 2
        assert gui.prompts == [] and service.runs.runs() == []
        # Le filtre des vrais travaux reste disponible sans les repères non confirmés.
        fresh.work_filter.setCurrentIndex(fresh.work_filter.findData("remaining"))
        assert docs.isHidden()
        fresh.work_filter.setCurrentIndex(fresh.work_filter.findData("all"))
        assert not docs.isHidden()
        v.update_structure(project,data)
        initial = next(item for item in v._items() if v._node(item)["id"] == "route:documents")
        assert not initial.isHidden() and initial.isExpanded()
        settle(gui,width,height)
        v.tree.setCurrentItem(initial)
        v.tree.scrollToItem(initial)
        v.page_scroll.verticalScrollBar().setValue(v.content.mapTo(v.page_scroll.widget(),v.content.rect().topLeft()).y())
        gui.app.processEvents()
        capture(gui,f"structure-axes-{width}x{height}")
    finally:
        fresh.close(); fresh.deleteLater()


def test_idee_contextuelle_stable_prepare_sans_appel_ia(gui):
    v = _reference(gui)
    v.work_filter.setCurrentIndex(v.work_filter.findData("all"))
    target = next(i for i in v._items() if v._node(i)["label"] == "Autre chantier")
    v.tree.setCurrentItem(target)
    button = next(b for b in v.detail.widget().findChildren(QPushButton) if b.text() == "Ajouter une id\u00e9e ici")
    emitted = []
    v.action_requested.connect(lambda *args: emitted.append(args))
    with patch.object(QInputDialog, "getMultiLineText", return_value=("Id\u00e9e valable", True)):
        button.click()
    assert len(emitted) == 1 and emitted[0][0] == "idee" and "Autre chantier" in emitted[0][1]
    assert gui.win._page == "scoping"
    assert gui.prompts == [] and gui.vm.coordination.runs.runs() == []


def test_resume_ne_melange_pas_reperes_documentaires_et_etapes():
    from ai_coordinator_gui.views.structure_view import ReferenceTree
    from workspace import DOC_STATE
    leaf = lambda ident, state: dict(id=ident, state=state, children=[], runs=[])
    node = dict(id="route", runs=[], children=[
        leaf("M1", "Prouv\u00e9 par une mission"), leaf("doc1", DOC_STATE), leaf("document:fichier", "Source")])
    assert ReferenceTree.resume(node) == "1 \u00e9tape : 1 v\u00e9rifi\u00e9e, 0 d\u00e9clar\u00e9e, 0 avec r\u00e9serves \u00b7 2 rep\u00e8res documentaires hors avancement"


@pytest.mark.parametrize("width,height", [(960,640),(1240,800)])
def test_priorites_documentaires_du_projet_visible_sans_creer_mission(gui,width,height):
    from ai_coordinator_gui.views.structure_view import StructureView
    (gui.root / "TASKS.md").write_text(
        "# Tâches\n\n## Prochaines étapes du joueur\n1. Reprendre le routage\n2. Contrôler le débit\n\n"
        "## Chantiers ouverts\n| Chantier | État |\n|---|---|\n| Test Lab | À tester |\n\n| Implantation | Déclaré posé |\n",
        encoding="utf8")
    gui.sh(gui.root,"add","--","TASKS.md")
    gui.sh(gui.root,"commit","-m","roadmap")
    project=gui.vm.get_active_project()
    workspace=gui.vm.coordination.workspace(project.coordination_id,project.root_path)
    data=workspace["structure"]
    fresh=StructureView()
    try:
        fresh.update_structure(project,data)
        fresh.resize(width-204,height);fresh.show()
        for _ in range(4):gui.app.processEvents()
        assert "Feuille de route retrouvée" == fresh.figure.text()
        assert "aucune étape confirmée" in fresh.compact_work.text()
        assert "Reprendre le routage" in fresh.next_label.text()
        assert fresh.next_btn.text()=="Voir la source"
        groups={fresh._node(i)["label"]:i for i in fresh._items()
                if fresh._node(i).get("document_group")}
        assert list(groups)==["Prochaines étapes du joueur","Chantiers ouverts"]
        assert all(not x.isHidden() for x in groups.values())
        fresh.next_btn.click()
        assert fresh._node(fresh.tree.currentItem())["label"]=="Reprendre le routage"
        assert not data["avancement"]["total"]
        assert gui.prompts==[] and gui.vm.coordination.runs.runs()==[]
    finally:
        fresh.close();fresh.deleteLater()


def test_five_documented_axes_in_first_960_view_with_proof_reachable(gui):
    from PySide6.QtCore import QPoint
    (gui.root / "ROADMAP.md").write_text(
        "# Route\n\n| Axe permanent | Situation | Reste |\n|---|---|---|\n"
        "| G1 Autonomie intelligente | En cours | Prouver |\n"
        "| G2 Pilotage et performance | En cours | Mesurer |\n"
        "| G3 Intelligence cumulative | En cours | Vérifier |\n"
        "| G4 Excellence logicielle | Historique | Qualifier |\n"
        "| G5 Qualification opérationnelle | 0/2 | Démontrer |\n", encoding="utf-8")
    gui.sh(gui.root,"add","--","ROADMAP.md");gui.sh(gui.root,"commit","-m","roadmap axes")
    project=gui.vm.get_active_project()
    data=gui.vm.coordination.workspace(project.coordination_id,project.root_path)["structure"]
    gui.win.navigate_to("structure");view=gui.win.structure_view
    view.update_structure(project,data);gui.win.resize(960,640)
    for _ in range(8):gui.app.processEvents()
    view.page_scroll.verticalScrollBar().setValue(0);gui.app.processEvents()
    axes=[i for i in view._items() if ('Rôle','Axe principal') in view._node(i).get('lines',())]
    assert len(axes)==5
    assert view.tree.documentary_context and view.progress.text()=="Repères documentaires à confirmer"
    assert view.tree.currentItem() in axes and view._node(view.tree.currentItem())["label"]=="G1 Autonomie intelligente"
    from PySide6.QtWidgets import QLabel, QPushButton
    labels = [l.text() for l in view.detail.widget().findChildren(QLabel)]
    assert any("Document : ROADMAP.md:" in text for text in labels)
    assert any(button.text()=="Préparer une idée pour cet axe" for button in view.detail.widget().findChildren(QPushButton))
    for item in axes:
        rect=view.tree.visualItemRect(item)
        top=view.tree.viewport().mapTo(view.page_scroll.viewport(),rect.topLeft()).y()
        assert rect.isValid() and rect.top()>=0 and rect.bottom()<view.tree.viewport().height()
        assert top>=0 and top+rect.height()<=view.page_scroll.viewport().height(),item.text(0)
    assert view.summary_more_btn.isVisible()
    view.summary_more_btn.click();gui.app.processEvents()
    pos=view.summary_details.mapTo(view.page_scroll.viewport(),QPoint()).y()
    assert 0<=pos<view.page_scroll.viewport().height()
    view.proof_details.set_expanded(True);gui.app.processEvents()
    assert view.analysis.isVisible() and view.steps.isVisible()
    # Synthetic mixed view: a measured percentage has its own heading; the
    # documentary row states must no longer disappear behind that heading.
    av = data["avancement"]
    mixed = {**data, "couverture": "complete", "avancement": {**av, "total": 2,
             "presentation": {**(av.get("presentation") or av),"projet_pct":50,"pct_affiche":50,
                              "total":2,"prouvees":1,"ouvertes":1}}}
    view.update_structure(project,mixed);gui.app.processEvents()
    assert not view.tree.documentary_context and view.figure.text()=="50 %"
    assert not gui.prompts and not gui.vm.coordination.runs.runs()
