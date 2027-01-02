"""Structure et Demande lisibles à la taille minimale ; navigation réelle, agent simulé."""
from pathlib import Path
import os
import pytest
pytest.importorskip("PySide6")
from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QLabel
from ai_coordinator_gui.theme import build_stylesheet
from ai_coordinator_gui.widgets.action_card import ActionCard
import test_gui_coordination as parcours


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
    assert gui.win.width() == width and gui.win.height() == height


def capture(gui, name):
    directory = os.environ.get("AIC_CONTEXT_CAPTURES")
    if directory:
        path = Path(directory)
        path.mkdir(parents=True, exist_ok=True)
        assert gui.win.grab().save(str(path / (name + ".png")))


def inside(widget, parent):
    return parent.rect().contains(widget.rect().translated(widget.mapTo(parent, QPoint())))


@pytest.mark.parametrize("width,height", [(960,640), (1240,800)])
def test_structure_full_summary_and_long_detail_reachable(gui, width, height):
    gui.win.navigate_to("structure")
    v = gui.win.structure_view
    service, project = gui.vm.coordination, gui.vm.get_active_project()
    data = service.structure(project.coordination_id, root=project.root_path)
    data["analysis"] = " ".join(["Analyse détaillée sans preuve de réalisation."] * 18)
    data["nodes"][0]["lines"] = [("Preuve exhaustive", " ".join(["Information complète et vérifiable."] * 100) + " FIN_DE_PREUVE")]
    v.update_structure(project, data)
    settle(gui, width, height)
    assert project.name in v.title.text()
    assert v.steps.text() == "Aucune feuille de route validée"
    assert v.steps.height() >= v.steps.heightForWidth(v.steps.width())
    assert v.analysis.height() >= v.analysis.heightForWidth(v.analysis.width())
    assert v.tree.height() >= 260 and v.detail.height() >= 260
    capture(gui, f"A9-structure-synthese-{width}x{height}")
    # The complete proof summary now follows the tree; reach the tree itself,
    # not the end of the page, then inspect the same exhaustive proof.
    v.page_scroll.verticalScrollBar().setValue(v.content.mapTo(v.page_scroll.widget(), QPoint()).y())
    gui.app.processEvents()
    v.tree.setCurrentItem(v.tree.topLevelItem(0))
    gui.app.processEvents()
    assert inside(v.tree, v.page_scroll.viewport())
    assert v.detail.verticalScrollBar().maximum() > 0
    v.detail.verticalScrollBar().setValue(v.detail.verticalScrollBar().maximum())
    gui.app.processEvents()
    from PySide6.QtWidgets import QLabel
    end = next(label for label in v.detail.widget().findChildren(QLabel) if "FIN_DE_PREUVE" in label.text())
    assert end.height() >= end.heightForWidth(end.width())
    assert end.mapTo(v.detail.viewport(), end.rect().bottomLeft()).y() <= v.detail.viewport().height()
    capture(gui, f"A9-structure-preuves-{width}x{height}")


