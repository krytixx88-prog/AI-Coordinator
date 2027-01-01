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

def _with_compileall(run):
    from toolbox import BUILT_IN
    argv = ["python", "-m", "compileall", "-q", "."]
    run["tools"] = {"checks": [{"name": "compileall", "argv": argv, "url": BUILT_IN, "only": ".py"}]}
    row = {"command": "python -m compileall -q .", "argv": argv, "tool": "compileall",
           "status": "passed", "code": 0, "output": ""}
    run["baseline"].append(dict(row))
    run["tests"]["results"].append(dict(row))


def test_bounded_review_accepts_passed_approved_compileall_as_supplement(scenario):
    chain, run, makers, _ = scenario
    _with_compileall(run)
    assert chain._bounded_review_scope(run, {"acceptance": ["add fonctionne"]}, makers)


@pytest.mark.parametrize("bad", ["failed", "incomplete", "unknown", "bad_argv", "not_approved",
                                "no_baseline", "baseline_failed", "only_tool", "too_many_criteria"])
def test_supplement_never_replaces_primary_proof_or_advanced_guard(scenario, bad):
    chain, run, makers, _ = scenario
    _with_compileall(run)
    criteria = ["add fonctionne"]
    row = run["tests"]["results"][-1]
    if bad == "failed": row.update(status="failed", code=1)
    if bad == "incomplete": row["incomplet"] = {"collecte": 1}
    if bad == "unknown": row["tool"] = "mystery"
    if bad == "bad_argv": row["argv"] = ["python", "-c", "print('x')"]
    if bad == "not_approved": run["tools"]["checks"] = []
    if bad == "no_baseline": run["baseline"].pop()
    if bad == "baseline_failed": run["baseline"][-1].update(status="failed", code=1)
    if bad == "only_tool": run["tests"]["results"].pop(0)
    if bad == "too_many_criteria": criteria = ["one", "two", "three", "four"]
    assert not chain._bounded_review_scope(run, {"acceptance": criteria}, makers)

def test_mechanical_proof_counts_tests_not_compileall(scenario):
    from orchestrator import bounded_mechanical_criteria
    _, run, _, _ = scenario
    _with_compileall(run)
    criteria = ["Les tests existants passent"]
    remaining, proven = bounded_mechanical_criteria(criteria, run["tests"]["results"])
    assert not remaining and len(proven) == 1
    assert proven[0]["evidence"].startswith("1 commande")
    remaining, proven = bounded_mechanical_criteria(criteria, [run["tests"]["results"][-1]])
    assert remaining == criteria and not proven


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
    monkeypatch.setattr(agent,'BOUNDED_REVIEW_CONTROL_DIGESTS',frozenset(installed.values()))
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

@pytest.fixture
def structured_facts():
    from orchestrator import bounded_review_facts
    return bounded_review_facts(
        'diff --git a/calc.py b/calc.py\n-    return a - b\n+    return a + b',
        [{'output': 'AssertionError: -1 != 5'}],
        [{'output': 'Ran 1 test in 0.001s\r\n\r\nOK\r\n'}])


def local_response():
    return {'criteria': {
        'C1': {'status': 'met', 'fact': 'D1', 'quote': 'return a + b'},
        'C2': {'status': 'met', 'fact': 'T1', 'quote': 'Ran 1 test in 0.001s'},
    }, 'observations': []}


def test_structured_local_review_is_derived_not_asserted(structured_facts):
    from agents import check_schema
    from orchestrator import bounded_review_schema, bounded_review_assessment
    criteria = ['add fonctionne', 'tests réussis']
    schema = bounded_review_schema(criteria, structured_facts)
    assert 'verdict' not in schema['properties']
    assert 'summary' not in schema['properties']
    data = local_response()
    check_schema(data, schema)
    review, reasons = bounded_review_assessment(criteria, structured_facts, data)
    assert not reasons and review['verdict'] == 'approved'
    assert review['criteria'][0]['evidence'] == 'D1 : return a + b'
    assert review['criteria'][1]['evidence'].startswith('T1 : Ran 1 test')


@pytest.mark.parametrize('bad', [
    'missing','duplicate','unknown','unverified','unmet','contradictory',
    'invented_quote','baseline_quote','short_quote','blocking','uncertain','unsupported_minor'])
