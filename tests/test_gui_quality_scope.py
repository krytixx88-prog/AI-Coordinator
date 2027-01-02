"""One proof across surfaces, and project-owned manual checks (QF9 A2/A5)."""
import time
from types import SimpleNamespace as NS

import pytest
pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication, QLabel

from health import check_finding, FINE, CRITICAL, PARTIAL, STALE, UNKNOWN
from ai_coordinator_gui.services.coordination import CoordinationService
from ai_coordinator_gui.views.quality_view import QualityView

SHA = "a" * 40
ARGS = ["pytest", "test_a.py"]
RESULT = {"command": "pytest test_a.py", "argv": ARGS, "status": "passed", "code": 0,
          "duration_s": 1, "output": "1 passed in 1.0s"}


def measure(results, **extra):
    return {"commit": SHA, "at": time.time(), "results": results, **extra}


def checks(m, **extra):
    return {"measure": m, "commit": SHA, "current": True, "commands_match": True,
            "commands": "pytest test_a.py", "branch": "dev", "approved": True, **extra}


def snapshot(name, root=None):
    project = NS(project_id=name, coordination_id=name, name=name, root_path=root or f"/{name}", git_branch="dev")
    return NS(project=project, validation=NS(branch="dev"), display_status="discovery_only",
              suspended=False, cleanup_failed=False)


@pytest.fixture
def desk():
    app = QApplication.instance() or QApplication([])
    stored, calls = {}, []
    service = NS(checks=lambda key, root: stored[key], tests_de_mission=lambda key: None,
                 save_checks=lambda *a: calls.append(("save", *a)), cancel_reflection=lambda: calls.append(("cancel",)))
    page = QualityView(NS(coordination=service, coordination_project_id=lambda key: key))
    yield app, page, stored, calls
    page.close()
    page.deleteLater()
    app.processEvents()


@pytest.mark.parametrize("data, verdict, label", [
    (measure([]), PARTIAL, "à vérifier"),
    (measure([RESULT | {"argv": ["pytest", "--collect-only"], "command": "pytest --collect-only"}]), PARTIAL, "à vérifier"),
    (measure([RESULT | {"code": 1}]), PARTIAL, "à vérifier"),
    (measure([RESULT | {"status": "timeout"}]), PARTIAL, "à vérifier"),
    (measure([RESULT | {"status": "failed", "code": 1, "output": "1 failed in 1.0s"}]), CRITICAL, "échec constaté"),
    (measure([RESULT]), FINE, "réussi"),
    (measure([RESULT], requested_commands=[ARGS, ["pytest", "test_b.py"]]), PARTIAL, "à vérifier"),
])
def test_quality_and_project_share_the_same_truth(desk, data, verdict, label):
    app, page, stored, _ = desk
    stored["A"] = checks(data)
    page.set_project_state(snapshot("A"), ())
    page.show()
    app.processEvents()
    assert check_finding(stored["A"])["etat"] == verdict
    if verdict in (FINE, CRITICAL):
        assert f"Résultat actuel : {label}" in page.tests_result.text()
        assert check_finding(stored["A"])["texte"] in page.tests_result.text()
    else:
        assert page.tests_result.text().startswith("Non vérifié actuellement")
    if verdict == PARTIAL and data["results"]:
        detail = "\n".join(w.text() for w in page.tests_details.body_widget.findChildren(QLabel))
        assert "Vérification non établie" in detail
        assert not any(w.text().startswith("Réussi") for w in page.tests_details.body_widget.findChildren(QLabel))


