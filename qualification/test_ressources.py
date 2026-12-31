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

def _review_results():
    return [dict(name=name, variant=variant, public_before=1, public_after=0,
                 oracle_code=0 if variant=='correct' else 1, model='local',
                 model_digest='a'*64, cost=0, approved=variant=='correct',
                 detected=variant=='defect')
            for name in ('libelle','dernier_indice','intervalle') for variant in ('correct','defect')]


@pytest.mark.parametrize('bad', ['none','false_positive','false_negative','refusal','cost','alias','missing','simulation','no_mxc'])
def test_local_review_qualification_requires_all_pairs_and_real_evidence(bad):
    from qualification.ressources import qualification_controle_borne
    results=_review_results()
    if bad == 'false_positive': results[1]['approved']=True
    if bad == 'false_negative': results[0]['approved']=False
    if bad == 'refusal': results[1]['detected']=False
    if bad == 'cost': results[0]['cost']=None
    if bad == 'alias': results[0]['model_digest']='b'*64
    if bad == 'missing': results.pop()
    outcome=qualification_controle_borne(results,reelle=bad!='simulation',mxc=bad!='no_mxc',model='local',digest='a'*64)
    assert outcome['qualified'] is (bad=='none')

def test_remote_sku_qualification_never_invents_digest_or_advanced_level():
    from qualification.ressources import qualification_controle_externe
    model='opencode/deepseek-v4.1-flash-free'
    rows=[dict(r,model=model,model_digest=None) for r in _review_results()]
    proof=qualification_controle_externe(rows,reelle=True,mxc=True,model=model)
    assert proof['qualified'] and proof['advanced'] is False
    rows[0]['model_digest']='a'*64
    assert not qualification_controle_externe(rows,reelle=True,mxc=True,model=model)['qualified']
    rows[0]['model_digest']=None
    rows[1]['approved']=True
    assert not qualification_controle_externe(rows,reelle=True,mxc=True,model=model)['qualified']
