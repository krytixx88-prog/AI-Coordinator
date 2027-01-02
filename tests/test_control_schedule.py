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


@pytest.fixture
def auto_bureau(world, tmp_path):
    import subprocess
    from agents import AgentStatus
    from test_orchestrator import TEST, good, sh
    dev = Scripted("dev", build=good)
    other, late = Scripted("other"), Scripted("late")
    other.reads_quota = late.reads_quota = True  # this fake provider reads a live plan, unlike Claude's historical limits
    other.state = late.state = AgentStatus("unavailable", "attend")
    service = CoordinationService(world.store, tmp_path / "auto-data", [dev, other, late], tmp_path / "auto-cat.db")
    service.pool.set_enabled("dev", True)
    service.pool.set_enabled("other", True)
    service.pool.set_enabled("late", False)
    def create(opt_in=True, followups=False):
        payload = {f: [] for f in world.store.FRAMING_FIELDS}
        payload.update(objective="Clarifier add", acceptance=["add fonctionne"], lots=["Lot A"])
        if followups:
            payload["method"] = ["route | ajouter | - | Reste à faire : Documenter add"]
        framing = world.store.add_framing(world.project, "Réparer add", payload)
        before = sh(world.root, "rev-parse", "HEAD")
        run_id = service.confirm(framing, world.project, str(world.root), subprocess.list2cmdline(TEST),
                                 controle_auto=opt_in, enchainer=followups)
        service._active[run_id][0].join(60)
        assert not service.executing(run_id)
        run = service.runs.run(run_id)
        assert run["state"] == "delivered" and not run["review"]["independent"]
        assert sh(world.root, "rev-parse", "HEAD") == before
        return run_id, before
    yield service, dev, other, late, create
    for thread, control in service._active.values():
        control.stop()
        thread.join(15)


def test_auto_deepens_only_originally_authorized_safe_agent(auto_bureau, world):
    from agents import AgentStatus
    from test_orchestrator import sh
    service, dev, other, late, create = auto_bureau
    run_id, before = create()
    grant = service.runs.run(run_id)["tools"]["controle_auto"]
    assert grant["state"] == "pending" and grant["agents"] == ["dev", "other"]
    other.state = late.state = AgentStatus("ready", "ok", paid_credits=False)
    service.pool.set_enabled("late", True)
    service.pool._cache.clear()
    ticket = service.control_due()
    assert ticket and ticket.run_id == run_id
    assert service.auto_control_state(service.runs.run(run_id)) == "planned"
    assert service.run_control(run_id, scheduled=ticket)
    run = service.runs.run(run_id)
    assert service.auto_control_state(run) == "completed" and service.advanced_review(run_id)
    assert other.calls == ["review"] and late.calls == []
    assert service.control_due() is None
    assert sh(world.root, "rev-parse", "HEAD") == before


@pytest.mark.parametrize("paid", [None, True])
def test_auto_never_calls_unknown_or_paid_or_newly_enabled_reviewer(auto_bureau, paid):
    from agents import AgentStatus
    service, _, other, late, create = auto_bureau
    run_id, _ = create()
    other.state = AgentStatus("ready", "coût", paid_credits=paid)
    late.state = AgentStatus("ready", "ok", paid_credits=False)
    service.pool.set_enabled("late", True)
    service.pool._cache.clear()
    assert service.control_due() is None
    assert service.auto_control_state(service.runs.run(run_id)) == "blocked"
    assert service.control_due() is None and other.calls == late.calls == []


def test_auto_revoke_after_scan_cannot_rearm_or_call(auto_bureau):
    from agents import AgentStatus
    service, _, other, late, create = auto_bureau
    run_id, _ = create()
    other.state = AgentStatus("ready", "ok", paid_credits=False)
    service.pool._cache.clear()
    ticket = service.control_due()
    assert ticket
    service.plan_control(run_id, None)
    with pytest.raises(ValueError):
        service.run_control(run_id, scheduled=ticket)
    assert service.auto_control_state(service.runs.run(run_id)) == "revoked"
    assert service.control_due() is None and other.calls == late.calls == []


