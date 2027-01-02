"""The timer carries an exact prior agreement, never permission to create one."""
import time
from types import SimpleNamespace

import pytest

from ai_coordinator_gui.services.coordination import CoordinationService
from coordinator import Store
from test_orchestrator import Scripted


@pytest.fixture
def scheduled(tmp_path):
    desk = CoordinationService(Store(tmp_path / "c.db"), tmp_path / "data", [Scripted("a")], tmp_path / "cat.db")
    run = {"state": "delivered", "review": None, "head_sha": "a" * 40, "base_sha": "b" * 40, "project_id": "p"}
    desk.runs.run = lambda _: dict(run)
    desk.pool.eligible = lambda **_: []
    calls = []
    desk.runs.event = lambda *args: calls.append(("event", args))
    desk.engine.independent = lambda _: ([SimpleNamespace(label="autre")], "")
    desk.control_offer = lambda _: None

    def deepen(_, control, *, guard):
        guard(dict(run))
        calls.append("IA")
        return True

    desk.engine.deepen = deepen
    return desk, run, calls


def ticket(desk):
    desk.plan_control("m", time.time() - 10)
    return desk.control_due()


@pytest.mark.parametrize("changed", ["cancel", "revision", "project", "new_agreement", "already_reviewed", "state"])
def test_a_late_timer_cannot_launch_after_its_agreement_changed(scheduled, changed):
    desk, run, calls = scheduled
    old = ticket(desk)
    if changed == "cancel":
        desk.plan_control("m", None)
    elif changed == "revision":
        run["head_sha"] = "c" * 40
    elif changed == "project":
        run["project_id"] = "other"
    elif changed == "new_agreement":
        desk.plan_control("m", time.time() + 3600)
    elif changed == "already_reviewed":
        run["review"] = {"independent": True, "agent": "autre", "commit": run["head_sha"]}
        desk.runs.steps = lambda _: [{"kind": "development", "state": "completed", "agent": "dev"},
                                    {"kind": "review", "state": "completed", "agent": "autre", "level": 3}]
    else:
        run["state"] = "attention"
    before = desk._read(desk._CONTROL_FILE)
    with pytest.raises(ValueError):
        desk.run_control("m", scheduled=old)
    assert calls == [] and desk._read(desk._CONTROL_FILE) == before


def test_a_successful_timer_consumes_only_this_agreement_once(scheduled):
    desk, _, calls = scheduled
    old = ticket(desk)
    assert desk.run_control("m", scheduled=old)
    assert desk.planned_control("m") is None
    with pytest.raises(ValueError):
        desk.run_control("m", scheduled=old)
    assert calls == ["IA"] and desk.control_due() is None


@pytest.mark.parametrize("replace", [False, True])
def test_revocation_or_new_agreement_during_an_attempt_is_not_overwritten(scheduled, replace):
    desk, run, calls = scheduled
    old = ticket(desk)
    def interrupted(_, control, *, guard):
        guard(dict(run))
        calls.append("IA")
        desk.plan_control("m", time.time() + 100 if replace else None)
        raise ValueError("quota")
    desk.engine.deepen = interrupted
    with pytest.raises(ValueError, match="quota"):
        desk.run_control("m", scheduled=old)
    plan = desk._read(desk._CONTROL_FILE)["m"]
    assert calls == ["IA"]
    if replace:
        assert plan["accord"] != old.agreement and plan["essais"] == 0
    else:
        assert plan is None


def test_a_timer_ticket_for_an_earlier_attempt_cannot_retry_immediately(scheduled):
    desk, run, calls = scheduled
    def interrupted(_, control, *, guard):
        guard(dict(run))
        calls.append("IA")
        raise ValueError("quota")
    desk.engine.deepen = interrupted
    old = ticket(desk)
    with pytest.raises(ValueError, match="quota"):
        desk.run_control("m", scheduled=old)
    with pytest.raises(ValueError):
        desk.run_control("m", scheduled=old)
    assert calls == ["IA"]
    for _ in range(2):
        now = desk.planned_control("m") + 1
        current = desk.control_due(now)
        with pytest.raises(ValueError, match="quota"):
            desk.run_control("m", scheduled=current)
    assert calls.count("IA") == 3 and desk.control_due(time.time() + 99999) is None
    assert desk.planned_control("m") is None


def test_an_old_unpinned_plan_never_becomes_an_authorization(scheduled):
    desk, _, calls = scheduled
    desk._save(desk._CONTROL_FILE, "m", {"at": 1, "essais": 0})
    assert desk.planned_control("m") is None and desk.control_due() is None
    assert len(calls) == 1 and calls[0][0] == "event"
    assert desk.control_due() is None and len(calls) == 1


def test_manual_confirmation_still_works_and_pins_the_displayed_revision(scheduled):
    desk, run, calls = scheduled
    with pytest.raises(ValueError):
        desk.run_control("m", expected_head="c" * 40)
    assert calls == []
    assert desk.run_control("m", expected_head=run["head_sha"])
    assert calls == ["IA"] and desk.planned_control("m") is None


def test_scan_does_not_restore_a_revoked_ticket_when_quota_is_unavailable(scheduled):
    desk, _, calls = scheduled
    desk.plan_control("m", time.time() - 10)
    def unavailable(_):
        desk.plan_control("m", None)
        return [], "quota"
    desk.engine.independent = unavailable
    assert desk.control_due() is None and desk.planned_control("m") is None
    assert calls == []


def test_standard_independent_control_stays_valid_but_can_be_deepened(scheduled):
    desk, run, calls = scheduled
    run["review"] = {"independent": True, "agent": "autre", "commit": run["head_sha"], "effective_level": 2}
    desk.runs.steps = lambda _: [{"kind": "development", "state": "completed", "agent": "dev"},
                                 {"kind": "review", "state": "completed", "agent": "autre", "level": 2}]
    assert not desk.advanced_review("m") and desk.mise_en_garde(run) == ""
    assert ticket(desk) is not None and desk.planned_control("m") is not None
    assert "approfondi" in desk.etat_controle("m") and calls == []