@pytest.mark.parametrize("width,height", [(960,640),(1240,800)])
def test_demande_decision_accessible_and_confirmation_preserved(gui,width,height):
    gui.questions = ["Quel nom garder ?"]
    gui._avec_choix(objective=" ".join(["Clarifier le fonctionnement sans modifier le périmètre."] * 25))
    gui.win.navigate_to("scoping")
    gui.envoyer("Rends add plus claire")
    v=gui.view
    settle(gui,width,height)
    assert len(gui.prompts)==1
    assert v.zone.viewport().height() >= 100
    assert v.decision_btn.isVisible() and "à prendre" in v.decision_btn.text()
    assert inside(v.decision_btn, v) and inside(v.idee_edit,v) and inside(v.confirmer_btn,v)
    assert not v.confirmer_btn.isEnabled()
    v.decision_btn.click()
    gui.app.processEvents()
    cadre=v._cadres[1]
    assert 0 <= cadre.mapTo(v.zone.viewport(),QPoint()).y() < 15
    capture(gui,f"A9-demande-decision-{width}x{height}")
    button=v._boutons_choix[1]["Garder le nom"]
    button.click()
    assert v.confirmer_btn.isEnabled() and v._choix[1]=="Garder le nom"
    assert len(gui.prompts)==1 and gui.vm.coordination.runs.runs()==[]
    v.idee_edit.setPlainText("Autre réponse libre")
    assert not v.confirmer_btn.isEnabled()
    v.idee_edit.clear()
    assert v.confirmer_btn.isEnabled()
    # Par le service, comme dans l'application : un texte posé sur l'écran est effacé par la relecture suivante du projet.
    raison = " ".join(["Vérification indisponible sur ce poste."]*40)+" FIN_CONDITIONS"
    gui.vm.coordination.tests_prets = lambda *_: {"ready": False, "collected": 0, "reason": raison}
    v._afficher()
    assert "FIN_CONDITIONS" in v.tests_prets.text() and v.conditions.isVisible()
    settle(gui,width,height)
    assert inside(v.confirmer_btn,v) and inside(v.idee_edit,v)
    assert v.conditions.verticalScrollBar().maximum()>0
    v.conditions.verticalScrollBar().setValue(v.conditions.verticalScrollBar().maximum())
    gui.app.processEvents()
    assert v.tests_prets.mapTo(v.conditions.viewport(),v.tests_prets.rect().bottomLeft()).y() <= v.conditions.viewport().height()
    capture(gui,f"A9-demande-confirmation-{width}x{height}")


def test_verifications_returns_to_actual_entry_and_keeps_project(gui):
    w=gui.win
    project=gui.vm.active_project_id
    w.navigate_to("dashboard")
    w.dashboard_view.quality_btn.click()
    assert w._page=="quality" and w.sidebar._buttons["dashboard"].isChecked()
    assert w.back_btn.text().strip().startswith("Projet")
    w.back_btn.click()
    assert w._page=="dashboard" and gui.vm.active_project_id==project
    w.navigate_to("settings")
    w.navigate_to("quality")
    assert w.sidebar._buttons["settings"].isChecked()
    w.back_btn.click()
    assert w._page=="settings"
    w.navigate_to("projects")
    w.projects_view.open_quality_requested.emit(project)
    assert w._page=="quality" and w.sidebar._buttons["dashboard"].isChecked()
    w.back_btn.click()
    assert w._page=="projects" and gui.vm.active_project_id==project


