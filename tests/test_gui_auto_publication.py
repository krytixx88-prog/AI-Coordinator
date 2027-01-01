"""Real service and Qt integration path, only temporary local Git remotes."""
import json
from unittest.mock import patch

import pytest

import test_gui_coordination as gui


@pytest.fixture
def mission():
    case = gui.CoordinationGuiTests()
    case.setUp()
    try:
        service = case.vm.coordination
        bare = case.tmp / "publication.git"
        case.sh(case.tmp, "init", "--bare", "-b", "developpement", str(bare))
        case.sh(case.root, "remote", "add", "origin", str(bare))
        case.sh(case.root, "push", "-u", "origin", "developpement")
        project = case.vm.coordination_project_id(case.vm.active_project_id)
        case.questions = []
        framing = service.reflect(project, str(case.root), "Clarifier add")
        run_id = service.confirm(framing, project, str(case.root), "")
        case.attendre(lambda: not service.executing(run_id))
        run = service.runs.run(run_id)
        assert run["state"] == "delivered", run["message"]
        missions = case.win.missions_view
        case.win.navigate_to("missions")
        missions.ouvrir(run_id)
        service._avec_distant.clear()
        missions.recharger()
        case.attendre(lambda: missions._trust is not None and missions.buttons["integrate"].isEnabled())
        yield case, service, missions, run, bare
    finally:
        case.doCleanups()


def head(case, bare):
    return case.sh(bare, "-c", "safe.bareRepository=all", "rev-parse", "developpement")


def test_gui_consent_then_one_integration_click_publishes(mission):
    case, service, view, run, bare = mission
    ident = run["id"]
    before = head(case, bare)
    assert not service.auto_publication_enabled(ident)
    assert not view.publication_choice.isHidden()
    # Declining the initial agreement never enables it.
    with patch.object(view, "_demander", return_value=False):
        view.publication_choice.click()
        case.attendre(lambda: not view._deep_runner.busy())
    assert not service.auto_publication_enabled(ident) and head(case, bare) == before
    asked = []
    with patch.object(view, "_demander", side_effect=lambda title, text, detail="": asked.append((title, text)) or True):
        view.publication_choice.click()
        case.attendre(lambda: service.auto_publication_enabled(ident) and not view._deep_runner.busy())
        assert len(asked) == 1
        assert "developpement" in asked[0][1] and "publication.git" in asked[0][1]
        assert head(case, bare) == before
        saved = json.loads((service.data_dir / "publication.json").read_text(encoding="utf-8"))
        entry = saved[service._publication_key(run)]
        assert set(entry) == {"consent", "remote", "fingerprint"}
        assert "publication.git" not in json.dumps(entry)
        view.buttons["integrate"].click()
        case.attendre(lambda: not view._deep_runner.busy() and service.publication_status(run) is not None)
    assert len(asked) == 2  # initial consent and ordinary integration; no second publishing question
    assert head(case, bare) == run["head_sha"]
    assert service.engine.integrated(ident)
    assert service.publication_status(run)["status"] == "published"
    assert "Publié après intégration" in service.synthese(run)["suite"]
    service.choose_auto_publication(ident)
    assert not service.auto_publication_enabled(ident)


def test_destination_change_and_revocation_fail_closed_without_network(mission):
    case, service, view, run, bare = mission
    ident = run["id"]
    before = head(case, bare)
    offer = service.publication_offer(ident)
    service.choose_auto_publication(ident, offer)
    case.sh(case.root, "remote", "set-url", "--push", "origin", str(case.tmp / "different.git"))
    with pytest.raises(ValueError, match="destination"):
        service.choose_auto_publication(ident, offer)
    with patch.object(service.engine, "publish_integrated", side_effect=AssertionError("not allowed")):
        result = service.integrate_and_publish(ident)
    assert result["status"] == "blocked" and service.engine.integrated(ident)
    assert case.sh(case.root, "rev-parse", "HEAD") == run["head_sha"]
    assert head(case, bare) == before
    assert service.publication_status(run)["status"] == "blocked"
    service.choose_auto_publication(ident)
    with patch.object(service.engine, "publish_integrated", side_effect=AssertionError("revoked")):
        assert service.publish_after_integration(ident)["status"] == "disabled"


def test_failed_publication_is_separate_from_successful_integration(mission):
    case, service, view, run, bare = mission
    ident = run["id"]
    before = head(case, bare)
    service.choose_auto_publication(ident, service.publication_offer(ident))
    with patch.object(service.engine, "publish_integrated",
                      return_value={"status": "failed", "message": "Intégration conservée ; réseau indisponible."}):
        with patch.object(view, "_demander", return_value=True):
            view.buttons["integrate"].click()
            case.attendre(lambda: not view._deep_runner.busy() and service.publication_status(run) is not None)
    assert service.engine.integrated(ident)
    assert head(case, bare) == before
    assert service.publication_status(run)["status"] == "failed"
    assert "réseau indisponible" in service.synthese(run)["suite"]
