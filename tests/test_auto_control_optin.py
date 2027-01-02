"""Opt-in belongs to an exact framing; objective waiting is not completion."""
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from ai_coordinator_gui.services.objectifs import ObjectifsMixin
from ai_coordinator_gui.services.coordination import CoordinationService
import test_gui_coordination as gui


class ObjectiveDesk(ObjectifsMixin):
    """Only the service boundary is simulated; the real objective gate runs."""
    def __init__(self, state, *, proof=False, reserves=([], []), spent=0):
        self._init_objectifs()
        self.state, self.proof = state, proof
        self.run = {"id": "m", "project_id": "p", "state": "delivered", "spent": spent,
                    "tools": {"objectif": {"accord": "a", "rang": 1, "total": 2, "reste": ["suite"]}}}
        self.runs = SimpleNamespace(runs=lambda *args, **kw: [self.run] if not args else [], run=lambda _: self.run)
        self.engine = SimpleNamespace(reserves=Mock(return_value=reserves), integrated=Mock(return_value=False))
        self.revoke_auto_control = Mock()
        self._suivante = Mock()
        self.notes = []

    def auto_control_state(self, run):
        return self.state

    def advanced_review(self, *args, **kwargs):
        return self.proof

    def _note_objectif(self, run_id, dit, **changes):
        self.notes.append(dit)
        self.run["tools"]["objectif"].update(dit=dit, **changes)

    def wait_thread(self):
        if self._fil_suite is not None:
            self._fil_suite.join(5)


@pytest.mark.parametrize("state", ["pending", "planned"])
def test_objective_waits_for_an_authorized_review_then_can_continue(state):
    desk = ObjectiveDesk(state, reserves=(["reserve"], []))
    assert desk.enchainer() is None and desk.enchainer() is None
    assert not desk.notes and not desk._suivante.called and not desk.engine.reserves.called
    assert "attente" in desk.dit_objectif(desk.run) and desk.suite_en_attente(desk.run)
    desk.state, desk.proof = "completed", True
    desk.engine.reserves.return_value = ([], [])
    assert desk.enchainer() == "m"
    desk.wait_thread()
    desk._suivante.assert_called_once_with("m")


@pytest.mark.parametrize("state", ["blocked", "failed"])
def test_failed_advanced_review_stops_the_objective_even_without_reserves(state):
    desk = ObjectiveDesk(state)
    assert desk.enchainer() is None and not desk.suite_en_attente(desk.run)
    assert "contrôle approfondi" in desk.notes[0] and not desk._suivante.called
    assert desk.enchainer() is None and len(desk.notes) == 1
    desk = ObjectiveDesk(state, proof=True)
    assert desk.enchainer() == "m"
    desk.wait_thread()


@pytest.mark.parametrize("state", ["completed", "revoked"])
def test_finished_or_revoked_agreement_keeps_normal_reserve_gate(state):
    desk = ObjectiveDesk(state, reserves=(["reserve"], []))
    assert desk.enchainer() is None and "réserves" in desk.notes[0]
    desk = ObjectiveDesk(state)
    assert desk.enchainer() == "m"
    desk.wait_thread()


def test_pending_review_does_not_hide_an_actual_cost_stop():
    desk = ObjectiveDesk("pending", spent=1)
    assert desk.enchainer() is None and "dépense" in desk.notes[0]


def test_stopping_the_objective_revokes_only_its_auto_control_agreement():
    desk = ObjectiveDesk("pending")
    desk.arreter_suite("m")
    desk.revoke_auto_control.assert_called_once_with("m", objective_only=True)
    assert desk._arret_suite.is_set() and not desk.suite_en_attente(desk.run)
    assert desk.enchainer() is None


@pytest.fixture
def case(monkeypatch):
    # The GUI exercises the service interface; a pending/blocked state is not a real provider call.
    monkeypatch.setattr(CoordinationService, "auto_control_state", lambda self, run: None, raising=False)
    monkeypatch.setattr(CoordinationService, "revoke_auto_control", lambda *a, **k: None, raising=False)
    gui_case = gui.CoordinationGuiTests()
    gui_case.setUp()
    try:
        gui_case.questions = []
        yield gui_case
    finally:
        gui_case.doCleanups()


def test_checkbox_never_carries_consent_to_a_new_framing_or_hidden_control(case):
    view, service = case.view, case.vm.coordination
    assert view.controle_auto.isHidden()
    case.envoyer("Clarifier add")
    assert not view.controle_auto.isHidden() and not view.controle_auto.isChecked()
    assert "sans frais" in view.controle_auto.text() and "enchaînement" in view.controle_auto.toolTip()
    with patch.object(service, "confirm", side_effect=ValueError("test : aucune mission créée")) as confirm:
        view._confirmer()
        assert "controle_auto" not in confirm.call_args.kwargs
        view.controle_auto.setChecked(True)
        view._confirmer()
        assert confirm.call_args.kwargs["controle_auto"] is True
        view.controle_auto.hide()
        view._confirmer()
        assert "controle_auto" not in confirm.call_args.kwargs
        view.controle_auto.setProperty("cadrage", "autre")
        view.controle_auto.show()
        view._confirmer()
        assert "controle_auto" not in confirm.call_args.kwargs
    view.controle_auto.setChecked(True)
    before = view._dernier["id"]
    view.nouvelle_btn.click()
    case.envoyer("Nouvelle demande indépendante")
    assert view._dernier["id"] != before and not view.controle_auto.isChecked()
    assert not view.controle_auto.isHidden()
    view.idee_edit.setPlainText("Réponse non envoyée")
    assert view.controle_auto.isHidden()
    view.idee_edit.clear()
    assert not view.controle_auto.isHidden()
    # A foundations-only proposal is never an auto-control consent.
    view._dernier["payload"]["lots"] = []
    view._dernier["payload"]["method"] = ["route | ajouter | - | Fondations"]
    view._boutons()
    assert view.controle_auto.isHidden()


