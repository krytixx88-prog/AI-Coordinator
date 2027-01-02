"""A measured zero plus an unmeasured cost is not proof of no expense."""
from copy import deepcopy
from threading import RLock
from types import SimpleNamespace
from unittest.mock import Mock
import time

import pytest

from ai_coordinator_gui.services.coordination import CoordinationService
from ai_coordinator_gui.services.objectifs import ObjectifsMixin, Arret


class ObjectiveDesk(ObjectifsMixin):
    def __init__(self, state, *, spent=0.0, unknown="Claude"):
        self._init_objectifs()
        self.state = state
        self.run = {"id": "m", "project_id": "p", "state": "delivered", "spent": spent, "spent_unknown": unknown,
                    "tools": {"objectif": {"accord": "f", "rang": 1, "total": 2, "reste": ["suite"]}}}
        self.runs = SimpleNamespace(runs=lambda *args, **kw: [self.run] if not args else [], run=lambda _: self.run)
        self.engine = SimpleNamespace(reserves=Mock(return_value=([], [])), integrated=Mock(return_value=False))
        self._suivante = Mock()
        self.notes = []

    def auto_control_state(self, run):
        return self.state

    def advanced_review(self, *args, **kwargs):
        return True

    def _note_objectif(self, run_id, dit, **changes):
        self.notes.append(dit)
        self.run["tools"]["objectif"].update(dit=dit, **changes)


@pytest.mark.parametrize("state", ["pending", "planned", "completed", "skipped", "revoked", ""])
def test_objective_unknown_cost_stops_even_with_review_or_no_reserves(state):
    desk = ObjectiveDesk(state)
    assert "vérifiable" in desk.dit_objectif(desk.run) and "sans nouvelle confirmation" not in desk.dit_objectif(desk.run)
    assert desk.enchainer() is None and not desk.suite_en_attente(desk.run)
    assert not desk._suivante.called and not desk.engine.reserves.called
    assert len(desk.notes) == 1 and "coût" in desk.notes[0] and "entraîné une dépense" not in desk.notes[0]
    assert desk.enchainer() is None and len(desk.notes) == 1


def test_objective_known_zero_retains_normal_chaining_and_measured_spend_has_distinct_message():
    desk = ObjectiveDesk("completed", unknown="")
    assert desk.enchainer() == "m"
    desk._fil_suite.join(5)
    desk._suivante.assert_called_once_with("m")
    desk = ObjectiveDesk("completed", spent=.01, unknown="")
    assert desk.enchainer() is None and "entraîné une dépense" in desk.notes[0]
    desk = ObjectiveDesk("completed", spent=.004, unknown="Claude")
    assert desk.enchainer() is None and "0,004 €" in desk.notes[0] and "non vérifiable" in desk.notes[0]


def test_objective_worker_rechecks_cost_before_new_framing():
    desk = ObjectiveDesk("completed", unknown="")
    prior = deepcopy(desk.run)
    desk.run["spent_unknown"] = "Claude"  # appeared after the timer's initial read
    with pytest.raises(Arret, match="vérifiable"):
        desk._cadrer_suite(prior, prior["tools"]["objectif"])


@pytest.fixture
def memory_control():
    def make(unknown=""):
        service = object.__new__(CoordinationService)
        grant = {"id": "g", "origine": "f", "projet": "p", "scope": "objective", "agents": ["a"], "state": "pending"}
        run = {"id": "m", "project_id": "p", "state": "delivered", "head_sha": "a" * 40, "base_sha": "b" * 40,
               "spent": 0.0, "spent_unknown": unknown, "review": None, "tools": {"controle_auto": grant}}
        saved, events, calls = {}, [], []
        service._accord_lock, service._revus = RLock(), {}
        service._read = lambda _: deepcopy(saved)
        service._save = lambda _, key, value: saved.update({key: deepcopy(value)})
        def update(_, *, outils):
            run["tools"] = outils(deepcopy(run["tools"]))
        service.runs = SimpleNamespace(runs=lambda **_: [deepcopy(run)], run=lambda _: deepcopy(run),
                                       update_run=update, event=lambda _, msg: events.append(msg))
        service.advanced_review = lambda *a, **k: False
        service.engine = SimpleNamespace(reserves=lambda _: ([], []), integrated=lambda _: False,
                                         _review_candidates=lambda *a: [SimpleNamespace(id="a")],
                                         independent=lambda *a, **k: ([1], ""))
        service.pool = SimpleNamespace(status=Mock())
        service.control_offer = Mock(return_value=None)
        def deepen(_, control, *, guard):
            calls.append(guard(deepcopy(run)))
            run["spent_unknown"] = "a"
            raise ValueError("provider refused cost unknown")
        service.engine.deepen = deepen
        return service, run, saved, calls, events
    return make


