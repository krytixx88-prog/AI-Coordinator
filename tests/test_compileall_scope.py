"""Compilation stays inside the mission and never claims absent proofs."""
from types import SimpleNamespace
import pytest
import orchestrator
import toolbox

def generic():
    return ['python.exe','-m','compileall',*toolbox.CHECKERS[toolbox.BUILT_IN][4]]

def configured(tmp_path):
    p=tmp_path/'src'; p.mkdir()
    for f in ('a.py','b.py'): (p/f).write_text('x=1',encoding='utf-8')
    events=[]
    chain=orchestrator.Orchestrator(None,SimpleNamespace(event=lambda _,msg:events.append(msg)),None,tmp_path)
    run={'id':'r','base_sha':'before','head_sha':'after','plan':[{'changes_files':True,'files':['src/a.py','src/new.py']}]}
    chain._git=lambda *_:'src/a.py\0src/b.py\0'
    return chain,run,events

def test_baseline_targets_real_existing_files_only(tmp_path):
    chain,run,events=configured(tmp_path)
    tools=[(generic(),'compileall')]
    selected=chain._baseline_syntax(run,tmp_path,[['venv/python.exe','-m','pytest','-q']],tools)
    assert selected==[(['venv/python.exe','-m','compileall','-q','src/a.py'],'compileall')]
    assert 'aucune preuve initiale' in events[-1]
    run['plan']=None
    assert chain._baseline_syntax(run,tmp_path,[],tools)==[]
    assert 'sans parcourir le dépôt' in events[-1]

def test_result_scope_deduplicates_only_actual_success(tmp_path):
    chain,run,events=configured(tmp_path)
    commands=[['venv/python.exe','-m','pytest','-q']]
    expected=['venv/python.exe','-m','compileall','-q','src/a.py','src/b.py']
    row={'argv':expected,'status':'passed','code':0,'asked':True,'output':''}
    assert chain._result_syntax(run,tmp_path,commands,[(generic(),'compileall')],[row])==[]
    assert row['tool']=='compileall' and row['compile_scope']==['src/a.py','src/b.py']
    assert 'non relancée' in events[-1]

@pytest.mark.parametrize('bad', [
    {'argv':['venv/python.exe','-m','compileall','-q','src/a.py']},
    {'argv':['python.exe','-m','compileall','-q','src/a.py','src/b.py']},
    {'status':'failed','code':1},{'incomplet':True},{'code':None},{'code':False}
])
def test_unproven_compilation_keeps_scoped_check(tmp_path,bad):
    chain,run,_=configured(tmp_path)
    commands=[['venv/python.exe','-m','pytest','-q']]
    argv=['venv/python.exe','-m','compileall','-q','src/a.py','src/b.py']
    row={'argv':argv,'status':'passed','code':0,'output':'',**bad}
    assert chain._result_syntax(run,tmp_path,commands,[(generic(),'compileall')],[row])==[(argv,'compileall')]
    assert 'tool' not in row

def test_unsafe_or_unknown_diff_never_falls_back_to_whole(tmp_path):
    chain,run,_=configured(tmp_path)
    for changed in ('missing.py\0','../escape.py\0','src/a.py','src/a.py\0src/new.py\0'):
        chain._git=lambda *_,changed=changed:changed
        with pytest.raises(orchestrator.Suspended):
            chain._result_syntax(run,tmp_path,[],[(generic(),'compileall')],[])
    chain._git=lambda *_:''
    assert chain._result_syntax(run,tmp_path,[],[(generic(),'compileall')],[])==[]

def test_other_tools_unchanged_and_compile_cache_is_isolated(tmp_path):
    chain,run,_=configured(tmp_path)
    other=(['gitleaks.exe','dir','.','--redact'],'Gitleaks')
    assert chain._result_syntax(run,tmp_path,[],[other],[])==[other]
    argv=['python.exe','-m','compileall','-q','src/a.py','src/b.py']
    box=SimpleNamespace(own=tmp_path/'own',copy=tmp_path)
    assert orchestrator._isolated_compileall(argv,box)==[argv[0],'-X','pycache_prefix='+str(box.own/'temp'/'compileall-cache'),*argv[1:]]
    assert orchestrator._isolated_compileall([*argv,'src'],box)==[*argv,'src']

def test_light_review_cannot_reuse_narrower_baseline_for_new_files():
    def row(paths):
        return {'argv':['python.exe','-m','compileall','-q',*paths],'status':'passed',
                'code':0,'tool':'compileall','compile_scope':paths,'output':''}
    run={'baseline':[row(['a.py'])],'tests':{'results':[row(['a.py','b.py'])]},
         'tools':{'checks':[{'name':'compileall','argv':generic(),'url':toolbox.BUILT_IN}]}}
    assert not orchestrator._bounded_supplemental_checks(run)
    run['tests']['results']=[row(['a.py'])]
    assert orchestrator._bounded_supplemental_checks(run)


def test_baseline_explicit_compilation_is_not_repeated(tmp_path):
    chain,run,events=configured(tmp_path)
    argv=['venv/python.exe','-m','compileall','-q','src/a.py']
    row={'argv':argv,'status':'passed','code':0,'output':''}
    assert chain._baseline_syntax(run,tmp_path,[argv],[(generic(),'compileall')],[row])==[]
    assert row['tool']=='compileall' and row['compile_scope']==['src/a.py']
    assert 'non relancée' in events[-1]

def test_result_reuses_same_literal_set_even_when_order_differs(tmp_path):
    chain,run,_=configured(tmp_path)
    argv=['python.exe','-m','compileall','-q','src/b.py','src/a.py']
    row={'argv':argv,'status':'passed','code':0,'output':''}
    assert chain._result_syntax(run,tmp_path,[],[(generic(),'compileall')],[row])==[]
    assert row['argv']==argv and row['compile_scope']==['src/b.py','src/a.py']


def test_explicit_integral_catalogue_without_manual_command_is_suspended(tmp_path):
    chain,run,_=configured(tmp_path)
    run['tools']={'choices':['compileall | utiliser | Compiler tout le dépôt']}
    with pytest.raises(orchestrator.Suspended,match='intégrale'):
        chain._baseline_syntax(run,tmp_path,[],[(generic(),'compileall')])
    with pytest.raises(orchestrator.Suspended,match='intégrale'):
        chain._result_syntax(run,tmp_path,[],[(generic(),'compileall')],[])
    run['tools']['choices']=['compileall | utiliser | Vérifier les fichiers modifiés sans compiler tout le dépôt']
    assert chain._baseline_syntax(run,tmp_path,[],[(generic(),'compileall')])