def test_changed_commands_are_not_proved_by_an_old_measure(desk):
    app, page, stored, _ = desk
    actual = measure([RESULT], requested_commands=[ARGS], root=CoordinationService._measurement_root("/A"))
    service = NS(_read=lambda name: {"A": actual} if name == "mesures.json" else {"A": {}},
                 version=lambda root:(SHA, "dev"), commands=lambda *a: "pytest test_b.py",
                 parse_commands=CoordinationService.parse_commands,
                 _measurement_commands=CoordinationService._measurement_commands,
                 _measurement_key=CoordinationService._measurement_key,
                 _measurement_root=CoordinationService._measurement_root)
    stored["A"] = CoordinationService.checks(service, "A", "/A")
    assert stored["A"]["current"] is True
    assert stored["A"]["commands_match"] is False
    assert check_finding(stored["A"])["etat"] == STALE
    page.set_project_state(snapshot("A"), ())
    page.show()
    app.processEvents()
    assert page.tests_result.text().startswith("Non vérifié actuellement : les commandes ont changé")
    labels = [w.text() for w in page.tests_details.body_widget.findChildren(QLabel)]
    assert any("Ancien résultat" in t for t in labels)
    assert any("(ancienne mesure)" in t for t in labels)
    assert not any(t.startswith("Échec") and "ancienne" not in t for t in labels)
    # Old records without exact argv remain historical, not today's proof.
    actual.pop("requested_commands")
    actual["results"] = [{"command": "pytest test_b.py", "status": "passed"}]
    assert CoordinationService.checks(service, "A", "/A")["commands_match"] is None
    assert check_finding(CoordinationService.checks(service, "A", "/A"))["etat"] == PARTIAL


def test_measurement_activity_and_edit_drafts_follow_only_own_project(desk, monkeypatch):
    app, page, stored, calls = desk
    stored["A"] = checks(None, commands="pytest test_a.py")
    stored["B"] = checks(None, commands="pytest test_b.py")
    pending, running = [], [False]

    def start(work, done, failed):
        running[0] = True
        pending.append((work, done, failed))
        return True

    monkeypatch.setattr(page._tests, "busy", lambda: running[0])
    monkeypatch.setattr(page._tests, "start", start)
    page.set_project_state(snapshot("A"), ())
    page.show()
    app.processEvents()
    page.tests_edit.setPlainText("pytest test_a.py -q")
    page.set_project_state(snapshot("A"), ())   # refresh cannot erase unsubmitted input
    assert page.tests_edit.toPlainText() == "pytest test_a.py -q"
    page.tests_run_btn.click()
    assert page.tests_stop_btn.isVisible()
    assert "En cours" in page.tests_live.text()
    assert page.tests_edit.toPlainText() == "pytest test_a.py -q"  # not reset to old command

    page.set_project_state(snapshot("B"), ())
    assert "autre projet" in page.tests_live.text()
    assert not page.tests_stop_btn.isVisible()
    assert not page.tests_run_btn.isEnabled()
    page._stop_tests()
    assert ("cancel",) not in calls
    page.tests_edit.setPlainText("pytest test_b.py -k nouveau")
    page.set_project_state(snapshot("A"), ())
    assert page.tests_stop_btn.isVisible()
    assert page.tests_edit.toPlainText() == "pytest test_a.py -q"
    page.set_project_state(snapshot("B"), ())
    assert page.tests_edit.toPlainText() == "pytest test_b.py -k nouveau"

    stored["A"] = checks(measure([RESULT]), commands="pytest test_a.py -q")
    running[0] = False
    pending[0][1](stored["A"]["measure"])  # result A arrives while B is active
    assert "Vérification terminée" not in page.tests_live.text()
    assert not page.tests_live.text()
    assert page.tests_edit.toPlainText() == "pytest test_b.py -k nouveau"
    assert "Aucun résultat" in page.tests_result.text()
    page.set_project_state(snapshot("A"), ())
    assert "Vérification terminée" in page.tests_live.text()
    assert "1/1 commandes réussies" in page.tests_result.text()
    assert page.tests_edit.toPlainText() == "pytest test_a.py -q"
    page.set_project_state(snapshot("B"), ())
    assert "Vérification terminée" not in page.tests_live.text()
    assert page.tests_edit.toPlainText() == "pytest test_b.py -k nouveau"


