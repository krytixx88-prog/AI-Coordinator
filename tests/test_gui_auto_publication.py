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


@pytest.fixture
def other_mission(mission):
    """Deuxième fiche synthétique dans les vrais registres du profil de recette."""
    case, service, view, run, _ = mission
    payload = {field: [] for field in service.store.FRAMING_FIELDS}
    payload.update(objective="Autre mission", acceptance=["Autre critere"])
    fid = service.store.add_framing(run["project_id"], "Autre mission", payload)
    service.store.decide_framing(fid, "approved", "Moi", "ok")
    data = {**run, "id": "autre-mission-test", "framing_id": fid, "title": "Autre mission",
            "branch": "aic/autre", "message": "Autre resultat", "report": ""}
    data = {k: json.dumps(v) if k in service.runs.JSON and v is not None else v for k,v in data.items()}
    service.runs.create(data, [])
    view.recharger()
    case.attendre(lambda: not view._trust_runner.busy())
    return service.runs.run(data["id"])


def test_accord_integration_refuse_si_selection_change(mission, other_mission):
    case, service, view, run, bare = mission
    before = head(case, bare)
    def changer(*_):
        view.ouvrir(other_mission["id"])
        return True
    with patch.object(view, "_demander", side_effect=changer), \
            patch.object(service, "integrate_and_publish") as integrate:
        view.buttons["integrate"].click()
    integrate.assert_not_called()
    assert view._run_id == other_mission["id"] and head(case, bare) == before
    assert not service.engine.integrated(run["id"])


def test_accord_integration_refuse_si_revision_change(mission):
    case, service, view, run, bare = mission
    before = head(case, bare)
    def changer(*_):
        service.runs.update_run(run["id"], head_sha=run["base_sha"])
        return True
    with patch.object(view, "_demander", side_effect=changer), \
            patch.object(service, "integrate_and_publish") as integrate:
        view.buttons["integrate"].click()
    integrate.assert_not_called()
    assert head(case, bare) == before


def test_consentement_publication_ne_signe_pas_apres_changement_mission(mission, other_mission):
    case, service, view, run, bare = mission
    before = head(case, bare)
    def changer(*_):
        view.ouvrir(other_mission["id"])
        return True
    with patch.object(view, "_demander", side_effect=changer), \
            patch.object(service, "choose_auto_publication", wraps=service.choose_auto_publication) as choose:
        view.publication_choice.click()
        case.attendre(lambda: not view._deep_runner.busy())
    choose.assert_not_called()
    assert not service.auto_publication_enabled(run["id"]) and head(case, bare) == before


def test_resultat_async_publication_reste_sur_sa_mission(mission, other_mission):
    import threading
    case, service, view, run, bare = mission
    ident = run["id"]
    service.choose_auto_publication(ident, service.publication_offer(ident))
    done, release = threading.Event(), threading.Event()
    real = service.integrate_and_publish
    def operation(run_id):
        result = real(run_id)
        done.set()
        assert release.wait(20)
        return result
    with patch.object(service, "integrate_and_publish", side_effect=operation), \
            patch.object(view, "_demander", return_value=True):
        try:
            view.buttons["integrate"].click()
            case.attendre(done.is_set)
            view.ouvrir(other_mission["id"])
            assert not view.deep_text.text()
        finally:
            release.set()
            case.attendre(lambda: not view._deep_runner.busy())
    assert view._run_id == other_mission["id"] and not view.deep_text.text()
    assert service.publication_status(run)["status"] == "published" and head(case,bare) == run["head_sha"]
    assert service.publication_status(other_mission) is None
    view.ouvrir(ident)
    assert "Publi\u00e9 apr\u00e8s int\u00e9gration" in view.publication_text.text()


def test_offre_envoi_et_controle_obsolete_ne_modifie_pas_autre_fiche(mission, other_mission):
    from types import SimpleNamespace
    _, service, view, run, _ = mission
    view.ouvrir(other_mission["id"])
    view.deep_text.setText("Message de la seconde fiche")
    with patch.object(view, "_demander", return_value=True) as ask, \
            patch.object(service.engine, "carried_text", return_value=""), \
            patch.object(view, "controler") as control:
        view._envoyer(run["id"], {})
        assert view.deep_text.text() == "Message de la seconde fiche"
        view._proposer_controle(run["id"], [SimpleNamespace(label="Autre IA")], "", None)
    ask.assert_not_called(); control.assert_not_called()
    assert view.deep_text.text() == "Message de la seconde fiche"