def test_structured_local_review_cannot_discard_objection_or_invent_proof(structured_facts, bad):
    from orchestrator import bounded_review_assessment
    data = local_response()
    first = data['criteria']['C1']
    if bad == 'missing': data['criteria'].pop('C2')
    if bad == 'duplicate': data['criteria'] = [first, first]
    if bad == 'unknown': data['criteria']['C3'] = data['criteria'].pop('C1')
    if bad in ('unverified','unmet','contradictory'): first['status'] = bad
    if bad == 'invented_quote': first['quote'] = 'return a * b'
    if bad == 'baseline_quote': first.update(fact='B1', quote='AssertionError: -1 != 5')
    if bad == 'short_quote': first['quote'] = 'return'
    if bad in ('blocking','uncertain','unsupported_minor'):
        data['observations'] = [{'severity': 'minor' if bad == 'unsupported_minor' else bad,
            'description': 'Risque non réglé', 'fact': 'D1',
            'quote': 'return a * b' if bad == 'unsupported_minor' else 'return a + b'}]
    review, reasons = bounded_review_assessment(['add fonctionne', 'tests réussis'], structured_facts, data)
    assert review is None and reasons


def test_minor_proven_observation_is_preserved(structured_facts):
    from orchestrator import bounded_review_assessment
    data = local_response()
    data['observations'] = [{'severity':'minor','description':'Une remarque', 'fact':'D1', 'quote':'return a + b'}]
    review, reasons = bounded_review_assessment(['add fonctionne','tests réussis'], structured_facts, data)
    assert not reasons and review['issues'][0]['description']=='Une remarque'
    assert review['issues'][0]['fix'] is False

def test_basic_stage_qualification_does_not_qualify_review(monkeypatch):
    import urllib.request
    agent=OllamaAgent('qwen2.5-coder:7b')
    installed=dict(agent.BOUNDED_REVIEW_DIGESTS)
    class Answer:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def read(self): return json.dumps({'models':[{'name':n,'digest':d} for n,d in installed.items()]})
    monkeypatch.setattr(urllib.request,'build_opener',lambda *_: SimpleNamespace(open=lambda *a,**k: Answer()))
    monkeypatch.setattr(agent,'BOUNDED_REVIEW_CONTROL_DIGESTS',frozenset())
    assert agent.bounded_review_model([agent.model]) is None


def test_machine_proves_only_literal_test_success(scenario):
    from orchestrator import bounded_mechanical_criteria
    _,run,_,_=scenario
    results=run['tests']['results']
    criteria=['Les tests existants réussissent.', 'Aucune régression.', 'add fonctionne']
    remaining,proved=bounded_mechanical_criteria(criteria,results)
    assert remaining==criteria[1:]
    assert [r['criterion'] for r in proved]==criteria[:1]
    result=results[0] | {'code':1}
    remaining,proved=bounded_mechanical_criteria(criteria,[result])
    assert remaining==criteria and not proved


def test_local_source_facts_include_only_referenced_test_source(scenario):
    chain,run,_,_=scenario
    run['baseline'][0]['output']='File "C:\\test\\test_calc.py", line 5'
    listed=[]
    def fakegit(repo,command,*args):
        if command=='ls-tree': return 'test_calc.py\0test_other.py\0secret_test.py\0'
        if command=='show':
            listed.append(args[0])
            return 'assert add(2, 3) == 5'
        raise ValueError(command)
    chain._git=fakegit
    facts=chain._bounded_test_sources(run)
    assert list(facts)==['S1'] and listed==['new:test_calc.py']
    assert 'assert add(2, 3) == 5' in facts['S1']