def test_control_unknown_cost_before_scan_is_blocked_without_provider(memory_control):
    service, run, saved, calls, events = memory_control("Claude")
    assert service.control_due() is None and service.auto_control_state(run) == "blocked"
    assert not saved and not calls and not service.pool.status.called
    assert "vérifiable" in events[-1]


def test_control_unknown_cost_after_scan_is_rechecked_at_claim(memory_control):
    service, run, saved, calls, events = memory_control()
    ticket = service.control_due()
    assert ticket
    run["spent_unknown"] = "a"
    with pytest.raises(ValueError, match="vérifiable"):
        service.run_control("m", scheduled=ticket)
    assert not calls and service.auto_control_state(run) == "blocked" and service.control_due() is None


def test_control_attempt_with_new_unknown_cost_is_terminal_not_retried(memory_control):
    service, run, saved, calls, _ = memory_control()
    ticket = service.control_due()
    assert ticket
    with pytest.raises(ValueError, match="cost unknown"):
        service.run_control("m", scheduled=ticket)
    assert calls == [("a",)] and run["spent_unknown"] == "a"
    assert service.auto_control_state(run) == "blocked" and saved["m"] is None
    assert not service.control_offer.called and service.control_due(time.time() + 99999) is None


@pytest.mark.parametrize("spent, unknown", [(0.01, ""), (0.0, "Claude")])
def test_due_ia_resume_with_nonzero_or_unknown_cost_stops_before_status_or_start(spent, unknown):
    service = object.__new__(CoordinationService)
    run = {"id": "m", "state": "suspended", "auto_resume": 1, "spent": spent, "spent_unknown": unknown,
           "waiting": {"level": 3}, "resume_at": 1, "resumes": 0, "resumed_at": 0, "message": "quota"}
    service._balaye, service._active, service._relues = True, {}, {}
    service.executing = lambda _: False
    service.runs = SimpleNamespace(runs=lambda *, states: [deepcopy(run)] if "suspended" in states else [],
                                update_run=lambda _, **k: run.update(k), event=Mock())
    service.engine = SimpleNamespace(settle=Mock())
    service.pool = SimpleNamespace(eligible=Mock(return_value=[]), status=Mock(), select=Mock(return_value=object()))
    service.start = Mock()
    assert service.resume_due() == [] and not service.start.called and not service.pool.select.called
    assert run["auto_resume"] == 0 and run["resume_at"] is None
    assert service.runs.event.call_count == 1 and service.resume_due() == []
    assert service.runs.event.call_count == 1


def test_automatic_successor_confirmation_checks_latest_cost_before_approval_or_creation(monkeypatch):
    import toolbox
    service = object.__new__(CoordinationService)
    prior = {"id": "m", "spent": 0.0, "spent_unknown": "", "tools": {}}
    latest = {**prior, "spent_unknown": "Claude"}
    objective = {"accord": "f"}
    framing = {"id": "next", "decision": None, "payload": {"lots": ["suite"]}}
    service._accord_lock = RLock()
    service.parse_commands = lambda _: []
    service.commande_illisible = lambda _: False
    service.runs = SimpleNamespace(run_for_framing=lambda _: None, run=lambda _: deepcopy(latest))
    service._objectif_repris = lambda *a: (prior, objective)
    service._poursuivre = lambda *a: prior
    service._check_tool_commands = Mock()
    service.catalogue = Mock()
    service.store = SimpleNamespace(framings=lambda _: [framing], decide_framing=Mock())
    monkeypatch.setattr(toolbox, "mission_tools", lambda *a: {"blocked": []})
    service.refresh_history = Mock()
    service.tests_prets = lambda *a: None
    service._personnelle = lambda *a: False
    service.choices = lambda *_: {}
    service._mission_reference = Mock()
    service.engine = SimpleNamespace(create=Mock())
    with pytest.raises(Arret, match="vérifiable"):
        service.confirm("next", "p", "synthetic", "", accord="f")
    assert not service.store.decide_framing.called and not service.engine.create.called


def test_generic_recovered_checkpoint_with_unknown_cost_can_still_resume_local_work():
    from run_store import RECOVERED_CLOSED_MESSAGE
    service = object.__new__(CoordinationService)
    run = {"id": "m", "state": "suspended", "auto_resume": 1, "spent": 0.0, "spent_unknown": "Claude",
           "waiting": None, "resume_at": None, "resumes": 0, "resumed_at": 0, "message": RECOVERED_CLOSED_MESSAGE}
    service._balaye, service._active, service._relues = True, {}, {}
    service.executing = lambda _: False
    service.runs = SimpleNamespace(runs=lambda *, states: [deepcopy(run)] if "suspended" in states else [],
                                update_run=lambda _, **k: run.update(k), event=Mock())
    service.engine = SimpleNamespace(settle=Mock())
    service.pool = SimpleNamespace(select=Mock())
    service.start = Mock()
    assert service.resume_due() == ["m"] and not service.pool.select.called
    service.start.assert_called_once_with("m", alone=True)
    assert run["resumes"] == 1 and run["auto_resume"] == 1