def test_arret_modal_ne_cible_pas_la_nouvelle_mission(mission, other_mission):
    _, service, view, run, _ = mission
    def changer(*_):
        view.ouvrir(other_mission["id"])
        return True
    with patch.object(view, "_demander", side_effect=changer), patch.object(service, "stop") as stop:
        view._arreter()
    stop.assert_not_called()


def test_accord_integration_refuse_si_projet_change_avant_actualisation(mission):
    case, service, view, run, bare = mission
    before = head(case, bare)
    other = case.tmp / "autre-projet"
    other.mkdir()
    def changer(*_):
        case.vm.add_project(name="Autre projet", root_path=str(other))
        # The active project can change before Missions has received its refresh.
        assert view._run_id == run["id"]
        return True
    with patch.object(view, "_demander", side_effect=changer), \
            patch.object(service, "integrate_and_publish") as integrate:
        view.buttons["integrate"].click()
    integrate.assert_not_called()
    assert head(case, bare) == before


def test_modales_de_commande_et_relecture_ne_survivent_pas_au_changement(mission, other_mission):
    from types import SimpleNamespace
    from PySide6.QtWidgets import QInputDialog
    _, service, view, run, _ = mission
    ident = run["id"]
    def changer(*_):
        view.ouvrir(other_mission["id"])
        return True
    with patch.object(QInputDialog, "getText", side_effect=lambda *a: ("autre commande", changer())), \
            patch.object(service, "change_commands") as commands:
        view._modifier_tests()
    commands.assert_not_called()
    view.ouvrir(ident)
    with patch.object(view, "_demander", side_effect=changer), patch.object(view, "controler") as control:
        view._proposer_controle(ident, [SimpleNamespace(label="Autre IA")], "", None)
    control.assert_not_called()
    view.ouvrir(ident)
    with patch.object(view, "_demander", side_effect=changer), patch.object(service, "plan_control") as plan:
        view._annuler_controle()
    plan.assert_not_called()


def test_controle_deja_autorise_ne_change_pas_la_mission_affichee(mission, other_mission):
    case, service, view, run, _ = mission
    view.ouvrir(other_mission["id"])
    view.deep_text.setText("Message de la seconde fiche")
    from types import SimpleNamespace
    # The fixture normally has an adequate review; exercise a mission that needs one.
    service.runs.update_run(run["id"], review={**run["review"], "independent": False})
    service.plan_control(run["id"], 1.0)
    with patch.object(service.pool, "eligible", return_value=[]), \
            patch.object(service.engine, "independent", return_value=([SimpleNamespace(label="autre")], "")):
        ticket = service.control_due()
    assert ticket.run_id == run["id"]
    with patch.object(service, "run_control", return_value=True) as control, \
            patch.object(service, "each_minute", return_value=([], ticket, [])):
        case.win._resume_due()
        case.attendre(lambda: control.called and not view._deep_runner.busy())
    assert control.call_count == 1 and control.call_args.args[0] == run["id"]
    assert control.call_args.kwargs["scheduled"] == ticket
    assert view._run_id == other_mission["id"]
    assert view.deep_text.text() == "Message de la seconde fiche"


def test_message_publication_obsolete_sur_revision_changee_ne_devient_pas_preuve(mission):
    case, service, view, run, _ = mission
    ident = run["id"]
    scope = view._selection_scope()
    service.choose_auto_publication(ident, service.publication_offer(ident))
    published = service.integrate_and_publish(ident)
    assert published["status"] == "published"
    assert service.publication_status(run) == published
    service.runs.update_run(ident, head_sha=run["base_sha"])
    view._publication_finished(scope, published)
    assert not view.deep_text.text()
    assert service.publication_status(service.runs.run(ident)) is None