def test_bounded_free_independent_controller_only_with_current_proof_and_authorized_writer(tmp_path, monkeypatch):
    from agents import OpenCodeAgent, ECONOMY
    from datetime import datetime
    agent=OpenCodeAgent(executable='fake.exe')
    writer=OllamaAgent('qwen2.5-coder:7b')
    monkeypatch.setattr(writer,'verified_bounded_writers',lambda names: {'qwen2.5-coder:7b':'qualified'} if names==['qwen2.5-coder:7b'] else {})
    pool=AgentPool(tmp_path/'settings.json',[writer,agent])
    pool.set_enabled('opencode',True); pool.set_enabled('ollama',True)
    monkeypatch.setattr(pool,'status',lambda _:AgentStatus('ready','fake'))
    import agents
    monkeypatch.setattr(agents.time,'time',lambda:datetime.fromisoformat('2026-12-31T16:10:00+00:00').timestamp())
    makers=[{'agent':'ollama','model':'qwen2.5-coder:7b'}]
    choice=pool.bounded_independent_review(makers)
    assert choice and choice.agent.id=='opencode' and choice.agent.model=='opencode/deepseek-v4.1-flash-free'
    assert choice.level==ECONOMY and ADVANCED not in choice.agent.levels()
    assert pool.bounded_independent_review(makers+[{ 'agent':'opencode','model':agent.model}]) is None
    assert pool.bounded_independent_review([{'agent':'ollama','model':'unknown'}]) is None
    pool.set_enabled('opencode',False)
    assert pool.bounded_independent_review(makers) is None
    pool.set_enabled('opencode',True)
    monkeypatch.setattr(agent,'withdrawn',{agent.model})
    assert pool.bounded_independent_review(makers) is None
    monkeypatch.setattr(agent,'withdrawn',set())
    monkeypatch.setattr(agents.time,'time',lambda:datetime.fromisoformat('2027-01-08T00:00:00+00:00').timestamp())
    assert pool.bounded_independent_review(makers) is None


def test_independent_bounded_does_not_claim_advanced_or_allow_integration_without_reserve(world):
    from orchestrator import INDEPENDENT_BOUNDED_RESERVE, advanced_independent_review
    from test_orchestrator import Scripted, good, sh
    chain, run_id=world(Scripted('dev',build=good),Scripted('reviewer'))
    assert chain.execute(run_id)=='delivered'
    run=world.runs.run(run_id)
    review=dict(run['review'],bounded_independent=True,independent=True,required_level=ADVANCED,effective_level=1)
    world.runs.update_run(run_id,review=review)
    assert not advanced_independent_review(review)
    before=sh(world.root,'rev-parse','HEAD')
    assert chain.awaited(run_id)==[INDEPENDENT_BOUNDED_RESERVE]
    with pytest.raises(ValueError,match='accord'):
        chain.integrate(run_id)
    assert sh(world.root,'rev-parse','HEAD')==before
    chain.accept_reserves(run_id,[INDEPENDENT_BOUNDED_RESERVE])
    chain.integrate(run_id)
    assert sh(world.root,'rev-parse','HEAD')==run['head_sha']

def test_bounded_control_is_not_a_proof_without_reserve(scenario):
    from ai_coordinator_gui.services.coordination import CoordinationService
    _,run,_,_=scenario
    run['review']={'commit':'new','verdict':'approved','criteria':[{'status':'met'}],'independent':True,'bounded_independent':True}
    stub=SimpleNamespace(_echecs=lambda _: (True,[]))
    assert CoordinationService._proven(stub,run)=='à vérifier'

@pytest.mark.parametrize('bad',[None,'known_failure','unknown_failure','incomplete','infra','sensitive',
                                'baseline_test_changed','advanced','corrected','asked','unplanned'])
def test_mechanical_repair_requires_new_proven_failure_and_bounded_scope(scenario,bad):
    chain,run,makers,git=scenario
    makers[0].update(kind='development', state='completed')
    chain.runs=SimpleNamespace(steps=lambda _:makers)
    chain._forbidden=lambda _: []
    run['baseline']=[dict(command='pytest',status='passed',code=0,output='1 passed in 0.02s')]
    run['tests']['results']=[dict(command='pytest',status='failed',code=1,output='1 failed in 0.01s',failed=['test_add'])]
    if bad=='known_failure':run['baseline'][0]['status']='failed'
    if bad=='unknown_failure':run['tests']['results'][0].update(output='command refused',failed=[])
    if bad=='incomplete':run['tests']['results'][0]['incomplet']=True
    if bad=='infra':run['tests']['results'][0]['enceinte']='refus'
    if bad=='sensitive':chain._wish=lambda _: 'migration des données'
    if bad=='baseline_test_changed':
        git.update({'--numstat':'1\t1\ttest_calc.py','--name-status':'M\ttest_calc.py'})
    if bad=='advanced':run['plan'][0]['difficulty']='complex'
    if bad=='corrected':run['corrections']=1
    if bad=='asked':run['tests']['results'][0]['asked']=True
    if bad=='unplanned':makers[0]['detail']['unplanned']=['x']
    scope,level=chain._mechanical_repair_scope(run,{'acceptance':['add fonctionne'],'requirements':[]})
    assert bool(scope)==(bad is None)
    if scope: assert scope==('calc.py',) and level==STANDARD


