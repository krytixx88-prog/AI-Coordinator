import pytest

from qualification.ressources import qualification_par_nature


def stage(*, status="ok", validated=True, cost=0.0):
    return {"status": status, "validated": validated, "cost": cost}


def test_simulated_results_never_qualify_resources():
    results = qualification_par_nature(
        {name: stage() for name in ("lecture", "cadrage", "developpement", "correction", "controle")},
        reelle=False,
        mxc=True,
    )
    assert all(not result["qualified"] for result in results.values())
    assert all("aucun essai réel" in result["reason"] for result in results.values())


@pytest.mark.parametrize(
    "result,reelle,mxc",
    [
        (stage(), False, True),
        (stage(), True, False),
        (stage(validated=False), True, True),
        (stage(status="error"), True, True),
        (stage(cost=None), True, True),
        (stage(cost=False), True, True),
        (stage(cost=0.01), True, True),
    ],
)
def test_task_kind_requires_live_mxc_checked_zero_cost_evidence(result, reelle, mxc):
    results = qualification_par_nature({"lecture": result}, reelle=reelle, mxc=mxc)
    assert not results["lecture"]["qualified"]
    assert not results["cadrage"]["qualified"]


def test_each_task_kind_is_qualified_independently():
    results = qualification_par_nature(
        {
            "lecture": stage(),
            "cadrage": stage(validated=False),
            "developpement": stage(status="error"),
            "correction": stage(cost=None),
            "controle": stage(),
        },
        reelle=True,
        mxc=True,
    )
    assert results["lecture"]["qualified"]
    assert not results["cadrage"]["qualified"]
    assert not results["ecriture"]["qualified"]
    assert not results["correction"]["qualified"]
    assert results["controle"]["qualified"]


def test_nested_run_cost_is_transmitted_to_the_qualification_contract():
    results = qualification_par_nature(
        {"lecture": {"status": "ok", "validated": True, "detail": {"cost": 0.0}}},
        reelle=True,
        mxc=True,
    )
    assert results["lecture"]["qualified"]
    assert results["lecture"]["cost_zero_confirmed"]