def test_local_roadmap_preview_is_visible_provisional_and_project_scoped(gui):
    from ai_coordinator_gui.views.dashboard_view import repere_texte
    gui.root.joinpath('TASKS.md').write_text('## Prochaines étapes\n1. Corriger le tri des factures\n2. Rejouer les tests\n',encoding='utf8')
    gui.sh(gui.root,'add','--','TASKS.md');gui.sh(gui.root,'commit','-m','roadmap')
    service,project=gui.vm.coordination,gui.vm.get_active_project()
    data=service.workspace(project.coordination_id,project.root_path)
    tree=data['structure']; preview=tree['roadmap_preview']
    assert len(preview)==2 and preview[0]['text']=='Corriger le tri des factures'
    assert tree['avancement']['total']==0 and tree['avancement']['pct_affiche'] is None
    assert service.workspace(project.coordination_id,project.root_path,data)['structure']['roadmap_preview']==preview
    v=gui.win.structure_view; v.update_structure(project,tree)
    gui.win.navigate_to('structure');settle(gui,960,640)
    v.update_structure(project,tree);gui.app.processEvents()
    assert v.figure.text()=='Feuille de route retrouvée' and not v.bar.isVisible()
    assert 'aucune étape confirmée' in v.compact_work.text().casefold()
    assert repere_texte(preview[0]) in v.roadmap_preview_text.text()
    assert v.roadmap_preview.isVisible() and 'Rejouer les tests' in v.roadmap_preview_text.text()
    assert v.notice_btn.text() == 'Approfondir avec une IA' and v.notice_btn.isVisible()
    route = next(n for n in tree['nodes'] if n['id'] == 'route')
    from core.workspace import DOC_STATE
    group, = route['children']
    assert group.get('document_group') and group['label']=='Prochaines étapes'
    assert [n['label'] for n in group['children']] == ['Corriger le tri des factures', 'Rejouer les tests']
    step = group['children'][0]
    assert step['state'] == DOC_STATE and step['tone'] == 'none' and not step['runs']
    assert dict(step['lines'])['Sources'].startswith('TASKS.md:')
    v._show(next(i for i in v._items() if v._node(i)['id']==step['id']));gui.app.processEvents()
    said = [l.text() for l in v.findChildren(QLabel) if l.isVisible()]
    assert DOC_STATE in said and not [b for b in v.findChildren(ActionCard) if b.isVisible()]
    assert tree['document_tree'] and service.store.framings(project.coordination_id) == []
    assert gui.prompts == []
    gui.win._prepare_action('reprise')
    assert gui.prompts == [] and service.runs.runs() == []
    capture(gui,'reperes-structure-960x640')
    gui.win.navigate_to('dashboard');d=gui.win.dashboard_view
    d.update_workspace(data,service.titre,service.overview,service.synthese);gui.app.processEvents()
    assert d.progress_box.value.text()=='Retrouvée'
    assert service.runs.runs()==[] and gui.prompts==[]
    capture(gui,'reperes-projet-960x640')
    # A partial approved reference must not hide a documentary priority of the same project.
    approved={**tree,'avancement':{**tree['avancement'],'total':1,
        'presentation':{**tree['avancement']['presentation'],'total':1}}}
    v.update_structure(project,approved)
    assert not v.roadmap_preview.isHidden() and repere_texte(preview[0]) in v.roadmap_preview_text.text()
    # No previously imported roadmap may survive project switch/no data.
    other=gui.tmp/'autre_projet';other.mkdir();(other/'README.md').write_text('# Autre projet',encoding='utf8')
    p2=gui.vm.add_project(name='Autre projet',root_path=str(other))
    other_data=service.workspace(p2.coordination_id,p2.root_path)
    v.update_structure(p2,other_data['structure']);gui.app.processEvents()
    assert v.roadmap_preview.isHidden() and not v.roadmap_preview_text.text()
    assert 'factures' not in v.compact_work.text()
    d.update_workspace(other_data,service.titre,service.overview,service.synthese)
    assert d.progress_box.value.text()!='À structurer'


def test_approved_mission_does_not_hide_document_roadmap(gui):
    gui.root.joinpath('ROADMAP.md').write_text(
        '## Prochaines étapes\n1. Qualifier les relais\n2. Vérifier la reprise\n', encoding='utf8')
    gui.sh(gui.root, 'add', '--', 'ROADMAP.md')
    gui.sh(gui.root, 'commit', '-m', 'roadmap')
    service, project = gui.vm.coordination, gui.vm.get_active_project()
    key = gui.vm.coordination_project_id(gui.vm.active_project_id)
    payload = {field: [] for field in service.store.FRAMING_FIELDS}
    payload.update(objective='Corriger un défaut', lots=['Correction'], acceptance=['Test concluant'],
                   method=['route | ajouter | ici | Corriger un défaut'])
    fid = service.store.add_framing(key, 'Correction', payload)
    service.store.decide_framing(fid, 'approved', 'Moi', 'ok')
    data = service.workspace(key, project.root_path)
    route = next(n for n in data['structure']['nodes'] if n['id'] == 'route')
    docs = next(n for n in route['children'] if n['id'] == 'route:documents')
    assert [n['label'] for n in docs['children']] == ['Qualifier les relais', 'Vérifier la reprise']
    assert data['structure']['avancement']['total'] == 1
    assert len(service.store.framings(key)) == 1
    cached = service.workspace(key, project.root_path, data)
    assert any(n['id'] == 'route:documents' for n in next(n for n in cached['structure']['nodes'] if n['id']=='route')['children'])
