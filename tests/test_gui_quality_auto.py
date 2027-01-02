"""Automatic mission selection must not be presented as no tests, or trigger a full suite."""
from types import SimpleNamespace as NS

import pytest
pytest.importorskip("PySide6")
from ai_coordinator_gui.services.coordination import CoordinationService
from test_gui_quality_scope import desk, checks, snapshot, SHA

DETECTED = [["python", "-m", "pytest", "-q", "--import-mode=importlib", "tests", "executor/tests", "qualification"]]


def test_auto_detection_is_separate_from_saved_commands_and_proof(tmp_path, monkeypatch):
    import orchestrator
    calls=[]
    monkeypatch.setattr(orchestrator, "detect_commands", lambda root: calls.append(root) or DETECTED)
    service=NS(_read=lambda _: {}, version=lambda _: (SHA,"dev"), commands=lambda *_: "auto",
               parse_commands=CoordinationService.parse_commands,
               _measurement_commands=CoordinationService._measurement_commands,
               _measurement_key=CoordinationService._measurement_key,
               _measurement_root=CoordinationService._measurement_root,
               measure_tests=lambda *_a, **_kw: pytest.fail("unexpected execution"))
    data=CoordinationService.checks(service,"A",str(tmp_path))
    assert data["commands"]=="auto" and data["automatic"]
    assert data["detected_commands"].endswith("tests executor/tests qualification")
    assert data["measure"] is None and data["commands_match"] is None
    kind,report=CoordinationService.lancer_action_directe(service,"A",str(tmp_path),"tests")
    assert kind=="outil" and report["status"]=="inconnu"
    assert "Tests détectés" in report["raison"] and "Aucun test lancé" in report["raison"]
    assert calls==[str(tmp_path),str(tmp_path)]
    service.commands=lambda *_:"pytest test_a.py -q"
    data=CoordinationService.checks(service,"A",str(tmp_path))
    assert not data["automatic"] and data["commands"]=="pytest test_a.py -q"
    assert data["detected_commands"]=="" and len(calls)==2


def test_auto_button_opens_readonly_candidates_and_never_runs(desk,monkeypatch):
    app,page,stored,calls=desk
    stored["A"]=checks(None,commands="auto",automatic=True,detected_commands="python -m pytest -q tests")
    monkeypatch.setattr(page._tests,"start",lambda *_: pytest.fail("unexpected measurement"))
    page.set_project_state(snapshot("A"),())
    page.show();app.processEvents()
    assert "Tests détectés" in page.tests_state.text() and "mission" in page.tests_state.text()
    assert page.tests_edit.toPlainText()=="auto"
    assert page.tests_run_btn.text()=="Choisir un contrôle"
    assert page.tests_detected.isReadOnly()
    assert page.tests_detected.toPlainText()=="python -m pytest -q tests"
    page.tests_run_btn.click()
    assert page.tests_diagnostic.is_expanded()
    assert "Aucune vérification lancée" in page.tests_live.text()
    assert page.tests_edit.toPlainText()=="auto" and not calls
    assert "Aucun résultat mesuré" in page.tests_result.text()
    page.tests_edit.setPlainText("pytest tests/test_a.py -q")
    assert page.tests_run_btn.text()=="Lancer maintenant"


@pytest.mark.parametrize("detected,error,phrase",[("",False,"Aucun test reconnu"),("",True,"Détection indisponible")])
def test_auto_discovery_absence_is_not_an_execution(desk,detected,error,phrase):
    app,page,stored,calls=desk
    stored["A"]=checks(None,commands="auto",automatic=True,detected_commands=detected,detection_error=error)
    page.set_project_state(snapshot("A"),())
    page.show();app.processEvents()
    assert phrase in page.tests_state.text()
    assert page.tests_run_btn.text()=="Choisir un contrôle"
    assert page.tests_detected.isHidden()
    page.tests_run_btn.click()
    assert page.tests_diagnostic.is_expanded() and not calls


def test_manual_measure_refuses_auto_before_any_execution(tmp_path):
    service=NS(parse_commands=CoordinationService.parse_commands)
    with pytest.raises(ValueError,match="commande ciblée"):
        CoordinationService.measure_tests(service,"A",str(tmp_path),"auto",explicit=True)