def test_foundations_and_action_context_do_not_create_a_separate_success(tmp_path, monkeypatch):
    from workspace import foundations, _tests
    (tmp_path / "test_a.py").write_text("def test_a(): pass\n")
    bad = measure([RESULT | {"code": 1}], requested_commands=[ARGS])
    known = checks(bad)
    row = next(r for r in foundations(tmp_path, {}, checks=known)["rows"] if r[0] == "Validation")
    assert row[1] != "ok"
    assert check_finding(known)["texte"] in row[2]
    import workspace
    monkeypatch.setattr(workspace, "git", lambda *_args: "")
    facts = _tests(tmp_path, bad)
    assert ": vérification non établie" in facts or ": vérification incomplète" in facts
    assert "pytest test_a.py : réussi" not in facts
    assert "0/1 commandes réussies" in facts


def test_two_checkouts_keep_independent_measures_even_with_same_project_id():
    key = CoordinationService._measurement_key
    root_a, root_b = "/a", "/b"
    data = {
        key("P", root_a): measure([RESULT], requested_commands=[ARGS], root=CoordinationService._measurement_root(root_a)),
        key("P", root_b): measure([RESULT | {"status": "failed", "code": 1}], requested_commands=[ARGS],
                                 root=CoordinationService._measurement_root(root_b)),
    }
    service = NS(_read=lambda name: data if name == "mesures.json" else {},
                 version=lambda root:(SHA, "dev"), commands=lambda *a: "pytest test_a.py",
                 parse_commands=CoordinationService.parse_commands,
                 _measurement_commands=CoordinationService._measurement_commands,
                 _measurement_key=CoordinationService._measurement_key,
                 _measurement_root=CoordinationService._measurement_root)
    assert check_finding(CoordinationService.checks(service, "P", root_a))["etat"] == FINE
    assert check_finding(CoordinationService.checks(service, "P", root_b))["etat"] == CRITICAL
    assert check_finding(CoordinationService.checks(service, "P", "/new"))["etat"] == UNKNOWN
    assert check_finding(CoordinationService.checks(service, "P", root_a))["etat"] == FINE


def test_measured_checkout_keeps_proof_and_does_not_replace_a_newer_command():
    key = CoordinationService._measurement_key
    measured, saved = {}, [[ARGS[0], ARGS[1]]]
    newer = ["pytest", "test_new.py"]

    def engine_measure(root, parsed, stop, watch):
        if root == "/a":
            # A choice saved while the original test is running must take priority.
            saved[:] = [newer]
        return measure([RESULT | {"argv": parsed[0], "command": " ".join(parsed[0])}])

    def remember(project, commands, personal):
        saved[:] = commands

    service = NS(parse_commands=CoordinationService.parse_commands,
                 _measurement_key=key,
                 _measurement_root=CoordinationService._measurement_root,
                 _measurement_commands=CoordinationService._measurement_commands,
                 _reflection=NS(clear=lambda:None), refresh_history=lambda root:None,
                 _personnelle=lambda *a:True, _saved_commands=lambda project:([list(x) for x in saved], True),
                 engine=NS(measure=engine_measure), _remember=remember,
                 _check_tool_commands=lambda *a, **k: CoordinationService._check_tool_commands(service, *a, **k),
                 _save=lambda name, k, value: measured.__setitem__(k, value),
                 _read=lambda name: measured if name == "mesures.json" else {},
                 version=lambda root:(SHA, "dev"), commands=lambda *a:" ".join(saved[0]))
    CoordinationService.measure_tests(service, "P", "/a", "pytest test_a.py")
    assert saved == [newer]
    assert check_finding(CoordinationService.checks(service, "P", "/a"))["etat"] == STALE
    CoordinationService.measure_tests(service, "P", "/b", "pytest test_new.py")
    assert check_finding(CoordinationService.checks(service, "P", "/b"))["etat"] == FINE
    assert measured[key("P", "/a")]["requested_commands"] == [ARGS]
    assert measured[key("P", "/b")]["requested_commands"] == [newer]