def test_no_opt_in_no_automatic_review(auto_bureau):
    from agents import AgentStatus
    service, _, other, late, create = auto_bureau
    run_id, _ = create(opt_in=False)
    other.state = AgentStatus("ready", "ok", paid_credits=False)
    service.pool._cache.clear()
    assert "controle_auto" not in service.runs.run(run_id)["tools"]
    assert service.control_due() is None and other.calls == late.calls == []


def test_auto_rechecks_cost_between_scan_and_provider_call(auto_bureau, monkeypatch):
    from agents import AgentStatus
    service, _, other, late, create = auto_bureau
    run_id, _ = create()
    old = service.runs.run(run_id)["review"]
    other.state = AgentStatus("ready", "ok", paid_credits=False)
    service.pool._cache.clear()
    ticket = service.control_due()
    assert ticket
    status = service.pool.status
    refreshed = []
    def change(agent_id, *, refresh=False):
        if agent_id == "other" and refresh:
            other.state = AgentStatus("ready", "supplément activé", paid_credits=True)
            refreshed.append(True)
        return status(agent_id, refresh=refresh)
    monkeypatch.setattr(service.pool, "status", change)
    with pytest.raises(ValueError):
        service.run_control(run_id, scheduled=ticket)
    assert refreshed and other.calls == late.calls == []
    assert service.runs.run(run_id)["review"] == old
    assert service.auto_control_state(service.runs.run(run_id)) == "failed"


@pytest.mark.parametrize("changed", ["integrated", "locked", "spent"])
def test_auto_rechecks_result_gate_at_claim_after_scan(auto_bureau, monkeypatch, changed):
    from agents import AgentStatus
    service, _, other, _, create = auto_bureau
    run_id, _ = create()
    other.state = AgentStatus("ready", "ok", paid_credits=False)
    service.pool._cache.clear()
    ticket = service.control_due()
    assert ticket
    if changed == "integrated":
        monkeypatch.setattr(service.engine, "integrated", lambda _: "integrated after scan")
    elif changed == "locked":
        monkeypatch.setattr(service.engine, "reserves", lambda _: ([], ["new lock"]))
    else:
        service.runs.update_run(run_id, spent=1.0)
    with pytest.raises(ValueError):
        service.run_control(run_id, scheduled=ticket)
    assert other.calls == [] and service.planned_control(run_id) is None
    assert service.auto_control_state(service.runs.run(run_id)) == ("skipped" if changed == "integrated" else "blocked")
    assert service.control_due() is None


def test_withdrawal_after_completed_review_preserves_proof_but_prevents_successor_auto_grant(auto_bureau, world):
    from agents import AgentStatus
    from test_orchestrator import TEST
    import subprocess
    service, _, other, _, create = auto_bureau
    run_id, _ = create(followups=True)
    other.state = AgentStatus("ready", "ok", paid_credits=False)
    service.pool._cache.clear()
    ticket = service.control_due()
    assert ticket and service.run_control(run_id, scheduled=ticket)
    reviewed = service.runs.run(run_id)
    assert service.auto_control_state(reviewed) == "completed" and service.advanced_review(run_id)
    # The control completed while the withdrawal dialog was open: the same SHA/state is still displayed.
    service.plan_control(run_id, None)
    withdrawn = service.runs.run(run_id)
    assert withdrawn["review"] == reviewed["review"] and service.advanced_review(run_id)
    assert service.auto_control_state(withdrawn) == "completed" and withdrawn["tools"]["controle_auto"]["retire"] is True
    objective = withdrawn["tools"]["objectif"]
    payload = {f: [] for f in world.store.FRAMING_FIELDS}
    payload.update(objective="Documenter add", acceptance=["add fonctionne"], lots=["Documenter add"])
    framing = world.store.add_framing(world.project, service._demande_suite(objective), payload)
    successor = service.confirm(framing, world.project, str(world.root), subprocess.list2cmdline(TEST), accord=objective["accord"])
    assert "controle_auto" not in service.runs.run(successor)["tools"]


