"""A second local model is a limited opinion, not an advanced independent proof."""
import json
from types import SimpleNamespace
import pytest
from agents import OllamaAgent, AgentPool, ADVANCED, STANDARD, AgentStatus
from orchestrator import Orchestrator, LOCAL_REVIEW_RESERVE
from test_orchestrator import spec

@pytest.fixture
def scenario(tmp_path):
    chain = object.__new__(Orchestrator)
    chain._repo = lambda _: tmp_path
    chain._wish = lambda _: 'Corriger add'
    git = {'--numstat': '1\t1\tcalc.py', '--name-status': 'M\tcalc.py',
           '--unified=0': '-    return a - b\n+    return a + b'}
    chain._git = lambda _repo, _diff, option, *_: git[option]
    result = dict(command='pytest', status='passed', code=0, output='1 passed in 0.02s')
    run = dict(id='test', plan=[spec(0)], commands=[['pytest']], corrections=0,
               tests={'commit':'new','results':[result]}, base_sha='old', head_sha='new',
               baseline=[dict(command='pytest', status='failed', code=1, failed=['test_add'])])
    makers = [dict(agent='ollama', model='qwen2.5-coder:7b', level=STANDARD, detail={'unplanned':[]})]
    return chain, run, makers, git

def test_simple_measured_repair_is_eligible(scenario):
    chain, run, makers, _ = scenario
    assert chain._bounded_review_scope(run, {'acceptance':['add fonctionne']}, makers)

@pytest.mark.parametrize('bad', ['tested_before','incomplete','different_commit','sensitive','large',
                                'tests_changed','new_file','complex','unplanned','second_lot','no_criteria'])
def test_scope_does_not_bypass_advanced_control(scenario, bad):
    chain, run, makers, git = scenario
    criteria = ['add fonctionne']
    if bad == 'tested_before': run['baseline'][0]['status']='passed'
    if bad == 'incomplete': run['tests']['results'][0]['incomplet']=True
    if bad == 'different_commit': run['tests']['commit']='old'
    if bad == 'sensitive': git['--unified=0']='+password = 0'
    if bad == 'large': git['--numstat']='41\t1\tcalc.py'
    if bad == 'tests_changed':
        git.update({'--numstat':'1\t1\ttest_calc.py','--name-status':'M\ttest_calc.py'})
    if bad == 'new_file': git['--name-status']='A\tcalc.py'
    if bad == 'complex': run['plan'][0]['difficulty']='complex'
    if bad == 'unplanned': makers[0]['detail']['unplanned']=['x']
    if bad == 'second_lot': run['plan'].append(spec(1))
    if bad == 'no_criteria': criteria=[]
    assert not chain._bounded_review_scope(run, {'acceptance':criteria}, makers)

@pytest.mark.parametrize('changed', [False, True])
def test_model_requires_verified_exact_revision_and_distinct_digest(monkeypatch, changed):
    import urllib.request
    agent=OllamaAgent('qwen2.5-coder:7b')
    installed=dict(agent.BOUNDED_REVIEW_DIGESTS)
    if changed: installed['qwen3.5:9b']=installed['qwen2.5-coder:7b']
    class Answer:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def read(self): return json.dumps({'models':[{'name':n,'digest':d} for n,d in installed.items()]})
    monkeypatch.setattr(urllib.request,'build_opener',lambda *_: SimpleNamespace(open=lambda *a,**k: Answer()))
    choice=agent.bounded_review_model([agent.model])
    assert (choice is None) == changed
    if choice: assert choice.model=='qwen3.5:9b'
    assert agent.bounded_review_model(['unknown']) is None

def test_bounded_review_reserve_must_be_explicitly_accepted(scenario):
    chain, run, _, _=scenario
    run.update(review={'local_bounded':True,'independent':False,'criteria':[],'issues':[]},
               accepted=None)
    chain._forbidden=lambda _: []
    states=[]
    chain.runs=SimpleNamespace(run=lambda _:run, update_run=lambda _,**kw:states.append(kw))
    assert chain._problems(run)==[]
    assert chain.awaited(run['id'])==[LOCAL_REVIEW_RESERVE]
    with pytest.raises(ValueError): chain._agree(run,[])
    chain._agree(run,[LOCAL_REVIEW_RESERVE])
    assert states[0]['accepted']['reserves']==[LOCAL_REVIEW_RESERVE]

def test_real_integration_gate_requires_acceptance_of_local_review_reserve(world):
    from test_orchestrator import Scripted, good, sh
    chain, run_id = world(Scripted('dev', build=good), Scripted('reviewer'))
    assert chain.execute(run_id) == 'delivered'
    run = world.runs.run(run_id)
    # Inject the exact persisted classification to exercise the actual gate,
    # separate from the model selection/qualification tests.
    review = dict(run['review'], local_bounded=True, independent=False, other_model=True)
    world.runs.update_run(run_id, review=review)
    before=sh(world.root, 'rev-parse', 'HEAD')
    assert chain.awaited(run_id)==[LOCAL_REVIEW_RESERVE]
    with pytest.raises(ValueError, match='accord'):
        chain.integrate(run_id)
    assert sh(world.root, 'rev-parse', 'HEAD')==before
    chain.accept_reserves(run_id,[LOCAL_REVIEW_RESERVE])
    chain.integrate(run_id)
    assert sh(world.root,'rev-parse','HEAD')==run['head_sha']