def test_measured_regression_can_be_corrected_before_missing_advanced_review(world):
    from test_orchestrator import Scripted, bad, good, sh
    class Current(Scripted):
        def levels(self): return [STANDARD]
    stages=iter([bad,good])
    agent=Current('current',advanced=False,build=lambda folder,prompt:next(stages)(folder,prompt))
    chain,run_id=world(agent,lots=('Corriger la fonction add de calc.py sans modifier les tests existants ni ajouter de fichier.',))
    before=sh(world.root,'rev-parse','HEAD')
    assert chain.execute(run_id)=='suspended'
    run=world.runs.run(run_id)
    assert run['corrections']==1 and agent.calls.count('write')==2, (run['message'],run['plan'],run['baseline'],run['tests'],agent.calls,world.runs.steps(run_id))
    assert run['tests']['results'][0]['status']=='passed'
    assert not run['review'] and sh(world.root,'rev-parse','HEAD')==before
    assert 'contrôle' in run['message']

def test_structured_local_compaction_keeps_exact_request_and_failed_tests(tmp_path):
    import json
    from orchestrator_local import _compact_prompt_for_local
    (tmp_path/'duree.js').write_text('return 0;',encoding='utf-8')
    data={'demande':'65 secondes donne 1:05 ; aucune dépendance.',
          'cadrage':{'requirements':['Pas d’heures sous une heure.'],'acceptance':['0:00 si vide.']},
          'etape':{'files':['duree.js'],'instructions':'Réparer le format'},
          'defauts':['duree.test.js:5 attendu 1:12'],
          'tests':[{'command':'npm test','status':'failed','code':1,
                    'output':'Expected 1:12, received 0:01:12\n'+'e'*8000}],
          'difference':'diff --git a/duree.js b/duree.js\n'+'x'*18000}
    prompt='Format JSON obligatoire.\n\nRègles de réalisation.\n\n--- DONNÉES ---\n'+json.dumps(data,ensure_ascii=False)
    compact=_compact_prompt_for_local(tmp_path,prompt,4000)
    assert len(compact)<=4000
    assert 'Format JSON obligatoire' in compact and 'Règles de réalisation' in compact
    _,payload=compact.split('\n\n--- DONNÉES ---\n',1)
    kept,_=json.JSONDecoder().raw_decode(payload)
    assert kept['demande']==data['demande'] and kept['cadrage']==data['cadrage']
    assert kept['defauts']==data['defauts'] and 'Expected 1:12' in kept['tests'][0]['output']


def test_structured_local_compaction_does_not_truncate_essential_contract(tmp_path):
    import json
    from agents import AgentError
    from orchestrator_local import _compact_prompt_for_local
    prompt='Règles\n\n--- DONNÉES ---\n'+json.dumps({'demande':'x'*9000})
    with pytest.raises(AgentError,match='essentielles'):
        _compact_prompt_for_local(tmp_path,prompt,4000)


@pytest.mark.parametrize('payload', [{}, {'requirements': []}, {'acceptance': ['x']},
                                     {'requirements': None, 'acceptance': ['x']},
                                     {'requirements': [None], 'acceptance': ['x']},
                                     {'requirements': [], 'acceptance': 'x'}])
def test_mechanical_repair_refuses_missing_or_malformed_contract(scenario, payload):
    chain, run, makers, git = scenario
    run['baseline'] = [dict(command='pytest', status='passed', code=0, output='1 passed in 0.02s')]
    run['tests']['results'] = [dict(command='pytest', status='failed', code=1, output='1 failed in 0.01s', failed=['test_add'])]
    chain._repo = lambda _: pytest.fail('Aucune réparation autorisée sans contrat lisible')
    assert chain._mechanical_repair_scope(run, payload) == ((), None)


