"""Demandes et missions : dire les faits sans accorder de travail implicite."""
from unittest.mock import patch
from pathlib import Path

import pytest
from PySide6.QtWidgets import QLabel
from test_gui_context_layout import gui, capture, settle
from coordinator import Store

REF = "a" * 40 + ":src/rapport.py : lot 1/4 non analysé (notes d’analyse non substantielles)"


@pytest.fixture(autouse=True)
def _native_fonts_for_capture():
    import os
    if os.environ.get("AIC_CONTEXT_CAPTURES"):
        from PySide6.QtWidgets import QApplication
        from PySide6.QtGui import QFontDatabase
        app = QApplication.instance() or QApplication([])
        for font in ("segoeui.ttf", "segoeuib.ttf", "segoeuisl.ttf", "seguisb.ttf"):
            assert QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts" / font)) >= 0
        yield app
    else:
        yield


def _capture(gui, name):
    import os
    if os.environ.get("AIC_CONTEXT_CAPTURES"):
        for width, height in ((960, 640), (1240, 800)):
            settle(gui, width, height)
            capture(gui, f"{name}-{width}x{height}")


def _draft(gui, **extra):
    service = gui.vm.coordination
    project = gui.vm.coordination_project_id(gui.vm.active_project_id)
    payload = {field: [] for field in Store.FRAMING_FIELDS + Store.OPTIONAL_FRAMING_FIELDS}
    payload.update(objective="Synthèse locale partielle pour le rapport", missing_sources=[REF],
                   acceptance=["Prix affiché sans perte"])
    payload.update(extra)
    ident = service.store.add_framing(project, "Corriger le coût dans le rapport", payload, gratuit="exigence")
    gui.win.navigate_to("scoping")
    gui.view.recharger()
    gui.app.processEvents()
    assert gui.view._dernier["id"] == ident
    return service


def test_internal_incomplete_is_retry_not_user_question(gui):
    service = _draft(gui)
    view = gui.view
    assert view._statut.text() == "Analyse incomplète"
    assert view.saisie_titre.text() == "Précision facultative"
    assert view.envoyer_btn.text() == "Relancer l'analyse"
    assert not view.confirmer_btn.isEnabled() and view.controle_auto.isHidden()
    assert not view.question_courante.isVisible()
    _capture(gui,"relance-interne")
    assert not any(REF in label.text() for label in view.findChildren(QLabel) if label.isVisible())
    assert any(REF in label.text() for label in view.findChildren(QLabel))
    with patch.object(view, "_envoyer") as send:
        view.envoyer_btn.click()
    from ai_coordinator_gui.views.scoping_view import RETRY_FRAMING
    send.assert_called_once_with(RETRY_FRAMING)
    assert not service.runs.runs() and not gui.prompts
    from agents import STANDARD
    from reflection import voeu_cadrage
    assert voeu_cadrage(service.store, view._dernier["project_id"], RETRY_FRAMING, view._dernier["id"]) == ("exigence", STANDARD)


def test_real_question_remains_a_decision_even_with_unanalysed_lot(gui):
    service = _draft(gui, questions=["Quel nom conserver ?"])
    view = gui.view
    assert view.question_courante.text() == "Quel nom conserver ?"
    assert view.envoyer_btn.text() == "Envoyer"
    assert not view.confirmer_btn.isEnabled() and "décision" in view._statut.text().lower()
    assert not service.runs.runs()


def test_missing_source_and_absent_criteria_do_not_forge_an_internal_lot():
    from ai_coordinator_gui.views.scoping_view import cadrage_gaps
    missing = "src/absent.py : source explicite indisponible localement"
    assert cadrage_gaps({"missing_sources": [missing], "acceptance": [], "lots": ["Corriger"]}) == ([], [missing], False)
    assert cadrage_gaps({"missing_sources": [], "acceptance": [], "lots": ["Corriger"]}) == ([], [], True)
    assert cadrage_gaps({"missing_sources": ["Une IA dit lot non analysé"]}) == ([], ["Une IA dit lot non analysé"], False)


