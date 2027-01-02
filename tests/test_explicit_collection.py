import pytest
import orchestrator
from coordinator import Store
from test_orchestrator import Scripted, good, verdict, world, TEST

COMMAND = 'python -m pytest --collect-only -q'
IDEA = 'Renomme le fichier. La commande ' + COMMAND + ' doit fonctionner sans erreur.'
CRITERION = 'La commande ' + chr(96) + COMMAND + chr(96) + ' se termine avec un code de sortie 0.'

def test_actual_ficsit_formulation_preserves_confirmed_collection():
    assert orchestrator.requested_collections(IDEA, [CRITERION]) == [COMMAND.split()]

@pytest.mark.parametrize('idea,criterion', [
    ('Ne lance pas la commande ' + COMMAND + '.', CRITERION),
    (IDEA, 'Verifier les tests.'),
    (IDEA, 'Ne pas executer ' + chr(96) + COMMAND + chr(96) + '.'),
    (IDEA.replace('-q', '-Q'), CRITERION.replace('-q', '-Q')),
    (IDEA + ' Ne la lance pas.', CRITERION),
    (IDEA + ' Ne la lance jamais.', CRITERION),
    (IDEA + ' Ne jamais executer cette commande.', CRITERION),
    (IDEA + " N'ex\u00e9cute pas la commande.", CRITERION),
    (IDEA + ' Do not execute this check.', CRITERION),
    (IDEA + ' Execution interdite.', CRITERION),
    (IDEA + ' Ne lance aucune verification.', CRITERION),
    (IDEA, 'La commande ' + chr(96) + COMMAND + ' --ignore=tests' + chr(96) + ' doit passer.'),
    (IDEA + ' Ne lance pas les tests.', CRITERION),
    ('La commande python -m pytest --collect-only -q && autre doit fonctionner.', CRITERION),
    ('La commande python -m pytest --collect-only -q tests/a.py doit fonctionner.', CRITERION),
])
def test_command_not_inferred_without_precise_positive_user_requirement(idea, criterion):
    assert orchestrator.requested_collections(idea, [criterion]) == []

def test_successful_requested_collection_does_not_count_as_executed_tests_or_block_delivery():
    result = {'command': COMMAND, 'argv': COMMAND.split(), 'status': 'passed', 'code': 0,
              'criterion_collection': True, 'output': '1717 tests collected in 4.97s'}
    assert orchestrator.collection_proved(result) == 1717
    assert not orchestrator.verification_finished(result)
    assert not orchestrator.launched(result)
    assert not orchestrator.Orchestrator._cut({'tests': {'results': [result]}})
    assert '1717' in orchestrator.outcome_text([result])
    for change in ({'code': 2}, {'output': '1717 tests collected, 2 errors in 4s'}, {'enceinte': True},
                   {'criterion_collection': False}, {'output': 'aucun resultat'}):
        rejected = result | change
        assert not orchestrator.collection_proved(rejected)
        assert orchestrator.Orchestrator._cut({'tests': {'results': [rejected]}})

def test_confirmed_collection_is_executed_before_reviewer_without_agent_request(world):
    def reviewed(_):
        return verdict() | {'criteria': [{'criterion': CRITERION, 'status': 'met', 'evidence': 'collecte'}]}
    developer=Scripted('dev',build=good)
    reviewer=Scripted('judge',review=reviewed)
    chain,_=world(developer,reviewer,prepare=False)
    payload={f: [] for f in Store.FRAMING_FIELDS}
    payload.update(objective='Corriger add',acceptance=[CRITERION],lots=['Lot A'])
    frame=world.store.add_framing(world.project,IDEA,payload)
    world.store.decide_framing(frame,'approved','Moi','ok')
    rid=chain.create(frame,world.root,[TEST])
    assert chain.execute(rid)=='delivered'
    run=world.runs.run(rid)
    rows=run['tests']['results']
    assert len(rows)==2
    exact=next(r for r in rows if r.get('criterion_collection'))
    assert exact['argv'][1:]==COMMAND.split()[1:]
    assert exact['code']==0 and orchestrator.collection_proved(exact)==1
    assert not orchestrator.verification_finished(exact)
    assert any(orchestrator.verification_finished(r) for r in rows)
    assert run['review']['independent']

@pytest.mark.parametrize('criteria,exclusions', [
    ([CRITERION, 'Ne la lance jamais.'], []),
    (['Ne la lance jamais.', CRITERION], []),
    ([CRITERION], ['Ne la lance jamais.']),
])
def test_any_conflicting_approved_criterion_or_exclusion_vetoes_collection(criteria, exclusions):
    assert orchestrator.requested_collections(IDEA, criteria, exclusions) == []


def test_no_saved_frame_store_never_authorises_supplemental_collection():
    engine=object.__new__(orchestrator.Orchestrator)
    assert engine._requested_collections({"framing_id": "unavailable"}) == []