def test_missing_module_not_confused_with_dns_or_permission():
    from orchestrator import WALL, _only_missing_test_module
    ids=['tests/test_new.py::test_a','tests/test_new.py::test_b']
    output="E       ModuleNotFoundError: No module named 'pkg.new'\nE       ModuleNotFoundError: No module named 'pkg.new'\n2 failed in 0.1s"
    assert not WALL.search(output)
    assert _only_missing_test_module(output,ids)=='pkg.new'
    assert WALL.search('getaddrinfo ENOTFOUND example.test')
    assert WALL.search('EAI_AGAIN')
    assert WALL.search('WinError 10013')
    assert _only_missing_test_module(output+'\ngetaddrinfo ENOTFOUND example.test',ids) is None
    assert _only_missing_test_module(output.replace("'pkg.new'", "'pkg.other'", 1),ids) is None
    assert _only_missing_test_module(output+'\nE       AssertionError: mismatch',ids) is None
    assert _only_missing_test_module(output,['tests/test_new.py::test_a']) is None


@pytest.mark.parametrize('bad',[None,'wrong_module','no_diagnostic','wrong_base','not_collected','not_verified',
                                'rights','unverified','new_regression','not_created','wrong_plan','multi_file','non_python',
                                'sensitive','unstable','incomplete','unplanned','new_test_file'])
def test_tdd_repair_requires_exact_missing_created_module(scenario,bad):
    from test_orchestrator import spec
    chain,run,makers,git=scenario
    makers[0].update(kind='development',state='completed')
    chain.runs=SimpleNamespace(steps=lambda _:makers)
    chain._forbidden=lambda _:[]
    path='src/pkg/new.py'; test='tests/test_new.py::test_a'; file=test.split('::')[0]
    run['plan']=[spec(0,files=[path])]
    run['baseline']=[dict(command='pytest',status='ready',code=0,argv=['python','-m','pytest','--collect-only'],charges=[test])]
    origin=dict(base='old',status='failed',failed=[test],verifies=[file],missing_test_module='pkg.new')
    row=dict(command='pytest',status='failed',code=1,output='1 failed in 0.01s',failed=[test],deja_avant=[test],nouveaux=[],origine_tests=origin)
    run['tests']['results']=[row]
    git.update({'--numstat':'3\t0\t'+path,'--name-status':'A\t'+path})
    if bad=='wrong_module':origin['missing_test_module']='pkg.other'
    if bad=='no_diagnostic':origin.pop('missing_test_module')
    if bad=='wrong_base':origin['base']='other'
    if bad=='not_collected':run['baseline'][0]['charges']=[]
    if bad=='not_verified':origin['verifies']=[]
    if bad=='rights':origin['droits']=True
    if bad=='unverified':row['origine_non_verifiee']=[test]
    if bad=='new_regression':row['nouveaux']=[test];row['deja_avant']=[]
    if bad=='not_created':git['--name-status']='M\t'+path
    if bad=='wrong_plan':run['plan'][0]['files']=['src/pkg/other.py']
    if bad=='multi_file':git.update({'--numstat':'3\t0\t'+path+'\n1\t1\tcalc.py','--name-status':'A\t'+path+'\nM\tcalc.py'})
    if bad=='non_python':git.update({'--numstat':'3\t0\t'+path+'.md','--name-status':'A\t'+path+'.md'})
    if bad=='sensitive':chain._wish=lambda _: 'migration des donnees sensibles'
    if bad=='unstable':row['instables']=[test]
    if bad=='incomplete':row['incomplet']=True
    if bad=='unplanned':makers[0]['detail']['unplanned']=['x']
    if bad=='new_test_file':
        path='src/pkg/test_new.py';run['plan'][0]['files']=[path];origin['missing_test_module']='pkg.test_new'
        git.update({'--numstat':'3\t0\t'+path,'--name-status':'A\t'+path})
    scope,level=chain._mechanical_repair_scope(run,{'acceptance':['Le module calcule le resultat attendu'],'requirements':[]})
    assert bool(scope)==(bad is None)
    if scope:assert scope==(path,) and level==STANDARD