def test_paused_current_advanced_proof_and_reserve_override_stale_waiting_label(gui):
    service = gui.vm.coordination
    gui.questions = []
    gui.win.navigate_to("scoping")
    gui.envoyer("Clarifier add")
    gui.view.confirmer_btn.click()
    run = service.runs.runs()[0]
    gui.attendre(lambda: not service.executing(run["id"]))
    run = service.runs.run(run["id"])
    assert service.advanced_review(run["id"], run=run)
    issue = {"severity":"minor", "fix":False, "nature":"resultat_faux", "usage":False,
             "file":"calc.py", "description":"Ambiguïté Unicode", "consequence":"Le montant peut être faux.",
             "reproduction":"Cas fictif", "evidence":"Preuve fictive"}
    review = run["review"] | {"issues":[issue]}
    grant = {"id":"a", "origine":run["framing_id"], "projet":run["project_id"], "scope":"mission", "agents":["relecteur"], "state":"pending"}
    message = "Contrôle indépendant obtenu. Réserve Unicode confirmée ; correction à autoriser avant livraison."
    service.runs.update_run(run["id"], state="suspended", message=message, review=review,
                            outils=lambda t:t | {"controle_auto":grant})
    gui.win.navigate_to("missions"); view=gui.win.missions_view;view.ouvrir(run["id"])
    assert "réserve à traiter" in view.now_title.text() and "Le montant peut être faux" in view.now_text.text()
    assert "Reprendre ne garantit pas" in view.now_text.text()
    assert "obtenu sur cette version" in view.control_status.text() and not view.wait_off.isHidden()
    assert view.buttons["integrate"].isHidden()
    persisted = service.runs.run(run["id"])
    assert persisted["state"] == "suspended" and service.auto_control_state(persisted) == "pending"
    with patch.object(view, "_demander", return_value=False) as consent, patch.object(service, "start") as start:
        view.buttons["resume"].click()
    consent.assert_called_once()
    assert "ne garantit pas" in consent.call_args.args[1] and not start.called
    service.runs.update_run(run["id"], outils=lambda t:t | {"controle_auto":grant | {"state":"revoked"}})
    view._tick()
    assert "obtenu sur cette version" in view.control_status.text() and "retiré" in view.control_status.text()
    assert view.wait_off.isHidden()
    _capture(gui,"reserve-et-retrait")
    service.runs.update_run(run["id"], outils=lambda t:t | {"controle_auto":grant})
    service.runs.update_run(run["id"], review=review | {"commit":run["base_sha"]})
    view._tick()
    assert "obtenu sur cette version" not in view.control_status.text() and "en attente" in view.control_status.text()


def test_mixed_sources_require_real_information_not_blank_retry(gui):
    missing = "src/absent.py : source explicite indisponible localement"
    service = _draft(gui, missing_sources=[REF, missing])
    view = gui.view
    assert view._statut.text() == "Sources à vérifier"
    assert view.envoyer_btn.text() == "Envoyer"
    assert view.saisie_titre.text() != "Précision facultative"
    _capture(gui,"sources-mixtes")
    assert not view.confirmer_btn.isEnabled()
    with patch.object(view, "_envoyer") as send:
        view.envoyer_btn.click()
    assert not send.called or send.call_args.args == ("",)
    assert not service.runs.runs()


def test_internal_marker_on_whitelisted_system_sources_only():
    from ai_coordinator_gui.views.scoping_view import cadrage_gaps
    local = "inventaire local en lecture seule : lot 1/4 non analysé (réponse inutilisable)"
    unknown = "fichier externe caché : lot 1/4 non analysé (réponse inutilisable)"
    fake = "inventaire local en lecture seule : lot 1/4 non analysé (donnée à demander)"
    assert cadrage_gaps({"missing_sources":[local]}) == ([local],[],True)
    assert cadrage_gaps({"missing_sources":[local,unknown,fake]}) == ([local],[unknown,fake],False)