def test_historical_claude_limits_are_not_a_fresh_no_overage_proof():
    from agents import ClaudeAgent
    from orchestrator import Orchestrator
    import time
    agent = object.__new__(ClaudeAgent)  # parse historical data only; never authenticate or call a model
    agent.model, agent.effort = "opus", "high"
    now = time.time()
    old = {"status": "allowed", "overageStatus": "rejected", "lu_a": now - 30 * 86400,
           "resetsAt": now - 25 * 86400,
           "unifiedWindows": {"five_hour": {"resetsAt": now - 29 * 86400, "utilization": .9}}}
    status = agent.read_limits(old, now=now)
    assert status.ready and status.paid_credits is False
    assert not Orchestrator._no_extra_review_cost(agent, status)


def test_explicit_manual_review_can_replace_auto_plan_without_treating_stale_subscription_as_free(auto_bureau):
    from agents import AgentStatus
    service, _, other, _, create = auto_bureau
    run_id, _ = create()
    other.state = AgentStatus("ready", "ok", paid_credits=False)
    service.pool._cache.clear()
    assert service.control_due()
    other.reads_quota = False  # provider has only historical subscription status now
    assert service.run_control(run_id, expected_head=service.runs.run(run_id)["head_sha"])
    assert other.calls == ["review"] and service.auto_control_state(service.runs.run(run_id)) == "revoked"
    assert service.advanced_review(run_id)


def test_auto_rechecks_live_subscription_immediately_before_call(auto_bureau, monkeypatch):
    from agents import AgentStatus
    service, _, other, _, create = auto_bureau
    run_id, _ = create()
    other.state = AgentStatus("ready", "ok", paid_credits=False)
    service.pool._cache.clear()
    ticket = service.control_due()
    assert ticket
    status = service.pool.status
    refreshes = []
    def change(agent_id, *, refresh=False):
        if agent_id == "other" and refresh:
            refreshes.append(True)
            if len(refreshes) >= 2:
                other.state = AgentStatus("ready", "supplément activé après sélection", paid_credits=True)
        return status(agent_id, refresh=refresh)
    monkeypatch.setattr(service.pool, "status", change)
    with pytest.raises(ValueError):
        service.run_control(run_id, scheduled=ticket)
    assert len(refreshes) >= 2 and other.calls == []
    assert service.auto_control_state(service.runs.run(run_id)) == "failed"


def test_auto_successful_but_unproved_review_does_not_report_approval_or_retry(auto_bureau, monkeypatch):
    from agents import AgentStatus
    service, _, other, _, create = auto_bureau
    run_id, _ = create()
    other.state = AgentStatus("ready", "ok", paid_credits=False)
    service.pool._cache.clear()
    ticket = service.control_due()
    assert ticket
    before = service.runs.run(run_id)["review"]
    def unproved(run_id, control, *, guard):
        guard(service.runs.run(run_id))
        return True  # no fault found, but no new strict proof exists
    monkeypatch.setattr(service.engine, "deepen", unproved)
    with pytest.raises(ValueError, match="non concluant"):
        service.run_control(run_id, scheduled=ticket)
    run = service.runs.run(run_id)
    assert run["review"] == before and not service.advanced_review(run_id)
    assert service.auto_control_state(run) == "failed" and service.control_due() is None


def test_auto_missing_persisted_ticket_fails_closed_instead_of_rearming(auto_bureau):
    from agents import AgentStatus
    service, _, other, _, create = auto_bureau
    run_id, _ = create()
    other.state = AgentStatus("ready", "ok", paid_credits=False)
    service.pool._cache.clear()
    assert service.control_due()
    service._save(service._CONTROL_FILE, run_id, None)
    assert service.control_due() is None and service.auto_control_state(service.runs.run(run_id)) == "failed"
    assert service.control_due() is None and other.calls == []


def test_withdrawal_after_skipped_control_keeps_history_and_marks_agreement_retired(scheduled):
    desk, run, calls = scheduled
    original = {"id": "g", "origine": "f", "projet": "p", "scope": "objective", "agents": ["a"], "state": "skipped"}
    run["tools"] = {"controle_auto": original}
    def update(_, *, outils):
        run["tools"] = outils(run["tools"])
    desk.runs.update_run = update
    desk.plan_control("m", None)
    assert run["tools"]["controle_auto"] == {**original, "retire": True}
    assert desk.auto_control_state(run) == "skipped"
    assert len(calls) == 1 and calls[0][0] == "event"
    desk.plan_control("m", None)
    assert len(calls) == 1  # idempotent and historical proof retained