def test_tdd_creation_corrected_before_missing_advanced_review(world):
    from test_orchestrator import Scripted, sh, spec
    (world.root/'test_new_feature.py').write_text('def test_feature():\n    from new_feature import value\n    assert value() == 42\n',encoding='utf-8')
    sh(world.root,'add','--','test_new_feature.py');sh(world.root,'commit','-m','preexisting acceptance')
    before=sh(world.root,'rev-parse','HEAD')
    class Current(Scripted):
        def levels(self):return [STANDARD]
    numbers=iter([41,42]); prompts=[]
    def build(folder,prompt):
        prompts.append(prompt)
        (folder/'new_feature.py').write_text('def value():\n    return '+str(next(numbers))+'\n',encoding='utf-8')
    agent=Current('current',advanced=False,build=build,plan=[spec(0,files=['new_feature.py'])])
    chain,run_id=world(agent,lots=('Creer uniquement new_feature.py pour satisfaire le test preexistant.',),acceptance=('Le test preexistant passe.',),etapes=['1 | standard | new_feature.py | -'])
    assert chain.execute(run_id)=='suspended'
    run=world.runs.run(run_id)
    assert run['corrections']==1 and agent.calls.count('write')==2,(run['message'],run['tests'],world.runs.steps(run_id))
    assert run['tests']['results'][0]['status']=='passed' and not run['review']
    assert 'Tests de la creation toujours en echec' in prompts[-1]
    assert sh(world.root,'rev-parse','HEAD')==before and not (world.root/'new_feature.py').exists()

@pytest.fixture
def pytest_origin(scenario, monkeypatch, tmp_path):
    import orchestrator
    chain, run, makers, git = scenario
    words = ['pytest', '-q', 'test_calc.py']
    key = ' '.join(words)
    stamp = ['pytest.exe', 1, 2, 3, 4, 'Windows', 'mxc']
    selected = ['test_calc.py::test_two', 'test_calc.py::test_zero']
    run['root'] = str(tmp_path)
    run['commands'] = [words]
    run['tests']['results'] = [dict(command=key, argv=words, status='passed', code=0,
                                  output='2 passed in 0.02s', empreinte=stamp)]
    run['baseline'] = [dict(command=key, argv=[*words,'--collect-only'], status='ready',
                            code=0, collected=2, charges=selected, empreinte=stamp)]
    (tmp_path/'test_calc.py').write_text('pass')
    states, attempts, events = [], [], []
    chain._checkout = lambda _, sha: states.append(sha) or tmp_path
    chain._require_tool_command = lambda *_: None
    chain.runs = SimpleNamespace(update_run=lambda _, **kw: run.update(kw),
                                event=lambda _, msg: events.append(msg))
    box = SimpleNamespace(mxc=True)
    from contextlib import nullcontext
    monkeypatch.setattr(orchestrator, 'Enclosure', lambda *_: nullcontext(box))
    monkeypatch.setattr(orchestrator, '_print', lambda *_: stamp)
    result = dict(status='failed', code=1, output='1 failed, 1 passed in 0.02s',
                  failed=[selected[0]])
    chain._launch = lambda *a, **k: attempts.append((a[2], k['limit'])) or dict(result)
    return chain, run, makers, git, result, states, attempts


def test_replay_proves_an_actual_small_pytest_regression_without_losing_collection(pytest_origin):
    chain, run, makers, _, _, states, attempts = pytest_origin
    payload = {'acceptance':['add fonctionne']}
    assert not chain._bounded_review_scope(run,payload,makers)
    assert chain._bounded_review_scope(run,payload,makers,require_origin=False)
    assert chain._bounded_origin_probe(run, None, None)
    assert states == ['old','new'] and len(attempts)==1
    assert run['baseline'][0]['status']=='ready'
    assert chain._bounded_review_scope(run,payload,makers)
    before=chain._bounded_review_baseline(run)
    assert len(before)==2 and before[1]['failed']==['test_calc.py::test_two']
    assert not chain._bounded_origin_probe(run, None, None)
    assert len(attempts)==1


@pytest.mark.parametrize('bad', ['green','unknown_id','count','skipped','rights','incomplete','uncollected',
                                'wrong_stamp','wrong_words','partial','asked','conserves','too_many','stale'])
