"""An incomplete structural comparison is not a user decision."""
from unittest.mock import patch
import pytest
from PySide6.QtWidgets import QLabel
from coordinator import Store
from test_gui_context_layout import gui

LEGACY_Q = "Souhaitez-vous conserver l'existant ou demander une révision de la comparaison C2 ?"
ASSUMPTION = "Comparaison C2 (renommage) non concluante : voies, décision ou preuve à clarifier ; aucun gain démontré."
MARKER = "Comparaison C2 à réviser par le coordinateur : voies, décision ou preuve non établies."


def payload():
    p = {field: [] for field in Store.FRAMING_FIELDS + Store.OPTIONAL_FRAMING_FIELDS}
    p.update(objective="Renommer un test homonyme sans changer son contenu", acceptance=["Collecte sans erreur"],
             questions=[LEGACY_Q], assumptions=[ASSUMPTION], lots=["Renommer a.py en b.py"],
             etapes=["1 | simple | files | deps or -"])
    return p


def check(gui, p, *, idea="Renommer le fichier a.py en b.py sans changer son contenu"):
    service = gui.vm.coordination
    project = gui.vm.coordination_project_id(gui.vm.active_project_id)
    ident = service.store.add_framing(project, idea, p, gratuit="exigence")
    gui.win.navigate_to("scoping"); gui.view.recharger(); gui.app.processEvents()
    v = gui.view
    assert v._dernier["id"] == ident
    assert not v.confirmer_btn.isEnabled() and v.controle_auto.isHidden()
    with pytest.raises(ValueError):
        service.store.decide_framing(ident, "approved", "test", "ok")
    return service, v


@pytest.mark.parametrize("legacy", [True, False])
def test_comparison_revision_retry_and_no_implicit_approval(gui, legacy):
    p = payload()
    if not legacy:
        p.update(questions=[], missing_sources=[MARKER])
    service,v=check(gui,p)
    assert v._statut.text()=="Analyse incomplète"
    assert not v.question_courante.isVisible()
    assert v.envoyer_btn.text()=="Relancer l'analyse"
    assert not any(LEGACY_Q in w.text() for w in v.findChildren(QLabel) if w.isVisible())
    with patch.object(v,"_envoyer") as send:
        v.envoyer_btn.click()
    from ai_coordinator_gui.views.scoping_view import RETRY_FRAMING
    send.assert_called_once_with(RETRY_FRAMING)
    from reflection import voeu_cadrage
    from agents import STANDARD
    assert voeu_cadrage(service.store, v._dernier["project_id"], RETRY_FRAMING, v._dernier["id"]) == ("exigence", STANDARD)
    assert not gui.prompts and not service.runs.runs()


def test_mixed_legacy_comparison_preserves_real_question_index(gui):
    p=payload(); real="Quel format conserver ?"; p['questions'].append(real)
    p['choices']=['Q2 | recommander | CSV | simple', 'Q2 | alternative | JSON | structuré']
    service,v=check(gui,p)
    assert v.question_courante.text()==real and v.envoyer_btn.text()=="Envoyer"
    assert 2 in v._boutons_choix and 1 not in v._cadres
    v._boutons_choix[2]['CSV'].click()
    assert not v.confirmer_btn.isEnabled() and v.envoyer_btn.text()=="Relancer l'analyse"
    assert service.choices(v._dernier['id'])=={2:'CSV'}
    with patch.object(v,'_envoyer') as send:
        v.envoyer_btn.click()
    assert 'CSV' in send.call_args.args[0] and LEGACY_Q not in send.call_args.args[0]


def test_real_question_without_system_evidence_stays_a_question(gui):
    p=payload(); p['assumptions']=[]
    _,v=check(gui,p)
    assert v.question_courante.text()==LEGACY_Q and v.envoyer_btn.text()=="Envoyer"