def _standard_review_fixture(service, run_id):
    """The scripted delivery is truly advanced; represent a historical standard independent review instead."""
    from agents import ADVANCED, STANDARD
    run = service.runs.run(run_id)
    assert service.advanced_review(run_id, run=run)
    step, = [s for s in service.runs.steps(run_id) if s["kind"] == "review"]
    assert step["level"] == ADVANCED and run["review"]["independent"] is True
    service.runs.update_step(step["id"], level=STANDARD)
    service.runs.update_run(run_id, review=run["review"] | {"effective_level": STANDARD})
    assert not service.advanced_review(run_id)


def test_pending_consent_can_be_withdrawn_before_a_timer_exists(case):
    service = case.vm.coordination
    case.envoyer("Clarifier add")
    case.view.confirmer_btn.click()
    run = service.runs.runs()[0]
    case.attendre(lambda: not service.executing(run["id"]))
    _standard_review_fixture(service, run["id"])
    missions = case.win.missions_view
    case.win.navigate_to("missions")
    missions.ouvrir(run["id"])
    with patch.object(service, "auto_control_state", return_value="pending"), \
            patch.object(service, "planned_control", return_value=None):
        missions._tick()
        assert not missions.wait_off.isHidden()
        assert "accord" in missions.wait_off.text()
        with patch.object(missions, "_demander", return_value=True), patch.object(service, "plan_control") as cancel:
            missions.wait_off.click()
        cancel.assert_called_once_with(run["id"], None)


@pytest.mark.parametrize("scope", [None, "mission", "objective"])
def test_gui_confirmation_persists_only_the_chosen_auto_control_scope(case, scope):
    service = case.vm.coordination
    old = case.agent.frame
    case.agent.frame = lambda cwd, prompt: old(cwd, prompt) | {"method": ["route | ajouter | - | Reste à faire : Documenter add"]}
    case.envoyer("Clarifier add")
    framing_id = case.view._dernier["id"]
    case.view.controle_auto.setChecked(scope is not None)
    case.view.enchainer.setChecked(scope == "objective")
    case.view.confirmer_btn.click()
    run = service.runs.run_for_framing(framing_id)
    assert run is not None
    case.attendre(lambda: not service.executing(run["id"]))
    run = service.runs.run(run["id"])
    grant = run["tools"].get("controle_auto")
    if scope is None:
        assert grant is None
    else:
        assert grant["scope"] == scope and grant["origine"] == framing_id and grant["projet"] == run["project_id"]
        assert grant["state"] == "pending"  # no scheduler or real provider is asked in this test


@pytest.mark.parametrize("size", [(960, 640), (1240, 800)])
def test_control_agreement_and_withdrawal_stay_visible_at_top_of_missions(case, size):
    from PySide6.QtWidgets import QScrollArea
    from PySide6.QtGui import QAccessible

    service = case.vm.coordination
    case.envoyer("Clarifier add")
    case.view.confirmer_btn.click()
    run = service.runs.runs()[0]
    case.attendre(lambda: not service.executing(run["id"]))
    _standard_review_fixture(service, run["id"])
    view = case.win.missions_view
    case.win.navigate_to("missions")
    view.ouvrir(run["id"])
    case.attendre(lambda: not view._trust_runner.busy())
    case.win.resize(*size)
    view._trust[1]["a_approfondir"] = True

    def visible(widget):
        return widget.isVisible() and widget.visibleRegion().boundingRect().contains(widget.rect())
    for state, planned, short in (("pending", None, "en attente"),
                                 ("planned", 1234567890, "programmé"),
                                 ("revoked", None, "retiré")):
        with patch.object(service, "auto_control_state", return_value=state), \
                patch.object(service, "planned_control", return_value=planned):
            view._tick()
            view.findChild(QScrollArea).verticalScrollBar().setValue(0)
            case.app.processEvents()
            assert visible(view.buttons["integrate"]) and visible(view.buttons["deepen"])
            if state == "revoked":
                assert view.wait_off.isHidden()
            else:
                assert visible(view.wait_off) and "Retirer" in view.wait_off.text()
                accessible = QAccessible.queryAccessibleInterface(view.wait_off)
                assert accessible.text(QAccessible.Text.Name) == view.wait_off.text()
            assert short in view.control_status.text() and visible(view.control_status)
    with patch.object(service.runs, "runs", return_value=[]):
        view.recharger()
        assert view.control_footer.isHidden()