def test_replay_never_accepts_inconclusive_or_mismatched_results(pytest_origin,bad):
    chain,run,makers,_,result,states,attempts=pytest_origin
    before=run['baseline'][0];after=run['tests']['results'][0]
    if bad=='green': result.update(status='passed',code=0,output='2 passed in 0.02s',failed=[])
    if bad=='unknown_id':result['failed']=['test_calc.py::unknown']
    if bad=='count':result['output']='1 failed in 0.02s'
    if bad=='skipped':result['output']='1 failed, 1 skipped in 0.02s'
    if bad=='rights':result['droits']=True
    if bad=='incomplete':result['incomplet']={'manquants':1}
    if bad=='uncollected':before.pop('charges')
    if bad=='wrong_stamp':after['empreinte']=['changed']
    if bad=='wrong_words':after['argv']=['pytest','-q','other.py']
    if bad=='partial':after['partial']=True
    if bad=='asked':after['asked']=True
    if bad=='conserves':after['conserves']={'test_calc.py':'old'}
    if bad=='too_many':before['collected']=61
    if bad=='stale':run['tests']['commit']='old'
    assert not chain._bounded_origin_probe(run,None,None)
    assert not chain._bounded_review_scope(run,{'acceptance':['add fonctionne']},makers)
    assert len(chain._bounded_review_baseline(run))==1
    if attempts:
        assert states==['old','new']
        assert not chain._bounded_origin_probe(run,None,None)
        assert len(attempts)==1


def test_new_replay_cannot_be_reused_after_head_changes(pytest_origin):
    chain,run,makers,_,_,_,_=pytest_origin
    assert chain._bounded_origin_probe(run,None,None)
    run['head_sha']=run['tests']['commit']='other'
    assert not chain._bounded_review_scope(run,{'acceptance':['add fonctionne']},makers)

def test_real_pytest_origin_replayed_in_verification_checkout(world):
    import sys
    from test_orchestrator import Scripted, good, sh
    from orchestrator import Control
    (world.root/'calc.py').write_text('def add(a,b): return a-b\n',encoding='utf-8')
    sh(world.root,'add','--','calc.py')
    sh(world.root,'commit','-m','Reproduire regression')
    base=sh(world.root,'rev-parse','HEAD')
    words=[sys.executable,'-m','pytest','-q','test_calc.py']
    chain, rid=world(Scripted('dev',build=good),commands=(words,))
    run=world.runs.run(rid)
    repo=chain._prepare(run)
    control=Control()
    before=chain._measure(world.runs.run(rid),control)
    assert before[0]['status']=='ready' and before[0]['charges']==['test_calc.py::test_add']
    if any(v is None for v in before[0]['empreinte']):
        pytest.skip('Incomplete environment fingerprint: replay is intentionally unavailable')
    good(repo,'')
    sh(repo,'add','--','calc.py')
    sh(repo,'commit','-m','Correction sur la copie')
    head=sh(repo,'rev-parse','HEAD')
    world.runs.update_run(rid,head_sha=head)
    chain._test(rid,control)
    run=world.runs.run(rid)
    assert run['tests']['results'][0]['status']=='passed'
    assert chain._bounded_origin_probe(run,control,lambda *_:None)
    current=world.runs.run(rid)
    assert current['baseline'][0]['status']=='ready'
    replay=chain._bounded_review_baseline(current)[-1]
    assert replay['code']==1 and replay['failed']==['test_calc.py::test_add']
    assert sh(chain._dir(rid)/'verification','rev-parse','HEAD')==head
    assert sh(world.root,'rev-parse','HEAD')==base
    assert 'a-b' in (world.root/'calc.py').read_text(encoding='utf8')
    assert not chain._bounded_origin_probe(current,control,lambda *_:None)


def test_multi_author_split_is_not_eligible_for_single_author_bounded_control(scenario):
    chain, run, makers, _ = scenario
    makers[0]['detail']['auteurs'] = [['opencode', 'free-model', 1],
                                      [makers[0]['agent'], makers[0]['model'], makers[0]['level']]]
    assert not chain._bounded_review_scope(run, {'acceptance': ['add fonctionne']}, makers)
