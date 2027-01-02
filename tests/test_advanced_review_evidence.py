"""An independent opinion is not automatically an advanced opinion."""
from copy import deepcopy

import pytest

from agents import Model
from orchestrator import advanced_independent_review, advanced_review_for, ADVANCED, STANDARD
from test_orchestrator import Scripted, good, step, world


@pytest.fixture
def evidence():
    head = "a" * 40
    run = {"head_sha": head, "base_sha": "b" * 40,
           "review": {"agent": "reviewer", "commit": head, "independent": True}}
    steps = [{"kind": "development", "state": "completed", "agent": "dev", "level": 1},
             {"kind": "review", "state": "completed", "agent": "reviewer", "level": 3}]
    return run, steps


def test_legacy_step_proves_actual_advanced_level_without_rewriting_history(evidence):
    run, steps = evidence
    before = deepcopy((run, steps))
    assert advanced_review_for(run, steps)
    assert (run, steps) == before
    run["review"]["effective_level"] = ADVANCED
    assert advanced_review_for(run, steps)


@pytest.mark.parametrize("case", ["standard", "economy", "missing", "bool", "string", "incomplete", "wrong_agent",
                                   "stale", "bounded", "not_independent", "author", "partial_author",
                                   "unknown_author", "adopted_author", "no_authors", "wrong_level", "duplicate", "no_step", "unknown_new"])
def test_only_exact_independent_advanced_review_is_proved(evidence, case):
    run, steps = evidence
    review, check, maker = run["review"], steps[-1], steps[0]
    if case in ("standard", "economy", "missing", "bool", "string"):
        check["level"] = {"standard": 2, "economy": 1, "missing": None, "bool": True, "string": "3"}[case]
    elif case == "incomplete":
        check["state"] = "running"
    elif case == "wrong_agent":
        check["agent"] = "someone"
    elif case == "stale":
        review["commit"] = "c" * 40
    elif case == "bounded":
        review["bounded_independent"] = True
    elif case == "not_independent":
        review["independent"] = False
    elif case == "author":
        maker["agent"] = "reviewer"
    elif case == "partial_author":
        maker["detail"] = {"auteurs": [["reviewer", "m", 1]]}
    elif case == "unknown_author":
        steps.append({"kind": "development", "state": "completed", "agent": ""})
    elif case == "adopted_author":
        steps.append({"kind": "development", "state": "completed", "agent": "local"})
    elif case == "no_authors":
        steps.pop(0)
    elif case == "wrong_level":
        review["effective_level"] = 2
    elif case == "duplicate":
        steps.append(dict(check))
    elif case == "no_step":
        steps.pop()
    else:
        review["effective_level"] = None
    assert not advanced_review_for(run, steps)
    if case in ("standard", "economy", "missing"):
        assert advanced_independent_review(review)  # historical full independent review remains true


def test_effective_level_saved_from_real_selected_step_then_deepened(world):
    dev = Scripted("dev", advanced=False, build=good)
    reviewer = Scripted("reviewer", plan=[step(0, difficulty="simple")])
    reviewer.models = (Model("courant", STANDARD, "", "", "", ""),
                       Model("avance", ADVANCED, "", "", "", ""))
    chain, run_id = world(dev, reviewer)
    assert chain.execute(run_id) == "delivered"
    run, steps = world.runs.run(run_id), world.runs.steps(run_id)
    assert run["review"]["independent"] and run["review"]["effective_level"] == STANDARD
    assert not advanced_review_for(run, steps)
    assert chain.deepen(run_id)
    run, steps = world.runs.run(run_id), world.runs.steps(run_id)
    assert run["review"]["effective_level"] == ADVANCED and advanced_review_for(run, steps)
